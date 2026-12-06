#!/usr/bin/env python3
"""Require crate-root deny(unsafe_code) attributes on standard Rust targets."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAYERS = ("apps", "platforms", "foundations", "crates")
LINT = re.compile(r"^\s*#!\s*\[\s*deny\s*\(\s*unsafe_code\s*\)\s*\]\s*$", re.MULTILINE)


def iter_target_roots(package: Path):
    candidates = [package / "src" / "lib.rs", package / "src" / "main.rs", package / "build.rs"]
    for directory in (package / "src" / "bin", package / "examples", package / "benches", package / "tests"):
        if directory.is_dir():
            candidates.extend(path for path in directory.glob("*.rs") if path.is_file())
            candidates.extend(path / "main.rs" for path in directory.iterdir() if path.is_dir())
    seen: set[Path] = set()
    for path in candidates:
        if path.is_file() and path not in seen:
            seen.add(path)
            yield path


def check(root: Path) -> tuple[list[str], int]:
    errors: list[str] = []
    checked = 0
    for layer in LAYERS:
        layer_dir = root / layer
        if not layer_dir.is_dir():
            continue
        for package in sorted(layer_dir.iterdir()):
            if not package.is_dir() or not (package / "Cargo.toml").is_file():
                continue
            targets = list(iter_target_roots(package))
            for target in targets:
                checked += 1
                try:
                    source = target.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError) as exc:
                    errors.append(f"{target.relative_to(root)}: cannot read Rust target: {exc}")
                    continue
                # Require the crate-level lint near the beginning of the target, not a module-level lint.
                prefix = "\n".join(source.splitlines()[:12])
                if not LINT.search(prefix):
                    errors.append(f"{target.relative_to(root)}: missing crate-level #![deny(unsafe_code)]")
    return errors, checked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="workspace root")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error(f"workspace root does not exist: {args.root}")
    errors, checked = check(args.root)
    print(f"Rust target roots checked: {checked}")
    if errors:
        for error in errors:
            print(f"[P0] {error}")
        return 1
    print("[PASS] All standard Rust target roots deny unsafe_code by default.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

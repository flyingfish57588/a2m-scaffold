#!/usr/bin/env python3
"""Validate formal document metadata, unique IDs, and relative Markdown links."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
FORMAL_DOCS = [
    *sorted((DOCS / "architecture").glob("*.md")),
    *sorted((DOCS / "process").rglob("*.md")),
    *sorted((DOCS / "maps").rglob("*.md")),
    DOCS / "PROJECT-MAP.md",
    *sorted((DOCS / "testing").glob("*.md")),
    *sorted((DOCS / "engineering").glob("*.md")),
    *sorted((DOCS / "security").glob("*.md")),
    *sorted((DOCS / "features").rglob("*.md")),
    DOCS / "README.md",
]
REQUIRED_FIELDS = {"id", "title", "version", "status", "owner", "created", "updated"}
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")


def strip_code_fences(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.DOTALL)


def read_front_matter(path: Path) -> dict[str, str]:
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing YAML Front Matter")
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("unterminated YAML Front Matter") from exc
    data: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"invalid Front Matter line: {line}")
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"\'')
    return data


def check_links(path: Path) -> list[str]:
    content = strip_code_fences(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for raw_target in LINK_RE.findall(content):
        target = raw_target.strip().split(maxsplit=1)[0].strip("<>")
        parsed = urlparse(target)
        if parsed.scheme or target.startswith("#") or target.startswith("//"):
            continue
        target_path = unquote(parsed.path)
        if not target_path:
            continue
        resolved = (path.parent / target_path).resolve()
        if not resolved.exists():
            errors.append(f"{path.relative_to(ROOT)}: broken link -> {target}")
    return errors


def main() -> int:
    errors: list[str] = []
    ids: dict[str, Path] = {}
    for path in FORMAL_DOCS:
        if not path.is_file():
            errors.append(f"required formal document missing: {path.relative_to(ROOT)}")
            continue
        try:
            metadata = read_front_matter(path)
            missing = REQUIRED_FIELDS - metadata.keys()
            if missing:
                errors.append(f"{path.relative_to(ROOT)}: missing metadata fields {sorted(missing)}")
            doc_id = metadata.get("id", "")
            if doc_id:
                if doc_id in ids:
                    errors.append(f"duplicate document id {doc_id}: {ids[doc_id].relative_to(ROOT)} and {path.relative_to(ROOT)}")
                ids[doc_id] = path
            if metadata.get("status") not in {"draft", "in-review", "active", "deprecated"}:
                errors.append(f"{path.relative_to(ROOT)}: invalid status {metadata.get('status')!r}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata.get("created", "")):
                errors.append(f"{path.relative_to(ROOT)}: created must be YYYY-MM-DD")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata.get("updated", "")):
                errors.append(f"{path.relative_to(ROOT)}: updated must be YYYY-MM-DD")
        except Exception as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")

    feature_root = DOCS / "features"
    if feature_root.exists():
        for feature_dir in sorted(p for p in feature_root.iterdir() if p.is_dir()):
            if not (feature_dir / "README.md").is_file():
                errors.append(f"{feature_dir.relative_to(ROOT)}: feature document package requires README.md index")

    for path in sorted(DOCS.rglob("*.md")):
        errors.extend(check_links(path))
    errors.extend(check_links(ROOT / "README.md"))
    errors.extend(check_links(ROOT / "AGENTS.md"))

    print(f"Formal documents checked: {len([p for p in FORMAL_DOCS if p.is_file()])}")
    print(f"Markdown files scanned for relative links: {len(list(DOCS.rglob('*.md'))) + 2}")
    if errors:
        print("Documentation validation errors:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("[PASS] Document metadata, IDs, and local Markdown links are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

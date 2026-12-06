#!/usr/bin/env python3
"""Report graded Rust source-organization warnings without replacing Rust parsing or Clippy."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAYER_DIRS = ("apps", "platforms", "foundations", "crates")
PRODUCTION_FILE_LIMIT = 500
TEST_HELPER_MISPLACEMENT = "common.rs"
GENERATED_MARKERS = ("@generated", "code generated", "automatically generated")


@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    path: str
    message: str
    lines: int | None = None


def is_test_only(path: Path) -> bool:
    return "tests" in path.parts or path.name == "tests.rs" or path.name.endswith("_tests.rs") or path.name.startswith("test_")


def is_generated(path: Path) -> bool:
    if "generated" in path.parts or path.name.endswith(".generated.rs"):
        return True
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:2048].lower()
    except OSError:
        return False
    return any(marker in head for marker in GENERATED_MARKERS)


def scan(root: Path) -> tuple[list[Finding], int, int]:
    findings: list[Finding] = []
    production_count = 0
    test_count = 0

    for layer in LAYER_DIRS:
        layer_root = root / layer
        if not layer_root.is_dir():
            continue
        for package_root in sorted(path for path in layer_root.iterdir() if path.is_dir()):
            for path in sorted(package_root.rglob("*.rs")):
                if not path.is_file() or any(part in {"target", ".git"} for part in path.parts) or is_generated(path):
                    continue
                if is_test_only(path):
                    test_count += 1
                    continue
                production_count += 1
                try:
                    line_count = len(path.read_text(encoding="utf-8").splitlines())
                except (OSError, UnicodeDecodeError) as exc:
                    findings.append(Finding("P0", "SOURCE_READ_ERROR", path.relative_to(root).as_posix(), str(exc)))
                    continue
                if line_count > PRODUCTION_FILE_LIMIT:
                    findings.append(
                        Finding(
                            "P1",
                            "PRODUCTION_FILE_OVER_LIMIT",
                            path.relative_to(root).as_posix(),
                            f"生产 Rust 文件 {line_count} 行，超过默认 {PRODUCTION_FILE_LIMIT} 行；请评估职责拆分或记录经批准的例外。",
                            line_count,
                        )
                    )

        # Cargo treats each top-level tests/*.rs as an integration-test target.
        # Shared helper modules belong under tests/common/mod.rs, not tests/common.rs.
        for common in sorted(layer_root.glob("*/tests/common.rs")):
            findings.append(
                Finding(
                    "P1",
                    "MISPLACED_TEST_COMMON",
                    common.relative_to(root).as_posix(),
                    "共享测试辅助模块建议移至 tests/common/mod.rs，避免被 Cargo 识别为独立集成测试目标。",
                )
            )

    return findings, production_count, test_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="workspace root (defaults to repository root)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error(f"workspace root does not exist: {root}")

    findings, production_count, test_count = scan(root)
    payload = {
        "production_rust_files": production_count,
        "test_only_rust_files": test_count,
        "limits": {"production_file_lines_p1": PRODUCTION_FILE_LIMIT, "function_lines_p1": 100},
        "findings": [asdict(item) for item in findings],
        "note": "文件行数按物理行统计。函数长度由 Clippy clippy::too_many_lines 检查。P1 为预警，不单独阻断 CI。",
    }
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Production Rust files scanned: {production_count}")
        print(f"Test-only Rust files reported separately: {test_count}")
        print(f"Production file default limit: {PRODUCTION_FILE_LIMIT} physical lines (P1 warning)")
        print("Function default limit: 100 lines (Clippy too_many_lines, P1 warning)")
        if findings:
            for item in findings:
                suffix = f" ({item.lines} lines)" if item.lines is not None else ""
                print(f"[{item.level}:{item.code}] {item.path}{suffix}: {item.message}")
        else:
            print("[PASS] No Rust source-organization warnings found.")
        print("P1 warnings are advisory; review or approve an explicit exception before feature acceptance.")

    if any(item.level == "P0" for item in findings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

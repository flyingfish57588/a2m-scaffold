#!/usr/bin/env python3
"""Enforce design and test package completeness before G4 coding authorization."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PRE_G4_STAGES = {"design", "planning"}

DESIGN_TOPICS = (
    ("configuration/defaults", re.compile(r"配置")),
    ("public API contract", re.compile(r"公开\s*API|接口契约|公开接口")),
    ("error taxonomy/redaction", re.compile(r"错误.*脱敏|脱敏.*错误|错误分类")),
    ("resource lifecycle", re.compile(r"生命周期")),
    ("timeout/retry", re.compile(r"超时.*重试|重试.*超时")),
    ("security/TLS/credentials", re.compile(r"TLS|凭据|安全")),
    ("observability", re.compile(r"可观测|tracing|span")),
    ("migration/data consistency", re.compile(r"迁移|数据一致性")),
    ("compatibility", re.compile(r"兼容")),
    ("failure/boundaries", re.compile(r"失败.*边界|边界.*失败|失败与边界")),
    ("risks/open items", re.compile(r"风险|未决")),
)
API_CODE_BLOCK = re.compile(r"```(?:rust|rs)\b[\s\S]*?\bpub\b[\s\S]*?```")
TEST_SECTIONS = (
    "测试目标",
    "测试用例",
    "测试分层与边界",
    "失败与边界场景",
    "实现追踪要求",
    "通过标准",
)
DETAIL_COLUMN_GROUPS = (
    ("Test ID", ("Test ID", "TestID", "TC ID")),
    ("前置条件", ("前置条件", "前提条件")),
    ("测试数据", ("测试数据", "数据与隔离")),
    ("执行步骤", ("执行步骤", "步骤")),
    ("期望结果", ("期望结果", "预期结果", "期望")),
    ("清理", ("清理", "恢复/清理")),
    ("执行命令", ("执行命令", "命令/环境", "环境/命令")),
)
TRACEABILITY_MARKERS = ("// Traceability:", "Traceability:")


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator_row(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def parse_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    lines = text.splitlines()
    tables: list[tuple[list[str], list[list[str]]]] = []
    index = 0
    while index + 1 < len(lines):
        if not lines[index].strip().startswith("|") or not is_separator_row(lines[index + 1]):
            index += 1
            continue
        headers = split_table_row(lines[index])
        rows: list[list[str]] = []
        cursor = index + 2
        while cursor < len(lines) and lines[cursor].strip().startswith("|"):
            rows.append(split_table_row(lines[cursor]))
            cursor += 1
        tables.append((headers, rows))
        index = cursor
    return tables


def resolve_source(root: Path, value: Any, label: str, errors: list[str]) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label} must be a non-empty repository-relative path")
        return None
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        errors.append(f"{label} must stay inside the repository: {value}")
        return None
    path = (root / candidate).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        errors.append(f"{label} escapes the repository: {value}")
        return None
    if not path.is_file():
        errors.append(f"{label} does not exist: {value}")
        return None
    return path


def read_text(path: Path, label: str, errors: list[str]) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"{label} cannot be read: {exc}")
        return ""


def check_design_text(label: str, text: str, errors: list[str]) -> None:
    for topic, pattern in DESIGN_TOPICS:
        if not pattern.search(text):
            errors.append(f"{label}: missing design topic {topic!r}")
    if not API_CODE_BLOCK.search(text):
        errors.append(
            f"{label}: public API contract requires a fenced rust code block with a `pub` signature"
        )


def check_test_text(label: str, text: str, expected_test_ids: set[str], errors: list[str]) -> None:
    for section in TEST_SECTIONS:
        if section not in text:
            errors.append(f"{label}: missing required test section {section!r}")
    if not expected_test_ids:
        return
    detail_table: tuple[list[str], list[list[str]]] | None = None
    for headers, rows in parse_tables(text):
        matched: dict[str, int] = {}
        for group, alternatives in DETAIL_COLUMN_GROUPS:
            for column, header in enumerate(headers):
                if any(alternative in header for alternative in alternatives):
                    matched[group] = column
                    break
        if len(matched) == len(DETAIL_COLUMN_GROUPS):
            detail_table = (headers, rows)
            detail_columns = matched
            break
    if detail_table is None:
        required = ", ".join(group for group, _ in DETAIL_COLUMN_GROUPS)
        errors.append(
            f"{label}: missing a detailed test-case table with columns: {required}"
        )
        return
    _, rows = detail_table
    seen: set[str] = set()
    for row_number, row in enumerate(rows, start=1):
        test_id = row[detail_columns["Test ID"]] if detail_columns["Test ID"] < len(row) else ""
        if test_id not in expected_test_ids:
            continue
        seen.add(test_id)
        for group, _ in DETAIL_COLUMN_GROUPS:
            column = detail_columns[group]
            value = row[column] if column < len(row) else ""
            if not value.strip():
                errors.append(f"{label}: TC row {test_id} has an empty {group!r} cell (row {row_number})")
    missing = sorted(expected_test_ids - seen)
    if missing:
        errors.append(f"{label}: detailed test table does not cover test IDs: {', '.join(missing)}")
    if not any(marker in text for marker in TRACEABILITY_MARKERS):
        errors.append(f"{label}: must document the // Traceability: TC-NNN requirement")


def validate_manifest(root: Path, manifest_path: Path) -> list[str]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{manifest_path.relative_to(root)}: invalid JSON: {exc}"]
    if not isinstance(manifest, dict):
        return [f"{manifest_path.relative_to(root)}: manifest root must be an object"]
    stage = manifest.get("stage")
    if stage not in PRE_G4_STAGES:
        return []
    feature_id = str(manifest.get("feature_id", manifest_path.parent.name))
    label = f"{feature_id} ({manifest_path.relative_to(root)})"
    sources = manifest.get("sources", {})
    if not isinstance(sources, dict):
        return [f"{label}: sources must be an object"]

    design_values = sources.get("design")
    if not isinstance(design_values, list) or not design_values:
        errors.append(f"{label}: sources.design must be a non-empty array")
        design_values = []
    design_paths = [
        resolve_source(root, value, f"{label} sources.design[{index}]", errors)
        for index, value in enumerate(design_values)
    ]
    design_text = "\n".join(
        read_text(path, f"{label} design source {path.relative_to(root)}", errors)
        for path in design_paths
        if path is not None
    )
    if design_text:
        check_design_text(f"{label} design package", design_text, errors)

    test_path = resolve_source(root, sources.get("tests"), f"{label} sources.tests", errors)
    if test_path is not None:
        expected_test_ids: set[str] = set()
        for link in manifest.get("links", []):
            if isinstance(link, dict):
                expected_test_ids.update(
                    value for value in link.get("test_ids", []) if isinstance(value, str)
                )
        check_test_text(
            f"{label} test specification",
            read_text(test_path, f"{label} test specification", errors),
            expected_test_ids,
            errors,
        )
    return errors


def candidate_manifests(root: Path) -> list[Path]:
    patterns = (
        "docs/features/*/10-需求交付追踪.json",
        "harness/work-items/*/design/10-需求交付追踪.json",
    )
    paths: list[Path] = []
    for pattern in patterns:
        paths.extend(root.glob(pattern))
    return sorted(set(paths))


def pre_g4_manifests(root: Path) -> list[Path]:
    paths: list[Path] = []
    for manifest_path in candidate_manifests(root):
        try:
            stage = json.loads(manifest_path.read_text(encoding="utf-8")).get("stage")
        except Exception:
            # validate() reports malformed JSON with the precise path.
            paths.append(manifest_path)
            continue
        if stage in PRE_G4_STAGES:
            paths.append(manifest_path)
    return paths


def validate(root: Path = ROOT) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    for manifest_path in candidate_manifests(root):
        errors.extend(validate_manifest(root, manifest_path))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    manifests = pre_g4_manifests(root)
    if not manifests:
        print("[PASS] No pre-G4 design packages require completeness validation.")
    else:
        print(f"Pre-G4 design packages checked: {len(manifests)}")
    errors = validate(root)
    if errors:
        print("[FAIL] Design/test package completeness:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("[PASS] Design and test packages are complete before G4.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

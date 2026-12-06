#!/usr/bin/env python3
"""Generate a deterministic inventory of Workspace crates from Cargo manifests."""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs" / "reference" / "当前工程清单.md"
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
from project_model import layer_for_path, load_workspace, local_dependencies  # noqa: E402

LAYER_LABELS = {
    "apps": "Apps",
    "platforms": "Platforms",
    "foundations": "Foundations",
    "crates": "Crates",
    "other": "Other",
}


def markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def generate() -> str:
    workspace, packages = load_workspace(ROOT)
    toolchain_path = ROOT / "rust-toolchain.toml"
    toolchain = "未声明"
    if toolchain_path.is_file():
        toolchain_data = tomllib.loads(toolchain_path.read_text(encoding="utf-8"))
        toolchain = str(toolchain_data.get("toolchain", {}).get("channel", "未声明"))

    ws = workspace.get("workspace", {})
    workspace_package = ws.get("package", {})
    edition = workspace_package.get("edition", "未声明")
    rust_version = workspace_package.get("rust-version", "未声明")
    resolver = ws.get("resolver", "未声明")

    lines = [
        "<!-- GENERATED FILE: run `python3 scripts/project-map/generate_crate_catalog.py`; do not edit by hand. -->",
        "# 当前 Workspace Crate 清单",
        "",
        "本文件由 Cargo Workspace manifests 和源码目录自动生成。它记录包名、路径、本地 Workspace 依赖和源码文件入口，不推断业务语义、实现成熟度或生产可用性。",
        "",
        "## Workspace 基本信息",
        "",
        "| 属性 | 当前配置 |",
        "|---|---|",
        f"| Resolver | `{markdown_cell(str(resolver))}` |",
        f"| 默认 Edition | `{markdown_cell(str(edition))}` |",
        f"| 声明的 MSRV | `{markdown_cell(str(rust_version))}` |",
        f"| `rust-toolchain.toml` | `{markdown_cell(toolchain)}` |",
        f"| Workspace Package 数量 | {len(packages)} |",
        "",
        "说明：`rust-version` 是包的最低兼容版本声明，`rust-toolchain.toml` 是本仓库开发工具链选择；两者用途不同，更新时应分别评估。",
        "",
        "## Crate 清单",
        "",
        "| 层级 | Package | 路径 | 本地 Workspace 依赖 | Rust 源码文件 |",
        "|---|---|---|---|---|",
    ]

    for name, info in sorted(packages.items(), key=lambda item: (layer_for_path(item[1]["relative_path"]), item[0])):
        layer = layer_for_path(info["relative_path"])
        deps, _ = local_dependencies(info, workspace, packages)
        dep_text = ", ".join(f"`{dep['name']}`" for dep in deps) or "—"
        source_files = sorted(
            path.relative_to(info["directory"]).as_posix()
            for path in (info["directory"] / "src").rglob("*.rs")
            if path.is_file()
        ) if (info["directory"] / "src").is_dir() else []
        source_text = ", ".join(f"`{item}`" for item in source_files) or "—"
        lines.append(
            f"| {LAYER_LABELS.get(layer, layer)} | `{name}` | `{info['relative_path']}` | "
            f"{markdown_cell(dep_text)} | {markdown_cell(source_text)} |"
        )

    lines.extend([
        "",
        "## 更新方式",
        "",
        "```bash",
        "python3 scripts/project-map/generate_crate_catalog.py",
        "python3 scripts/project-map/generate_crate_catalog.py --check",
        "```",
        "",
        "本清单只反映当前文件系统与 Cargo manifest。目标职责、业务边界及实际功能状态请查看 `docs/PROJECT-MAP.md` 和对应专题设计，并以源码与测试为最终事实。",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check whether the generated file is up to date")
    args = parser.parse_args()
    content = generate()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != content:
            print(f"[FAIL] {OUTPUT.relative_to(ROOT)} is missing or stale; run the generator.")
            return 1
        print(f"[PASS] {OUTPUT.relative_to(ROOT)} is up to date.")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(content, encoding="utf-8")
    print(f"[OK] Generated {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

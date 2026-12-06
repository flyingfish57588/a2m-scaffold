"""Small Cargo workspace reader shared by repository maintenance scripts."""
from __future__ import annotations

import glob
import tomllib
from pathlib import Path
from typing import Any


def load_workspace(root: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    root = root.resolve()
    root_manifest = root / "Cargo.toml"
    if not root_manifest.is_file():
        raise FileNotFoundError(f"Cargo workspace manifest not found: {root_manifest}")

    workspace = tomllib.loads(root_manifest.read_text(encoding="utf-8"))
    members = workspace.get("workspace", {}).get("members", [])
    packages: dict[str, dict[str, Any]] = {}

    for pattern in members:
        candidates = sorted(glob.glob(str(root / pattern)))
        if not candidates:
            raise ValueError(f"Workspace member pattern did not match: {pattern}")
        for candidate in candidates:
            manifest_path = Path(candidate)
            if manifest_path.is_dir():
                manifest_path = manifest_path / "Cargo.toml"
            if not manifest_path.is_file():
                raise FileNotFoundError(f"Workspace member manifest not found: {manifest_path}")
            manifest_path = manifest_path.resolve()
            manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
            package = manifest.get("package")
            if not package or not package.get("name"):
                raise ValueError(f"Workspace member has no [package].name: {manifest_path}")
            name = package["name"]
            if name in packages:
                raise ValueError(f"Duplicate Workspace package name {name!r}: {manifest_path}")
            packages[name] = {
                "name": name,
                "manifest_path": manifest_path,
                "directory": manifest_path.parent,
                "manifest": manifest,
                "relative_path": manifest_path.parent.relative_to(root).as_posix(),
            }
    return workspace, packages


def _dependency_sections(manifest: dict[str, Any]):
    section_names = ("dependencies", "dev-dependencies", "build-dependencies")
    for section_name in section_names:
        section = manifest.get(section_name, {})
        if isinstance(section, dict):
            yield section_name, section
    targets = manifest.get("target", {})
    if isinstance(targets, dict):
        for target_name, target_value in targets.items():
            if not isinstance(target_value, dict):
                continue
            for section_name in section_names:
                section = target_value.get(section_name, {})
                if isinstance(section, dict):
                    yield f"target.{target_name}.{section_name}", section


def local_dependencies(
    package_info: dict[str, Any],
    root_workspace: dict[str, Any],
    workspace_packages: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, str]], list[str]]:
    """Return resolved Workspace path dependencies and resolution errors."""
    # The project root can be recovered from the manifest path and its relative path.
    root = package_info["manifest_path"].parent
    for _ in Path(package_info["relative_path"]).parts:
        root = root.parent

    root_deps = root_workspace.get("workspace", {}).get("dependencies", {})
    deps: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    manifest = package_info["manifest"]

    for section_label, section in _dependency_sections(manifest):
        for dependency_alias, raw_spec in section.items():
            spec = raw_spec
            if isinstance(spec, dict) and spec.get("workspace") is True:
                spec = root_deps.get(dependency_alias, spec)
            if not isinstance(spec, dict) or not spec.get("path"):
                continue

            package_name = spec.get("package", dependency_alias)
            dependency_path = (package_info["directory"] / spec["path"]).resolve()
            dependency_manifest = dependency_path / "Cargo.toml" if dependency_path.is_dir() else dependency_path
            if not dependency_manifest.is_file():
                errors.append(
                    f"{package_info['name']} [{section_label}] -> {dependency_alias}: "
                    f"path manifest not found at {dependency_manifest}"
                )
                continue
            dependency_manifest = dependency_manifest.resolve()
            target_info = next(
                (item for item in workspace_packages.values() if item["manifest_path"] == dependency_manifest),
                None,
            )
            if target_info is None:
                errors.append(
                    f"{package_info['name']} [{section_label}] -> {dependency_alias}: "
                    f"local path dependency is not a Workspace member ({dependency_manifest})"
                )
                continue
            deps[package_name] = {
                "name": package_name,
                "path": target_info["relative_path"],
                "layer": layer_for_path(target_info["relative_path"]),
                "section": section_label,
            }

    return sorted(deps.values(), key=lambda item: item["name"]), errors


def layer_for_path(relative_path: str) -> str:
    parts = Path(relative_path).parts
    if not parts:
        return "workspace"
    first = parts[0]
    if first in {"apps", "platforms", "foundations", "crates"}:
        return first
    return "other"


def context_for_path(relative_path: str) -> str | None:
    parts = Path(relative_path).parts
    if len(parts) >= 2 and parts[0] == "crates":
        return parts[1]
    return None

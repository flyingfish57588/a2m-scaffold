#!/usr/bin/env python3
"""Check Cargo path dependencies against ARCH-001 layer boundaries.

This checks package-level Workspace dependencies only. It does not parse Rust
module imports inside a package; module-level rules still require Rust tests and
review as documented in ARCH-004 and TEST-001.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
from project_model import context_for_path, layer_for_path, load_workspace, local_dependencies  # noqa: E402


def allowed_dependency(source: dict, target: dict) -> tuple[bool, str]:
    source_layer = layer_for_path(source["relative_path"])
    target_layer = layer_for_path(target["path"])
    source_name = source["name"]
    target_name = target["name"]

    if source_layer == "foundations":
        if target_layer == "platforms" and target_name == "platform-kernel":
            return True, "Foundation may use platform-kernel"
        return False, "Foundations may depend only on platform-kernel among Workspace crates"

    if source_layer == "platforms":
        if source_name == "platform-kernel":
            return False, "platform-kernel must not depend on another Workspace crate"
        if source_name == "platform-contract":
            if target_layer == "platforms" and target_name == "platform-kernel":
                return True, "platform-contract may use platform-kernel"
            return False, "platform-contract may depend only on platform-kernel among Workspace crates"
        if target_layer == "platforms" and target_name in {"platform-kernel", "platform-contract"}:
            return True, "Platform Runtime may use Kernel and Contract"
        if target_layer == "foundations":
            return True, "Platform Runtime may use Foundation technical capabilities"
        return False, "Platform Runtime must not depend on BC, Apps, or another Runtime"

    if source_layer == "crates":
        if target_layer == "apps":
            return False, "BC must not depend on Apps"
        if target_layer == "platforms":
            if target_name in {"platform-kernel", "platform-contract"}:
                return True, "BC may use Kernel and neutral platform contracts"
            if target_name == "platform-observability":
                return True, "BC package may depend on the approved stable observability facade; module-level checks must restrict usage to Application/Adapter"
            if target_name == "platform-audit":
                return True, "BC package may depend on the approved stable audit ingestion facade; module-level checks must restrict usage to its audit Adapter"
            return False, "BC must not depend on Platform Runtime/Service implementations outside the explicitly approved audit/observability facades"
        if target_layer == "foundations":
            return True, "Package-level Foundation dependency is permitted for BC Adapters; module isolation remains required"
        if target_layer == "crates":
            source_context = context_for_path(source["relative_path"])
            target_context = context_for_path(target["path"])
            if source_context == target_context:
                return True, "Packages inside the same BC may collaborate"
            target_is_contract = "/contracts/" in f"/{target['path'].strip('/')}/"
            if target_is_contract:
                return True, "Cross-BC dependency is permitted only on a published contract package"
            return False, "BC must not depend on another BC's internal implementation"
        return True, "No restricted cross-layer dependency identified"

    if source_layer == "apps":
        if target_layer == "apps":
            if source_name == "server" and target_name in {"bff-gateway", "worker"}:
                return True, "Server may compose public BFF/Worker library APIs"
            return False, "BFF and Worker must not depend on peer hosts or Server"
        if target_layer in {"platforms", "foundations", "crates"}:
            return True, "Apps is the composition root and may assemble lower layers"
        return False, "Apps may depend only on Platforms, Foundations, and BC public APIs"

    return False, "Workspace package is not under an approved top-level layer"


def main() -> int:
    try:
        root_manifest, packages = load_workspace(ROOT)
    except Exception as exc:  # fail closed on an unreadable Workspace
        print(f"[ERROR] Could not read Workspace: {exc}", file=sys.stderr)
        return 2

    graph: dict[str, list[str]] = {name: [] for name in packages}
    failures: list[str] = []
    warnings: list[str] = []

    for source in packages.values():
        deps, resolution_errors = local_dependencies(source, root_manifest, packages)
        failures.extend(resolution_errors)
        for dep in deps:
            target = packages[dep["name"]]
            graph[source["name"]].append(target["name"])
            ok, reason = allowed_dependency(source, dep)
            message = f"{source['name']} ({source['relative_path']}) -> {target['name']} ({dep['path']}): {reason}"
            if not ok:
                failures.append(message)

    # Cargo will also reject many dependency cycles, but report cycles here as an architecture diagnostic.
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> None:
        if node in visited:
            return
        if node in visiting:
            try:
                start = stack.index(node)
                cycle = stack[start:] + [node]
            except ValueError:
                cycle = [node]
            failures.append("Workspace path dependency cycle: " + " -> ".join(cycle))
            return
        visiting.add(node)
        stack.append(node)
        for child in graph.get(node, []):
            visit(child)
        stack.pop()
        visiting.remove(node)
        visited.add(node)

    for package_name in sorted(graph):
        visit(package_name)

    print(f"Workspace packages checked: {len(packages)}")
    print(f"Workspace path dependency edges checked: {sum(len(edges) for edges in graph.values())}")
    if failures:
        print("\nArchitecture boundary violations:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("[PASS] Cargo package-level dependency boundaries are satisfied.")
    print("[NOTE] Rust module-level boundaries are not inferred by this script; keep module architecture tests and review in place.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

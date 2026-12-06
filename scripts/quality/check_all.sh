#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"

printf '\n== CI workflow policy ==\n'
"$PYTHON_BIN" scripts/ci/test_validate_workflows.py
"$PYTHON_BIN" scripts/ci/validate_workflows.py

printf '\n== Signed G4 changed-path authorization ==\n'
"$PYTHON_BIN" scripts/authorization/test_validate_g4_changes.py
"$PYTHON_BIN" scripts/authorization/test_classify_changes.py
"$PYTHON_BIN" scripts/authorization/test_validate_trust_root_changes.py
if [[ -n "${G4_BASE_REF:-}" ]]; then
  "$PYTHON_BIN" scripts/authorization/validate_g4_changes.py --base-ref "$G4_BASE_REF" --head-ref "${G4_HEAD_REF:-HEAD}"
else
  printf '[INFO] G4 Git diff enforcement requires a trusted base ref; CI supplies it.\n'
fi

printf '\n== Tiered context routing ==\n'
"$PYTHON_BIN" scripts/context/test_resolve_context.py
"$PYTHON_BIN" scripts/context/resolve_context.py --kind overview --stage discovery --format json >/dev/null

printf '\n== Project map freshness ==\n'
"$PYTHON_BIN" scripts/project-map/generate_crate_catalog.py --check

printf '\n== Cargo dependency boundaries ==\n'
"$PYTHON_BIN" scripts/architecture/check_workspace_boundaries.py

printf '\n== Documentation metadata and links ==\n'
"$PYTHON_BIN" scripts/docs/check_documentation.py

printf '\n== Design and test package completeness ==\n'
"$PYTHON_BIN" scripts/docs/test_check_design_package.py
"$PYTHON_BIN" scripts/docs/check_design_package.py

printf '\n== Unsafe Rust policy (P0) ==\n'
"$PYTHON_BIN" scripts/security/test_check_unsafe_policy.py
"$PYTHON_BIN" scripts/security/check_unsafe_policy.py

printf '\n== Secret and sensitive credential file scan ==\n'
"$PYTHON_BIN" scripts/security/test_check_secrets.py
"$PYTHON_BIN" scripts/security/check_secrets.py

printf '\n== Rust source organization (P1 advisory) ==\n'
"$PYTHON_BIN" scripts/code/test_check_rust_organization.py
"$PYTHON_BIN" scripts/code/check_rust_organization.py

printf '\n== Requirement-to-delivery traceability validator ==\n'
"$PYTHON_BIN" scripts/traceability/test_validate_traceability.py
"$PYTHON_BIN" scripts/traceability/validate_traceability.py --all

printf '\n== Work-item workflow states and approvals ==\n'
"$PYTHON_BIN" scripts/workflow/validate_work_item.py --all
"$PYTHON_BIN" scripts/workflow/test_validate_work_item.py
"$PYTHON_BIN" scripts/workflow/test_validate_task_plan.py
"$PYTHON_BIN" scripts/workflow/validate_task_plan.py --all

if [[ "${SKIP_RUST_CHECKS:-0}" == "1" ]]; then
  printf '\n[SKIP] Rust checks skipped because SKIP_RUST_CHECKS=1.\n'
  exit 0
fi

if ! command -v cargo >/dev/null 2>&1; then
  printf '\n[ERROR] cargo is not available. Install the toolchain from rust-toolchain.toml or set SKIP_RUST_CHECKS=1 to run only repository scripts.\n' >&2
  exit 2
fi

printf '\n== Rust formatting ==\n'
cargo fmt --all -- --check

printf '\n== Clippy correctness/style gate (P0) ==\n'
cargo clippy --locked --workspace --all-targets -- -D warnings -A clippy::too_many_lines

printf '\n== Clippy function-size advisory (P1; non-blocking) ==\n'
cargo clippy --locked --workspace --all-targets -- -A warnings -W clippy::too_many_lines

printf '\n== Workspace tests ==\n'
cargo test --locked --workspace

printf '\n[PASS] All configured quality checks completed.\n'

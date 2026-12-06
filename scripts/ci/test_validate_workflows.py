#!/usr/bin/env python3
"""Regression tests for CI workflow security policy validation."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
from validate_workflows import validate, validate_text  # noqa: E402

VALID = (ROOT / ".github" / "workflows" / "repository-quality.yml").read_text(encoding="utf-8")


class WorkflowPolicyTests(unittest.TestCase):
    def test_accepts_read_only_sha_pinned_workflow(self) -> None:
        self.assertEqual(validate_text(Path("test.yml"), VALID), [])

    def test_rejects_mutable_action_tag(self) -> None:
        text = VALID.replace("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", "actions/checkout@v7")
        self.assertTrue(any("full 40-character commit SHA" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_write_permissions(self) -> None:
        text = VALID.replace("contents: read", "contents: write")
        self.assertTrue(any("exactly contents: read" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_broader_read_permissions(self) -> None:
        text = VALID.replace("  contents: read\n", "  contents: read\n  pull-requests: read\n")
        self.assertTrue(any("exactly contents: read" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_job_permission_elevation(self) -> None:
        text = VALID.replace("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    permissions:\n      contents: write\n")
        self.assertTrue(any("may not elevate" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_unapproved_runner(self) -> None:
        text = VALID.replace("runs-on: ubuntu-24.04", "runs-on: ubuntu-latest")
        self.assertTrue(any("approved ubuntu-24.04" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_privileged_pull_request_target(self) -> None:
        text = VALID.replace("  pull_request:\n", "  pull_request_target:\n")
        self.assertTrue(any("privileged untrusted" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_missing_job_timeout(self) -> None:
        text = VALID.replace("    timeout-minutes: 10\n", "")
        self.assertTrue(any("timeout-minutes" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_checkout_persisted_credentials(self) -> None:
        text = VALID.replace("persist-credentials: false", "persist-credentials: true")
        self.assertTrue(any("persist-credentials: false" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_unexplained_continue_on_error(self) -> None:
        text = VALID.replace("      - name: Run repository-level quality gates", "      - name: No explanation\n        continue-on-error: true\n        run: echo ok\n      - name: Run repository-level quality gates")
        self.assertTrue(any("continue-on-error requires" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_unpinned_action_even_with_valid_checkout(self) -> None:
        text = VALID.replace("      - name: Run repository-level quality gates", "      - uses: vendor/action@v1\n      - name: Run repository-level quality gates")
        self.assertTrue(any("full 40-character commit SHA" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_missing_g4_changed_path_guard(self) -> None:
        text = VALID.replace('git show "${BASE_REF}:scripts/authorization/validate_g4_changes.py"', 'echo no trusted validator')
        self.assertTrue(any("signed G4 changed-path authorization gate" in issue for issue in validate_text(Path("test.yml"), text)))


    def test_rejects_execution_of_pr_head_g4_validator(self) -> None:
        text = VALID.replace('git show "${BASE_REF}:scripts/authorization/validate_g4_changes.py"', 'git show HEAD:scripts/authorization/validate_g4_changes.py')
        self.assertTrue(any("trusted base-commit G4 validator" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_shallow_checkout_for_g4_diff(self) -> None:
        text = VALID.replace("fetch-depth: 0", "fetch-depth: 1")
        self.assertTrue(any("fetch-depth: 0" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_missing_g4_base_precondition_guard(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/ci.yml").write_text(VALID, encoding="utf-8")
            (root / ".github/dependabot.yml").write_text(
                "updates:\n  - package-ecosystem: cargo\n    schedule:\n      interval: weekly\n  - package-ecosystem: github-actions\n    schedule:\n      interval: weekly\n",
                encoding="utf-8",
            )
            (root / "scripts/quality").mkdir(parents=True)
            (root / "scripts/quality/check_all.sh").write_text(
                "scripts/authorization/test_validate_g4_changes.py\nscripts/authorization/test_classify_changes.py\nscripts/authorization/test_validate_trust_root_changes.py\nscripts/traceability/validate_traceability.py --all\n",
                encoding="utf-8",
            )
            auth = root / "scripts/authorization"
            auth.mkdir(parents=True)
            (auth / "validate_g4_changes.py").write_text("def validate_signed_g4_payload(): pass\n", encoding="utf-8")
            (auth / "validate_trust_root_changes.py").write_text("pass\n", encoding="utf-8")
            (auth / "classify_changes.py").write_text("pass\n", encoding="utf-8")
            (root / ".github/g4-approvers").mkdir(parents=True)
            (root / ".github/g4-approvers/README.md").write_text("trust-root-maintenance\n", encoding="utf-8")
            failures = validate(root)
            self.assertTrue(any("missing base-anchored G4 precondition" in failure for failure in failures), failures)

    def test_rejects_missing_all_feature_traceability_scan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/ci.yml").write_text(VALID, encoding="utf-8")
            (root / ".github/dependabot.yml").write_text(
                "updates:\n  - package-ecosystem: cargo\n    schedule:\n      interval: weekly\n  - package-ecosystem: github-actions\n    schedule:\n      interval: weekly\n",
                encoding="utf-8",
            )
            (root / "scripts/quality").mkdir(parents=True)
            (root / "scripts/quality/check_all.sh").write_text("echo no trace scan\n", encoding="utf-8")
            self.assertTrue(any("scan every formal Feature" in issue for issue in validate(root)))

    def test_rejects_missing_trust_root_environment_gate(self) -> None:
        text = VALID.replace("trust-root-maintenance", "unprotected-environment")
        self.assertTrue(any("missing protected base-ref" in issue or "trust-root-maintenance environment" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_accepts_first_push_all_zero_before_default_branch_merge_base_fallback(self) -> None:
        self.assertIn('[[ -n "$EVENT_BEFORE" && ! "$EVENT_BEFORE" =~ ^0+$ ]]', VALID)
        self.assertIn('git fetch origin "refs/heads/${DEFAULT_BRANCH}:refs/remotes/origin/${DEFAULT_BRANCH}"', VALID)
        self.assertIn('BASE_REF="$(git merge-base "refs/remotes/origin/${DEFAULT_BRANCH}" "$HEAD_SHA")"', VALID)

    def test_rejects_removal_of_first_push_all_zero_guard(self) -> None:
        text = VALID.replace('! "$EVENT_BEFORE" =~ ^0+$', '"$EVENT_BEFORE" != ""')
        self.assertTrue(any("all-zero" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_missing_first_push_merge_base_fallback(self) -> None:
        text = VALID.replace("git merge-base", "git rev-parse")
        self.assertTrue(any("git merge-base" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_rejects_execution_of_pr_head_trust_root_validator(self) -> None:
        text = VALID.replace('git show "${BASE_REF}:scripts/authorization/validate_trust_root_changes.py"', 'git show HEAD:scripts/authorization/validate_trust_root_changes.py')
        self.assertTrue(any("missing protected base-ref change classification/trust-root maintenance control" in issue for issue in validate_text(Path("test.yml"), text)))

    def test_repository_workflows_pass(self) -> None:
        self.assertEqual(validate(ROOT), [])

    def test_missing_workflows_fail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(validate(Path(directory)))

    def test_missing_dependabot_policy_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow_dir = root / ".github" / "workflows"
            workflow_dir.mkdir(parents=True)
            (workflow_dir / "ci.yml").write_text(VALID, encoding="utf-8")
            self.assertTrue(any("dependabot.yml" in issue for issue in validate(root)))

    def test_rejects_secrets_in_initial_quality_workflow(self) -> None:
        text = VALID + "\n# ${{ secrets.API_TOKEN }}\n"
        self.assertTrue(any("must not consume repository Secrets" in issue for issue in validate_text(Path("test.yml"), text)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Positive and negative tests for G4 signed approval + Git changed-path enforcement."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from validate_g4_changes import task_plan_digest, traceability_scope_digest, validate


class G4ChangeAuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gpg_home = Path(tempfile.mkdtemp(prefix="g4-test-key-"))
        os.chmod(cls.gpg_home, 0o700)
        subprocess.run([
            "gpg", "--batch", "--homedir", str(cls.gpg_home), "--passphrase", "",
            "--quick-generate-key", "G4 Test Approver <g4-test@example.invalid>", "ed25519", "sign", "1d",
        ], check=True, capture_output=True)
        listing = subprocess.run([
            "gpg", "--batch", "--homedir", str(cls.gpg_home), "--with-colons", "--fingerprint", "--list-secret-keys",
        ], check=True, capture_output=True, text=True).stdout
        cls.fingerprint = next(line.split(":")[9].upper() for line in listing.splitlines() if line.startswith("fpr:"))
        cls.public_key = subprocess.run([
            "gpg", "--batch", "--homedir", str(cls.gpg_home), "--armor", "--export", cls.fingerprint,
        ], check=True, capture_output=True).stdout

    @classmethod
    def tearDownClass(cls) -> None:
        subprocess.run(["gpgconf", "--homedir", str(cls.gpg_home), "--kill", "gpg-agent"], capture_output=True)
        import shutil
        shutil.rmtree(cls.gpg_home, ignore_errors=True)

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="g4-fixture-")
        self.root = Path(self.tmp.name)
        self._git("init", "-q")
        self._git("config", "user.name", "Fixture Builder")
        self._git("config", "user.email", "fixture@example.invalid")
        (self.root / ".github/g4-approvers/keys").mkdir(parents=True)
        (self.root / ".github/g4-approvers/approvers.txt").write_text(self.fingerprint + "|Project Owner\n", encoding="utf-8")
        (self.root / f".github/g4-approvers/keys/{self.fingerprint}.asc").write_bytes(self.public_key)
        work = self.root / "harness/work-items/FEATURE-DEMO-001"
        work.mkdir(parents=True)
        feature_docs = self.root / "docs/features/feature-demo"
        feature_docs.mkdir(parents=True)
        (self.root / "crates/demo/src").mkdir(parents=True)

        trace = {
            "schema_version": "1.0", "feature_id": "FEATURE-DEMO-001", "stage": "planning", "baseline_revision": 1,
            "sources": {"requirements": "docs/features/feature-demo/01-requirements.md", "capabilities": "docs/features/feature-demo/03-capabilities.md", "design": ["docs/features/feature-demo/05-design.md"], "tests": "docs/features/feature-demo/08-tests.md", "task_plan": "harness/work-items/FEATURE-DEMO-001/task-plan.json"},
            "links": [{"trace_id": "TRACE-001", "requirement_id": "REQ-001", "acceptance_criteria_id": "AC-001", "capability_ids": ["CAP-001"], "design_ids": ["DSN-001"], "task_ids": ["TASK-001"], "test_ids": ["TC-001"], "implementation_refs": {"source": [], "tests": []}, "evidence_ids": []}],
            "evidence": [],
        }
        self.trace_path = "docs/features/feature-demo/10-需求交付追踪.json"
        (self.root / self.trace_path).write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
        for name, body in {
            "01-requirements.md": "REQ-001 AC-001",
            "03-capabilities.md": "CAP-001",
            "05-design.md": "DSN-001",
            "08-tests.md": "TC-001",
        }.items():
            (feature_docs / name).write_text(body + "\n", encoding="utf-8")

        plan_path = work / "task-plan.json"
        self.plan_rel = "harness/work-items/FEATURE-DEMO-001/task-plan.json"
        plan = {
            "schema_version": "1.0", "feature_id": "FEATURE-DEMO-001", "plan_version": 1, "status": "approved",
            "approval": {"approved_by": "Project Owner", "approved_at": "2026-12-06T08:00:00Z", "approved_scope": "Implement demo source", "approval_artifact": "harness/work-items/FEATURE-DEMO-001/g4-approval.json", "approved_traceability_revision": 1},
            "work_packages": [{"id": "WP-001", "title": "Demo", "objective": "Implement demo", "deliverables": ["Source"], "exit_criteria": ["Test passes"], "task_ids": ["TASK-001"]}],
            "tasks": [{"id": "TASK-001", "work_package_id": "WP-001", "title": "Implement demo", "objective": "Implement the approved demo behavior", "scope": {"in_scope": ["demo source"], "out_of_scope": ["other crates"]}, "crates": ["bc-demo"], "depends_on": [], "inputs": ["DSN-001"], "outputs": ["demo source"], "acceptance_criteria": ["AC-001"], "test_ids": ["TC-001"], "risk": "L1", "size": "S", "exclusive_resources": ["crate:demo"], "allowed_paths": ["crates/demo/src/**", "crates/demo/tests/**"], "state": "READY", "blocked_reasons": [], "attempts": 0, "completed_at": "", "evidence": [], "size_rationale": "", "cancellation_reason": "", "primary_owner": "crates/demo", "security_impact": "SI-1", "required_permission": "OP-2", "special_authorization_ref": ""}],
            "execution_waves": [["TASK-001"]], "change_log": [],
        }
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        workflow = {
            "workflow_id": "FEATURE-DEMO-001", "task_id": "FEATURE-DEMO-001", "feature_name": "Demo", "current_state": "IMPLEMENTING", "risk_level": "L1", "blocking_issues": [], "canonical_documents": [], "approval_gates": {
                key: ({"status": "approved", "approved_scope": "Approved", "approved_by": "Project Owner", "approved_at": "2026-12-06T08:00:00Z", "artifact": "docs/features/feature-demo/09-approval.md"} if key != "G4" else {"status": "approved", "approved_scope": "Implement demo source", "approved_by": "Project Owner", "approved_at": "2026-12-06T08:00:00Z", "artifact": "harness/work-items/FEATURE-DEMO-001/g4-approval.json"}) for key in ("G1", "G2", "G3", "G4")},
            "task_plan": "task-plan.json", "approved_task_plan_version": 1, "approved_traceability_revision": 1, "security_impact_level": "SI-1",
        }
        (work / "workflow.json").write_text(json.dumps(workflow, ensure_ascii=False, indent=2), encoding="utf-8")
        self.approval_path = "harness/work-items/FEATURE-DEMO-001/g4-approval.json"
        approval = {
            "schema_version": "1.0", "approval_id": "G4-FEATURE-DEMO-001-1", "feature_id": "FEATURE-DEMO-001",
            "task_plan_path": self.plan_rel, "plan_version": 1, "task_plan_sha256": task_plan_digest(plan),
            "traceability_path": self.trace_path, "traceability_revision": 1, "traceability_scope_sha256": traceability_scope_digest(trace),
            "authorized_task_ids": ["TASK-001"], "allowed_paths": ["crates/demo/src/**", "crates/demo/tests/**"],
            "approved_scope": "Implement demo source", "approved_by": "Project Owner", "approved_by_fingerprint": self.fingerprint,
            "approved_at": "2026-12-06T08:00:00Z", "expires_at": "2027-12-06T10:00:00Z", "status": "approved",
        }
        approval_file = self.root / self.approval_path
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "-qm", "approved G4 baseline")
        self.base = self._git("rev-parse", "HEAD").strip()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def _sign(self, path: Path) -> None:
        subprocess.run([
            "gpg", "--batch", "--homedir", str(self.gpg_home), "--yes", "--armor", "--detach-sign",
            "--output", str(path) + ".asc", str(path),
        ], check=True, capture_output=True)

    def _make_change(self, path: str = "crates/demo/src/account.rs") -> str:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("pub fn demo() {}\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "implementation change")
        return self._git("rev-parse", "HEAD").strip()

    def _run(self, head: str) -> list[str]:
        return validate(self.root, self.base, head)[0]


    def _reset_to_wait_g4_base(self) -> None:
        """Turn the fixture into a G3-approved, pre-G4 Feature baseline."""
        for suffix in ("", ".asc"):
            path = self.root / (self.approval_path + suffix)
            if path.exists():
                path.unlink()
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["status"] = "review"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["current_state"] = "WAIT_G4"
        workflow["approval_gates"]["G4"]["status"] = "pending"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()

    def _issue_g4_in_head(self) -> str:
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["status"] = "approved"
        plan["approval"]["approved_by"] = "Project Owner"
        plan["approval"]["approved_at"] = "2026-12-06T08:00:00Z"
        plan["approval"]["approved_scope"] = "Implement demo source"
        plan["approval"]["approval_artifact"] = self.approval_path
        plan["approval"]["approved_traceability_revision"] = 1
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["current_state"] = "IMPLEMENTING"
        workflow["approved_task_plan_version"] = 1
        workflow["approved_traceability_revision"] = 1
        workflow["approval_gates"]["G4"] = {
            "status": "approved", "approved_scope": "Implement demo source", "approved_by": "Project Owner",
            "approved_at": "2026-12-06T08:00:00Z", "artifact": self.approval_path,
        }
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        approval = {
            "schema_version": "1.0", "approval_id": "G4-FEATURE-DEMO-001-1", "feature_id": "FEATURE-DEMO-001",
            "task_plan_path": self.plan_rel, "plan_version": 1, "task_plan_sha256": task_plan_digest(plan),
            "traceability_path": self.trace_path, "traceability_revision": 1,
            "traceability_scope_sha256": traceability_scope_digest(json.loads((self.root / self.trace_path).read_text(encoding="utf-8"))),
            "authorized_task_ids": ["TASK-001"], "allowed_paths": ["crates/demo/src/**", "crates/demo/tests/**"],
            "approved_scope": "Implement demo source", "approved_by": "Project Owner", "approved_by_fingerprint": self.fingerprint,
            "approved_at": "2026-12-06T08:00:00Z", "expires_at": "2027-12-06T10:00:00Z", "status": "approved",
        }
        approval_file = self.root / self.approval_path
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "-qm", "issue signed G4 approval")
        return self._git("rev-parse", "HEAD").strip()

    def test_new_feature_design_and_work_item_can_be_created_before_g4(self) -> None:
        feature_dir = self.root / "docs/features/feature-new"
        feature_dir.mkdir(parents=True)
        (feature_dir / "01-requirements.md").write_text("REQ-NEW\n", encoding="utf-8")
        (feature_dir / "10-需求交付追踪.json").write_text(json.dumps({
            "schema_version": "1.0", "feature_id": "FEATURE-NEW-001", "baseline_revision": 1,
            "sources": {}, "links": [], "evidence": [],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        work = self.root / "harness/work-items/FEATURE-NEW-001"
        work.mkdir(parents=True)
        (work / "workflow.json").write_text(json.dumps({
            "workflow_id": "FEATURE-NEW-001", "task_id": "FEATURE-NEW-001", "current_state": "DISCOVERY",
            "approval_gates": {name: {"status": "not_reached"} for name in ("G1", "G2", "G3", "G4")},
            "task_plan": "task-plan.json",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        (work / "task-plan.json").write_text(json.dumps({
            "schema_version": "1.0", "feature_id": "FEATURE-NEW-001", "plan_version": 1,
            "status": "draft", "approval": {}, "work_packages": [], "tasks": [], "execution_waves": [],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "start a new feature before G4")
        head = self._git("rev-parse", "HEAD").strip()
        errors, paths = validate(self.root, self.base, head)
        self.assertEqual(errors, [], errors)
        self.assertEqual(paths, [])

    def test_new_work_item_cannot_issue_g4_before_its_baseline_is_on_base(self) -> None:
        self._git("rm", "-qr", "harness/work-items/FEATURE-DEMO-001")
        self._git("commit", "-qm", "remove work item from trusted base")
        base_without_work_item = self._git("rev-parse", "HEAD").strip()
        work = self.root / "harness/work-items/FEATURE-DEMO-001"
        work.mkdir(parents=True)
        (work / "workflow.json").write_text("{}\n", encoding="utf-8")
        (work / "task-plan.json").write_text("{}\n", encoding="utf-8")
        (work / "g4-approval.json").write_text("{}\n", encoding="utf-8")
        (work / "g4-approval.json.asc").write_text("invalid signature\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "attempt to issue G4 with a new work item")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, base_without_work_item, head)
        self.assertTrue(any("G4 approval cannot be issued until workflow.json and task-plan.json are present on the base branch" in item for item in errors), errors)

    def test_pre_g3_feature_design_document_can_be_committed_without_g4(self) -> None:
        self._reset_to_wait_g4_base()
        design = self.root / "docs/features/feature-demo/05-design.md"
        design.write_text("DSN-001 revised before G3 approval\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "revise feature design before G4")
        head = self._git("rev-parse", "HEAD").strip()
        errors, paths = validate(self.root, self.base, head)
        self.assertEqual(errors, [], errors)
        self.assertEqual(paths, [])

    def test_trust_root_change_is_rejected_by_feature_g4_gate(self) -> None:
        allowlist = self.root / ".github/g4-approvers/approvers.txt"
        allowlist.write_text(allowlist.read_text(encoding="utf-8") + "# attempted trust root edit\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "edit trust root")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("trust-root/control-plane paths require" in item for item in errors), errors)

    def test_workflow_control_tamper_is_checked_without_source_changes(self) -> None:
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["approval_gates"]["G4"]["approved_scope"] = "Tampered without source change"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "tamper control record only")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("G4 approved_scope does not match" in item for item in errors), errors)

    def test_task_plan_control_tamper_is_checked_without_source_changes(self) -> None:
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["tasks"][0]["allowed_paths"] = ["crates/other/src/**"]
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "tamper task plan only")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("task plan changed after G4 approval" in item for item in errors), errors)

    def test_initial_g4_signature_must_be_valid_in_separate_approval_pr(self) -> None:
        self._reset_to_wait_g4_base()
        head = self._issue_g4_in_head()
        errors, paths = validate(self.root, self.base, head)
        self.assertEqual(errors, [], errors)
        self.assertEqual(paths, [])

    def test_initial_g4_issuance_allows_stage_only_traceability_transition(self) -> None:
        self._reset_to_wait_g4_base()
        self._issue_g4_in_head()
        trace_file = self.root / self.trace_path
        trace = json.loads(trace_file.read_text(encoding="utf-8"))
        trace["stage"] = "implementation"
        trace_file.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        head = self._git("rev-parse", "HEAD").strip()
        errors, paths = validate(self.root, self.base, head)
        self.assertEqual(errors, [], errors)
        self.assertEqual(paths, [])

    def test_initial_g4_issuance_rejects_traceability_scope_change(self) -> None:
        self._reset_to_wait_g4_base()
        self._issue_g4_in_head()
        trace_file = self.root / self.trace_path
        trace = json.loads(trace_file.read_text(encoding="utf-8"))
        trace["links"][0]["test_ids"] = ["TC-001", "TC-999"]
        trace_file.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(
            any("isolated from design, traceability scope" in item or "traceability scope changed" in item for item in errors),
            errors,
        )

    def test_initial_g4_issuance_requires_g1_g3_approved_on_base(self) -> None:
        self._reset_to_wait_g4_base()
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["approval_gates"]["G2"]["status"] = "pending"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()

        head = self._issue_g4_in_head()
        # Simulate a PR that merely self-asserts G2 as approved in the proposed HEAD.
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["approval_gates"]["G2"]["status"] = "approved"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("G2 must already be approved on the trusted base" in item for item in errors), errors)

    def test_initial_g4_issuance_requires_base_task_plan_review_state(self) -> None:
        self._reset_to_wait_g4_base()
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["status"] = "draft"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()

        head = self._issue_g4_in_head()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("base task plan must be in review state" in item for item in errors), errors)

    def test_initial_g4_issuance_rejects_task_scope_changed_after_g3(self) -> None:
        self._reset_to_wait_g4_base()
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["tasks"][0]["objective"] = "Changed after G3 review"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        head = self._issue_g4_in_head()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("task-plan scope changed between G3-reviewed base and G4 approval" in item for item in errors), errors)

    def test_initial_g4_issuance_requires_base_workflow_wait_g4_state(self) -> None:
        self._reset_to_wait_g4_base()
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["current_state"] = "DESIGN_REVIEW"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()

        head = self._issue_g4_in_head()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("base workflow must already be IMPLEMENTATION_READY/WAIT_G4" in item for item in errors), errors)

    def test_g4_approval_artifact_cannot_be_changed_after_issuance(self) -> None:
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["approved_scope"] = "Changed after issuance"
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "-qm", "replace issued G4 artifact")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("already-issued G4 artifact is immutable" in item for item in errors), errors)

    def test_design_and_implementation_cannot_be_combined(self) -> None:
        design = self.root / "docs/features/feature-demo/05-design.md"
        design.write_text("Changed design and implementation together\n", encoding="utf-8")
        source = self.root / "crates/demo/src/account.rs"
        source.write_text("pub fn changed() {}\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "mix design and implementation")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("must be merged and approved before G4 issuance or implementation" in item for item in errors), errors)

    def test_valid_signed_base_approval_allows_scoped_path(self) -> None:
        head = self._make_change()
        errors = self._run(head)
        self.assertEqual(errors, [], errors)

    def test_out_of_scope_path_is_rejected(self) -> None:
        head = self._make_change("crates/other/src/account.rs")
        errors = self._run(head)
        self.assertTrue(any("must match exactly one approved Task allowlist" in item for item in errors), errors)

    def test_g4_added_in_same_pr_as_code_is_rejected(self) -> None:
        # Remove the approved work item from base trust context; it is re-added only in the proposed head.
        self._git("rm", "-qr", "harness/work-items/FEATURE-DEMO-001")
        self._git("commit", "-qm", "remove approved baseline")
        no_approval_base = self._git("rev-parse", "HEAD").strip()
        (self.root / "harness/work-items/FEATURE-DEMO-001").mkdir(parents=True)
        (self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json").write_text("{}", encoding="utf-8")
        head = self._make_change()
        errors = validate(self.root, no_approval_base, head)[0]
        self.assertTrue(any("no approved Feature work item" in item or "no trusted" in item for item in errors), errors)

    def test_modified_task_plan_after_g4_is_rejected(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["tasks"][0]["allowed_paths"] = ["crates/other/src/**"]
        plan_file.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "tamper approved plan")
        head = self._make_change("crates/other/src/account.rs")
        errors = self._run(head)
        self.assertTrue(any("task plan changed after G4 approval" in item for item in errors), errors)

    def test_modified_g4_workflow_scope_is_rejected(self) -> None:
        workflow_file = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_file.read_text(encoding="utf-8"))
        workflow["approval_gates"]["G4"]["approved_scope"] = "Everything"
        workflow_file.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "tamper workflow approval")
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("G4 approved_scope does not match" in item for item in errors), errors)

    def test_expired_signed_approval_is_rejected(self) -> None:
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["expires_at"] = "2026-12-06T08:30:00Z"
        approval_file.write_text(json.dumps(approval, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "-qm", "expired approval in base")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("has expired" in item for item in errors), errors)

    def test_unsigned_or_tampered_approval_is_rejected(self) -> None:
        approval_file = self.root / self.approval_path
        approval_file.write_text(approval_file.read_text(encoding="utf-8").replace('"status": "approved"', '"status": "pending"'), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "tamper signed approval")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("signature is invalid" in item for item in errors), errors)

    def test_missing_trusted_approver_key_fails_closed(self) -> None:
        (self.root / ".github/g4-approvers/approvers.txt").write_text("# no approvers\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "remove trust anchor")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("no trusted G4 approver identities" in item for item in errors), errors)


    def test_proposed_task_plan_must_remain_in_approved_execution_state(self) -> None:
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["status"] = "draft"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "downgrade proposed plan status")
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("proposed task plan must remain in an approved execution state" in item for item in errors), errors)

    def test_g3_feature_design_documents_are_immutable_during_implementation(self) -> None:
        head = self._make_change("docs/features/feature-demo/05-design.md")
        errors = self._run(head)
        self.assertTrue(any("approved G4 design baseline is immutable" in item or "G3/G4-approved design document is protected" in item for item in errors), errors)

    def test_traceability_matrix_can_be_updated_within_approved_scope(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["tasks"][0]["allowed_paths"] = [self.trace_path]
        plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["task_plan_sha256"] = task_plan_digest(plan)
        approval["allowed_paths"] = [self.trace_path]
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()

        trace_file = self.root / self.trace_path
        trace = json.loads(trace_file.read_text(encoding="utf-8"))
        trace["links"][0]["implementation_refs"]["source"] = ["crates/demo/src/account.rs"]
        trace_file.write_text(json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "record implementation traceability")
        head = self._git("rev-parse", "HEAD").strip()
        errors = self._run(head)
        self.assertEqual(errors, [], errors)

    def test_task_must_be_in_executable_state(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["tasks"][0]["state"] = "PLANNED"
        plan_file.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "set task to planned")
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("non-executable state" in item for item in errors), errors)


    def test_approved_by_must_match_trusted_fingerprint_identity(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["approval"]["approved_by"] = "Impersonated Administrator"
        plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["approval_gates"]["G4"]["approved_by"] = "Impersonated Administrator"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2), encoding="utf-8")
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["approved_by"] = "Impersonated Administrator"
        approval["task_plan_sha256"] = task_plan_digest(plan)
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("canonical human identity" in item for item in errors), errors)

    def test_base_must_already_be_in_implementation_state(self) -> None:
        workflow_path = self.root / "harness/work-items/FEATURE-DEMO-001/workflow.json"
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        workflow["current_state"] = "WAIT_G4"
        workflow_path.write_text(json.dumps(workflow, ensure_ascii=False, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("base workflow must already be in an approved implementation state" in item for item in errors), errors)


    def test_base_task_plan_must_already_be_approved(self) -> None:
        plan_path = self.root / self.plan_rel
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        plan["status"] = "review"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("base task plan must already be approved" in item for item in errors), errors)


    def test_policy_scripts_are_trust_root_and_require_dedicated_gate(self) -> None:
        head = self._make_change("scripts/authorization/prepare_g4_approval.py")
        errors = self._run(head)
        self.assertTrue(
            any("trust-root/control-plane paths require the dedicated trust-root-maintenance environment" in item for item in errors),
            errors,
        )

    def test_feature_g4_cannot_authorize_trust_root_script_even_with_exact_scope(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["tasks"][0]["allowed_paths"] = ["scripts/authorization/prepare_g4_approval.py"]
        plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["task_plan_sha256"] = task_plan_digest(plan)
        approval["allowed_paths"] = ["scripts/authorization/prepare_g4_approval.py"]
        approval_file.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "--amend", "--no-edit", "-q")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change("scripts/authorization/prepare_g4_approval.py")
        errors = self._run(head)
        self.assertTrue(
            any("trust-root/control-plane paths require the dedicated trust-root-maintenance environment" in item for item in errors),
            errors,
        )

    def test_invalid_broad_allowlist_is_rejected(self) -> None:
        plan_file = self.root / self.plan_rel
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        plan["tasks"][0]["allowed_paths"] = ["crates/**"]
        plan_file.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        approval_file = self.root / self.approval_path
        approval = json.loads(approval_file.read_text(encoding="utf-8"))
        approval["task_plan_sha256"] = task_plan_digest(plan)
        approval["allowed_paths"] = ["crates/**"]
        approval_file.write_text(json.dumps(approval, indent=2) + "\n", encoding="utf-8")
        self._sign(approval_file)
        self._git("add", ".")
        self._git("commit", "-qm", "approve overly broad scope")
        self.base = self._git("rev-parse", "HEAD").strip()
        head = self._make_change()
        errors = self._run(head)
        self.assertTrue(any("unsafe or over-broad" in item for item in errors), errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)

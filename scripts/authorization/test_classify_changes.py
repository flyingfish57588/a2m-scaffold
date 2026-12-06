#!/usr/bin/env python3
"""Regression tests for Git change classification."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from validate_g4_changes import TRUST_ROOT_PREFIXES as G4_TRUST_ROOT_PREFIXES, TRUST_ROOT_FILES as G4_TRUST_ROOT_FILES
from validate_trust_root_changes import ALLOWED_PREFIXES, ALLOWED_FILES
from classify_changes import TRUST_ROOT_PREFIXES, TRUST_ROOT_FILES, classify, is_trust_root_path


class ChangeClassificationTests(unittest.TestCase):
    def test_trust_root_path_sets_match_across_all_base_loaded_guards(self) -> None:
        self.assertEqual(TRUST_ROOT_PREFIXES, G4_TRUST_ROOT_PREFIXES)
        self.assertEqual(TRUST_ROOT_PREFIXES, ALLOWED_PREFIXES)
        self.assertEqual(TRUST_ROOT_FILES, G4_TRUST_ROOT_FILES)
        self.assertEqual(TRUST_ROOT_FILES, ALLOWED_FILES)

    def test_trust_root_paths_are_detected(self) -> None:
        for path in (
            ".github/g4-approvers/approvers.txt",
            ".github/workflows/repository-quality.yml",
            ".github/CODEOWNERS",
            "scripts/authorization/validate_g4_changes.py",
        ):
            self.assertTrue(is_trust_root_path(path), path)

    def test_feature_docs_and_business_source_are_not_trust_root(self) -> None:
        self.assertFalse(is_trust_root_path("docs/features/new/01-requirements.md"))
        self.assertFalse(is_trust_root_path("crates/bc-demo/src/lib.rs"))

    def test_governance_helpers_and_templates_are_trust_root(self) -> None:
        for path in (
            "scripts/authorization/prepare_g4_approval.py",
            "scripts/workflow/validate_work_item.py",
            "scripts/traceability/validate_traceability.py",
            "scripts/security/check_secrets.py",
            "scripts/ci/validate_workflows.py",
            "harness/templates/G4编码授权模板.json",
            "docs/process/项目开发流程与交付规范.md",
            "docs/architecture/01-脚手架总体架构规范.md",
            "AGENTS.md",
        ):
            self.assertTrue(is_trust_root_path(path), path)

    def test_classifies_trust_root_change_from_git_diff(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            target = root / "docs/features/demo/01-requirements.md"
            target.parent.mkdir(parents=True)
            target.write_text("REQ-1\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            (root / ".github/g4-approvers").mkdir(parents=True)
            (root / ".github/g4-approvers/approvers.txt").write_text("# trust root\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "trust root"], cwd=root, check=True)
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            result = classify(root, base, head)
            self.assertTrue(result["trust_root_changed"])
            self.assertIn(".github/g4-approvers/approvers.txt", result["trust_root_paths"])

    def test_classifies_design_only_change_as_normal_feature_work(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            target = root / "docs/features/demo/01-requirements.md"
            target.parent.mkdir(parents=True)
            target.write_text("REQ-1\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            target.write_text("REQ-1 revised\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "design"], cwd=root, check=True)
            head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
            result = classify(root, base, head)
            self.assertFalse(result["trust_root_changed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

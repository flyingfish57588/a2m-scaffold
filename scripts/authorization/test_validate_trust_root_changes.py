#!/usr/bin/env python3
"""Regression tests for isolated trust-root maintenance validation."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from validate_trust_root_changes import validate


class TrustRootChangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gpg_home = Path(tempfile.mkdtemp(prefix="trust-root-test-key-"))
        cls.gpg_home.chmod(0o700)
        subprocess.run([
            "gpg", "--batch", "--homedir", str(cls.gpg_home), "--passphrase", "",
            "--quick-generate-key", "Trust Root Test <trust-root@example.invalid>", "ed25519", "sign", "1d",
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
        shutil.rmtree(cls.gpg_home, ignore_errors=True)

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="trust-root-fixture-")
        self.root = Path(self.tmp.name)
        self._git("init", "-q")
        self._git("config", "user.name", "Fixture Builder")
        self._git("config", "user.email", "fixture@example.invalid")
        self._write_valid_trust_root()
        self._git("add", ".")
        self._git("commit", "-qm", "base")
        self.base = self._git("rev-parse", "HEAD").strip()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def _write_valid_trust_root(self) -> None:
        key_dir = self.root / ".github/g4-approvers/keys"
        key_dir.mkdir(parents=True, exist_ok=True)
        (self.root / ".github/g4-approvers/approvers.txt").write_text(
            self.fingerprint + "|github:security-owner\n", encoding="utf-8"
        )
        (key_dir / f"{self.fingerprint}.asc").write_bytes(self.public_key)
        owners = self.root / ".github/CODEOWNERS"
        owners.parent.mkdir(parents=True, exist_ok=True)
        owners.write_text(
            "/.github/g4-approvers/ @example/security\n"
            "/.github/workflows/ @example/security\n"
            "/.github/rulesets/ @example/security\n"
            "/.github/CODEOWNERS @example/admins\n"
            "/scripts/authorization/ @example/security\n"
            "/scripts/ci/ @example/security\n"
            "/scripts/architecture/ @example/architecture\n"
            "/scripts/code/ @example/architecture\n"
            "/scripts/context/ @example/architecture\n"
            "/scripts/docs/ @example/architecture\n"
            "/scripts/lib/ @example/admins\n"
            "/scripts/project-map/ @example/architecture\n"
            "/scripts/quality/ @example/admins\n"
            "/scripts/security/ @example/security\n"
            "/scripts/traceability/ @example/architecture\n"
            "/scripts/workflow/ @example/architecture\n"
            "/harness/templates/ @example/architecture\n"
            "/docs/architecture/ @example/architecture\n"
            "/docs/engineering/ @example/admins\n"
            "/docs/process/ @example/architecture\n"
            "/docs/security/ @example/security\n"
            "/AGENTS.md @example/architecture\n",
            encoding="utf-8",
        )

    def _commit_change(self, path: str, content: str) -> str:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "trust root maintenance")
        return self._git("rev-parse", "HEAD").strip()

    def test_valid_isolated_trust_root_change_passes_content_checks(self) -> None:
        head = self._commit_change(".github/g4-approvers/README.md", "Trust root process updated\n")
        errors, paths = validate(self.root, self.base, head)
        self.assertEqual(errors, [], errors)
        self.assertIn(".github/g4-approvers/README.md", paths)

    def test_mixed_trust_root_and_business_source_change_is_rejected(self) -> None:
        (self.root / ".github/g4-approvers/README.md").write_text("update\n", encoding="utf-8")
        source = self.root / "crates/bc-demo/src/lib.rs"
        source.parent.mkdir(parents=True)
        source.write_text("pub fn demo() {}\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "mixed change")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("must be isolated" in error for error in errors), errors)

    def test_missing_active_codeowners_is_rejected(self) -> None:
        (self.root / ".github/CODEOWNERS").unlink()
        self._git("add", "-A")
        self._git("commit", "-qm", "remove codeowners")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("active .github/CODEOWNERS" in error for error in errors), errors)

    def test_placeholder_codeowners_is_rejected(self) -> None:
        (self.root / ".github/CODEOWNERS").write_text(
            "/.github/g4-approvers/ @ORG/SECURITY\n", encoding="utf-8"
        )
        self._git("add", ".")
        self._git("commit", "-qm", "placeholder codeowners")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("placeholder owner" in error or "must explicitly protect" in error for error in errors), errors)

    def test_missing_public_key_for_allowlisted_fingerprint_is_rejected(self) -> None:
        (self.root / ".github/g4-approvers/keys" / f"{self.fingerprint}.asc").unlink()
        self._git("add", "-A")
        self._git("commit", "-qm", "remove public key")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("lack matching imported public keys" in error for error in errors), errors)

    def test_empty_approver_allowlist_is_rejected(self) -> None:
        (self.root / ".github/g4-approvers/approvers.txt").write_text("# empty\n", encoding="utf-8")
        self._git("add", ".")
        self._git("commit", "-qm", "empty allowlist")
        head = self._git("rev-parse", "HEAD").strip()
        errors, _ = validate(self.root, self.base, head)
        self.assertTrue(any("at least one trusted approver" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)

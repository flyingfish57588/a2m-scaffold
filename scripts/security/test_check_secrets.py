#!/usr/bin/env python3
"""Regression tests for the repository secret scanner."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_secrets import scan  # noqa: E402


class SecretScannerTests(unittest.TestCase):
    def test_detects_high_confidence_token_without_printing_value(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            token = "ghp_" + "A" * 36
            (root / "config.toml").write_text(f'token = "{token}"\n', encoding="utf-8")
            findings, _ = scan(root)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].rule, "GITHUB_TOKEN")
            self.assertNotIn(token, findings[0].message)

    def test_detects_private_key_block(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "sample.txt").write_text("-----BEGIN " + "PRIVATE KEY" + "-----\nredacted\n", encoding="utf-8")
            findings, _ = scan(root)
            self.assertTrue(any(item.rule == "PRIVATE_KEY_BLOCK" for item in findings))

    def test_flags_env_but_allows_env_example(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text("APP_MODE=dev\n", encoding="utf-8")
            (root / ".env.example").write_text("API_TOKEN=REPLACE_ME\n", encoding="utf-8")
            findings, _ = scan(root)
            self.assertTrue(any(item.rule == "SENSITIVE_FILE" and item.path == ".env" for item in findings))
            self.assertFalse(any(item.path == ".env.example" for item in findings))

    def test_ignores_placeholder_and_binary_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "config.md").write_text('token = "<YOUR_TOKEN_HERE>"\n', encoding="utf-8")
            (root / "image.png").write_bytes(b"\x89PNG\x00AKIA1234567890123456")
            findings, scanned = scan(root)
            self.assertEqual(findings, [])
            self.assertEqual(scanned, 1)

    def test_skips_build_and_vcs_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "target").mkdir()
            (root / "target" / "secret.txt").write_text("-----BEGIN " + "PRIVATE KEY" + "-----", encoding="utf-8")
            findings, scanned = scan(root)
            self.assertEqual(findings, [])
            self.assertEqual(scanned, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

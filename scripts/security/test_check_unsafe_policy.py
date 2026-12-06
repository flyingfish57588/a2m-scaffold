#!/usr/bin/env python3
"""Regression tests for crate-root unsafe-code policy enforcement."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from check_unsafe_policy import check


class UnsafePolicyTests(unittest.TestCase):
    def make_package(self, root: Path) -> Path:
        package = root / "crates" / "sample"
        (package / "src").mkdir(parents=True)
        (package / "Cargo.toml").write_text("[package]\nname='sample'\nversion='0.1.0'\n", encoding="utf-8")
        return package

    def test_accepts_crate_root_lint(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = self.make_package(root)
            (package / "src" / "lib.rs").write_text("#![deny(unsafe_code)]\npub fn f() {}\n", encoding="utf-8")
            errors, checked = check(root)
            self.assertEqual(errors, [])
            self.assertEqual(checked, 1)

    def test_rejects_missing_crate_root_lint(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = self.make_package(root)
            (package / "src" / "lib.rs").write_text("pub fn f() {}\n", encoding="utf-8")
            errors, checked = check(root)
            self.assertEqual(checked, 1)
            self.assertTrue(any("missing crate-level" in item for item in errors))

    def test_checks_each_binary_example_and_integration_target(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = self.make_package(root)
            (package / "src" / "main.rs").write_text("#![deny(unsafe_code)]\nfn main() {}\n", encoding="utf-8")
            for folder, filename in (("src/bin", "tool.rs"), ("examples", "demo.rs"), ("tests", "api.rs")):
                directory = package / folder
                directory.mkdir(parents=True, exist_ok=True)
                (directory / filename).write_text("#![deny(unsafe_code)]\nfn main() {}\n", encoding="utf-8")
            errors, checked = check(root)
            self.assertEqual(errors, [])
            self.assertEqual(checked, 4)

    def test_ignores_nested_test_helper_module(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = self.make_package(root)
            (package / "src" / "lib.rs").write_text("#![deny(unsafe_code)]\n", encoding="utf-8")
            common = package / "tests" / "common"
            common.mkdir(parents=True)
            (common / "mod.rs").write_text("pub fn fixture() {}\n", encoding="utf-8")
            errors, checked = check(root)
            self.assertEqual(errors, [])
            self.assertEqual(checked, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

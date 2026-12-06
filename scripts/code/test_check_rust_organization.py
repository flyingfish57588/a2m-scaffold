#!/usr/bin/env python3
"""Regression tests for the Rust source-organization reporter."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from check_rust_organization import PRODUCTION_FILE_LIMIT, scan


class RustOrganizationTests(unittest.TestCase):
    def test_file_at_limit_is_not_warned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "crates/bc-example/src/lib.rs"
            source.parent.mkdir(parents=True)
            source.write_text("\n".join("// line" for _ in range(PRODUCTION_FILE_LIMIT)), encoding="utf-8")
            findings, production_count, _ = scan(root)
            self.assertEqual(production_count, 1)
            self.assertEqual(findings, [])

    def test_production_file_over_limit_warns_but_is_not_p0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "crates/bc-example/src/lib.rs"
            source.parent.mkdir(parents=True)
            source.write_text("\n".join("// line" for _ in range(PRODUCTION_FILE_LIMIT + 1)), encoding="utf-8")
            findings, _, _ = scan(root)
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0].level, "P1")
            self.assertEqual(findings[0].code, "PRODUCTION_FILE_OVER_LIMIT")

    def test_test_files_are_not_counted_as_production_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            test_file = root / "crates/bc-example/src/domain/account_tests.rs"
            test_file.parent.mkdir(parents=True)
            test_file.write_text("\n".join("// test" for _ in range(PRODUCTION_FILE_LIMIT + 50)), encoding="utf-8")
            findings, production_count, test_count = scan(root)
            self.assertEqual(production_count, 0)
            self.assertEqual(test_count, 1)
            self.assertEqual(findings, [])

    def test_generated_files_are_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "platforms/platform-example/src/generated/api.rs"
            source.parent.mkdir(parents=True)
            source.write_text("\n".join("// generated" for _ in range(PRODUCTION_FILE_LIMIT + 10)), encoding="utf-8")
            findings, production_count, _ = scan(root)
            self.assertEqual(production_count, 0)
            self.assertEqual(findings, [])

    def test_tests_common_rs_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            helper = root / "apps/worker/tests/common.rs"
            helper.parent.mkdir(parents=True)
            helper.write_text("pub fn fixture() {}\n", encoding="utf-8")
            findings, _, _ = scan(root)
            self.assertEqual([item.code for item in findings], ["MISPLACED_TEST_COMMON"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

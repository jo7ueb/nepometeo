import unittest

from scripts.check_tracked_data import forbidden


class DataGuardTests(unittest.TestCase):
    def test_private_paths(self):
        for path in (
            "raw", "raw/file.json", "data/anonymized", "data/anonymized/file.json",
            "data/published", "data/published/metrics.json", "reports", "reports/week.md",
        ):
            with self.subTest(path=path):
                self.assertTrue(forbidden(path))

    def test_allowed_paths(self):
        for path in (
            "data/published/.gitkeep", "reports/.gitkeep",
            "tests/fixtures/manifest.json", "docs/design/data-contract.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(forbidden(path))

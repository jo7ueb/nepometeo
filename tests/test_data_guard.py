import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check_tracked_data import forbidden

ROOT = Path(__file__).resolve().parents[1]


class DataGuardTests(unittest.TestCase):
    def test_private_and_publication_paths(self):
        for path in (
            "data", "data/private/raw/file.json", "data/private/ledger/a.sqlite",
            "data/private/normalized/a.jsonl", "data/private/assessments/a.json",
            "data/private/metrics/a.json", "data/publication/reports/week.md",
            "data/publication/datasets/a.csv", "data/.gitkeep",
            "data/anonymized/file.json", "data/published/.gitkeep",
            "raw/file.json", "reports/week.md", "reports/.gitkeep",
        ):
            with self.subTest(path=path):
                self.assertTrue(forbidden(path))

    def test_allowed_paths(self):
        for path in (
            "tests/fixtures/manifest.json", "docs/design/data-contract.md",
            "src/nepometeo/data.py", "database.md",
        ):
            with self.subTest(path=path):
                self.assertFalse(forbidden(path))

    def test_ignore_and_force_add(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args, check=True):
                return subprocess.run(
                    ["git", *args], cwd=root, capture_output=True, check=check
                )

            def guard():
                return subprocess.run(
                    [sys.executable, str(ROOT / "scripts/check_tracked_data.py")],
                    cwd=root, capture_output=True, check=False,
                )

            git("init", "-q")
            (root / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
            for name in (
                "data/private/raw/synthetic.json",
                "data/publication/reports/synthetic.md",
                "raw/legacy.json",
                "reports/legacy.md",
                "tests/fixtures/synthetic.json",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("synthetic only", encoding="utf-8")
            git("add", ".gitignore", "tests/fixtures/synthetic.json")
            self.assertEqual(guard().returncode, 0)
            for name in (
                "data/private/raw/synthetic.json",
                "data/publication/reports/synthetic.md",
                "raw/legacy.json",
                "reports/legacy.md",
            ):
                with self.subTest(name=name):
                    self.assertEqual(git("check-ignore", name).returncode, 0)
                    git("add", "-f", name)
                    result = guard()
                    self.assertEqual(result.returncode, 1)
                    self.assertNotIn(name.encode(), result.stderr)
                    git("rm", "--cached", "-f", name)

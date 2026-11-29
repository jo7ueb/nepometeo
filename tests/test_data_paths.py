import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nepometeo.data_paths import ENV_DATA_ROOT, LAYOUT, DataPaths


class DataPathsTests(unittest.TestCase):
    def test_default_and_layout(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            repo = Path(tmp).resolve() / "repo"
            repo.mkdir()
            paths = DataPaths.resolve(repo)
            self.assertEqual(paths.root, repo / "data")
            self.assertFalse(paths.root.exists())
            paths.initialize()
            paths.initialize()
            self.assertTrue(all(paths.directory(name).is_dir() for name in LAYOUT))

    def test_precedence_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "repo"
            repo.mkdir()
            with patch.dict(os.environ, {ENV_DATA_ROOT: str(root / "env")}):
                self.assertEqual(DataPaths.resolve(repo).root, root / "env")
                paths = DataPaths.resolve(
                    repo, override="../explicit", configured="../config"
                )
                self.assertEqual(paths.root, root / "explicit")
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(
                    DataPaths.resolve(repo, configured="../config").root,
                    root / "config",
                )

    def test_reject_unsafe_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "repo"
            repo.mkdir()
            other = root / "other"
            other.mkdir()
            (other / ".git").mkdir()
            for value in ("", ".", "..", "src/output", "../other/data"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    DataPaths.resolve(repo, override=value)

    def test_reject_escaping_layout_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "repo"
            repo.mkdir()
            paths = DataPaths.resolve(repo, override="data")
            paths.root.mkdir()
            (paths.root / "private").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                paths.initialize()
            self.assertFalse((root / "raw").exists())

    def test_reject_unknown_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = DataPaths.resolve(Path(tmp), override="data")
            with self.assertRaises(ValueError):
                paths.directory("../outside")

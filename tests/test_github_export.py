import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths
from nepometeo.export.github import AcquisitionError, Collector, main

START = "2026-11-01T00:00:00Z"
END = "2026-11-08T00:00:00Z"
BEFORE = "2026-10-31T00:00:00Z"
MID = "2026-11-03T00:00:00Z"
PERIOD = Period(parse_utc(START), parse_utc(END))
PREFIX = "repos/example/synthetic/"


class GitHubExportTest(unittest.TestCase):
    def test_full_collection(self):
        pull = {
            "number": 1, "created_at": BEFORE, "closed_at": MID, "merged_at": MID,
            "head": {"sha": "abc", "ref": "test"}, "base": {"sha": "def", "ref": "trunk"},
            "user": {"login": "synthetic", "email": "never-copy"}, "body": "never-copy",
        }
        commit = {
            "sha": "abc", "commit": {"committer": {"date": MID}, "author": {"date": MID}},
            "author": {"login": "synthetic"},
        }
        run = {"id": 4, "created_at": BEFORE, "updated_at": MID, "run_attempt": 2}
        job = {"id": 5, "started_at": MID, "completed_at": MID, "runner_name": "fixture"}

        def get(endpoint):
            path = endpoint.removeprefix(PREFIX)
            resource = path.split("?")[0]
            if resource == "pulls":
                return [pull]
            if resource == "pulls/1":
                return {"additions": 4, "deletions": 2, "changed_files": 1}
            if resource == "pulls/1/reviews":
                return [{"id": 10, "state": "APPROVED", "body": "never-copy"}]
            if resource == "pulls/1/files":
                return [{"filename": "fixture.py", "patch": "never-copy"}]
            if resource == "commits/abc/check-runs":
                return {"check_runs": [{"id": 1, "conclusion": "success"}]}
            if resource == "commits/abc/statuses":
                return []
            if resource == "issues":
                return [
                    {**pull, "pull_request": {}},
                    {"number": 2, "created_at": BEFORE, "closed_at": MID},
                    {"number": 3, "created_at": END, "closed_at": None},
                ]
            if resource == "commits":
                return [commit, {
                    **commit, "sha": "excluded",
                    "commit": {"committer": {"date": END}, "author": {"date": MID}},
                }]
            if resource == "commits/abc":
                return {"stats": {"additions": 4, "deletions": 2, "total": 6}}
            if resource == "actions/runs":
                return {"workflow_runs": [run]}
            if resource == "actions/runs/4/attempts/1":
                return {**run, "run_attempt": 1, "conclusion": "failure"}
            if resource.endswith("/jobs"):
                return {"jobs": [job]}
            self.fail("unexpected synthetic endpoint")

        collected = Collector("example/synthetic", "repo-a", PERIOD, get).collect()
        self.assertEqual({1}, set(collected.rows["pulls"]))
        self.assertEqual({2}, set(collected.rows["issues"]))
        self.assertEqual({"abc"}, set(collected.rows["commits"]))
        self.assertEqual({(4, 1), (4, 2)}, set(collected.rows["runs"]))
        self.assertEqual({(4, 1, 5), (4, 2, 5)}, set(collected.rows["jobs"]))
        self.assertNotIn("never-copy", repr(collected.rows))
        with tempfile.TemporaryDirectory() as tmp:
            paths = DataPaths(Path(tmp))
            manifests = collected.save(paths, "batch-a", parse_utc(END))
            for manifest in manifests:
                self.assertEqual("complete", manifest["status"])
                validate_manifest(manifest)
                target = (
                    Path(tmp) / "private/raw" / manifest["source"] / "repo-a/batch-a"
                )
                for artifact in manifest["artifacts"]:
                    payload = (target / artifact["file_name"]).read_bytes()
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), artifact["sha256"])
                    self.assertEqual(len(payload), artifact["size_bytes"])
                    self.assertEqual(len(payload.splitlines()), artifact["record_count"])
                self.assertEqual(
                    manifest, json.loads((target / "manifest.json").read_text())
                )
            with self.assertRaises(FileExistsError):
                collected.save(paths, "batch-a", parse_utc(END))

    def test_pagination_and_partial_failure(self):
        def get(endpoint):
            if endpoint.endswith("page=1"):
                return [{"number": i, "created_at": MID} for i in range(100)]
            raise AcquisitionError("page_failed")

        collector = Collector("example/synthetic", "repo-a", PERIOD, get)
        collector.attempt("github", collector.issues)
        self.assertEqual(100, len(collector.rows["issues"]))
        self.assertEqual({"page_failed"}, collector.reasons["github"])
        with tempfile.TemporaryDirectory() as tmp:
            manifests = collector.save(DataPaths(Path(tmp)), "batch", parse_utc(END))
            self.assertEqual("partial", manifests[0]["status"])

    def test_all_queries_fail(self):
        def get(endpoint):
            raise AcquisitionError("permission_denied")

        collector = Collector("example/synthetic", "repo-a", PERIOD, get).collect()
        with tempfile.TemporaryDirectory() as tmp:
            for manifest in collector.save(DataPaths(Path(tmp)), "batch", parse_utc(END)):
                self.assertEqual("failed", manifest["status"])
                self.assertEqual([], manifest["artifacts"])
                self.assertEqual(0, manifest["record_count"])

    def test_dry_run_has_no_io(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("nepometeo.export.github.subprocess.run") as run:
                result = main([
                    "--repo", "example/synthetic", "--source-id", "repo-a",
                    "--start", START, "--end", END, "--repository-root", tmp,
                    "--data-root", "data",
                ])
                self.assertEqual(0, result)
                run.assert_not_called()
                self.assertFalse((Path(tmp) / "data").exists())


if __name__ == "__main__":
    unittest.main()

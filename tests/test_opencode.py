import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths
from nepometeo.export.opencode import (
    acquire,
    authorize,
    connect,
    inspect_schema,
)

SCHEMA = """
CREATE TABLE session_v2 (
 id TEXT PRIMARY KEY, time_created INTEGER, time_updated INTEGER,
 cost REAL, tokens_input INTEGER, directory TEXT
);
CREATE TABLE session_message (
 id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, data TEXT
);
CREATE TABLE session_part (
 id TEXT, session_id TEXT, message_id TEXT, type TEXT,
 call_id TEXT, time_created INTEGER, data TEXT
);
CREATE TABLE event (id TEXT, type TEXT, created INTEGER);
CREATE TABLE credential (secret TEXT);
INSERT INTO credential VALUES ('synthetic-credential-secret');
INSERT INTO session_v2 VALUES ('cross', 900, 1500, 0.25, 42, '/synthetic/project');
INSERT INTO session_v2 VALUES ('outside', 800, 999, 1, 2, '/synthetic/other');
INSERT INTO session_v2 VALUES ('stale', 800, 999, 0, 0, '/synthetic/stale');
INSERT INTO session_message VALUES (
 'm1', 'cross', 'assistant', 1, 1000,
 '{"role":"assistant","prompt":"synthetic-prompt-secret"}'
);
INSERT INTO session_message VALUES ('m2', 'cross', 'user', 2, 2000, '{}');
INSERT INTO session_message VALUES ('m3', 'stale', 'user', 1, 1500, '{}');
INSERT INTO session_part VALUES (
 'p1', 'cross', 'm1', 'tool', 'c1', 1999,
 '{"tool":"bash","state":{"status":"completed","input":"synthetic-tool-secret"}}'
);
INSERT INTO event VALUES ('e1', 'session.updated', 1000);
INSERT INTO event VALUES ('e2', 'session.updated', 2000);
"""


class OpenCodeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.paths = DataPaths.resolve(self.repo, override="data")
        self.db_path = root / "synthetic # source?.db"
        with closing(sqlite3.connect(self.db_path)) as db:
            db.executescript(SCHEMA)
        self.period = Period(
            parse_utc("1970-01-01T00:16:40Z"),
            parse_utc("1970-01-01T00:33:20Z"),
        )

    def acquire(self, site="site-a"):
        manifest = acquire(
            self.paths, self.db_path, site, self.period, "seconds",
            duration_unit="milliseconds", cost_unit="USD",
        )
        validate_manifest(manifest)
        dest = (
            self.paths.root / "private/raw/opencode" / site / manifest["acquisition_id"]
        )
        return manifest, dest

    def test_window_and_sanitized_payloads(self):
        manifest, dest = self.acquire()
        self.assertEqual(manifest["status"], "partial")
        self.assertEqual(manifest["record_count"], 6)
        self.assertEqual(manifest["missing_reasons"], ["partial_coverage"])
        rows = {}
        for entry in manifest["artifacts"]:
            raw = (dest / entry["file_name"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"])
            self.assertEqual(len(raw), entry["size_bytes"])
            self.assertNotIn(b"synthetic-credential-secret", raw)
            self.assertNotIn(b"synthetic-prompt-secret", raw)
            self.assertNotIn(b"synthetic-tool-secret", raw)
            rows[entry["file_name"]] = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual({r["id"] for r in rows["sessions.jsonl"]}, {"cross", "stale"})
        self.assertEqual({r["id"] for r in rows["messages.jsonl"]}, {"m1", "m3"})
        self.assertEqual(rows["parts.jsonl"][0]["tool"], "bash")
        self.assertEqual(rows["parts.jsonl"][0]["tool_status"], "completed")
        self.assertEqual(rows["events.jsonl"][0]["id"], "e1")
        self.assertEqual(rows["messages.jsonl"][0]["time_created"], "1970-01-01T00:16:40Z")

    def test_readonly_and_credential_authorizer(self):
        before = self.db_path.read_bytes()
        with closing(connect(self.db_path)) as db:
            schema = inspect_schema(db)
            self.assertNotIn("credential", schema)
            db.set_authorizer(authorize)
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("SELECT secret FROM credential")
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("DELETE FROM session_v2")
        self.acquire()
        self.assertEqual(before, self.db_path.read_bytes())

    def test_arbitrary_sites_and_reacquisition(self):
        destinations = set()
        for number in range(1, 101):
            site = f"site-{number:03d}"
            manifest, dest = self.acquire(site)
            self.assertEqual(manifest["source_id"], site)
            self.assertEqual(manifest["source_scope"], [site])
            self.assertEqual(dest.parent.name, site)
            record = json.loads((dest / "sessions.jsonl").read_text().splitlines()[0])
            self.assertEqual(record["source_id"], site)
            self.assertNotIn(dest, destinations)
            destinations.add(dest)
        self.assertEqual(len(destinations), 100)
        _, another = self.acquire("site-001")
        self.assertNotIn(another, destinations)
        self.assertTrue(all((dest / "manifest.json").exists() for dest in destinations))

    def test_invalid_site_id(self):
        for site in ("", "../escape", "site-../escape", "site-", "site-A",
                     "site-a/b", "site-" + "a" * 60, "actual-machine-name"):
            with self.subTest(site=site), self.assertRaises(ValueError):
                self.acquire(site)
        self.assertFalse(self.paths.root.exists())

    def test_unsupported_schema_has_failed_manifest(self):
        with closing(sqlite3.connect(self.db_path)) as db:
            db.execute("DROP TABLE session_part")
            db.commit()
        manifest, dest = self.acquire()
        self.assertEqual(manifest["status"], "failed")
        self.assertEqual(manifest["missing_reasons"], ["unsupported_schema"])
        self.assertEqual(list(dest.iterdir()), [dest / "manifest.json"])

    def test_wal_is_visible(self):
        with closing(sqlite3.connect(self.db_path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("INSERT INTO event VALUES ('wal', 'session.updated', 1200)")
            db.commit()
            _, dest = self.acquire()
            self.assertIn('"id": "wal"', (dest / "events.jsonl").read_text())

    def test_missing_db_does_not_create_input(self):
        self.db_path.unlink()
        manifest, _ = self.acquire()
        self.assertEqual(manifest["status"], "failed")
        self.assertFalse(self.db_path.exists())


if __name__ == "__main__":
    unittest.main()

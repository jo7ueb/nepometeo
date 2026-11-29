import json
import unittest
from datetime import UTC, datetime
from pathlib import Path

from nepometeo.contract import Period, parse_utc, validate_manifest


class ContractTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "manifest.json"
        self.manifest = json.loads(path.read_text(encoding="utf-8"))

    def test_fixture_and_jst_week(self):
        period = validate_manifest(self.manifest)
        self.assertEqual(period, Period.iso_week(2026, 48))
        self.assertTrue(period.contains(period.start))
        self.assertFalse(period.contains(period.end))
        self.assertEqual(period.start, datetime(2026, 11, 22, 15, tzinfo=UTC))

    def test_bad_bounds(self):
        with self.assertRaises(ValueError):
            Period(self.manifest_time(), self.manifest_time())
        with self.assertRaises(ValueError):
            Period(datetime(2026, 1, 1), datetime(2026, 1, 2))

    def manifest_time(self):
        return parse_utc(self.manifest["period_start"])

    def test_utc_required(self):
        for value in ("2026-11-23T00:00:00", "2026-11-23T00:00:00+09:00", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_utc(value)

    def test_missing_not_zero(self):
        partial = dict(self.manifest, status="partial", missing_reasons=["page_failed"])
        validate_manifest(partial)
        with self.assertRaises(ValueError):
            validate_manifest(dict(partial, missing_reasons=[]))
        with self.assertRaises(ValueError):
            validate_manifest(dict(partial, status="failed"))
        validate_manifest(dict(partial, status="failed", record_count=0))

    def test_invalid_manifest(self):
        for patch in (
            {"schema_version": True},
            {"source_id": "/private/path"},
            {"record_count": True},
            {"record_count": -1},
            {"source": []},
            {"units": []},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_manifest(dict(self.manifest, **patch))


class ManifestV2Tests(unittest.TestCase):
    def setUp(self):
        self.manifest = {
            "schema_version": 2,
            "source": "opencode",
            "source_id": "synthetic-site-a",
            "period_start": "2026-11-22T15:00:00Z",
            "period_end": "2026-11-29T15:00:00Z",
            "collected_at": "2026-11-30T00:00:00.123Z",
            "status": "complete",
            "record_count": 2,
            "missing_reasons": [],
            "units": {"records": "count"},
            "acquisition_id": "synthetic-batch-a",
            "source_scope": ["synthetic-project-a"],
            "source_version": "v1.2.3",
            "artifacts": [{
                "file_name": "sessions.jsonl",
                "sha256": "a" * 64,
                "size_bytes": 42,
                "record_count": 2,
            }],
        }

    def test_valid_v2_and_multiple_artifacts(self):
        second = dict(self.manifest["artifacts"][0], file_name="messages.jsonl")
        manifest = dict(
            self.manifest, artifacts=[*self.manifest["artifacts"], second],
            record_count=4,
        )
        self.assertEqual(validate_manifest(manifest), Period.iso_week(2026, 48))
        validate_manifest(dict(self.manifest, source_version=None))
        validate_manifest(dict(
            self.manifest, status="failed", missing_reasons=["timeout"],
            record_count=0, artifacts=[],
        ))
        validate_manifest(dict(
            self.manifest, status="partial", missing_reasons=["page_failed"],
        ))

    def test_invalid_v2_fields(self):
        for changes in (
            {"unexpected": "synthetic-secret"},
            {"source_scope": []},
            {"source_scope": ["a", "a"]},
            {"source_scope": ["/private/path"]},
            {"source_version": "https://invalid.example"},
            {"acquisition_id": "../invalid"},
            {"status": "partial", "missing_reasons": ["not_registered"]},
            {"units": {"records": "arbitrary"}},
            {"record_count": 3},
            {"record_count": 0, "artifacts": []},
            {"status": "failed", "record_count": 0, "missing_reasons": ["timeout"]},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_manifest(dict(self.manifest, **changes))
        with self.assertRaises(ValueError):
            validate_manifest([])

    def test_invalid_artifacts(self):
        artifact = self.manifest["artifacts"][0]
        for changes in (
            {"file_name": "../sessions.jsonl"},
            {"file_name": "manifest.json"},
            {"sha256": "abc"},
            {"size_bytes": -1},
            {"record_count": True},
            {"extra": "synthetic-secret"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_manifest(dict(self.manifest, artifacts=[dict(artifact, **changes)]))
        with self.assertRaises(ValueError):
            validate_manifest(dict(self.manifest, artifacts=[artifact, artifact], record_count=4))

    def test_strict_utc_format(self):
        for value in (
            "2026-11-23T00:00Z", "20261123T000000Z",
            "2026-11-23 00:00:00Z", "2026-11-23T00:00:00.1234567Z",
            "2026-02-30T00:00:00Z",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_utc(value)


if __name__ == "__main__":
    unittest.main()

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


if __name__ == "__main__":
    unittest.main()

import hashlib
import json
import tempfile
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from nepometeo.contract import Period, validate_manifest
from nepometeo.data_paths import DataPaths
from nepometeo.export.fastmetal import collect, fetch_key_info, import_pricing


class FastMetalTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.paths = DataPaths.resolve(Path(self.temp.name))
        self.period = Period(
            datetime(2026, 11, 22, tzinfo=UTC), datetime(2026, 11, 29, tzinfo=UTC),
        )
        self.args = dict(source_id="test-key", period=self.period, currency="JPY")

    def manifest(self, batch):
        result = json.loads((batch / "manifest.json").read_text())
        validate_manifest(result)
        for artifact in result["artifacts"]:
            data = (batch / artifact["file_name"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), artifact["sha256"])
            self.assertEqual(len(data), artifact["size_bytes"])
        return result

    def test_snapshot_and_repeat(self):
        payload = {
            "key": "synthetic-secret", "info": {
                "spend": Decimal("12.340"), "max_budget": 100,
                "secret": "synthetic-secret",
            },
        }
        a = collect(self.paths, **self.args, fetch=lambda: payload)
        b = collect(self.paths, **self.args, fetch=lambda: payload)
        self.assertNotEqual(a, b)
        manifest = self.manifest(a)
        self.assertEqual(manifest["status"], "partial")
        self.assertIn("missing_boundary", manifest["missing_reasons"])
        record = json.loads((a / "snapshot.json").read_text())
        self.assertEqual(record["spend"], "12.340")
        self.assertEqual(record["max_budget"], "100")
        self.assertNotIn("synthetic-secret", str(record) + str(manifest))
        self.assertNotIn("key", record)

    def test_missing_spend_is_failed(self):
        batch = collect(self.paths, **self.args, fetch=lambda: {"info": {}})
        self.assertEqual(self.manifest(batch)["status"], "failed")
        self.assertFalse((batch / "snapshot.json").exists())

    def test_missing_budget_is_not_zero(self):
        batch = collect(self.paths, **self.args, fetch=lambda: {"info": {"spend": 0}})
        self.assertIn("not_available", self.manifest(batch)["missing_reasons"])
        self.assertIsNone(json.loads((batch / "snapshot.json").read_text())["max_budget"])

    def test_no_live_without_flag(self):
        with patch("nepometeo.export.fastmetal.fetch_key_info") as fetch:
            with self.assertRaises(ValueError):
                collect(self.paths, **self.args)
            fetch.assert_not_called()

    def test_http_auth_failure(self):
        with patch.dict("os.environ", {"FASTMETAL_API_KEY": "synthetic-secret"}):
            with patch("nepometeo.export.fastmetal.build_opener") as opener:
                opener.return_value.open.side_effect = HTTPError(
                    "https://example.invalid", 401, "synthetic-secret", {}, None,
                )
                batch = collect(self.paths, **self.args, allow_live=True)
        result = self.manifest(batch)
        self.assertEqual(result["missing_reasons"], ["permission_denied"])
        self.assertNotIn("synthetic-secret", str(result))

    def test_http_json_preserves_decimal(self):
        with patch("nepometeo.export.fastmetal.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"info":{"spend":0.1234567890123456789}}'
            self.assertEqual(
                fetch_key_info("synthetic-secret")["info"]["spend"],
                Decimal("0.1234567890123456789"),
            )

    def test_price_table(self):
        pricing = {
            "effective_at": "2026-11-22T00:00:00Z",
            "currency": "JPY",
            "tokens_per_unit": 1000000,
            "models": [{
                "model": "synthetic/model", "input": Decimal("1.25"), "output": 2,
                "cache_read": None, "cache_write": None,
            }],
        }
        batch = import_pricing(
            self.paths, source_id="test-key", period=self.period, pricing=pricing,
        )
        self.assertEqual(self.manifest(batch)["record_count"], 1)
        record = json.loads((batch / "pricing.json").read_text())
        self.assertEqual(record["models"][0]["input"], "1.25")
        self.assertIsNone(record["models"][0]["cache_read"])

    def test_reject_non_numeric_spend(self):
        for spend in (True, "synthetic-secret", Decimal("NaN"), -1):
            batch = collect(
                self.paths, **self.args, fetch=lambda: {"info": {"spend": spend}},
            )
            self.assertEqual(self.manifest(batch)["status"], "failed")


if __name__ == "__main__":
    unittest.main()

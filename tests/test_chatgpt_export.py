import hashlib
import json
import tempfile
import unittest
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from nepometeo.contract import Period, validate_manifest
from nepometeo.data_paths import DataPaths
from nepometeo.export.chatgpt import collect, parse_conversations

PERIOD = Period(datetime.fromtimestamp(100, UTC), datetime.fromtimestamp(200, UTC))


def node(parent, role="assistant", kind="text", ts=110, **extra):
    message = {
        "author": {"role": role},
        "content": {"content_type": kind, "parts": ["abcd日本"]},
        "create_time": ts,
        "recipient": "all",
        "metadata": {},
    }
    message.update(extra)
    return {"parent": parent, "message": message}


def conversation():
    return {
        "id": "synthetic-conversation",
        "title": "DO_NOT_COPY_TITLE",
        "current_node": "answer",
        "mapping": {
            "root": {"parent": None, "message": None},
            "user": node(
                "root", "user", ts=150,
                content={"content_type": "multimodal_text",
                         "parts": ["abcd", {"text": "日本"}, {"asset_pointer": "SECRET"}]},
                metadata={"attachments": [{"name": "SECRET", "size": 12}],
                          "turn_exchange_id": "exchange"},
            ),
            "discard": node("user", ts=160),
            "code": node("user", kind="code", ts=140, recipient="python"),
            "output": node(
                "code", "tool", "execution_output", ts=141,
                metadata={"is_visually_hidden_from_conversation": True},
            ),
            "thought": node("output", kind="thoughts", ts=142),
            "answer": node("thought", ts=130, metadata={"model_slug": "gpt-example"}),
        },
    }


class ChatGPTTest(unittest.TestCase):
    def test_path_and_tool_evidence(self):
        rows, events, reasons = parse_conversations([conversation()], PERIOD)
        self.assertEqual(reasons, set())
        self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
        self.assertEqual([row["turn"] for row in rows], [1, 1])
        self.assertEqual(rows[0]["turn_exchange_id"], rows[1]["turn_exchange_id"])
        self.assertEqual(rows[0]["n_chars"], 6)
        self.assertEqual(rows[0]["est_tokens"], 3)
        self.assertEqual(rows[0]["attachment_known_bytes"], 12)
        self.assertEqual(rows[1]["model_slug"], "gpt-example")
        self.assertGreater(rows[0]["ts"], rows[1]["ts"])
        self.assertEqual(len(events), 2)
        self.assertTrue(events[0]["has_code"])
        self.assertFalse(events[0]["has_execution"])
        self.assertTrue(events[1]["has_execution"])
        self.assertTrue(events[1]["hidden"])
        output = json.dumps([rows, events])
        for secret in ("SECRET", "DO_NOT_COPY_TITLE", "abcd", "discard", "python"):
            self.assertNotIn(secret, output)

    def test_missing_and_cyclic_paths(self):
        for parent in ("absent", "answer"):
            data = conversation()
            data["mapping"]["answer"]["parent"] = parent
            rows, events, reasons = parse_conversations([data], PERIOD)
            self.assertEqual((rows, events), ([], []))
            self.assertIn("partial_coverage", reasons)

    def test_unknown_null_and_half_open_window(self):
        data = conversation()
        data["mapping"]["user"]["message"]["create_time"] = 100
        data["mapping"]["answer"]["message"]["create_time"] = None
        data["mapping"]["answer"]["message"]["content"] = {"content_type": "future"}
        data["mapping"]["output"]["message"]["create_time"] = 200
        rows, events, reasons = parse_conversations([data], PERIOD)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(events), 1)
        self.assertIsNone(rows[1]["ts"])
        self.assertIsNone(rows[1]["est_tokens"])
        self.assertIn("partial_coverage", reasons)
        self.assertIn("unsupported_schema", reasons)

    def test_zip_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            paths = DataPaths.resolve(repo, override=root / "private-data")
            export = root / "synthetic.zip"
            with zipfile.ZipFile(export, "w") as archive:
                archive.writestr("conversations.json", json.dumps([conversation()]))
                archive.writestr("../not-extracted", "synthetic")
            manifest = collect(export, paths, PERIOD, "account-a", "batch-a")
            validate_manifest(manifest)
            self.assertEqual(manifest["status"], "partial")
            self.assertEqual(manifest["record_count"], 4)
            dest = paths.root / "private/raw/chatgpt/account-a/batch-a"
            for artifact in manifest["artifacts"]:
                data = (dest / artifact["file_name"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), artifact["sha256"])
                self.assertEqual(len(data), artifact["size_bytes"])
                self.assertNotIn(b"SECRET", data)
            self.assertFalse((root / "not-extracted").exists())
            with self.assertRaises(FileExistsError):
                collect(export, paths, PERIOD, "account-a", "batch-a")
            failed = collect(root / "missing.json", paths, PERIOD, "account-a", "batch-b")
            self.assertEqual(failed["status"], "failed")
            self.assertEqual(failed["missing_reasons"], ["missing_input"])
            self.assertEqual(failed["artifacts"], [])


if __name__ == "__main__":
    unittest.main()

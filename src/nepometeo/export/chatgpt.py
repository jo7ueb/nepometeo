"""Offline ChatGPT export metadata adapter (no network or conversation text output)."""

import argparse
import hashlib
import json
import math
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths

KNOWN_TYPES = {
    "text", "multimodal_text", "code", "execution_output", "thoughts",
    "reasoning_recap", "tether_browsing_display", "tether_quote",
    "tether_browsing_result", "tool_result", "system_error",
}
PRIVATE_TYPES = {"thoughts", "reasoning_recap"}
ROLES = {"user", "assistant", "tool", "system"}
SAFE_CODE = re.compile(r"[A-Za-z0-9_-]{1,64}")
MODEL = re.compile(r"(?:gpt|o[134]|chatgpt|codex)[A-Za-z0-9_.-]{0,60}")
CJK = re.compile(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]")


def obj(value):
    return value if isinstance(value, dict) else {}


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def timestamp(value):
    if type(value) not in (int, float):
        return None
    try:
        return datetime.fromtimestamp(value, UTC)
    except (ValueError, OverflowError, OSError):
        return None


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def visible_path(conversation):
    """Return root-to-current nodes and whether traversal was incomplete."""
    mapping = obj(conversation.get("mapping"))
    node_id = conversation.get("current_node")
    chain, seen = [], set()
    if not isinstance(node_id, str):
        return [], True
    while isinstance(node_id, str):
        if node_id in seen or not isinstance(mapping.get(node_id), dict):
            return list(reversed(chain)), True
        seen.add(node_id)
        node = mapping[node_id]
        chain.append((node_id, node))
        if "parent" not in node:
            return list(reversed(chain)), True
        node_id = node["parent"]
    return list(reversed(chain)), node_id is not None


def text_parts(content):
    """Count only explicit text fields, never stringify arbitrary objects."""
    parts = content.get("parts")
    texts = []
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, str):
                texts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                texts.append(part["text"])
    if texts:
        return texts
    for key in ("text", "result"):
        if isinstance(content.get(key), str):
            return [content[key]]
    return []


def parse_conversations(conversations, period):
    if not isinstance(conversations, list):
        raise ValueError("unsupported export schema")
    rows, events, reasons = [], [], set()
    seen_conversations = set()
    for conversation in conversations:
        if not isinstance(conversation, dict):
            reasons.add("unsupported_schema")
            continue
        native_id = conversation.get("id") or conversation.get("conversation_id")
        if not isinstance(native_id, str) or not native_id:
            reasons.add("unsupported_schema")
            continue
        cid = digest(native_id)
        if cid in seen_conversations:
            reasons.add("partial_coverage")
            continue
        seen_conversations.add(cid)
        chain, incomplete = visible_path(conversation)
        if incomplete:
            reasons.add("partial_coverage")
            # Broken ancestry cannot establish a trustworthy visible route.
            continue
        turn = 0
        exchange = None
        for node_id, node in chain:
            if "message" not in node:
                reasons.add("unsupported_schema")
            message = node.get("message")
            if message is None:
                continue
            if not isinstance(message, dict):
                reasons.add("unsupported_schema")
                continue
            meta = obj(message.get("metadata"))
            content = obj(message.get("content"))
            kind = content.get("content_type")
            role = obj(message.get("author")).get("role")
            if not isinstance(role, str) or role not in ROLES:
                role = "unknown"
                reasons.add("unsupported_schema")
            if not isinstance(kind, str) or kind not in KNOWN_TYPES:
                kind = "unknown"
                reasons.add("unsupported_schema")
            hidden = meta.get("is_visually_hidden_from_conversation") is True
            recipient = message.get("recipient")
            tool = isinstance(recipient, str) and bool(recipient) and recipient != "all"
            execution = kind == "execution_output"
            code = kind == "code"
            visible = not hidden and role in {"user", "assistant"} and not tool
            explicit_exchange = meta.get("turn_exchange_id") or message.get("turn_exchange_id")
            if visible and role == "user":
                turn += 1
                exchange = None
            if isinstance(explicit_exchange, str) and explicit_exchange:
                exchange = digest(explicit_exchange)
            ts = timestamp(message.get("create_time"))
            if ts is None:
                reasons.add("partial_coverage")
            elif not period.contains(ts):
                continue
            model = meta.get("model_slug")
            if not isinstance(model, str) or not MODEL.fullmatch(model):
                model = None
            attachments = meta.get("attachments")
            attachments = attachments if isinstance(attachments, list) else []
            common = {
                "conversation_id": cid,
                "message_id": digest(node_id),
                "turn": turn or None,
                "turn_exchange_id": exchange,
                "ts": utc(ts) if ts else None,
                "role": role,
                "model_slug": model,
                "content_type": kind,
            }
            if tool or execution or code or role == "tool":
                events.append({
                    **common,
                    "hidden": hidden,
                    "has_code": code,
                    "has_execution": execution,
                    "recipient_tool": tool,
                    "recipient_id": digest(recipient) if tool else None,
                })
            if not visible or kind in PRIVATE_TYPES:
                continue
            texts = text_parts(content) if not kind.startswith("tether_") else []
            chars = sum(len(part) for part in texts)
            countable = kind != "unknown" and not kind.startswith("tether_")
            cjk = sum(len(CJK.findall(part)) for part in texts)
            sizes = [
                a["size"] for a in attachments
                if isinstance(a, dict) and type(a.get("size")) is int and a["size"] >= 0
            ]
            rows.append({
                **common,
                "n_chars": chars if countable else None,
                "est_tokens": math.ceil(cjk + (chars - cjk) / 4)
                if countable else None,
                "has_code": code,
                "has_execution": execution,
                "has_attachment": bool(attachments),
                "attachment_count": len(attachments),
                "attachment_known_bytes": sum(sizes),
                "attachment_sizes_known": len(sizes),
                "recipient_tool": tool,
            })
    return rows, events, reasons


def load_export(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = [
                info for info in archive.infolist()
                if not info.is_dir() and info.filename.rsplit("/", 1)[-1] == "conversations.json"
            ]
            if len(members) != 1:
                raise ValueError("expected exactly one conversations.json")
            with archive.open(members[0]) as source:
                return json.load(source)
    with path.open("rb") as source:
        return json.load(source)


def collect(input_path, paths, period, source_id, acquisition_id):
    for code in (source_id, acquisition_id):
        if not isinstance(code, str) or not SAFE_CODE.fullmatch(code):
            raise ValueError("invalid local identifier")
    paths.initialize()
    root = paths.directory("private/raw")
    dest = root / "chatgpt" / source_id / acquisition_id
    if dest.resolve() != dest:
        raise ValueError("symbolic link in acquisition path")
    # Reserve a new batch before writing; existing batches are immutable.
    dest.mkdir(parents=True, exist_ok=False, mode=0o700)
    collected_at = utc(datetime.now(UTC))
    artifacts, reasons = [], set()
    try:
        rows, events, reasons = parse_conversations(load_export(input_path), period)
    except FileNotFoundError:
        status = "failed"
        reasons = {"missing_input"}
    except PermissionError:
        status = "failed"
        reasons = {"permission_denied"}
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, NotImplementedError):
        status = "failed"
        reasons = {"unsupported_schema"}
    else:
        # The export alone cannot prove the requested historical coverage.
        reasons.add("partial_coverage")
        status = "partial"
        for name, records in (("turns.jsonl", rows), ("tool_events.jsonl", events)):
            payload = "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in records)
            data = payload.encode("utf-8")
            with (dest / name).open("xb") as target:
                target.write(data)
            artifacts.append({
                "file_name": name, "sha256": hashlib.sha256(data).hexdigest(),
                "size_bytes": len(data), "record_count": len(records),
            })
    manifest = {
        "schema_version": 2, "source": "chatgpt", "source_id": source_id,
        "acquisition_id": acquisition_id, "source_scope": [source_id],
        "source_version": None,
        "period_start": utc(period.start), "period_end": utc(period.end),
        "collected_at": collected_at, "status": status,
        "record_count": sum(a["record_count"] for a in artifacts),
        "missing_reasons": sorted(reasons),
        "units": {"n_chars": "characters", "est_tokens": "tokens",
                  "attachment_known_bytes": "bytes"},
        "artifacts": artifacts,
    }
    validate_manifest(manifest)
    with (dest / "manifest.json").open("x", encoding="utf-8") as target:
        json.dump(manifest, target, indent=2)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--data-root")
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--acquisition-id", required=True)
    args = parser.parse_args()
    try:
        period = Period(parse_utc(args.start), parse_utc(args.end))
        paths = DataPaths.resolve(args.repository_root, override=args.data_root)
        manifest = collect(args.input, paths, period, args.source_id, args.acquisition_id)
    except (ValueError, OSError):
        parser.exit(2, "invalid configuration or acquisition write failure\n")
    return 1 if manifest["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())

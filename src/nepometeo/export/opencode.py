"""Read-only OpenCode acquisition for the provisional session_v2 layout."""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths

SESSION = (
    "id", "project_id", "directory", "agent", "model", "cost", "tokens_input",
    "tokens_output", "tokens_reasoning", "tokens_cache_read", "tokens_cache_write",
    "time_busy", "time_idle", "summary_additions", "summary_deletions",
    "summary_files", "time_created", "time_updated",
)
FIELDS = {
    "session_v2": SESSION,
    "session_message": ("id", "session_id", "type", "seq", "time_created", "data"),
    "session_part": ("id", "session_id", "message_id", "type", "call_id", "time_created", "data"),
    "event": ("id", "type", "created"),
}
REQUIRED = {
    "session_v2": {"id", "time_created", "time_updated"},
    "session_message": {"id", "session_id", "time_created"},
    "session_part": {"id", "session_id", "message_id", "time_created"},
    "event": {"type", "created"},
}
FILES = {
    "session_v2": "sessions.jsonl", "session_message": "messages.jsonl",
    "session_part": "parts.jsonl", "event": "events.jsonl",
}
TOOLS = {
    "bash", "read", "write", "edit", "glob", "grep", "task", "webfetch",
    "apply_patch", "todowrite", "todoread", "question", "skill",
}
KINDS = {
    "user", "assistant", "tool", "text", "reasoning", "step-start", "step-finish",
    "file", "subtask", "agent", "snapshot", "patch", "retry", "compaction",
}
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
SITE_ID = re.compile(r"site-[a-z0-9][a-z0-9_-]{0,58}")


class UnsupportedSchema(ValueError):
    pass


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def epoch_units(value, unit):
    delta = value - EPOCH
    micros = (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
    # Integer database timestamps satisfying t >= boundary.
    divisor = 1000 if unit == "milliseconds" else 1_000_000
    return -(-micros // divisor)


def timestamp(value, unit):
    if type(value) is not int:
        raise ValueError("non-integer source timestamp")
    return utc(EPOCH + timedelta(**{unit: value}))


def inspect_schema(db):
    """Return only known fields; never read credential or unknown tables."""
    found = {}
    for table, fields in FIELDS.items():
        kind = db.execute(
            "SELECT type FROM sqlite_schema WHERE name = ?", (table,)
        ).fetchone()
        if kind is None or kind[0] != "table":
            found[table] = ()
            continue
        columns = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
        found[table] = tuple(field for field in fields if field in columns)
    return found


def authorize(action, table, field, database, trigger):
    if action == sqlite3.SQLITE_READ:
        if database == "main" and not trigger and table in FIELDS:
            if field in FIELDS[table] or field == "":
                return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def connect(path):
    # as_uri escapes spaces, # and ?; no immutable=1 (WAL must be visible).
    db = sqlite3.connect(Path(path).expanduser().resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    return db


def select(db, schema, table, condition, params):
    fields = schema[table]
    assert table in FIELDS and set(fields) <= set(FIELDS[table])
    columns = ", ".join(f'"{field}"' for field in fields)
    return db.execute(f'SELECT {columns} FROM "{table}" WHERE {condition}', params)


def metadata(data):
    """Never export raw JSON, prompts, tool arguments, results or headers."""
    if data is None:
        return {}, False
    try:
        obj = json.loads(data)
    except (TypeError, ValueError):
        return {}, True
    if not isinstance(obj, dict):
        return {}, True
    result = {}
    kind = obj.get("type", obj.get("role"))
    if isinstance(kind, str):
        result["data_type"] = kind if kind in KINDS else "other"
    tool = obj.get("tool")
    if isinstance(tool, str):
        result["tool"] = tool if tool in TOOLS else "other"
    state = obj.get("state")
    if isinstance(state, dict):
        status = state.get("status")
        if isinstance(status, str):
            result["tool_status"] = (
                status if status in {"pending", "running", "completed", "error"} else "other"
            )
    return result, False


def normalize(row, table, unit, site):
    out = {field: row[field] if field in row.keys() else None
           for field in FIELDS[table] if field != "data"}
    out["source_id"] = site
    for field in ("time_created", "time_updated", "created"):
        if field in out:
            out[field] = timestamp(out[field], unit)
    if "cost" in out and out["cost"] is not None:
        try:
            cost = Decimal(str(out["cost"]))
            if not cost.is_finite():
                raise ValueError("invalid cost")
            out["cost"] = str(cost)
        except InvalidOperation:
            raise ValueError("invalid cost") from None
    if table in {"session_message", "session_part"}:
        kind = out["type"]
        if kind is not None:
            out["type"] = kind if isinstance(kind, str) and kind in KINDS else "other"
        extra, invalid = metadata(row["data"] if "data" in row.keys() else None)
        out.update(extra)
        return out, invalid
    return out, False


def extract(db, schema, period, unit):
    for table in ("session_v2", "session_message", "session_part"):
        if not REQUIRED[table] <= set(schema[table]):
            raise UnsupportedSchema("unsupported_schema")
    lo, hi = (epoch_units(t, unit) for t in (period.start, period.end))
    db.set_authorizer(authorize)
    window = '"time_created" >= ? AND "time_created" < ?'
    # Include sessions overlapping the window, even if created earlier. Also
    # include a session with an in-window child despite stale update metadata.
    sessions = (
        '("time_created" < ? AND "time_updated" >= ?) OR '
        'EXISTS (SELECT 1 FROM session_message m WHERE m.session_id = session_v2.id '
        'AND m.time_created >= ? AND m.time_created < ?) OR '
        'EXISTS (SELECT 1 FROM session_part p WHERE p.session_id = session_v2.id '
        'AND p.time_created >= ? AND p.time_created < ?)'
    )
    yield "session_v2", select(db, schema, "session_v2", sessions, (hi, lo, lo, hi, lo, hi))
    for table in ("session_message", "session_part"):
        yield table, select(db, schema, table, window, (lo, hi))
    if REQUIRED["event"] <= set(schema["event"]):
        yield "event", select(db, schema, "event", '"created" >= ? AND "created" < ?', (lo, hi))


def artifact(path, count):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return {
        "file_name": path.name, "sha256": digest.hexdigest(),
        "size_bytes": path.stat().st_size, "record_count": count,
    }


def acquire(paths, db_path, site, period, unit, *, duration_unit=None, cost_unit=None):
    if not isinstance(site, str) or not SITE_ID.fullmatch(site):
        raise ValueError("invalid site")
    if unit not in {"seconds", "milliseconds"}:
        raise ValueError("explicit timestamp unit required")
    if duration_unit not in {None, "seconds", "milliseconds"} or cost_unit not in {
        None, "JPY", "USD",
    }:
        raise ValueError("invalid measurement unit")
    raw = paths.directory("private/raw")
    batch = uuid4().hex
    parent = raw / "opencode" / site
    if parent.resolve() != parent:
        raise ValueError("symbolic link in destination")
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    dest = parent / batch
    dest.mkdir(mode=0o700)
    reasons = set()
    artifacts = []
    units = {"records": "count", "tokens": "tokens"}
    if duration_unit:
        units.update(time_busy=duration_unit, time_idle=duration_unit)
    if cost_unit:
        units["cost"] = cost_unit
    if not duration_unit or not cost_unit:
        reasons.add("partial_coverage")
    try:
        with closing(connect(db_path)) as db:
            schema = inspect_schema(db)
            if any(set(schema[t]) != set(FIELDS[t]) for t in FIELDS):
                reasons.add("partial_coverage")
            for table, rows in extract(db, schema, period, unit):
                path = dest / FILES[table]
                count = 0
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    for row in rows:
                        record, invalid = normalize(row, table, unit, site)
                        if invalid:
                            reasons.add("invalid_response")
                        stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
                        count += 1
                artifacts.append(artifact(path, count))
    except (UnsupportedSchema, sqlite3.Error, OSError, ValueError, OverflowError) as exc:
        for name in FILES.values():
            (dest / name).unlink(missing_ok=True)
        artifacts = []
        if isinstance(exc, UnsupportedSchema):
            reasons = {"unsupported_schema"}
        elif isinstance(exc, sqlite3.OperationalError):
            reasons = {"not_available"}
        elif isinstance(exc, OSError):
            reasons = {"not_available"}
        else:
            reasons = {"invalid_response"}
    manifest = {
        "schema_version": 2, "source": "opencode", "source_id": site,
        "period_start": utc(period.start), "period_end": utc(period.end),
        "collected_at": utc(datetime.now(UTC)), "acquisition_id": batch,
        "source_scope": [site], "source_version": None,
        "status": ("partial" if reasons else "complete") if artifacts else "failed",
        "record_count": sum(item["record_count"] for item in artifacts),
        "missing_reasons": sorted(reasons), "units": units, "artifacts": artifacts,
    }
    validate_manifest(manifest)
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="~/.local/share/opencode/opencode.db")
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--site", help="stable pseudonymous ID, e.g. site-001")
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--timestamp-unit", choices=("seconds", "milliseconds"))
    parser.add_argument("--duration-unit", choices=("seconds", "milliseconds"))
    parser.add_argument("--cost-unit", choices=("JPY", "USD"))
    parser.add_argument("--repository-root", type=Path, default=Path.cwd())
    parser.add_argument("--data-root")
    parser.add_argument("--authorized", action="store_true")
    args = parser.parse_args(argv)
    if not args.authorized:
        parser.error("operator authorization required")
    try:
        if args.diagnose:
            with closing(connect(args.db)) as db:
                schema = inspect_schema(db)
                supported = all(REQUIRED[t] <= set(schema[t]) for t in (
                    "session_v2", "session_message", "session_part",
                ))
                print(json.dumps({"supported": supported, "known_fields": schema}, indent=2))
                return 0 if supported else 2
        if not all((args.site, args.start, args.end, args.timestamp_unit)):
            parser.error("site, start, end and timestamp-unit are required for acquisition")
        period = Period(parse_utc(args.start), parse_utc(args.end))
        paths = DataPaths.resolve(args.repository_root, override=args.data_root)
        manifest = acquire(
            paths, args.db, args.site, period, args.timestamp_unit,
            duration_unit=args.duration_unit, cost_unit=args.cost_unit,
        )
        print(manifest["status"])
        return {"complete": 0, "partial": 1, "failed": 2}[manifest["status"]]
    except (ValueError, OSError, sqlite3.Error):
        print("acquisition failed; check local configuration", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

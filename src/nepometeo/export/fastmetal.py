"""FastMetal point-in-time spend collection (not period cost)."""

import argparse
import hashlib
import json
import os
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from nepometeo.contract import Period, parse_utc, validate_manifest
from nepometeo.data_paths import DataPaths

URL = "https://api.fastmetal.ai/key/info"
MAX_RESPONSE_BYTES = 1024 * 1024


class CollectionError(Exception):
    """Only fixed reason codes may be exposed."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_key_info(key: str) -> object:
    """Never forward credentials on redirects or expose remote error bodies."""
    try:
        request = Request(URL, headers={"Authorization": "Bearer " + key})
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise CollectionError("invalid_response")
        return json.loads(raw, parse_float=Decimal, parse_int=Decimal)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise CollectionError("permission_denied") from None
        if exc.code == 429:
            raise CollectionError("rate_limited") from None
        raise CollectionError("not_available") from None
    except TimeoutError:
        raise CollectionError("timeout") from None
    except URLError as exc:
        reason = "timeout" if isinstance(exc.reason, TimeoutError) else "not_available"
        raise CollectionError(reason) from None
    except (ValueError, OSError, UnicodeError):
        raise CollectionError("invalid_response") from None


def amount(value: object) -> str:
    """Numeric JSON values only; no arbitrary remote strings."""
    if type(value) not in (int, Decimal):
        raise ValueError("invalid amount")
    number = Decimal(value)
    if (
        not number.is_finite() or number < 0
        or abs(number.adjusted()) > 100 or abs(number.as_tuple().exponent) > 1000
    ):
        raise ValueError("invalid amount")
    return format(number, "f")


def snapshot(payload: object, currency: str, observed_at: str) -> dict:
    """Construct an allowlisted snapshot; never retain key or arbitrary metadata."""
    parse_utc(observed_at)
    if currency not in ("JPY", "USD"):
        raise ValueError("unsupported currency")
    if not isinstance(payload, dict) or not isinstance(payload.get("info"), dict):
        raise ValueError("invalid response")
    info = payload["info"]
    budget = info.get("max_budget")
    return {
        "observed_at": observed_at,
        "currency": currency,
        "amount_unit": currency,
        "spend": amount(info.get("spend")),
        "max_budget": None if budget is None else amount(budget),
    }


def utc_string(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _code(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("invalid local identifier")
    return value


def _json_bytes(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def _write_batch(
    paths: DataPaths, manifest: dict, files: dict[str, bytes],
) -> Path:
    validate_manifest(manifest)
    root = paths.directory("private/raw")
    parent = root / "fastmetal" / manifest["source_id"]
    batch = parent / manifest["acquisition_id"]
    if batch.resolve() != batch:
        raise ValueError("symbolic links not allowed")
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    batch.mkdir(mode=0o700)
    # A failed local write leaves no valid manifest; never overwrite an existing batch.
    for name, data in files.items():
        with (batch / name).open("xb") as stream:
            stream.write(data)
    with (batch / "manifest.json").open("xb") as stream:
        stream.write(_json_bytes(manifest))
    return batch


def _artifact(name: str, content: bytes, count: int) -> dict:
    return {
        "file_name": name,
        "sha256": hashlib.sha256(content).hexdigest(),
        "size_bytes": len(content),
        "record_count": count,
    }


def collect(
    paths: DataPaths,
    *,
    source_id: str,
    period: Period,
    currency: str,
    allow_live: bool = False,
    fetch=None,
) -> Path:
    """Collect one point observation; requested interval remains uncovered."""
    _code(source_id)
    if currency not in ("JPY", "USD"):
        raise ValueError("unsupported currency")
    if fetch is None and not allow_live:
        raise ValueError("explicit live collection approval required")
    # Validate the destination before any network access.
    paths.initialize()
    parent = paths.directory("private/raw") / "fastmetal" / source_id
    if parent.resolve() != parent:
        raise ValueError("symbolic links not allowed")
    key = os.environ.get("FASTMETAL_API_KEY") if fetch is None else None
    if key and key in source_id:
        raise ValueError("invalid local identifier")
    files = {}
    reasons = []
    try:
        if fetch is None:
            if not key:
                raise CollectionError("missing_input")
            payload = fetch_key_info(key)
        else:
            payload = fetch()
        observed = utc_string(datetime.now(UTC))
        record = snapshot(payload, currency, observed)
        files["snapshot.json"] = _json_bytes(record)
        # One point never establishes coverage of a requested interval.
        reasons.append("missing_boundary")
        if record["max_budget"] is None:
            reasons.append("not_available")
    except CollectionError as exc:
        reason = str(exc)
        reasons = [reason if reason in {
            "permission_denied", "rate_limited", "not_available",
            "timeout", "invalid_response", "missing_input",
        } else "invalid_response"]
    except (ValueError, InvalidOperation, TypeError):
        reasons = ["invalid_response"]
    collected = utc_string(datetime.now(UTC))
    manifest = {
        "schema_version": 2,
        "source": "fastmetal",
        "source_id": source_id,
        "period_start": utc_string(period.start),
        "period_end": utc_string(period.end),
        "collected_at": collected,
        "status": "partial" if files else "failed",
        "record_count": len(files),
        "missing_reasons": reasons,
        "units": {"spend": currency, "max_budget": currency},
        "acquisition_id": uuid4().hex,
        "source_scope": [source_id],
        "source_version": None,
        "artifacts": [_artifact(name, data, 1) for name, data in files.items()],
    }
    return _write_batch(paths, manifest, files)


def import_pricing(
    paths: DataPaths, *, source_id: str, period: Period, pricing: dict,
) -> Path:
    """Save a manually verified price table, separate from spend observations."""
    _code(source_id)
    if set(pricing) != {"effective_at", "currency", "tokens_per_unit", "models"}:
        raise ValueError("invalid pricing fields")
    parse_utc(pricing["effective_at"])
    currency = pricing["currency"]
    if currency not in ("JPY", "USD"):
        raise ValueError("unsupported currency")
    unit = pricing["tokens_per_unit"]
    if type(unit) is not int or unit <= 0:
        raise ValueError("invalid price denominator")
    models = pricing["models"]
    if not isinstance(models, list) or not models:
        raise ValueError("missing model prices")
    records = []
    seen = set()
    for row in models:
        if not isinstance(row, dict) or set(row) != {
            "model", "input", "output", "cache_read", "cache_write",
        }:
            raise ValueError("invalid model price fields")
        model = row["model"]
        if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9_./:-]{1,128}", model):
            raise ValueError("invalid model identifier")
        if model in seen:
            raise ValueError("duplicate model")
        seen.add(model)
        record = {"model": model}
        for field in ("input", "output", "cache_read", "cache_write"):
            value = row[field]
            if value is None:
                record[field] = None
            else:
                record[field] = amount(value)
        records.append(record)
    content = _json_bytes({
        "effective_at": pricing["effective_at"],
        "currency": currency,
        "tokens_per_unit": unit,
        "models": records,
    })
    manifest = {
        "schema_version": 2,
        "source": "fastmetal",
        "source_id": source_id,
        "period_start": utc_string(period.start),
        "period_end": utc_string(period.end),
        "collected_at": utc_string(datetime.now(UTC)),
        "status": "partial",
        "record_count": len(records),
        "missing_reasons": ["partial_coverage"],
        "units": {"price": currency, "tokens_per_unit": "tokens"},
        "acquisition_id": uuid4().hex,
        "source_scope": [source_id],
        "source_version": None,
        "artifacts": [_artifact("pricing.json", content, len(records))],
    }
    paths.initialize()
    return _write_batch(paths, manifest, {"pricing.json": content})


def main() -> int:
    parser = argparse.ArgumentParser(description="FastMetal point-in-time snapshot")
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--source-id", required=True, help="local alias, never the API key")
    parser.add_argument("--period-start", required=True)
    parser.add_argument("--period-end", required=True)
    parser.add_argument("--currency", choices=("JPY", "USD"), required=True)
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--pricing-file", type=Path)
    args = parser.parse_args()
    try:
        paths = DataPaths.resolve(args.repository_root, override=args.data_root)
        period = Period(parse_utc(args.period_start), parse_utc(args.period_end))
        if args.pricing_file:
            pricing = json.loads(args.pricing_file.read_text(), parse_float=Decimal)
            if not isinstance(pricing, dict) or pricing.get("currency") != args.currency:
                raise ValueError("invalid pricing currency")
            batch = import_pricing(paths, source_id=args.source_id, period=period, pricing=pricing)
        else:
            batch = collect(
                paths, source_id=args.source_id, period=period,
                currency=args.currency, allow_live=args.allow_live,
            )
        status = json.loads((batch / "manifest.json").read_text())["status"]
    except (ValueError, OSError, InvalidOperation, TypeError):
        print("FastMetal collection failed: configuration or storage error")
        return 1
    print("FastMetal collection: " + status)
    return int(status == "failed")


if __name__ == "__main__":
    raise SystemExit(main())

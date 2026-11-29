"""Shared period and acquisition-manifest contract."""
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
SOURCES = {"fastmetal", "opencode", "github", "actions", "chatgpt"}
STATUSES = {"complete", "partial", "failed"}
CURRENT_SCHEMA_VERSION = 2
V1_KEYS = {
    "schema_version", "source", "source_id", "period_start", "period_end",
    "collected_at", "status", "record_count", "missing_reasons", "units",
}
V2_KEYS = V1_KEYS | {"acquisition_id", "source_scope", "source_version", "artifacts"}
REASON_CODES = {
    "page_failed", "unsupported_schema", "permission_denied", "not_available",
    "timeout", "invalid_response", "missing_input", "partial_coverage",
    "unknown", "scope_mismatch", "missing_boundary", "rate_limited", "interrupted",
}
UNIT_CODES = {"count", "seconds", "milliseconds", "tokens", "characters", "bytes", "JPY", "USD"}
UTC_PATTERN = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z"
)
ARTIFACT_NAME = re.compile(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*")
DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}")


def parse_utc(value: str) -> datetime:
    """Accept canonical UTC timestamps only."""
    if not isinstance(value, str) or not UTC_PATTERN.fullmatch(value):
        raise ValueError("UTC timestamp ending in Z required")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise ValueError("invalid timestamp") from None
    return parsed


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.start.utcoffset() is None or self.end.utcoffset() is None:
            raise ValueError("timezone-aware bounds required")
        if self.start >= self.end:
            raise ValueError("nonempty period required")

    def contains(self, instant: datetime) -> bool:
        if instant.utcoffset() is None:
            raise ValueError("timezone-aware instant required")
        return self.start <= instant < self.end

    @classmethod
    def iso_week(cls, year: int, week: int) -> "Period":
        monday = date.fromisocalendar(year, week, 1)
        start = datetime.combine(monday, time.min, JST)
        end = start + timedelta(days=7)
        return cls(start.astimezone(UTC), end.astimezone(UTC))


def _safe_code(value: object) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= 64
        and value.isascii()
        and all(c.isalnum() or c in "_-" for c in value)
    )


def validate_manifest(data: dict) -> Period:
    """Validate required fields without exposing raw values in errors."""
    if not isinstance(data, dict):
        raise ValueError("manifest object required")
    version = data.get("schema_version")
    if type(version) is not int or version not in {1, CURRENT_SCHEMA_VERSION}:
        raise ValueError("unsupported schema_version")
    if set(data) != (V1_KEYS if version == 1 else V2_KEYS):
        raise ValueError("invalid manifest fields")
    if not isinstance(data.get("source"), str) or data["source"] not in SOURCES:
        raise ValueError("invalid source")
    if not _safe_code(data.get("source_id")):
        raise ValueError("invalid source_id")
    period = Period(parse_utc(data.get("period_start")), parse_utc(data.get("period_end")))
    parse_utc(data.get("collected_at"))
    status = data.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("invalid status")
    count = data.get("record_count")
    if type(count) is not int or count < 0:
        raise ValueError("invalid record_count")
    reasons = data.get("missing_reasons")
    if not isinstance(reasons, list) or not all(_safe_code(x) for x in reasons):
        raise ValueError("invalid missing_reasons")
    if (status == "complete") != (not reasons):
        raise ValueError("status and missing_reasons disagree")
    if status == "failed" and count != 0:
        raise ValueError("failed collection must have zero records")
    units = data.get("units")
    if not isinstance(units, dict) or not all(
        _safe_code(k) and _safe_code(v) for k, v in units.items()
    ):
        raise ValueError("invalid units")
    if version == CURRENT_SCHEMA_VERSION:
        _validate_v2(data)
    return period


def _validate_v2(data: dict) -> None:
    if not _safe_code(data["acquisition_id"]):
        raise ValueError("invalid acquisition_id")
    scope = data["source_scope"]
    if (
        not isinstance(scope, list) or not scope
        or not all(_safe_code(item) for item in scope)
        or len(set(scope)) != len(scope)
    ):
        raise ValueError("invalid source_scope")
    source_version = data["source_version"]
    if source_version is not None and (
        not isinstance(source_version, str)
        or len(source_version) > 64
        or not ARTIFACT_NAME.fullmatch(source_version)
    ):
        raise ValueError("invalid source_version")
    if not all(reason in REASON_CODES for reason in data["missing_reasons"]):
        raise ValueError("unrecognized reason code")
    if not all(unit in UNIT_CODES for unit in data["units"].values()):
        raise ValueError("unrecognized unit")
    artifacts = data["artifacts"]
    if not isinstance(artifacts, list):
        raise ValueError("invalid artifacts")
    names = set()
    count = 0
    for artifact in artifacts:
        if not isinstance(artifact, dict) or set(artifact) != {
            "file_name", "sha256", "size_bytes", "record_count",
        }:
            raise ValueError("invalid artifact fields")
        name = artifact["file_name"]
        if (
            not isinstance(name, str) or len(name) > 128
            or not ARTIFACT_NAME.fullmatch(name)
            or name == "manifest.json" or name in names
        ):
            raise ValueError("invalid artifact name")
        names.add(name)
        digest = artifact["sha256"]
        if not isinstance(digest, str) or not DIGEST_PATTERN.fullmatch(digest):
            raise ValueError("invalid artifact digest")
        for field in ("size_bytes", "record_count"):
            if type(artifact[field]) is not int or artifact[field] < 0:
                raise ValueError("invalid artifact quantity")
        count += artifact["record_count"]
    if count != data["record_count"]:
        raise ValueError("artifact record counts disagree")
    if data["status"] == "failed" and artifacts:
        raise ValueError("failed collection must not contain artifacts")
    if data["status"] == "complete" and not artifacts:
        raise ValueError("complete collection requires an artifact")

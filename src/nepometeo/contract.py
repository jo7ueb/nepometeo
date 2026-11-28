"""Shared period and acquisition-manifest contract."""
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
SOURCES = {"fastmetal", "opencode", "github", "actions", "chatgpt"}
STATUSES = {"complete", "partial", "failed"}


def parse_utc(value: str) -> datetime:
    """Accept canonical UTC timestamps only."""
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("UTC timestamp ending in Z required")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise ValueError("invalid timestamp") from None
    if "T" not in value:
        raise ValueError("date and time required")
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
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported schema_version")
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
    return period

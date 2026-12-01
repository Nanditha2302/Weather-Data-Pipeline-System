"""Data-quality rules. Pure functions - no I/O, easy to unit test."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from .utils import parse_ts

# (min, max) physically plausible bounds
LIMITS = {
    "temperature_c": (-90.0, 60.0),
    "humidity": (0, 100),
    "pressure_hpa": (850.0, 1090.0),
    "wind_speed_mps": (0.0, 120.0),
    "rainfall_mm": (0.0, 500.0),
    "latitude": (-90.0, 90.0),
    "longitude": (-180.0, 180.0),
}
REQUIRED = ("city_name", "observed_at", "temperature_c", "humidity", "pressure_hpa", "condition")
MAX_JUMP_C = 15.0           # warn if temp moves more than this ...
MAX_JUMP_WINDOW_H = 3       # ... within this many hours


def validate_record(rec: Dict, now: Optional[datetime] = None) -> List[Dict[str, str]]:
    """Return a list of {'type','detail'} problems. Empty list == record is valid."""
    now = now or datetime.now(timezone.utc)
    issues: List[Dict[str, str]] = []

    for field in REQUIRED:
        if rec.get(field) in (None, ""):
            issues.append({"type": "missing_field", "detail": f"{field} is missing"})

    for field, (lo, hi) in LIMITS.items():
        value = rec.get(field)
        if value is None:
            continue
        if not isinstance(value, (int, float)) or value != value:  # NaN check
            issues.append({"type": "bad_type", "detail": f"{field}={value!r} is not numeric"})
        elif not lo <= value <= hi:
            issues.append({"type": "out_of_range", "detail": f"{field}={value} outside [{lo}, {hi}]"})

    ts = rec.get("observed_at")
    if ts:
        try:
            if parse_ts(ts) > now + timedelta(minutes=10):
                issues.append({"type": "future_timestamp", "detail": f"observed_at={ts} is in the future"})
        except ValueError:
            issues.append({"type": "bad_timestamp", "detail": f"observed_at={ts!r} unparseable"})
    return issues


def check_temperature_spike(prev_ts: Optional[str], prev_temp: Optional[float],
                            new_ts: str, new_temp: float) -> Optional[str]:
    """Soft check: return a warning string if temperature jumped implausibly fast."""
    if prev_ts is None or prev_temp is None:
        return None
    hours = (parse_ts(new_ts) - parse_ts(prev_ts)).total_seconds() / 3600
    if 0 < hours <= MAX_JUMP_WINDOW_H and abs(new_temp - prev_temp) > MAX_JUMP_C:
        return f"temperature moved {new_temp - prev_temp:+.1f}C in {hours:.1f}h"
    return None

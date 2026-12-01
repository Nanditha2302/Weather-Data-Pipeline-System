"""Threshold-based alert rules."""
from __future__ import annotations

from typing import Dict, List, Tuple

Alert = Tuple[str, str, float, float]   # (type, message, value, threshold)


def evaluate_alerts(rec: Dict, thresholds: Dict[str, float]) -> List[Alert]:
    city = rec["city_name"]
    out: List[Alert] = []
    t, h = rec["temperature_c"], rec["humidity"]
    w, r = rec.get("wind_speed_mps") or 0.0, rec.get("rainfall_mm") or 0.0

    if t > thresholds["temp_high_c"]:
        out.append(("HIGH_TEMPERATURE",
                    f"High temperature alert: {city} ({t}°C > {thresholds['temp_high_c']}°C threshold)",
                    t, thresholds["temp_high_c"]))
    if t < thresholds["temp_low_c"]:
        out.append(("LOW_TEMPERATURE",
                    f"Low temperature alert: {city} ({t}°C < {thresholds['temp_low_c']}°C threshold)",
                    t, thresholds["temp_low_c"]))
    if h > thresholds["humidity_high_pct"]:
        out.append(("HIGH_HUMIDITY",
                    f"High humidity alert: {city} ({h}% > {thresholds['humidity_high_pct']}% threshold)",
                    h, thresholds["humidity_high_pct"]))
    if w > thresholds["wind_high_mps"]:
        out.append(("HIGH_WIND",
                    f"High wind alert: {city} ({w} m/s > {thresholds['wind_high_mps']} m/s threshold)",
                    w, thresholds["wind_high_mps"]))
    if r > thresholds["rain_high_mm"]:
        out.append(("HEAVY_RAIN",
                    f"Heavy rain alert: {city} ({r} mm/h > {thresholds['rain_high_mm']} mm/h threshold)",
                    r, thresholds["rain_high_mm"]))
    return out

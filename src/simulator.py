"""Offline weather simulator.

Produces payloads in the *same shape* as OpenWeatherMap's /weather endpoint so
the whole ETL (extract -> transform -> validate -> load) can be exercised with
no API key or network. Values are deterministic per (city, timestamp).
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterator, Tuple

from .api_client import APIError

# key: (display name, lat, lon, base temp C, seasonal amplitude, base humidity %, monsoon boost %)
PROFILES = {
    "mumbai":        ("Mumbai",        19.0760, 72.8777, 27.5, 3.0, 68, 20),
    "delhi":         ("Delhi",         28.6139, 77.2090, 25.0, 10.5, 52, 18),
    "bengaluru":     ("Bengaluru",     12.9716, 77.5946, 23.5, 3.0, 62, 15),
    "bangalore":     ("Bengaluru",     12.9716, 77.5946, 23.5, 3.0, 62, 15),
    "chennai":       ("Chennai",       13.0827, 80.2707, 29.0, 4.0, 70, 8),
    "kolkata":       ("Kolkata",       22.5726, 88.3639, 26.5, 6.0, 72, 15),
    "hyderabad":     ("Hyderabad",     17.3850, 78.4867, 26.0, 5.5, 55, 18),
    "pune":          ("Pune",          18.5204, 73.8567, 25.0, 4.5, 55, 22),
    "ahmedabad":     ("Ahmedabad",     23.0225, 72.5714, 27.5, 7.0, 50, 20),
    "jaipur":        ("Jaipur",        26.9124, 75.7873, 25.5, 9.0, 48, 20),
    "lucknow":       ("Lucknow",       26.8467, 80.9462, 25.5, 9.5, 58, 18),
    "guntur":        ("Guntur",        16.3067, 80.4365, 28.5, 5.0, 62, 12),
    "visakhapatnam": ("Visakhapatnam", 17.6868, 83.2185, 27.5, 4.0, 72, 8),
    "kochi":         ("Kochi",         9.9312,  76.2673, 27.5, 1.8, 78, 12),
    "nagpur":        ("Nagpur",        21.1458, 79.0882, 27.0, 8.5, 50, 22),
    "bhopal":        ("Bhopal",        23.2599, 77.4126, 25.5, 8.0, 52, 22),
}
IST_OFFSET_S = 19800


def _profile(city_query: str):
    key = city_query.split(",")[0].strip().lower()
    if key not in PROFILES:
        raise APIError(f"City not found: {city_query}")
    return PROFILES[key]


def payload_at(city_query: str, when: datetime) -> Dict[str, Any]:
    name, lat, lon, base, amp, hum_base, monsoon = _profile(city_query)
    when = when.astimezone(timezone.utc)
    rng = random.Random(f"{name}|{int(when.timestamp())}")

    local = when + timedelta(seconds=IST_OFFSET_S)
    doy = local.timetuple().tm_yday
    hour = local.hour + local.minute / 60
    seasonal = amp * math.sin(2 * math.pi * (doy - 44) / 365)          # peaks mid-May
    diurnal = 5.0 * math.sin(2 * math.pi * (hour - 9) / 24)            # peaks ~15:00
    in_monsoon = 6 <= local.month <= 9
    cooling = -2.5 if in_monsoon else 0.0
    temp = round(base + seasonal + diurnal + cooling + rng.gauss(0, 0.7), 2)

    humidity = hum_base + (monsoon if in_monsoon else 0) - 1.6 * diurnal + rng.gauss(0, 4)
    humidity = int(max(15, min(100, round(humidity))))

    rain = 0.0
    if humidity >= 80 and rng.random() < 0.35:
        rain = round(rng.expovariate(1 / 2.5), 2)

    if rain > 5:
        desc = "moderate rain"
    elif rain > 0:
        desc = "light rain"
    elif humidity > 85:
        desc = "overcast clouds"
    elif humidity > 65:
        desc = "scattered clouds"
    elif humidity < 40 and temp > 30:
        desc = "haze"
    else:
        desc = "clear sky"

    payload: Dict[str, Any] = {
        "coord": {"lat": lat, "lon": lon},
        "weather": [{"id": 800, "main": "Simulated", "description": desc}],
        "main": {"temp": temp, "humidity": humidity,
                 "pressure": round(1008 + 4 * math.sin(doy / 58) + rng.gauss(0, 1.2), 1)},
        "wind": {"speed": round(max(0.2, rng.gauss(3.0 + (2 if in_monsoon else 0), 1.4)), 2)},
        "dt": int(when.timestamp()),
        "sys": {"country": "IN"},
        "timezone": IST_OFFSET_S,
        "name": name,
    }
    if rain:
        payload["rain"] = {"1h": rain}
    return payload


class SimulatedWeatherClient:
    """Drop-in replacement for OpenWeatherMapClient."""

    def fetch_current(self, city: str) -> Dict[str, Any]:
        return payload_at(city, datetime.now(timezone.utc))


def history(cities, days: int, step_hours: int = 1, end: datetime | None = None
            ) -> Iterator[Tuple[str, Dict[str, Any], None]]:
    """Yield (city_query, payload, None) for every city/time over the last `days`."""
    end = (end or datetime.now(timezone.utc)).replace(minute=0, second=0, microsecond=0)
    t = end - timedelta(days=days)
    while t <= end:
        for city in cities:
            yield city, payload_at(city, t), None
        t += timedelta(hours=step_hours)

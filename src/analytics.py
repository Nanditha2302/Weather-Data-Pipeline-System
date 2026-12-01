"""Historical analysis queries (the five project analysis questions)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Optional

from .database import Database
from .utils import fmt_ts, utcnow

SEASON_SQL = """CASE
    WHEN CAST(strftime('%m', w.observed_at) AS INTEGER) IN (12,1,2)   THEN 'Winter'
    WHEN CAST(strftime('%m', w.observed_at) AS INTEGER) IN (3,4,5)    THEN 'Summer'
    WHEN CAST(strftime('%m', w.observed_at) AS INTEGER) IN (6,7,8,9)  THEN 'Monsoon'
    ELSE 'Post-monsoon' END"""


def avg_temperature_by_city(db: Database) -> List[Dict]:
    """Q1: Which city has the highest average temperature?"""
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.city_name, ROUND(AVG(w.temperature_c),2) AS avg_temp_c,
                      ROUND(MAX(w.temperature_c),1) AS max_temp_c, COUNT(*) AS n
               FROM weather_data w JOIN cities c ON c.city_id = w.city_id
               GROUP BY c.city_id ORDER BY avg_temp_c DESC""").fetchall()
    return [dict(r) for r in rows]


def temperature_trend(db: Database, days: int = 30, now: Optional[datetime] = None) -> Dict[str, Dict]:
    """Q2: Daily mean temperatures over the last `days` complete UTC days, plus a least-squares slope per city."""
    now = now or utcnow()
    start = fmt_ts((now - timedelta(days=days)).replace(hour=0, minute=0, second=0))
    end = fmt_ts(now.replace(hour=0, minute=0, second=0))      # exclude today's partial day
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.city_name, date(w.observed_at) AS day,
                      ROUND(AVG(w.temperature_c),2) AS avg_c,
                      ROUND(MIN(w.temperature_c),1) AS min_c, ROUND(MAX(w.temperature_c),1) AS max_c
               FROM weather_data w JOIN cities c ON c.city_id = w.city_id
               WHERE w.observed_at >= ? AND w.observed_at < ?
               GROUP BY c.city_id, day ORDER BY c.city_name, day""", (start, end)).fetchall()
    out: Dict[str, Dict] = {}
    for r in rows:
        out.setdefault(r["city_name"], {"daily": []})["daily"].append(dict(r))
    for city, d in out.items():
        ys = [x["avg_c"] for x in d["daily"]]
        d["slope_c_per_day"] = round(_slope(ys), 4)
        d["change_c"] = round(ys[-1] - ys[0], 2) if len(ys) > 1 else 0.0
    return out


def humidity_rainfall_correlation(db: Database) -> List[Dict]:
    """Q3: Pearson correlation between humidity and hourly rainfall, per city (+ overall)."""
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.city_name, w.humidity, w.rainfall_mm
               FROM weather_data w JOIN cities c ON c.city_id = w.city_id""").fetchall()
    groups: Dict[str, List] = {}
    for r in rows:
        groups.setdefault(r["city_name"], []).append((r["humidity"], r["rainfall_mm"]))
    result = [{"city": k, "pearson_r": _pearson(*zip(*v)), "n": len(v)} for k, v in groups.items()]
    overall = [p for v in groups.values() for p in v]
    result.sort(key=lambda x: (x["pearson_r"] is None, -(x["pearson_r"] or 0)))
    if overall:
        result.append({"city": "ALL CITIES", "pearson_r": _pearson(*zip(*overall)), "n": len(overall)})
    return result


def seasonal_extremes(db: Database) -> List[Dict]:
    """Q4: Which seasons have the most extreme weather?"""
    with db.connect() as conn:
        rows = conn.execute(
            f"""SELECT {SEASON_SQL} AS season,
                       ROUND(AVG(w.temperature_c),1) AS avg_temp_c,
                       ROUND(MAX(w.temperature_c),1) AS max_temp_c,
                       ROUND(MIN(w.temperature_c),1) AS min_temp_c,
                       ROUND(MAX(w.rainfall_mm),1)   AS max_rain_mm,
                       ROUND(MAX(w.wind_speed_mps),1) AS max_wind_mps,
                       SUM(w.rainfall_mm > 0) AS rainy_hours,
                       COUNT(*) AS n
                FROM weather_data w GROUP BY season""").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["temp_range_c"] = round(d["max_temp_c"] - d["min_temp_c"], 1)
            hottest = conn.execute(
                f"""SELECT c.city_name FROM weather_data w JOIN cities c ON c.city_id=w.city_id
                    WHERE {SEASON_SQL} = ? ORDER BY w.temperature_c DESC LIMIT 1""",
                (d["season"],)).fetchone()
            d["hottest_city"] = hottest[0] if hottest else None
            result.append(d)
    result.sort(key=lambda x: x["temp_range_c"] + x["max_rain_mm"], reverse=True)
    return result


def peak_temperature_hours(db: Database) -> List[Dict]:
    """Q5: Local hour of day with the highest average temperature, per city."""
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.city_name,
                      CAST(strftime('%H', w.observed_at, printf('%+d seconds', c.timezone_offset_s)) AS INTEGER) AS hr,
                      AVG(w.temperature_c) AS avg_c
               FROM weather_data w JOIN cities c ON c.city_id = w.city_id
               GROUP BY c.city_id, hr""").fetchall()
    best: Dict[str, Dict] = {}
    for r in rows:
        if r["city_name"] not in best or r["avg_c"] > best[r["city_name"]]["avg_temp_c"]:
            best[r["city_name"]] = {"city": r["city_name"], "peak_hour_local": r["hr"],
                                    "avg_temp_c": round(r["avg_c"], 2)}
    return sorted(best.values(), key=lambda x: x["city"])


def query_city_history(db: Database, city: str, days: int = 7, limit: int = 50) -> List[Dict]:
    """Ad-hoc history lookup used by the `query` CLI command."""
    cutoff = fmt_ts(utcnow() - timedelta(days=days))
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT w.observed_at, w.temperature_c, w.humidity, w.pressure_hpa,
                      w.wind_speed_mps, w.rainfall_mm, wc.condition_name
               FROM weather_data w JOIN cities c ON c.city_id=w.city_id
               LEFT JOIN weather_conditions wc ON wc.condition_id=w.condition_id
               WHERE LOWER(c.city_name)=LOWER(?) AND w.observed_at >= ?
               ORDER BY w.observed_at DESC LIMIT ?""", (city, cutoff, limit)).fetchall()
    return [dict(r) for r in rows]


# ---- tiny stats helpers (no numpy dependency) ---------------------------------
def _slope(ys: List[float]) -> float:
    n = len(ys)
    if n < 2:
        return 0.0
    xs = range(n)
    mx, my = (n - 1) / 2, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0


def _pearson(xs, ys) -> Optional[float]:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return round(sxy / (sxx * syy) ** 0.5, 3)

"""Automated report generation (text + CSV) including alerts and analytics."""
from __future__ import annotations

import csv
from datetime import timedelta
from pathlib import Path
from typing import Optional

from . import analytics
from .config import Config
from .database import Database
from .utils import fmt_ts, parse_ts, utcnow

BAR = "=" * 45


def _r(v, none="n/a"):
    return none if v is None else v


def build_report(db: Database, config: Config, include_analysis: bool = True) -> str:
    now = utcnow()
    run = db.last_run()
    stats = db.stats()
    rs = db.run_stats(fmt_ts(now - timedelta(hours=24)))
    L = ["WEATHER DATA PIPELINE SYSTEM", BAR, ""]

    status = "NO RUNS YET"
    if run:
        status = {"success": "Successful", "partial": "Partial (see quality log)",
                  "failed": "FAILED", "running": "Running"}[run["status"]]
        L += ["📊 SYSTEM STATUS: " + ("RUNNING" if run["status"] != "failed" else "ATTENTION NEEDED"),
              f"⏰ Last Run: {run['started_at']} UTC",
              f"{'✅' if run['status'] == 'success' else '⚠️'} Status: {status}",
              f"📈 Records Processed: {run['records_loaded'] + run['records_duplicate']} "
              f"of {run['cities_requested']} cities"]
    else:
        L += ["📊 SYSTEM STATUS: NO RUNS YET"]

    L += ["", "🌤️ CURRENT WEATHER SNAPSHOT:", "-" * 33]
    snap = db.latest_snapshot()
    for r in snap:
        L.append(f"📍 {r['city_name']}: {r['temperature_c']}°C, {r['humidity']}% humidity, "
                 f"{(r['condition_name'] or 'n/a').capitalize()}  [{r['observed_at']} UTC]")
    if not snap:
        L.append("(no data)")

    alerts = db.recent_alerts(fmt_ts(now - timedelta(hours=24)))
    L += ["", "📅 ALERTS (last 24h):"]
    if alerts:
        seen = set()
        for a in alerts:                     # newest first; show latest per (city,type)
            key = (a["city_name"], a["alert_type"])
            if key not in seen:
                seen.add(key)
                L.append(f"• {a['message']}")
        L.append(f"  ({len(alerts)} alert events total)")
    else:
        L.append("• None")

    L += ["", "📊 DATABASE STATISTICS:",
          f"• Total records: {stats['total_records']:,}",
          f"• Cities tracked: {stats['cities']}",
          f"• Data range: {_r(stats['first_observation'])} → {_r(stats['last_observation'])}",
          f"• Data coverage (24h): {_r(rs['coverage_pct'])}%",
          f"• Runs (24h): {rs['runs']}  | partial/failed: {rs['bad_runs']}",
          f"• Last error: {stats['last_error'] or 'None'}"]
    if run:
        nxt = parse_ts(run["started_at"]) + timedelta(minutes=config.interval_minutes)
        L += ["", f"🔄 NEXT SCHEDULED RUN: {fmt_ts(nxt)} UTC"]

    if include_analysis and stats["total_records"]:
        L += ["", "", "HISTORICAL ANALYSIS", BAR]
        avg = analytics.avg_temperature_by_city(db)
        L += ["", "1) Highest average temperature (top 5):"]
        L += [f"   {i}. {x['city_name']}: {x['avg_temp_c']}°C (max {x['max_temp_c']}°C)"
              for i, x in enumerate(avg[:5], 1)]

        trend = analytics.temperature_trend(db, 30)
        L += ["", "2) 30-day temperature trend (°C/day, + = warming):"]
        for city, d in sorted(trend.items(), key=lambda kv: -kv[1]["slope_c_per_day"]):
            L.append(f"   {city:<15} {d['slope_c_per_day']:+.3f}  (net {d['change_c']:+.1f}°C over window)")

        L += ["", "3) Humidity vs rainfall (Pearson r):"]
        corr = analytics.humidity_rainfall_correlation(db)
        for x in corr[:4] + corr[-1:]:
            L.append(f"   {x['city']:<15} r = {_r(x['pearson_r'])}  (n={x['n']:,})")

        L += ["", "4) Seasonal extremes (most extreme first):"]
        for s in analytics.seasonal_extremes(db):
            L.append(f"   {s['season']:<13} range {s['temp_range_c']}°C "
                     f"(min {s['min_temp_c']} / max {s['max_temp_c']}), max rain {s['max_rain_mm']} mm/h, "
                     f"hottest: {s['hottest_city']}")

        L += ["", "5) Peak temperature hour (local time):"]
        for p in analytics.peak_temperature_hours(db):
            L.append(f"   {p['city']:<15} {p['peak_hour_local']:02d}:00  (avg {p['avg_temp_c']}°C)")
    return "\n".join(L) + "\n"


def write_report(db: Database, config: Config, include_analysis: bool = True) -> Path:
    config.report_dir.mkdir(parents=True, exist_ok=True)
    path = config.report_dir / f"weather_report_{utcnow().strftime('%Y%m%d_%H%M%S')}.txt"
    path.write_text(build_report(db, config, include_analysis), encoding="utf-8")
    return path


def export_csv(db: Database, config: Config, days: int = 30) -> Path:
    path = config.report_dir / f"weather_export_{utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    cutoff = fmt_ts(utcnow() - timedelta(days=days))
    with db.connect() as conn, open(path, "w", newline="", encoding="utf-8") as f:
        rows = conn.execute(
            """SELECT c.city_name, w.observed_at, w.temperature_c, w.humidity, w.pressure_hpa,
                      w.wind_speed_mps, w.rainfall_mm, wc.condition_name AS condition
               FROM weather_data w JOIN cities c ON c.city_id=w.city_id
               LEFT JOIN weather_conditions wc ON wc.condition_id=w.condition_id
               WHERE w.observed_at >= ? ORDER BY c.city_name, w.observed_at""", (cutoff,))
        cols = [d[0] for d in rows.description]
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)
    return path

"""Health checks and a basic static HTML dashboard."""
from __future__ import annotations

import html
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict

from .config import Config
from .database import Database
from .utils import fmt_ts, parse_ts, utcnow

OK, WARN, FAIL = "OK", "WARN", "FAIL"


def health_check(db: Database, config: Config) -> Dict[str, Any]:
    """Run all checks. overall: HEALTHY | DEGRADED | UNHEALTHY."""
    now = utcnow()
    checks = []

    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    if not db.ping():
        add("database", FAIL, f"cannot open {db.path}")
        return {"overall": "UNHEALTHY", "checked_at": fmt_ts(now), "checks": checks}
    add("database", OK, f"{db.path.name} reachable ({db.stats()['db_size_mb']} MB)")

    last = db.last_run()
    if last is None:
        add("last_run", WARN, "pipeline has never run")
    elif last["status"] == "failed":
        add("last_run", FAIL, f"run {last['run_id']} failed: {last['error_message'] or 'no records loaded'}")
    elif last["status"] == "partial":
        add("last_run", WARN, f"run {last['run_id']} partial "
            f"(rejected={last['records_rejected']}, failed={last['records_failed']})")
    else:
        add("last_run", OK, f"run {last['run_id']} {last['status']}")

    good = db.last_successful_run()
    if good is None:
        add("freshness", WARN if last is None else FAIL, "no successful run on record")
    else:
        age = (now - parse_ts(good["started_at"])).total_seconds() / 60
        limit = config.stale_after_minutes
        status = OK if age <= limit else WARN if age <= 3 * limit else FAIL
        add("freshness", status, f"last successful run {age:.0f} min ago (limit {limit})")

    rs = db.run_stats(fmt_ts(now - timedelta(hours=24)))
    if rs["runs"]:
        rate = rs["bad_runs"] / rs["runs"]
        add("error_rate_24h", OK if rate <= 0.2 else WARN if rate <= 0.5 else FAIL,
            f"{rs['bad_runs']}/{rs['runs']} runs partial/failed")
        cov = rs["coverage_pct"]
        add("coverage_24h", OK if cov >= 95 else WARN if cov >= 80 else FAIL, f"{cov}% of city fetches succeeded")
    else:
        add("error_rate_24h", WARN, "no runs in last 24h")

    statuses = {c["status"] for c in checks}
    overall = "UNHEALTHY" if FAIL in statuses else "DEGRADED" if WARN in statuses else "HEALTHY"
    return {"overall": overall, "checked_at": fmt_ts(now), "checks": checks}


def exit_code(result: Dict[str, Any]) -> int:
    return {"HEALTHY": 0, "DEGRADED": 1, "UNHEALTHY": 2}[result["overall"]]


def format_health(result: Dict[str, Any]) -> str:
    icon = {OK: "✅", WARN: "⚠️ ", FAIL: "❌"}
    lines = [f"HEALTH: {result['overall']}  (checked {result['checked_at']} UTC)"]
    lines += [f"  {icon[c['status']]} {c['name']:<16} {c['detail']}" for c in result["checks"]]
    return "\n".join(lines)


def write_dashboard(db: Database, config: Config) -> Path:
    h = health_check(db, config)
    stats = db.stats()
    e = html.escape
    rows = "".join(
        f"<tr><td>{e(r['city_name'])}</td><td>{r['temperature_c']}°C</td><td>{r['humidity']}%</td>"
        f"<td>{e((r['condition_name'] or '').capitalize())}</td><td>{e(r['observed_at'])}</td></tr>"
        for r in db.latest_snapshot())
    checks = "".join(f"<li class='{c['status']}'><b>{e(c['name'])}</b>: {e(c['detail'])}</li>" for c in h["checks"])
    alerts = "".join(f"<li>{e(a['message'])}</li>"
                     for a in db.recent_alerts(fmt_ts(utcnow() - timedelta(hours=24)))[:10]) or "<li>None</li>"
    page = f"""<!doctype html><meta charset="utf-8"><title>Weather Pipeline Dashboard</title>
<style>body{{font:15px system-ui;margin:2rem;max-width:900px}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}}.OK{{color:#1a7f37}}.WARN{{color:#b58900}}.FAIL{{color:#c62828}}
.pill{{padding:.2rem .7rem;border-radius:1rem;background:#eee}}</style>
<h1>Weather Pipeline Dashboard</h1>
<p>Status: <span class="pill">{e(h['overall'])}</span> &middot; checked {e(h['checked_at'])} UTC</p>
<h2>Health checks</h2><ul>{checks}</ul>
<h2>Database</h2><p>{stats['total_records']:,} records &middot; {stats['cities']} cities &middot;
{stats['total_runs']} runs &middot; {stats['db_size_mb']} MB</p>
<h2>Current weather</h2><table><tr><th>City</th><th>Temp</th><th>Humidity</th><th>Condition</th><th>Observed (UTC)</th></tr>{rows}</table>
<h2>Alerts (24h)</h2><ul>{alerts}</ul>"""
    config.report_dir.mkdir(parents=True, exist_ok=True)
    path = config.report_dir / "dashboard.html"
    path.write_text(page, encoding="utf-8")
    return path

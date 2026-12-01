"""Command-line entry point.   python -m src.main <command> [options]"""
from __future__ import annotations

import argparse
import json
import sys

from . import analytics, monitor, reporter
from .api_client import APIError, OpenWeatherMapClient
from .config import Config
from .database import Database
from .etl_pipeline import ETLPipeline
from .logger import setup_logging
from .scheduler import Scheduler
from .simulator import SimulatedWeatherClient, history


def build_pipeline(cfg: Config, db: Database) -> ETLPipeline:
    if cfg.demo:
        client = SimulatedWeatherClient()
    else:
        client = OpenWeatherMapClient(cfg.api_key, cfg.request_timeout_s, cfg.max_retries,
                                      cfg.backoff_base_s, cfg.request_delay_s)
    return ETLPipeline(cfg, db, client)


def cmd_run(cfg, db, args):
    summary = build_pipeline(cfg, db).run()
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] in ("success", "partial") else 1


def cmd_schedule(cfg, db, args):
    pipeline = build_pipeline(cfg, db)
    sched = Scheduler()
    sched.add_job("collect", pipeline.run, cfg.interval_minutes)
    sched.add_job("report", lambda: reporter.write_report(db, cfg), args.report_every, run_immediately=False)
    sched.add_job("dashboard", lambda: monitor.write_dashboard(db, cfg), 15)
    sched.add_job("backup", lambda: db.backup(cfg.backup_dir), 24 * 60, run_immediately=False)
    sched.run_forever()
    return 0


def cmd_report(cfg, db, args):
    text = reporter.build_report(db, cfg, include_analysis=not args.brief)
    print(text)
    print(f"Saved: {reporter.write_report(db, cfg, include_analysis=not args.brief)}")
    if args.csv:
        print(f"CSV:   {reporter.export_csv(db, cfg, args.days)}")
    return 0


def cmd_analyze(cfg, db, args):
    out = {"avg_temperature_by_city": analytics.avg_temperature_by_city(db),
           "humidity_rainfall_correlation": analytics.humidity_rainfall_correlation(db),
           "seasonal_extremes": analytics.seasonal_extremes(db),
           "peak_temperature_hours": analytics.peak_temperature_hours(db)}
    trend = analytics.temperature_trend(db, args.days)
    out["temperature_trend_slopes"] = {c: d["slope_c_per_day"] for c, d in trend.items()}
    print(json.dumps(out, indent=2))
    return 0


def cmd_query(cfg, db, args):
    rows = analytics.query_city_history(db, args.city, args.days, args.limit)
    if not rows:
        print(f"No data for '{args.city}' in the last {args.days} days")
        return 1
    print(f"{'observed_at (UTC)':<20} {'temp':>6} {'hum':>4} {'press':>7} {'wind':>5} {'rain':>5}  condition")
    for r in rows:
        print(f"{r['observed_at']:<20} {r['temperature_c']:>6} {r['humidity']:>4} {r['pressure_hpa']:>7} "
              f"{r['wind_speed_mps']:>5} {r['rainfall_mm']:>5}  {r['condition_name']}")
    return 0


def cmd_health(cfg, db, args):
    result = monitor.health_check(db, cfg)
    print(json.dumps(result, indent=2) if args.json else monitor.format_health(result))
    return monitor.exit_code(result)


def cmd_dashboard(cfg, db, args):
    print(f"Dashboard written to {monitor.write_dashboard(db, cfg)}")
    return 0


def cmd_backup(cfg, db, args):
    print(f"Backup: {db.backup(cfg.backup_dir)}")
    return 0


def cmd_seed(cfg, db, args):
    """Backfill simulated history so analytics work offline (never touches the real API)."""
    cfg.demo = True
    pipeline = build_pipeline(cfg, db)
    from datetime import datetime, timedelta, timezone
    end = datetime.now(timezone.utc)
    chunk_days = 30
    remaining = args.days
    cursor_end = end
    while remaining > 0:
        d = min(chunk_days, remaining)
        items = list(history(cfg.cities, d, args.step_hours, end=cursor_end))
        s = pipeline.run_batch(items, evaluate=False, run_type="backfill")
        print(f"backfill chunk {d}d -> {s['status']}, loaded={s['loaded']:,}")
        cursor_end = cursor_end - timedelta(days=d, hours=args.step_hours)
        remaining -= d
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="weather-pipeline", description=__doc__)
    p.add_argument("--demo", action="store_true", help="use offline simulator instead of OpenWeatherMap")
    p.add_argument("--db", help="override database path")
    p.add_argument("--cities", help="semicolon-separated override, e.g. 'Mumbai,IN;Delhi,IN'")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="create tables").set_defaults(fn=lambda c, d, a: (d.init_schema(), 0)[1])
    sub.add_parser("run", help="run the ETL once").set_defaults(fn=cmd_run)
    s = sub.add_parser("schedule", help="run continuously")
    s.add_argument("--report-every", type=float, default=24 * 60, help="minutes between reports")
    s.set_defaults(fn=cmd_schedule)
    r = sub.add_parser("report", help="print + save report")
    r.add_argument("--brief", action="store_true"); r.add_argument("--csv", action="store_true")
    r.add_argument("--days", type=int, default=30); r.set_defaults(fn=cmd_report)
    a = sub.add_parser("analyze", help="print analysis as JSON"); a.add_argument("--days", type=int, default=30)
    a.set_defaults(fn=cmd_analyze)
    q = sub.add_parser("query", help="show recent readings for a city")
    q.add_argument("city"); q.add_argument("--days", type=int, default=2); q.add_argument("--limit", type=int, default=24)
    q.set_defaults(fn=cmd_query)
    h = sub.add_parser("health", help="health check (exit 0/1/2)"); h.add_argument("--json", action="store_true")
    h.set_defaults(fn=cmd_health)
    sub.add_parser("dashboard", help="write reports/dashboard.html").set_defaults(fn=cmd_dashboard)
    sub.add_parser("backup", help="back up the database").set_defaults(fn=cmd_backup)
    sd = sub.add_parser("seed-demo", help="backfill SIMULATED history for demos/analytics")
    sd.add_argument("--days", type=int, default=120); sd.add_argument("--step-hours", type=int, default=1)
    sd.set_defaults(fn=cmd_seed)

    args = p.parse_args(argv)
    overrides = {"demo": True if args.demo else None, "db_path": args.db}
    if args.cities:
        overrides["cities"] = [c.strip() for c in args.cities.split(";") if c.strip()]
    cfg = Config.load(**overrides)
    setup_logging(cfg.log_dir, cfg.log_level)
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        return args.fn(cfg, db, args)
    except APIError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

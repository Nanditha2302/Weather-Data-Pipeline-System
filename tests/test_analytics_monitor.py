import json
from datetime import datetime, timedelta, timezone

from src import analytics, monitor, reporter
from src.alerts import evaluate_alerts
from src.config import DEFAULT_THRESHOLDS
from src.etl_pipeline import ETLPipeline
from src.simulator import SimulatedWeatherClient, history


def seed(cfg, db, days=10, step=1):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    p.run_batch(list(history(cfg.cities, days, step)), evaluate=False)
    return p


def test_analytics_answer_all_questions(cfg, db):
    seed(cfg, db)
    avg = analytics.avg_temperature_by_city(db)
    assert len(avg) == 3 and avg[0]["avg_temp_c"] >= avg[-1]["avg_temp_c"]
    trend = analytics.temperature_trend(db, 30)
    assert set(trend) == {"Mumbai", "Delhi", "Guntur"}
    assert analytics.humidity_rainfall_correlation(db)[-1]["city"] == "ALL CITIES"
    assert analytics.seasonal_extremes(db)
    peaks = analytics.peak_temperature_hours(db)
    assert all(11 <= p["peak_hour_local"] <= 18 for p in peaks)     # afternoon peak


def test_alert_rules():
    rec = dict(city_name="X", temperature_c=31, humidity=80, wind_speed_mps=20, rainfall_mm=15)
    assert {a[0] for a in evaluate_alerts(rec, DEFAULT_THRESHOLDS)} == {
        "HIGH_TEMPERATURE", "HIGH_HUMIDITY", "HIGH_WIND", "HEAVY_RAIN"}
    calm = dict(city_name="X", temperature_c=20, humidity=50, wind_speed_mps=2, rainfall_mm=0)
    assert evaluate_alerts(calm, DEFAULT_THRESHOLDS) == []


def test_report_contains_sections_and_file_written(cfg, db):
    seed(cfg, db, days=3)
    ETLPipeline(cfg, db, SimulatedWeatherClient()).run()
    text = reporter.build_report(db, cfg)
    for needle in ("WEATHER DATA PIPELINE SYSTEM", "CURRENT WEATHER SNAPSHOT", "DATABASE STATISTICS",
                   "HISTORICAL ANALYSIS", "Mumbai"):
        assert needle in text
    assert reporter.write_report(db, cfg).exists()
    assert reporter.export_csv(db, cfg, 5).read_text().startswith("city_name,")


def test_health_unhealthy_when_never_run_then_healthy(cfg, db):
    assert monitor.health_check(db, cfg)["overall"] == "DEGRADED"
    ETLPipeline(cfg, db, SimulatedWeatherClient()).run()
    h = monitor.health_check(db, cfg)
    assert h["overall"] == "HEALTHY" and monitor.exit_code(h) == 0
    json.dumps(h)


def test_health_unhealthy_after_failed_run(cfg, db):
    from src.api_client import APIError

    class Down:
        def fetch_current(self, c):
            raise APIError("down")

    ETLPipeline(cfg, db, Down()).run()
    h = monitor.health_check(db, cfg)
    assert h["overall"] == "UNHEALTHY" and monitor.exit_code(h) == 2


def test_dashboard_written(cfg, db):
    ETLPipeline(cfg, db, SimulatedWeatherClient()).run()
    assert "Weather Pipeline Dashboard" in monitor.write_dashboard(db, cfg).read_text(encoding="utf-8")


def test_scheduler_runs_jobs_and_survives_errors():
    from src.scheduler import Scheduler
    calls = []
    s = Scheduler()
    s.add_job("bad", lambda: (_ for _ in ()).throw(RuntimeError("x")), 0.0001)
    s.add_job("good", lambda: calls.append(1), 0.0001)
    s.run_forever(max_ticks=3)
    assert calls


def test_backfill_runs_do_not_pollute_health_or_coverage(cfg, db):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    p.run_batch(list(history(cfg.cities, 2)), evaluate=False, run_type="backfill")
    assert db.last_run() is None                      # only 'collect' runs count
    p.run()
    rs = db.run_stats("2000-01-01 00:00:00")
    assert rs["runs"] == 1 and rs["coverage_pct"] == 100.0

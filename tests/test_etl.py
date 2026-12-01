import copy
from datetime import datetime, timezone

from src.api_client import APIError
from src.etl_pipeline import ETLPipeline, TransformError, transform
from src.simulator import SimulatedWeatherClient, payload_at
import pytest


def test_transform_flattens_payload():
    raw = payload_at("Mumbai,IN", datetime(2026, 1, 1, 6, 0, tzinfo=timezone.utc))
    rec = transform(raw)
    assert rec["city_name"] == "Mumbai" and rec["country"] == "IN"
    assert rec["observed_at"] == "2026-01-01 06:00:00"
    assert isinstance(rec["humidity"], int)


def test_transform_rejects_malformed():
    with pytest.raises(TransformError):
        transform({"name": "X"})


def test_full_run_loads_all_cities(cfg, db):
    s = ETLPipeline(cfg, db, SimulatedWeatherClient()).run()
    assert s["status"] == "success" and s["loaded"] == 3
    st = db.stats()
    assert st["total_records"] == 3 and st["cities"] == 3


def test_duplicates_are_skipped(cfg, db):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    items = p.extract(["Mumbai,IN"])
    assert p.run_batch(items)["loaded"] == 1
    s = p.run_batch(items)
    assert s["loaded"] == 0 and s["duplicates"] == 1 and s["status"] == "success"
    assert db.stats()["total_records"] == 1


def test_invalid_data_is_rejected_and_logged(cfg, db):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    bad = payload_at("Delhi,IN", datetime.now(timezone.utc))
    bad["main"]["humidity"] = 250
    broken = {"name": "Pune"}
    good = payload_at("Mumbai,IN", datetime.now(timezone.utc))
    s = p.run_batch([("Delhi,IN", bad, None), ("Pune,IN", broken, None), ("Mumbai,IN", good, None)])
    assert s["loaded"] == 1 and s["rejected"] == 2 and s["status"] == "partial"
    with db.connect() as conn:
        kinds = {r[0] for r in conn.execute("SELECT issue_type FROM data_quality_issues")}
    assert {"out_of_range", "malformed_payload"} <= kinds


def test_extract_failure_does_not_stop_run(cfg, db):
    class Flaky:
        def fetch_current(self, city):
            if city.startswith("Delhi"):
                raise APIError("boom")
            return SimulatedWeatherClient().fetch_current(city)

    s = ETLPipeline(cfg, db, Flaky()).run()
    assert s["loaded"] == 2 and s["failed"] == 1 and s["status"] == "partial"


def test_all_failures_mark_run_failed(cfg, db):
    class Down:
        def fetch_current(self, city):
            raise APIError("down")

    s = ETLPipeline(cfg, db, Down()).run()
    assert s["status"] == "failed" and db.last_run()["status"] == "failed"


def test_alerts_created_for_threshold_breach(cfg, db):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    raw = copy.deepcopy(payload_at("Chennai,IN", datetime.now(timezone.utc)))
    raw["main"]["temp"], raw["main"]["humidity"] = 38.0, 90
    p.run_batch([("Chennai,IN", raw, None)])
    with db.connect() as conn:
        types = {r[0] for r in conn.execute("SELECT alert_type FROM alerts")}
    assert {"HIGH_TEMPERATURE", "HIGH_HUMIDITY"} <= types


def test_temperature_spike_is_flagged_but_loaded(cfg, db):
    p = ETLPipeline(cfg, db, SimulatedWeatherClient())
    t0 = datetime(2026, 1, 1, 6, tzinfo=timezone.utc)
    a = payload_at("Delhi,IN", t0)
    b = payload_at("Delhi,IN", t0.replace(hour=7))
    b["main"]["temp"] = a["main"]["temp"] + 20
    s = p.run_batch([("Delhi,IN", a, None), ("Delhi,IN", b, None)], evaluate=False)
    assert s["loaded"] == 2 and s["warnings"] == 1

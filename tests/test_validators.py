from datetime import datetime, timezone

from src.utils import fmt_ts
from src.validators import check_temperature_spike, validate_record

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def good(**kw):
    rec = dict(city_name="Mumbai", observed_at="2026-01-01 11:30:00", temperature_c=28.5, humidity=65,
               pressure_hpa=1010.0, wind_speed_mps=3.0, rainfall_mm=0.0, condition="clear sky",
               latitude=19.07, longitude=72.87)
    rec.update(kw)
    return rec


def types(rec):
    return {i["type"] for i in validate_record(rec, NOW)}


def test_valid_record_has_no_issues():
    assert validate_record(good(), NOW) == []


def test_humidity_out_of_range():
    assert "out_of_range" in types(good(humidity=150))


def test_temperature_out_of_range():
    assert "out_of_range" in types(good(temperature_c=99))


def test_missing_required_field():
    assert "missing_field" in types(good(temperature_c=None))


def test_future_timestamp_rejected():
    assert "future_timestamp" in types(good(observed_at="2026-01-01 13:00:00"))


def test_bad_timestamp():
    assert "bad_timestamp" in types(good(observed_at="yesterday"))


def test_nan_and_string_values():
    assert "bad_type" in types(good(pressure_hpa=float("nan")))
    assert "bad_type" in types(good(wind_speed_mps="fast"))


def test_spike_detection():
    assert check_temperature_spike("2026-01-01 10:00:00", 20.0, "2026-01-01 11:00:00", 40.0)
    assert check_temperature_spike("2026-01-01 10:00:00", 20.0, "2026-01-01 11:00:00", 22.0) is None
    # a large change over a long gap is normal (day vs night)
    assert check_temperature_spike("2026-01-01 00:00:00", 20.0, "2026-01-01 12:00:00", 40.0) is None
    assert check_temperature_spike(None, None, "2026-01-01 12:00:00", 40.0) is None

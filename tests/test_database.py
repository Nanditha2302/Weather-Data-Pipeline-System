import sqlite3

import pytest

REC = dict(observed_at="2026-01-01 10:00:00", temperature_c=25.0, humidity=60,
           pressure_hpa=1010.0, wind_speed_mps=2.0, rainfall_mm=0.0)


def test_schema_has_required_tables(db):
    with db.connect() as conn:
        names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"cities", "weather_data", "weather_conditions", "pipeline_runs", "alerts",
            "data_quality_issues"} <= names
    assert len([n for n in names if not n.startswith("sqlite_")]) >= 3


def test_city_upsert_is_idempotent(db):
    with db.connect() as conn:
        a = db.upsert_city(conn, "Mumbai", "IN", 19.0, 72.8, 19800)
        b = db.upsert_city(conn, "Mumbai", "IN", 19.1, 72.9, 19800)
        assert a == b
        assert conn.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 1
        assert conn.execute("SELECT latitude FROM cities").fetchone()[0] == 19.1


def test_conditions_are_normalised(db):
    with db.connect() as conn:
        assert db.get_condition_id(conn, "clear sky") == db.get_condition_id(conn, "clear sky")
        assert conn.execute("SELECT COUNT(*) FROM weather_conditions").fetchone()[0] == 1


def test_duplicate_reading_returns_none(db):
    with db.connect() as conn:
        cid = db.upsert_city(conn, "Mumbai", "IN", 19.0, 72.8, 0)
        k = db.get_condition_id(conn, "clear sky")
        assert db.insert_weather(conn, cid, k, REC) is not None
        assert db.insert_weather(conn, cid, k, REC) is None


def test_foreign_key_enforced(db):
    with pytest.raises(sqlite3.IntegrityError):
        with db.connect() as conn:
            db.insert_weather(conn, 999, None, REC)


def test_check_constraint_on_humidity(db):
    with pytest.raises(sqlite3.IntegrityError):
        with db.connect() as conn:
            cid = db.upsert_city(conn, "X", "IN", 0, 0, 0)
            db.insert_weather(conn, cid, None, {**REC, "humidity": 150})


def test_backup_creates_file_and_rotates(db, tmp_path):
    for _ in range(3):
        db.backup(tmp_path / "bk", keep=2)
    assert len(list((tmp_path / "bk").glob("*.db"))) <= 2

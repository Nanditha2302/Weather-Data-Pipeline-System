"""SQLite access layer: schema management and all SQL used by the pipeline."""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from .utils import fmt_ts, utcnow

log = logging.getLogger("weather.database")
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "database" / "schema.sql"


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    # ---- connection / schema -------------------------------------------------
    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        log.info("Schema ready at %s", self.path)

    def ping(self) -> bool:
        try:
            with self.connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    # ---- dimension upserts ---------------------------------------------------
    def upsert_city(self, conn, name: str, country: str, lat, lon, tz_offset: int) -> int:
        conn.execute(
            """INSERT INTO cities (city_name, country, latitude, longitude, timezone_offset_s)
               VALUES (?,?,?,?,?)
               ON CONFLICT(city_name, country) DO UPDATE SET
                 latitude=excluded.latitude, longitude=excluded.longitude,
                 timezone_offset_s=excluded.timezone_offset_s""",
            (name, country, lat, lon, tz_offset),
        )
        return conn.execute("SELECT city_id FROM cities WHERE city_name=? AND country=?",
                            (name, country)).fetchone()[0]

    def get_condition_id(self, conn, name: str) -> int:
        conn.execute("INSERT OR IGNORE INTO weather_conditions (condition_name) VALUES (?)", (name,))
        return conn.execute("SELECT condition_id FROM weather_conditions WHERE condition_name=?",
                            (name,)).fetchone()[0]

    # ---- facts ---------------------------------------------------------------
    def insert_weather(self, conn, city_id: int, condition_id: int, rec: Dict[str, Any]) -> Optional[int]:
        """Insert one reading. Returns record_id, or None if it already exists."""
        cur = conn.execute(
            """INSERT INTO weather_data
               (city_id, condition_id, observed_at, temperature_c, humidity,
                pressure_hpa, wind_speed_mps, rainfall_mm)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(city_id, observed_at) DO NOTHING""",   # only skips true duplicates
            (city_id, condition_id, rec["observed_at"], rec["temperature_c"], rec["humidity"],
             rec["pressure_hpa"], rec["wind_speed_mps"], rec["rainfall_mm"]),
        )
        return cur.lastrowid if cur.rowcount else None

    def previous_reading(self, conn, city_id: int, before: str):
        return conn.execute(
            """SELECT observed_at, temperature_c FROM weather_data
               WHERE city_id=? AND observed_at < ? ORDER BY observed_at DESC LIMIT 1""",
            (city_id, before),
        ).fetchone()

    # ---- runs / alerts / quality --------------------------------------------
    def start_run(self, cities_requested: int, run_type: str = "collect") -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO pipeline_runs (started_at, cities_requested, run_type) VALUES (?,?,?)",
                (fmt_ts(utcnow()), cities_requested, run_type))
            return cur.lastrowid

    def finish_run(self, run_id: int, status: str, loaded=0, duplicates=0,
                   rejected=0, failed=0, error: str | None = None) -> None:
        with self.connect() as conn:
            conn.execute(
                """UPDATE pipeline_runs SET finished_at=?, status=?, records_loaded=?,
                   records_duplicate=?, records_rejected=?, records_failed=?, error_message=?
                   WHERE run_id=?""",
                (fmt_ts(utcnow()), status, loaded, duplicates, rejected, failed, error, run_id))

    def log_quality_issue(self, conn, run_id, city_query, issue_type, details) -> None:
        conn.execute(
            "INSERT INTO data_quality_issues (run_id, city_query, issue_type, details) VALUES (?,?,?,?)",
            (run_id, city_query, issue_type, str(details)[:500]))

    def insert_alert(self, conn, city_id, record_id, alert_type, message, value, threshold) -> None:
        conn.execute(
            """INSERT INTO alerts (city_id, record_id, alert_type, message, value, threshold)
               VALUES (?,?,?,?,?,?)""",
            (city_id, record_id, alert_type, message, value, threshold))

    # ---- read helpers used by reporter / monitor -----------------------------
    def latest_snapshot(self):
        with self.connect() as conn:
            return conn.execute(
                """SELECT c.city_name, c.country, w.observed_at, w.temperature_c, w.humidity,
                          w.pressure_hpa, w.wind_speed_mps, w.rainfall_mm, wc.condition_name
                   FROM weather_data w
                   JOIN cities c ON c.city_id = w.city_id
                   LEFT JOIN weather_conditions wc ON wc.condition_id = w.condition_id
                   WHERE w.record_id = (SELECT record_id FROM weather_data
                                        WHERE city_id = w.city_id
                                        ORDER BY observed_at DESC LIMIT 1)
                   ORDER BY c.city_name""").fetchall()

    def last_run(self):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM pipeline_runs WHERE run_type='collect' ORDER BY run_id DESC LIMIT 1").fetchone()

    def last_successful_run(self):
        with self.connect() as conn:
            return conn.execute(
                "SELECT * FROM pipeline_runs WHERE run_type='collect' AND status IN ('success','partial') "
                "ORDER BY run_id DESC LIMIT 1").fetchone()

    def recent_alerts(self, since: str):
        with self.connect() as conn:
            return conn.execute(
                """SELECT a.*, c.city_name FROM alerts a JOIN cities c ON c.city_id=a.city_id
                   WHERE a.created_at >= ? ORDER BY a.created_at DESC""", (since,)).fetchall()

    def run_stats(self, since: str) -> Dict[str, Any]:
        with self.connect() as conn:
            r = conn.execute(
                """SELECT COUNT(*) runs,
                          SUM(status='failed') failed_runs,
                          SUM(status IN ('partial','failed')) bad_runs,
                          COALESCE(SUM(cities_requested),0) requested,
                          COALESCE(SUM(records_loaded + records_duplicate),0) ok
                   FROM pipeline_runs WHERE run_type='collect' AND started_at >= ? AND status != 'running'""",
                (since,)).fetchone()
        runs = r["runs"] or 0
        return {
            "runs": runs, "failed_runs": r["failed_runs"] or 0, "bad_runs": r["bad_runs"] or 0,
            "coverage_pct": round(100.0 * r["ok"] / r["requested"], 1) if r["requested"] else None,
        }

    def stats(self) -> Dict[str, Any]:
        with self.connect() as conn:
            g = lambda q: conn.execute(q).fetchone()[0]
            last_err = conn.execute(
                "SELECT error_message FROM pipeline_runs WHERE error_message IS NOT NULL "
                "ORDER BY run_id DESC LIMIT 1").fetchone()
            return {
                "total_records": g("SELECT COUNT(*) FROM weather_data"),
                "cities": g("SELECT COUNT(*) FROM cities"),
                "total_runs": g("SELECT COUNT(*) FROM pipeline_runs"),
                "quality_issues": g("SELECT COUNT(*) FROM data_quality_issues"),
                "first_observation": g("SELECT MIN(observed_at) FROM weather_data"),
                "last_observation": g("SELECT MAX(observed_at) FROM weather_data"),
                "last_error": last_err[0] if last_err else None,
                "db_size_mb": round(self.path.stat().st_size / 1_048_576, 2) if self.path.exists() else 0,
            }

    # ---- maintenance ---------------------------------------------------------
    def backup(self, dest_dir: Path, keep: int = 7) -> Path:
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{self.path.stem}_{utcnow().strftime('%Y%m%d_%H%M%S')}.db"
        src = sqlite3.connect(self.path)
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        for old in sorted(dest_dir.glob(f"{self.path.stem}_*.db"))[:-keep]:
            old.unlink()
        log.info("Backup written to %s", dest)
        return dest

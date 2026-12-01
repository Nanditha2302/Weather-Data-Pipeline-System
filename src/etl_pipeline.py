"""Main ETL workflow: Extract -> Transform -> Validate -> Load (+ alerts, audit trail)."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .alerts import evaluate_alerts
from .api_client import APIError
from .config import Config
from .database import Database
from .utils import fmt_ts
from .validators import check_temperature_spike, validate_record

log = logging.getLogger("weather.etl")

# (city_query, raw_payload_or_None, error_message_or_None)
Extracted = Tuple[str, Optional[Dict[str, Any]], Optional[str]]


class TransformError(Exception):
    pass


def transform(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten and normalise an OpenWeatherMap payload into one DB-ready record."""
    try:
        main = raw["main"]
        return {
            "city_name": str(raw["name"]).strip(),
            "country": str((raw.get("sys") or {}).get("country", "")).strip().upper(),
            "latitude": (raw.get("coord") or {}).get("lat"),
            "longitude": (raw.get("coord") or {}).get("lon"),
            "timezone_offset_s": int(raw.get("timezone", 0)),
            "observed_at": fmt_ts(datetime.fromtimestamp(int(raw["dt"]), tz=timezone.utc)),
            "temperature_c": round(float(main["temp"]), 2),
            "humidity": int(round(float(main["humidity"]))),
            "pressure_hpa": round(float(main["pressure"]), 1),
            "wind_speed_mps": round(float((raw.get("wind") or {}).get("speed", 0.0)), 2),
            "rainfall_mm": round(float((raw.get("rain") or {}).get("1h", 0.0)), 2),
            "condition": str(raw["weather"][0]["description"]).strip().lower(),
        }
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise TransformError(f"{type(exc).__name__}: {exc}") from exc


class ETLPipeline:
    def __init__(self, config: Config, db: Database, client):
        self.config, self.db, self.client = config, db, client

    # ---- E ---------------------------------------------------------------
    def extract(self, cities: Iterable[str]) -> List[Extracted]:
        results: List[Extracted] = []
        for city in cities:
            try:
                results.append((city, self.client.fetch_current(city), None))
            except APIError as exc:
                log.error("Extract failed for %s: %s", city, exc)
                results.append((city, None, str(exc)))
            except Exception as exc:  # never let one city kill the run
                log.exception("Unexpected extract error for %s", city)
                results.append((city, None, f"unexpected: {type(exc).__name__}: {exc}"))
        return results

    # ---- T + V + L -------------------------------------------------------
    def run_batch(self, items: List[Extracted], evaluate: bool = True,
                  run_type: str = "collect") -> Dict[str, Any]:
        t0 = time.time()
        run_id = self.db.start_run(len({c for c, _, _ in items}), run_type)
        c = dict(loaded=0, duplicates=0, rejected=0, failed=0, warnings=0)
        error: Optional[str] = None
        try:
            with self.db.connect() as conn:
                for city_query, raw, err in items:
                    self._process(conn, run_id, city_query, raw, err, c, evaluate)
        except Exception as exc:
            log.exception("Run %s aborted", run_id)
            error = f"{type(exc).__name__}: {exc}"
            c.update(loaded=0, duplicates=0)   # transaction rolled back

        if error or (c["loaded"] + c["duplicates"] == 0 and items):
            status = "failed"
        elif c["rejected"] or c["failed"]:
            status = "partial"
        else:
            status = "success"
        self.db.finish_run(run_id, status, c["loaded"], c["duplicates"], c["rejected"], c["failed"], error)
        summary = {"run_id": run_id, "status": status, "requested": len({x[0] for x in items}),
                   "duration_s": round(time.time() - t0, 2), "error": error, **c}
        log.info("Run %(run_id)s %(status)s: loaded=%(loaded)s dup=%(duplicates)s "
                 "rejected=%(rejected)s failed=%(failed)s (%(duration_s)ss)", summary)
        return summary

    def _process(self, conn, run_id, city_query, raw, err, c, evaluate) -> None:
        if err or raw is None:
            c["failed"] += 1
            self.db.log_quality_issue(conn, run_id, city_query, "extract_failed", err or "empty response")
            return
        try:
            rec = transform(raw)
        except TransformError as exc:
            c["rejected"] += 1
            self.db.log_quality_issue(conn, run_id, city_query, "malformed_payload", exc)
            log.warning("Rejected %s: malformed payload (%s)", city_query, exc)
            return

        issues = validate_record(rec)
        if issues:
            c["rejected"] += 1
            for i in issues:
                self.db.log_quality_issue(conn, run_id, city_query, i["type"], i["detail"])
            log.warning("Rejected %s: %s", city_query, "; ".join(i["detail"] for i in issues))
            return

        city_id = self.db.upsert_city(conn, rec["city_name"], rec["country"], rec["latitude"],
                                      rec["longitude"], rec["timezone_offset_s"])
        prev = self.db.previous_reading(conn, city_id, rec["observed_at"])
        if prev:
            warn = check_temperature_spike(prev["observed_at"], prev["temperature_c"],
                                           rec["observed_at"], rec["temperature_c"])
            if warn:
                c["warnings"] += 1
                self.db.log_quality_issue(conn, run_id, city_query, "temperature_spike", warn)
                log.warning("%s: %s (loaded anyway)", rec["city_name"], warn)

        cond_id = self.db.get_condition_id(conn, rec["condition"])
        record_id = self.db.insert_weather(conn, city_id, cond_id, rec)
        if record_id is None:
            c["duplicates"] += 1
            return
        c["loaded"] += 1
        if evaluate:
            for a_type, msg, value, thr in evaluate_alerts(rec, self.config.thresholds):
                self.db.insert_alert(conn, city_id, record_id, a_type, msg, value, thr)
                log.info("ALERT %s", msg)

    # ---- orchestration -----------------------------------------------------
    def run(self) -> Dict[str, Any]:
        cities = self.config.cities
        log.info("Pipeline start: %d cities", len(cities))
        return self.run_batch(self.extract(cities))

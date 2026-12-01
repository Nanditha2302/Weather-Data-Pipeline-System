"""Configuration: defaults -> JSON files in config/ -> environment variables."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_THRESHOLDS = {
    "temp_high_c": 30.0,
    "temp_low_c": 5.0,
    "humidity_high_pct": 75,
    "wind_high_mps": 15.0,
    "rain_high_mm": 10.0,
}


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader (no extra dependency). Real env vars win."""
    path = Path(path) if path else BASE_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


@dataclass
class Config:
    api_key: str = ""
    db_path: Path = BASE_DIR / "database" / "weather_data.db"
    log_dir: Path = BASE_DIR / "logs"
    report_dir: Path = BASE_DIR / "reports"
    backup_dir: Path = BASE_DIR / "database" / "backups"
    cities: List[str] = field(default_factory=list)
    thresholds: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    interval_minutes: int = 60
    request_timeout_s: int = 10
    max_retries: int = 3
    backoff_base_s: float = 1.0
    request_delay_s: float = 1.0       # politeness delay (free tier = 60 calls/min)
    stale_after_minutes: int = 150     # health check: no successful run for this long
    log_level: str = "INFO"
    demo: bool = False                 # use the offline simulator instead of the real API

    @classmethod
    def load(cls, **overrides) -> "Config":
        load_dotenv()
        cities = _read_json(BASE_DIR / "config" / "cities.json", {}).get("cities", [])
        if os.getenv("CITIES"):
            cities = [c.strip() for c in os.environ["CITIES"].split(";") if c.strip()]
        thresholds = dict(DEFAULT_THRESHOLDS)
        thresholds.update(_read_json(BASE_DIR / "config" / "thresholds.json", {}))

        def _path(env: str, default: Path) -> Path:
            p = Path(os.getenv(env, str(default)))
            return p if p.is_absolute() else BASE_DIR / p

        cfg = cls(
            api_key=os.getenv("OWM_API_KEY", ""),
            db_path=_path("WEATHER_DB_PATH", cls.db_path),
            cities=cities,
            thresholds=thresholds,
            interval_minutes=int(os.getenv("COLLECTION_INTERVAL_MINUTES", "60")),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )
        for key, value in overrides.items():
            if value is not None:
                setattr(cfg, key, value)
        cfg.db_path = Path(cfg.db_path)
        for d in (cfg.log_dir, cfg.report_dir, cfg.db_path.parent):
            Path(d).mkdir(parents=True, exist_ok=True)
        return cfg

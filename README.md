# 🌤️ Weather Data Pipeline System

End-to-end data-engineering project: **OpenWeatherMap API → ETL (clean + validate) → normalised SQLite → analytics, reports, alerts, monitoring.**

Pure Python 3.9+; the only runtime dependency is `requests`.

> **Offline / no API key?** Every command accepts `--demo`, which swaps the real API for a built-in simulator that
> returns payloads in the *exact* OpenWeatherMap format. The bundled `database/weather_data.db` contains
> **365 days of SIMULATED hourly data for 15 Indian cities** so analytics work immediately. Delete it and run
> with a real key to collect real data.

## Quick start

```bash
python3 -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

# --- try it with zero setup ---
python -m src.main --demo run          # one ETL run using the simulator
python -m src.main report              # full report (snapshot + alerts + 5 analyses)
python -m src.main health              # health check
python -m src.main dashboard           # writes reports/dashboard.html

# --- real data ---
cp .env.example .env                   # put your OWM_API_KEY in .env  (free key: openweathermap.org/api)
python -m src.main run                 # single run
python -m src.main schedule            # run forever (hourly by default)
```

New OpenWeatherMap keys can take up to ~2 hours to activate (HTTP 401 until then).

## Commands

| Command | What it does |
|---|---|
| `init-db` | Create tables (also done automatically on every start) |
| `run` | One Extract → Transform → Validate → Load cycle |
| `schedule` | Continuous: collect every `COLLECTION_INTERVAL_MINUTES`, dashboard every 15 min, daily report + backup |
| `report [--csv] [--brief]` | Print and save a report in `reports/` |
| `analyze` | The 5 analysis questions as JSON |
| `query CITY [--days N]` | Recent readings for one city |
| `health [--json]` | Health check, exit code 0 healthy / 1 degraded / 2 unhealthy |
| `dashboard` | Static HTML dashboard → `reports/dashboard.html` |
| `backup` | Safe online SQLite backup (keeps 7) |
| `seed-demo [--days N]` | Backfill **simulated** history |

Global flags: `--demo`, `--db PATH`, `--cities "Mumbai,IN;Delhi,IN"`.

## Project structure

```
README.md  requirements.txt  .env.example  Dockerfile  docker-compose.yml
config/      cities.json (cities to track), thresholds.json (alert thresholds)
src/
  config.py        settings: defaults → config/*.json → env vars
  database.py      all SQL, schema mgmt, backup
  api_client.py    OpenWeatherMap client: timeout, retry+backoff, 429/Retry-After, key redaction
  etl_pipeline.py  extract / transform / validate / load orchestration + audit trail
  validators.py    data-quality rules (ranges, required, timestamps, spike detection)
  alerts.py        threshold alert rules
  analytics.py     historical analysis queries
  reporter.py      text + CSV reports
  monitor.py       health checks + HTML dashboard
  scheduler.py     dependency-free interval scheduler (graceful SIGINT/SIGTERM)
  simulator.py     offline OpenWeatherMap-format data generator
  logger.py  utils.py  main.py (CLI)
database/    schema.sql, weather_data.db (simulated demo data)
tests/       38 unit + integration tests (pytest)
docs/        architecture, schema + ER diagram, API guide, ETL workflow, troubleshooting, deployment, sample output
scripts/     run_pipeline.sh, backup_db.sh, health_check.sh, install_cron.sh, systemd unit
logs/        sample log   |   reports/  sample report, CSV, dashboard
```

## Requirement coverage

| Requirement | Where |
|---|---|
| SQLite, 3+ normalised tables | `database/schema.sql` – 6 tables (3NF), see `docs/DATABASE_SCHEMA.md` |
| OpenWeatherMap client | `src/api_client.py` |
| ETL with error handling + logging | `src/etl_pipeline.py`, `src/logger.py` (rotating `logs/pipeline.log`) |
| Validation & QA | `src/validators.py` + DB `CHECK` constraints + `data_quality_issues` audit table |
| Scheduling | `src/scheduler.py` (`schedule` cmd) or cron / systemd / Docker |
| Historical analysis | `src/analytics.py` – answers all 5 analysis questions |
| Reports & alerts | `src/reporter.py`, `src/alerts.py` |
| Monitoring & health | `src/monitor.py`, `scripts/health_check.sh`, `reports/dashboard.html` |

### Project option levels
1. **Basic** – `--cities "Mumbai,IN" run`
2. **Standard** – default config (15 cities, scheduled)
3. **Advanced** – alerts + dashboard + health checks (included)
4. **Enterprise** – `Dockerfile`, `docker-compose.yml`, systemd unit; DB access is isolated in `database.py` so swapping to PostgreSQL means changing one module (see `docs/DEPLOYMENT.md`).

## Configuration

`.env` (see `.env.example`): `OWM_API_KEY`, `WEATHER_DB_PATH`, `COLLECTION_INTERVAL_MINUTES`, `LOG_LEVEL`, optional `CITIES`.
Alert thresholds live in `config/thresholds.json` (defaults: >30 °C, <5 °C, >75 % humidity, >15 m/s wind, >10 mm/h rain).
**API keys are only read from the environment / `.env` and are redacted from logs.**

## Testing

```bash
python -m pytest -q        # 38 tests, < 1 s, no network needed
```
See `docs/TESTING.md`.

## Screenshots

Terminal output captured from real runs is in `docs/SAMPLE_OUTPUT.md`; open `reports/dashboard.html` in a browser for the dashboard.
Add your own screenshots to `docs/screenshots/` before submitting if your rubric requires images.

## Docs index
`docs/ARCHITECTURE.md` · `docs/DATABASE_SCHEMA.md` · `docs/API_GUIDE.md` · `docs/ETL_WORKFLOW.md` · `docs/TESTING.md` · `docs/TROUBLESHOOTING.md` · `docs/DEPLOYMENT.md` · `docs/SAMPLE_OUTPUT.md`

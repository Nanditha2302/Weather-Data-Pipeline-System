# Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `OWM_API_KEY is not set` | create `.env` from `.env.example`, or use `--demo` |
| `Invalid API key (HTTP 401)` | key typo, or key created < ~2 h ago |
| `City not found: X` | use `City,CC` and the spelling OpenWeatherMap uses (e.g. `Bengaluru,IN`); test the name with the curl command in `docs/API_GUIDE.md` |
| Frequent HTTP 429 | too many cities/too short interval; raise `request_delay_s`, `COLLECTION_INTERVAL_MINUTES` |
| `database is locked` | another process holds a write lock for > 30 s; WAL mode is on, so readers are fine. Check for stuck processes |
| Health = DEGRADED "never run" | run `python -m src.main run` once |
| Health = UNHEALTHY "freshness" | scheduler stopped or API down – check `logs/pipeline.log`, `systemctl status` / `docker logs` |
| Coverage < 100 % | see `SELECT * FROM data_quality_issues ORDER BY issue_id DESC LIMIT 20;` |
| Emoji garbled on Windows console | `chcp 65001` (the CLI already forces UTF-8 output) |
| Analyses show nothing | no data yet: run a few collections or `seed-demo` |
| Duplicates counted every run | normal if the API returns the same observation `dt` twice within your polling interval |

Logs: `logs/pipeline.log` (rotating, 2 MB × 5). Raise detail with `LOG_LEVEL=DEBUG`.
Quick DB look: `sqlite3 database/weather_data.db "select * from pipeline_runs order by run_id desc limit 5;"`

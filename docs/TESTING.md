# Testing

```bash
python -m pytest -q            # all 38 tests, no network
python -m pytest tests/test_etl.py -v
```

| File | Covers |
|---|---|
| `test_validators.py` | valid record, range, missing, NaN/str, future & unparseable timestamp, spike rule |
| `test_database.py` | tables exist, idempotent upserts, normalised conditions, duplicate skip, FK + CHECK enforcement, backup rotation |
| `test_api_client.py` | success, retry/backoff, `Retry-After`, 401 (no retry), 404, timeout exhaustion, key redaction, missing key |
| `test_etl.py` | transform, full run, duplicates, rejects logged, one-city failure → `partial`, total failure → `failed`, alerts, spike warning |
| `test_analytics_monitor.py` | all 5 analyses, alert rules, report/CSV/dashboard, health states & exit codes, scheduler resilience, backfill isolation |

Sample result: `38 passed in 0.4s`.

Bugs found by the tests during development (kept as regression tests): `INSERT OR IGNORE` silently swallowed CHECK violations as "duplicates" – replaced with `ON CONFLICT DO NOTHING`; backfill runs inflated the 24 h coverage metric – fixed with `run_type`.

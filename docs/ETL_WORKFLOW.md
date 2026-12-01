# ETL workflow

```
 cities (config) ──► EXTRACT ──► TRANSFORM ──► VALIDATE ──► LOAD ──► ALERTS
                     per city    flatten,       rules +      upsert    thresholds
                     try/except  normalise      spike warn   city,     → alerts
                                                             condition,
                                                             reading
```

1. **Start** – insert `pipeline_runs` row (`running`).
2. **Extract** – call API for each city; failures become `(city, None, error)` – never exceptions.
3. **Transform** – `transform()` flattens JSON → record dict. Missing/odd keys raise `TransformError` → logged as `malformed_payload`, record rejected.
4. **Validate** – `validate_record()` checks required fields, numeric type/NaN, physical ranges, timestamp not in the future. Any issue → record rejected and every issue logged. A *soft* check flags temperature jumps > 15 °C within 3 h (loaded but logged as `temperature_spike`).
5. **Load** – upsert city → get-or-create condition → insert reading (`ON CONFLICT DO NOTHING`). Duplicates are counted, not errors.
6. **Alerts** – for each newly loaded reading compare to `config/thresholds.json`; write to `alerts`.
7. **Finish** – status: `success` (all good) · `partial` (some rejected/failed) · `failed` (nothing loaded, or unexpected exception → rolled back). Counters stored on the run row.

### Data-quality rules
| Rule | Action |
|---|---|
| Required fields present | reject |
| temperature −90…60 °C, humidity 0…100, pressure 850…1090 hPa, wind 0…120 m/s, rain 0…500 mm | reject |
| NaN / non-numeric | reject |
| `observed_at` > now + 10 min | reject |
| Duplicate `(city, observed_at)` | skip (counted) |
| Temperature spike | warn, load |

Data coverage (24 h) = (loaded + duplicate) ÷ cities requested over *collect* runs.

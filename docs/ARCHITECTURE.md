# Architecture

```mermaid
flowchart LR
    OWM[(OpenWeatherMap API)] -->|HTTPS JSON| C[api_client.py<br/>retry + backoff]
    SIM[simulator.py<br/>offline mode] -.-> E
    C --> E[Extract]
    E --> T[Transform<br/>flatten + normalise]
    T --> V[Validate<br/>validators.py]
    V -->|valid| L[Load<br/>database.py]
    V -->|invalid| Q[(data_quality_issues)]
    L --> DB[(SQLite)]
    L --> A[alerts.py] --> DB
    DB --> AN[analytics.py] --> R[reporter.py<br/>txt / csv]
    DB --> M[monitor.py<br/>health + dashboard]
    S[scheduler.py] -->|every N min| E
```

## Design decisions
| Decision | Reason |
|---|---|
| One failing city never aborts a run | `extract()` catches per city; failures are logged to `data_quality_issues` |
| All DB writes for a run share one transaction | partial writes impossible; an unexpected crash rolls back and the run is marked `failed` |
| `pipeline_runs` row written *before* work starts | a crash leaves a visible `running` row instead of silence |
| Idempotent loads (`UNIQUE(city_id, observed_at)` + `ON CONFLICT DO NOTHING`) | re-running or overlapping runs cannot create duplicates; only real duplicates are skipped, constraint violations still raise |
| Timestamps stored in UTC; city UTC offset stored on `cities` | analyses by *local* hour (peak temperature) stay correct |
| Validation before load, plus DB `CHECK`s | defence in depth |
| Backfill runs flagged `run_type='backfill'` | historical loads don't distort health/coverage metrics |
| Simulator emits the real API's JSON shape | the whole pipeline is testable offline with zero mocking of internals |
| No pandas/numpy/schedule dependencies | tiny install; stats helpers are ~20 lines |

## Module responsibilities
See the table in `README.md`. Data flows one way: `api_client → etl_pipeline → database → analytics/reporter/monitor`.

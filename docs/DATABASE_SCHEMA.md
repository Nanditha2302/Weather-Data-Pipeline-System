# Database schema (SQLite, 3NF)

```mermaid
erDiagram
    cities ||--o{ weather_data : "has readings"
    weather_conditions ||--o{ weather_data : "describes"
    cities ||--o{ alerts : "triggers"
    weather_data ||--o{ alerts : "caused by"
    pipeline_runs ||--o{ data_quality_issues : "logs"

    cities {
        int city_id PK
        text city_name
        text country
        real latitude
        real longitude
        int timezone_offset_s
        timestamp created_at
    }
    weather_conditions {
        int condition_id PK
        text condition_name UK
    }
    weather_data {
        int record_id PK
        int city_id FK
        int condition_id FK
        timestamp observed_at
        real temperature_c
        int humidity
        real pressure_hpa
        real wind_speed_mps
        real rainfall_mm
        timestamp collected_at
    }
    pipeline_runs {
        int run_id PK
        text run_type
        timestamp started_at
        timestamp finished_at
        text status
        int cities_requested
        int records_loaded
        int records_duplicate
        int records_rejected
        int records_failed
        text error_message
    }
    alerts {
        int alert_id PK
        int city_id FK
        int record_id FK
        text alert_type
        text message
        real value
        real threshold
        timestamp created_at
    }
    data_quality_issues {
        int issue_id PK
        int run_id FK
        text city_query
        text issue_type
        text details
        timestamp created_at
    }
```

## Normalisation notes
* **1NF** – atomic columns, no repeating groups.
* **2NF/3NF** – city attributes (name, country, coordinates, timezone) live only in `cities`; condition text lives only in `weather_conditions`; `weather_data` holds just measurements plus foreign keys. No transitive dependencies.
* **Keys** – `UNIQUE(city_name, country)` on cities; `UNIQUE(city_id, observed_at)` on readings (the natural key; makes loads idempotent).
* **Constraints** – humidity 0–100, lat/lon bounds, run status enum, foreign keys enforced (`PRAGMA foreign_keys=ON` on every connection).
* **Indexes** – `(city_id, observed_at)` for per-city time queries, `observed_at` for time-range scans, `alerts.created_at`.

## Useful queries
```sql
-- latest reading per city
SELECT c.city_name, w.temperature_c, w.observed_at
FROM weather_data w JOIN cities c USING(city_id)
WHERE w.record_id = (SELECT record_id FROM weather_data WHERE city_id = w.city_id
                     ORDER BY observed_at DESC LIMIT 1);

-- daily mean temperature, last 30 days
SELECT date(observed_at) d, ROUND(AVG(temperature_c),2) FROM weather_data
WHERE observed_at >= date('now','-30 day') GROUP BY d;

-- why were records rejected today?
SELECT issue_type, COUNT(*) FROM data_quality_issues WHERE created_at >= date('now') GROUP BY 1;
```
Browse visually with *DB Browser for SQLite*.

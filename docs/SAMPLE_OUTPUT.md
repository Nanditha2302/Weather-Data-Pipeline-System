# Sample output (captured from real runs of this project)

> Data in these samples is **simulated** (`--demo` / `seed-demo`) because the build environment had no OpenWeatherMap key or internet access. The code path is identical to live mode.

## `python -m src.main report`
```
WEATHER DATA PIPELINE SYSTEM
=============================================

📊 SYSTEM STATUS: RUNNING
⏰ Last Run: 2026-12-01 04:58:24 UTC
✅ Status: Successful
📈 Records Processed: 15 of 15 cities

🌤️ CURRENT WEATHER SNAPSHOT:
---------------------------------
📍 Ahmedabad: 22.64°C, 47% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Bengaluru: 22.52°C, 64% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Bhopal: 20.7°C, 47% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Chennai: 25.66°C, 75% humidity, Scattered clouds  [2026-12-01 04:58:24 UTC]
📍 Delhi: 16.4°C, 48% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Guntur: 26.33°C, 60% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Hyderabad: 22.32°C, 52% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Jaipur: 18.43°C, 44% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Kochi: 27.21°C, 76% humidity, Scattered clouds  [2026-12-01 04:58:24 UTC]
📍 Kolkata: 23.66°C, 64% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Lucknow: 18.21°C, 55% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Mumbai: 26.18°C, 64% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Nagpur: 21.87°C, 47% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Pune: 21.49°C, 55% humidity, Clear sky  [2026-12-01 04:58:24 UTC]
📍 Visakhapatnam: 26.21°C, 69% humidity, Scattered clouds  [2026-12-01 04:58:24 UTC]

📅 ALERTS (last 24h):
• High humidity alert: Kochi (76% > 75% threshold)
  (2 alert events total)

📊 DATABASE STATISTICS:
• Total records: 131,625
• Cities tracked: 15
• Data range: 2025-11-30 16:00:00 → 2026-12-01 04:58:24
• Data coverage (24h): 97.0%
• Runs (24h): 3  | partial/failed: 1
• Last error: None

🔄 NEXT SCHEDULED RUN: 2026-12-01 05:58:24 UTC


HISTORICAL ANALYSIS
=============================================

1) Highest average temperature (top 5):
   1. Chennai: 28.15°C (max 39.4°C)
   2. Guntur: 27.66°C (max 40.2°C)
   3. Visakhapatnam: 26.66°C (max 38.0°C)
   4. Kochi: 26.66°C (max 36.3°C)
   5. Mumbai: 26.65°C (max 37.5°C)

2) 30-day temperature trend (°C/day, + = warming):
   Lucknow         +0.010  (net +0.2°C over window)
   Nagpur          +0.009  (net +0.4°C over window)
   Delhi           +0.008  (net +0.1°C over window)
   Visakhapatnam   +0.006  (net +0.2°C over window)
   Jaipur          +0.005  (net +0.3°C over window)
   Bhopal          +0.005  (net +0.3°C over window)
   Chennai         +0.003  (net +0.1°C over window)
   Kolkata         +0.003  (net -0.0°C over window)
   Ahmedabad       +0.002  (net +0.2°C over window)
   Mumbai          +0.002  (net +0.1°C over window)
   Pune            +0.000  (net -0.3°C over window)
   Hyderabad       +0.000  (net +0.2°C over window)
   Guntur          +0.000  (net +0.2°C over window)
   Bengaluru       -0.001  (net +0.2°C over window)
   Kochi           -0.002  (net -0.5°C over window)

3) Humidity vs rainfall (Pearson r):
   Chennai         r = 0.286  (n=8,775)
   Mumbai          r = 0.283  (n=8,775)
   Visakhapatnam   r = 0.282  (n=8,775)
   Kolkata         r = 0.278  (n=8,775)
   ALL CITIES      r = 0.256  (n=131,625)

4) Seasonal extremes (most extreme first):
   Monsoon       range 30.1°C (min 8.9 / max 39.0), max rain 21.3 mm/h, hottest: Nagpur
   Summer        range 23.8°C (min 18.5 / max 42.3), max rain 18.1 mm/h, hottest: Nagpur
   Winter        range 26.7°C (min 8.9 / max 35.6), max rain 15.0 mm/h, hottest: Chennai
   Post-monsoon  range 24.4°C (min 8.1 / max 32.5), max rain 15.7 mm/h, hottest: Kochi

5) Peak temperature hour (local time):
   Ahmedabad       15:00  (avg 31.68°C)
   Bengaluru       14:00  (avg 27.62°C)
   Bhopal          15:00  (avg 29.66°C)
   Chennai         14:00  (avg 33.24°C)
   Delhi           14:00  (avg 29.13°C)
   Guntur          14:00  (avg 32.62°C)
   Hyderabad       15:00  (avg 30.18°C)
   Jaipur          14:00  (avg 29.64°C)
   Kochi           14:00  (avg 31.63°C)
   Kolkata         14:00  (avg 30.64°C)
   Lucknow         14:00  (avg 29.63°C)
   Mumbai          15:00  (avg 31.66°C)
   Nagpur          14:00  (avg 31.11°C)
   Pune            15:00  (avg 29.08°C)
   Visakhapatnam   15:00  (avg 31.63°C)

```

## `python -m src.main health`
```
HEALTH: DEGRADED  (checked 2026-12-01 04:58:24 UTC)
  ✅ database         weather_data.db reachable (23.66 MB)
  ✅ last_run         run 16 success
  ✅ freshness        last successful run 0 min ago (limit 150)
  ⚠️  error_rate_24h   1/3 runs partial/failed
  ✅ coverage_24h     97.0% of city fetches succeeded
```

## `python -m src.main query Guntur --limit 3`
```
observed_at (UTC)      temp  hum   press  wind  rain  condition
2026-12-01 04:58:24   26.33   60  1006.0  2.11   0.0  clear sky
2026-12-01 04:58:23   26.17   53  1003.7  2.55   0.0  clear sky
2026-12-01 04:00:00   24.42   59  1004.5  1.09   0.0  clear sky
```

## Pipeline log excerpt (includes a handled failure)
```
2026-12-01 04:58:23,657 | INFO     | weather.etl | Run 13 success: loaded=1815 dup=0 rejected=0 failed=0 (0.09s)
2026-12-01 04:58:23,795 | INFO     | weather.etl | Run 14 success: loaded=15 dup=0 rejected=0 failed=0 (0.01s)
2026-12-01 04:58:23,930 | ERROR    | weather.etl | Extract failed for Atlantis,IN: City not found: Atlantis,IN
2026-12-01 04:58:23,936 | INFO     | weather.etl | Run 15 partial: loaded=0 dup=2 rejected=0 failed=1 (0.01s)
2026-12-01 04:58:24,067 | INFO     | weather.etl | Run 16 success: loaded=15 dup=0 rejected=0 failed=0 (0.01s)
```

## `pytest`
```
......................................                                   [100%]
38 passed in 0.39s
```

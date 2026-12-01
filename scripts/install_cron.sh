#!/usr/bin/env bash
# Alternative to the built-in scheduler: install cron entries (hourly ETL, daily report+backup, 15-min health).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$(command -v python3)"
( crontab -l 2>/dev/null | grep -v "weather_pipeline_managed" || true
  echo "0 * * * *   cd $ROOT && $PY -m src.main run          >> logs/cron.log 2>&1 # weather_pipeline_managed"
  echo "5 6 * * *   cd $ROOT && $PY -m src.main report --csv  >> logs/cron.log 2>&1 # weather_pipeline_managed"
  echo "30 2 * * *  cd $ROOT && $PY -m src.main backup        >> logs/cron.log 2>&1 # weather_pipeline_managed"
  echo "*/15 * * * * cd $ROOT && $PY -m src.main dashboard    >> logs/cron.log 2>&1 # weather_pipeline_managed"
) | crontab -
echo "Cron entries installed. View with: crontab -l"

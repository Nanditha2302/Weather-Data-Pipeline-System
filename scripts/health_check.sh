#!/usr/bin/env bash
# Exit 0 = healthy, 1 = degraded, 2 = unhealthy. Wire into cron/Nagios/UptimeRobot/Docker HEALTHCHECK.
cd "$(dirname "$0")/.."
python3 -m src.main health

#!/usr/bin/env bash
# One ETL run. Usage: scripts/run_pipeline.sh [--demo]
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m src.main "$@" run

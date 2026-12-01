#!/usr/bin/env bash
# Online-safe SQLite backup (keeps the 7 newest copies in database/backups/)
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m src.main backup

#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
exec "${REPORTING_PYTHON:-python3}" -B "$HERE/run_saved_results.py" "$@"

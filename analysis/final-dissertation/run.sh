#!/usr/bin/env bash
set -euo pipefail
ANALYSIS_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_DIR="$(cd -- "$ANALYSIS_DIR/../.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
export LC_ALL=C.UTF-8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
PYTHON_BIN="${ANALYSIS_PYTHON:-$REPOSITORY_DIR/.venv/bin/python}"
R_SCRIPT="${ANALYSIS_RSCRIPT:-$ANALYSIS_DIR/runtime/bin/Rscript}"
if [[ ! -x "$R_SCRIPT" ]]; then R_SCRIPT="$(command -v Rscript)"; fi
"$PYTHON_BIN" -B -u "$ANALYSIS_DIR/scripts/export.py"
"$R_SCRIPT" "$ANALYSIS_DIR/scripts/analysis.R" "$ANALYSIS_DIR"
"$PYTHON_BIN" -B -u "$ANALYSIS_DIR/scripts/validate.py"
"$PYTHON_BIN" -B "$ANALYSIS_DIR/scripts/report.py"
"$PYTHON_BIN" -B "$ANALYSIS_DIR/scripts/validate.py" --reporting-only
"$PYTHON_BIN" -B "$ANALYSIS_DIR/scripts/seal.py"
printf 'Analysis, figures and independent validation complete: %s\n' "$ANALYSIS_DIR"

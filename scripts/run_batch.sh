#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
python3 - <<'PY'
from pathlib import Path
from harness import batch_profiles
ok = batch_profiles.run_batch()
Path("data/runs/batch.log").write_text("BATCH_PASS\n" if ok else "BATCH_FAIL\n", encoding="utf-8")
raise SystemExit(0 if ok else 1)
PY

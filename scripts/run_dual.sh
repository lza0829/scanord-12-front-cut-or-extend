#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
python3 - <<'PY'
from pathlib import Path
from harness import dual_slot
ok = dual_slot.run_dual()
Path("data/runs/dual.log").write_text("DUAL_PASS\n" if ok else "DUAL_FAIL\n", encoding="utf-8")
raise SystemExit(0 if ok else 1)
PY

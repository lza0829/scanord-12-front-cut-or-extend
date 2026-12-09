#!/bin/sh
# 邻签禁串：双线程并行探测槽甲/槽乙，失败即退出
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"
python3 - <<'PY'
from pathlib import Path
from harness import dual_slot
ok = dual_slot.run_dual()
Path("data/runs/neighbor.log").write_text(
    "NEIGHBOR_PASS\n" if ok else "NEIGHBOR_FAIL\n", encoding="utf-8"
)
raise SystemExit(0 if ok else 1)
PY

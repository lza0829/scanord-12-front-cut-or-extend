#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

# 无 root 的本地容器把 iverilog/yosys 解包在 /tmp/toolchain/bin 时自动接入；
# 标准环境（含 Dockerfile.api 的 apt 安装）没有该目录，此段为 no-op。
if [ -d /tmp/toolchain/bin ]; then
  export PATH="/tmp/toolchain/bin:$PATH"
fi

sh scripts/run_sim.sh
sh scripts/run_mid.sh
sh scripts/run_porch.sh
sh scripts/run_synth.sh
sh scripts/run_dual.sh
sh scripts/run_batch.sh
# 前肩归类单列闸：RTL 双核两面 + Python 交付验收（含冷启动/邻路起点）+ 单元测试。
sh scripts/run_front.sh
python3 -c "from harness import suite; raise SystemExit(0 if suite.run_suite()['ok'] else 1)"

grep -q "SIM_SUITE_PASS" "$OUT/sim.log"
grep -q "XY_PASS" "$OUT/xy.log"
grep -q "MID_PASS" "$OUT/mid.log"
grep -q "PORCH_PASS" "$OUT/porch.log"
grep -q "SYNTH_PASS" "$OUT/synth.log"
grep -q "DUAL_PASS" "$OUT/dual.log"
grep -q "BATCH_PASS" "$OUT/batch.log"
grep -q "FRONT_RTL_PASS" "$OUT/front_rtl.log"
grep -q "FRONT_CLASS_PASS" "$OUT/front_accept.log"
grep -q "^OK" "$OUT/front_unittest.log"
grep -q "FRONT_SUITE_PASS" "$OUT/front_accept.log"

echo "ALL_CONJ_PASS"

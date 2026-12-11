#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

# 同 run_conj.sh：接入无 root 本地工具链（若存在），标准/Docker 环境下为 no-op。
if [ -d /tmp/toolchain/bin ]; then
  export PATH="/tmp/toolchain/bin:$PATH"
fi

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

# 1) 前肩归类 RTL：叶子真值表 + cut/extend 双核 3000 拍监控。
iverilog -g2012 -I rtl -o "$OUT/tb_front_class.vvp" $RTL tb/tb_front_class.v
vvp "$OUT/tb_front_class.vvp" 2>&1 | tee "$OUT/front_rtl.log"
grep -q "FRONT_RTL_PASS" "$OUT/front_rtl.log"

# 2) Python 交付验收：两面互斥/零样同值/CLI 冷启动/邻路起点/页面载荷。
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python3 scripts/verify_front_class.py 2>&1 | tee "$OUT/front_accept.log"
grep -q "FRONT_CLASS_PASS" "$OUT/front_accept.log"

# 3) 前肩归类单元测试（stdlib unittest）。
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" python3 -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tee "$OUT/front_unittest.log"
grep -q "^OK" "$OUT/front_unittest.log"

echo "FRONT_SUITE_PASS" | tee -a "$OUT/front_accept.log"

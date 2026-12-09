#!/bin/sh
# 编译空桩钩子进顶层，并跑邻签双核激励
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

iverilog -g2012 -I rtl -o "$OUT/tb_neighbor_dual.vvp" $RTL tb/tb_neighbor_dual.v
vvp "$OUT/tb_neighbor_dual.vvp" | tee "$OUT/hooks.log"
grep -q "NEIGHBOR_PASS" "$OUT/hooks.log"
echo "HOOKS_PASS" | tee -a "$OUT/hooks.log"

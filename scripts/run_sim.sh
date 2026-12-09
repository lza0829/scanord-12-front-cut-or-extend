#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

iverilog -g2012 -I rtl -o "$OUT/tb_scan_core.vvp" $RTL tb/tb_scan_core.v
vvp "$OUT/tb_scan_core.vvp" | tee "$OUT/sim.log"
grep -q "TB_PASS" "$OUT/sim.log"

iverilog -g2012 -I rtl -o "$OUT/tb_pixel_xy.vvp" $RTL tb/tb_pixel_xy.v
vvp "$OUT/tb_pixel_xy.vvp" | tee "$OUT/xy.log"
grep -q "XY_PASS" "$OUT/xy.log"

echo "SIM_SUITE_PASS" | tee -a "$OUT/sim.log"

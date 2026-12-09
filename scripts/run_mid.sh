#!/bin/sh
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

RTL="rtl/h_beam.v rtl/v_beam.v rtl/active_window.v rtl/sync_form.v rtl/mid_event.v rtl/frame_stamp.v rtl/porch_book.v rtl/front_class.v rtl/spill_guard.v rtl/origin_pick.v rtl/latch_audit.v rtl/scan_core.v"

iverilog -g2012 -I rtl -o "$OUT/tb_mid_rst.vvp" $RTL tb/tb_mid_rst.v
vvp "$OUT/tb_mid_rst.vvp" | tee "$OUT/mid.log"
grep -q "MID_PASS" "$OUT/mid.log"
echo "MID_SUITE_PASS" | tee -a "$OUT/mid.log"

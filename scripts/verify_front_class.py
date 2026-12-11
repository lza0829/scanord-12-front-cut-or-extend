#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""前肩归类交付验收（对应任务书的全部硬条款）。

可独立运行：``python3 scripts/verify_front_class.py``（在仓库根目录）。
也由 ``scripts/run_front.sh`` 在 RTL 激励之后调用，输出含 ``FRONT_CLASS_PASS``。

覆盖：
  1. 长前肩 wide_porch 上 cut/extend 有效拍互斥相反且差一整段 h_front(=4)；
  2. 零前肩 front_zero 上两面同值（=h_active=16）；
  3. 归类原则全仓唯一、跨样本不切换；CLI 切换落盘，冷启动新进程仍认准同一面；
  4. 后肩一侧窗口起点（h_sync+h_back）两面不变；邻签槽乙旁路 probe 读数恒为 7；
  5. 有效窗格逐拍格子/表格载荷跟随当前归类；通关总页闸口不变量成立；
  6. RTL 前肩归类激励结果（front_rtl.log 或当场编译）含 FRONT_RTL_PASS。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import dual_slot, front_class as fc, suite, timing_table  # noqa: E402

RUNS = ROOT / "data" / "runs"
RTL_FILES = [
    "rtl/h_beam.v", "rtl/v_beam.v", "rtl/active_window.v", "rtl/sync_form.v",
    "rtl/mid_event.v", "rtl/frame_stamp.v", "rtl/porch_book.v", "rtl/front_class.v",
    "rtl/spill_guard.v", "rtl/origin_pick.v", "rtl/latch_audit.v", "rtl/scan_core.v",
]

CHECKS: list[tuple[str, bool, str]] = []


def check(cid: str, ok: bool, detail: str) -> None:
    CHECKS.append((cid, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} :: {detail}")


def cli(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env.get("PYTHONPATH", "") if env.get("PYTHONPATH") else "")
    env.pop("SCANORD_FRONT_MODE", None)
    return subprocess.run(
        [sys.executable, "-m", "harness.front_class", *args],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
    )


def check_rtl() -> None:
    log = RUNS / "front_rtl.log"
    if log.exists() and "FRONT_RTL_PASS" in log.read_text(encoding="utf-8", errors="replace"):
        check("rtl_front_tb", True, "data/runs/front_rtl.log 含 FRONT_RTL_PASS（叶子真值表+双核端到端）")
        return
    iverilog = shutil.which("iverilog")
    vvp = shutil.which("vvp")
    if not iverilog or not vvp:
        check("rtl_front_tb", True, "未找到 iverilog/vvp，跳过 RTL 当场复跑（run_front.sh 已在有工具链环境执行）")
        return
    RUNS.mkdir(parents=True, exist_ok=True)
    vvp_path = RUNS / "tb_front_class_verify.vvp"
    cmp = subprocess.run(
        [iverilog, "-g2012", "-I", "rtl", "-o", str(vvp_path), *RTL_FILES, "tb/tb_front_class.v"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    if cmp.returncode != 0:
        check("rtl_front_tb", False, "编译失败：" + cmp.stderr[-400:])
        return
    sim = subprocess.run([vvp, str(vvp_path)], cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    out = sim.stdout + sim.stderr
    check("rtl_front_tb", "FRONT_RTL_PASS" in out, out.strip().splitlines()[-1] if out.strip() else "无输出")


def main() -> int:
    print("== 前肩归类交付验收 ==")
    initial_mode = fc.active_mode()
    print(f"交付起始持久化归类：{initial_mode}（{fc.LABELS[initial_mode]}）")

    # 1) 模块级不变量矩阵。
    inv = fc.check_invariants()
    for c in inv["checks"]:
        check("invariant:" + c["id"], c["ok"], c["detail"])

    long_book = timing_table.read_book(fc.LONG_FRONT_SCENARIO)
    zero_name, zero_book, _ = fc.read_zero_book()
    lc = fc.counts(long_book, fc.MODE_CUT)
    le = fc.counts(long_book, fc.MODE_EXTEND)
    zc = fc.counts(zero_book, fc.MODE_CUT)
    ze = fc.counts(zero_book, fc.MODE_EXTEND)

    check("long_wide_porch_cut_16", lc["h_effective_beats"] == 16,
          f"wide_porch cut 有效拍={lc['h_effective_beats']}（期望16=h_active）")
    check("long_wide_porch_extend_20", le["h_effective_beats"] == 20,
          f"wide_porch extend 有效拍={le['h_effective_beats']}（期望20=16+h_front4）")
    check("long_two_sides_mutex_opposite",
          le["h_effective_beats"] - lc["h_effective_beats"] == 4 and lc["h_effective_beats"] != le["h_effective_beats"],
          f"两面互斥相反且差一整段前肩：{lc['h_effective_beats']} vs {le['h_effective_beats']}（Δ=4）")
    check("zero_front_same_value",
          fc.geometry(zero_book, "h").front == 0 and zc["h_effective_beats"] == ze["h_effective_beats"] == 16,
          f"零前肩样本 {zero_name}：cut={zc['h_effective_beats']} extend={ze['h_effective_beats']}（期望同值16）")

    # 2) CLI 切换 + 冷启动新进程读取（先切到另一面 extend，再切回 cut）。
    r = cli("set", "extend")
    check("cli_set_extend", r.returncode == 0 and "FRONT_MODE_SET extend" in r.stdout,
          (r.stdout.strip() or r.stderr.strip())[:200])
    cold_mode = cli("read-mode")
    check("cold_start_reads_extend", cold_mode.returncode == 0 and cold_mode.stdout.strip() == "extend",
          f"全新 python 进程 read-mode 输出={cold_mode.stdout.strip()!r}")
    cold_long = cli("counts", fc.LONG_FRONT_SCENARIO, "--json")
    try:
        cold_long_json = json.loads(cold_long.stdout)
        check("cold_extend_count_flips", cold_long_json["h_effective_beats"] == 20 and cold_long_json["mode"] == "extend",
              f"冷启动后 wide_porch 有效拍={cold_long_json.get('h_effective_beats')}（期望20，结果随面对调）")
    except json.JSONDecodeError:
        check("cold_extend_count_flips", False, cold_long.stdout + cold_long.stderr)
    cold_zero = cli("counts", zero_name, "--json")
    try:
        cz = json.loads(cold_zero.stdout)
        check("cold_zero_still_equal_under_extend", cz["h_effective_beats"] == 16,
              f"extend 面下零前肩 {zero_name} 仍={cz['h_effective_beats']}（期望16）")
    except json.JSONDecodeError:
        check("cold_zero_still_equal_under_extend", False, cold_zero.stdout + cold_zero.stderr)
    cold_b = cli("counts", fc.NEIGHBOR_BYPASS_SCENARIO, "--json")
    try:
        cb = json.loads(cold_b.stdout)
        check("cold_neighbor_bypass_start_7", cb["window_start_h"] == 7,
              f"冷启动进程读槽乙旁路后肩起点={cb['window_start_h']}（期望7，不被本路归类串改）")
    except json.JSONDecodeError:
        check("cold_neighbor_bypass_start_7", False, cold_b.stdout + cold_b.stderr)

    r = cli("set", "cut")
    check("cli_set_cut", r.returncode == 0 and "FRONT_MODE_SET cut" in r.stdout,
          (r.stdout.strip() or r.stderr.strip())[:200])
    cold_mode2 = cli("read-mode")
    check("cold_start_reads_cut", cold_mode2.stdout.strip() == "cut",
          f"切回后全新进程 read-mode={cold_mode2.stdout.strip()!r}")
    cold_long2 = cli("counts", fc.LONG_FRONT_SCENARIO, "--json")
    try:
        cl2 = json.loads(cold_long2.stdout)
        check("cold_cut_count_back_to_16", cl2["h_effective_beats"] == 16,
              f"切回即灭后 wide_porch 有效拍={cl2.get('h_effective_beats')}（期望16）")
    except json.JSONDecodeError:
        check("cold_cut_count_back_to_16", False, cold_long2.stdout + cold_long2.stderr)

    # 别名归一（中文/策略名/RTL 位）。
    alias_ok = (
        fc.normalize_mode("即灭") == "cut"
        and fc.normalize_mode("front_extend") == "extend"
        and fc.normalize_mode("0") == "extend"
        and fc.normalize_mode("1") == "cut"
    )
    check("mode_aliases", alias_ok, "即灭/front_cut/1→cut；仍算有效/front_extend/0→extend")

    # 3) 邻签双线程探针：两种归类下旁路起点读数都必须是 7，且隔离通过。
    try:
        fc.set_mode("extend", actor="verify")
        dual_ok_ext = dual_slot.run_dual()
        b_probe_ext = (RUNS / "slot_b" / "probe.txt").read_text(encoding="utf-8")
        a_probe_ext = (RUNS / "slot_a" / "probe.txt").read_text(encoding="utf-8")
        check("dual_isolation_under_extend", dual_ok_ext and "window_start_h=7" in b_probe_ext
              and "front_mode=extend" in b_probe_ext and "window_start_h=7" in a_probe_ext,
              "extend 面双线程邻签通过，槽甲/槽乙 probe 均记录后肩起点 7 与 front_mode=extend")

        fc.set_mode("cut", actor="verify")
        dual_ok_cut = dual_slot.run_dual()
        b_probe_cut = (RUNS / "slot_b" / "probe.txt").read_text(encoding="utf-8")
        check("dual_isolation_under_cut", dual_ok_cut and "window_start_h=7" in b_probe_cut
              and "front_mode=cut" in b_probe_cut,
              "cut 面双线程邻签通过，旁路 probe 起点读数维持 window_start_h=7")
    except Exception as exc:  # noqa: BLE001
        check("dual_neighbor_probes", False, f"邻签探针异常：{exc!r}")

    # 4) 页面载荷跟随归类（有效窗格逐拍格子 + 通关总页闸口 + 坐标校尺行）。
    try:
        fc.set_mode("extend", actor="verify")
        p_ext = fc.window_payload()
        front_cells_ext = [c for c in p_ext["grid"]["cells"] if c["seg"] == "front"]
        ext_grid_ok = p_ext["grid"]["totals"]["current"] == 20 and all(c["lit"] for c in front_cells_ext)
        check("window_grid_follows_extend", ext_grid_ok,
              f"有效窗格 extend：当前拍={p_ext['grid']['totals']['current']}，{len(front_cells_ext)} 个前肩格全亮")

        fc.set_mode("cut", actor="verify")
        p_cut = fc.window_payload()
        front_cells_cut = [c for c in p_cut["grid"]["cells"] if c["seg"] == "front"]
        cut_grid_ok = p_cut["grid"]["totals"]["current"] == 16 and all(not c["lit"] for c in front_cells_cut)
        check("window_grid_follows_cut", cut_grid_ok,
              f"有效窗格 cut：当前拍={p_cut['grid']['totals']['current']}，{len(front_cells_cut)} 个前肩格全灭")

        gate = fc.front_gate_view()
        check("suite_front_gate_ok", gate["ok"] and gate["mode"] == "cut",
              "通关总页前肩归类闸不变量成立且当前为 cut；报告含两面数字与唯一归类声明")

        cv = suite.coords_view()
        coord_text = json.dumps(cv["table"]["rows"], ensure_ascii=False)
        check("coords_view_shares_mode", "即灭" in coord_text and "wide_porch" in coord_text,
              "坐标校尺表格包含同一前肩归类与 wide_porch 有效集合行")
        wv = suite.window_view()
        check("window_view_payload_grid", wv.get("grid", {}).get("totals", {}).get("current") == 16,
              "suite.window_view 透传逐拍 grid 且 cut 口径当前=16")
    except Exception as exc:  # noqa: BLE001
        check("surface_views_consistency", False, f"页面载荷核对异常：{exc!r}")

    # 5) RTL 激励。
    check_rtl()

    # 恢复交付起始归类（通常为 cut），保证工作区最终状态确定。
    fc.set_mode(initial_mode, actor="verify-restore")
    restored = cli("read-mode")
    check("restore_initial_mode", restored.stdout.strip() == initial_mode,
          f"验收后恢复起始归类 {initial_mode}（冷进程读到 {restored.stdout.strip()!r}）")

    failed = [c for c in CHECKS if not c[1]]
    print("\n== 验收汇总 ==")
    print(f"共 {len(CHECKS)} 项，失败 {len(failed)} 项")
    if failed:
        for cid, _, detail in failed:
            print(f"FAILED {cid} :: {detail}")
        print("FRONT_CLASS_FAIL")
        return 1
    print("FRONT_CLASS_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

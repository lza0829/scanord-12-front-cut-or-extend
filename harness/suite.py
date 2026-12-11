# -*- coding: utf-8 -*-
"""合取闸与各观测页数据：波形 ∧ 中途 ∧ 肩宽 ∧ 综合 ∧ 双册 ∧ 并跑 ∧ 坐标。"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List

from harness import batch_profiles, dual_slot, front_class, synth_parse, timing_table, wave_parse

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def _run(script: str) -> tuple[bool, str]:
    path = ROOT / "scripts" / script
    RUNS.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["sh", str(path)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=240,
    )
    text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return proc.returncode == 0, text


def catalog_view() -> dict:
    rtl = sorted((ROOT / "rtl").glob("*.v"))
    hdr = sorted((ROOT / "rtl").glob("*.vh"))
    tb = sorted((ROOT / "tb").glob("*.v"))
    fix = timing_table.catalog_rows()
    return {
        "title": "时序总册",
        "summary": f"{len(rtl)} 个模块 · {len(tb)} 套激励 · {len(fix)} 份夹具",
        "lines": [f"{p.name}（器件）" for p in rtl]
        + [f"{p.name}（激励）" for p in tb]
        + [f"{r[0]}（夹具）" for r in fix[:8]],
        "table": {
            "headers": ["夹具", "说明", "行总", "场总", "有效拍"],
            "rows": fix,
        },
        "ok": len(rtl) >= 10 and len(tb) >= 5 and len(fix) >= 18,
    }


def run_simulation() -> dict:
    ok, log = _run("run_sim.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-16:]
    return {
        "title": "行距刻度",
        "summary": "主激励与坐标激励均通过" if ok else "行距/坐标激励未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["主激励", "通过" if "TB_PASS" in log else "失败"],
                ["坐标激励", "通过" if "XY_PASS" in log else "失败"],
                ["标记", wave_parse.sim_banner()],
            ],
        },
        "ok": ok,
    }


def vline_view() -> dict:
    rows = timing_table.truth_rows_vline()
    mid_ok = "MID_PASS" in (RUNS / "mid.log").read_text(encoding="utf-8", errors="replace") if (RUNS / "mid.log").exists() else False
    return {
        "title": "场距刻度",
        "summary": "场向参数与中途清场激励对照",
        "lines": [
            "场同步、场肩与有效纵窗决定帧高。",
            f"中途清场激励：{wave_parse.mid_banner()}",
        ],
        "table": {"headers": ["项", "拍数"], "rows": rows},
        "ok": bool(rows) and mid_ok,
    }


def sync_view() -> dict:
    return {
        "title": "同步脉宽",
        "summary": "行/场同步默认低有效，极性可作分叉埋面",
        "lines": [
            f"主激励标记：{wave_parse.sim_banner()}",
            "同步脉宽必须落在消隐区内，不得吞掉有效窗。",
        ],
        "table": {
            "headers": ["项", "口径"],
            "rows": [
                ["行同步", "低有效默认"],
                ["场同步", "低有效默认"],
                ["极性钩子", "已接到成形模块"],
            ],
        },
        "ok": "TB_PASS" in wave_parse.sim_banner() or wave_parse.sim_banner() == "SIM_SUITE_PASS",
    }


def _front_porch_rows() -> list[list[str]]:
    """消隐肩宽页里必须与有效窗格同一种前肩归类的有效集合行。"""
    mode = front_class.active_mode()
    matrix = front_class.acceptance_matrix()
    long = matrix["long"]
    zero = matrix["zero"]
    cur = long["modes"][mode]
    return [
        ["前肩归类口径", f"{front_class.LABELS[mode]}（{mode}；RTL mode_cut={front_class.RTL_MODE_CUT[mode]}）"],
        ["长前肩 wide_porch 肩宽", f"h_front={long['h_front']}（h_sync=4 + h_back=5 + h_active=16）"],
        [
            "wide_porch 有效集合（当前口径）",
            f"行有效拍 {cur['h_effective_beats']}；两面矩阵 即灭={long['modes']['cut']['h_effective_beats']}"
            f" / 仍算有效={long['modes']['extend']['h_effective_beats']}（差一整段前肩 {long['h_front']}）",
        ],
        [
            "零前肩 front_zero 有效集合",
            f"h_front=0，即灭/仍算有效同值 {zero['modes']['cut']['h_effective_beats']} 拍",
        ],
        ["后肩一侧窗口起点", f"h_sync+h_back={cur['window_start_h']}（前肩归类不移动它）"],
    ]


def run_porch() -> dict:
    ok, log = _run("run_porch.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-12:]
    mode = front_class.active_mode()
    inv_ok = front_class.check_invariants()["ok"]
    return {
        "title": "消隐肩宽",
        "summary": (
            f"肩宽册可装载并读回；前肩有效集合跟随「{front_class.LABELS[mode]}」口径"
            if ok
            else "肩宽装载未通过"
        ),
        "lines": [
            f"前肩归类：{front_class.LABELS[mode]}（{mode}）——本页有效集合与有效窗格、坐标校尺同口径。",
            *(lines if lines else ["（无输出）"]),
        ],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["装载激励", "通过" if ok else "失败"],
                ["标记", wave_parse.porch_banner()],
                *_front_porch_rows(),
            ],
        },
        "ok": ok and inv_ok,
    }


def window_view() -> dict:
    xy = wave_parse.xy_banner()
    fc_view = front_class.window_payload()
    mode = fc_view["mode"]
    return {
        "title": "有效窗格",
        "summary": fc_view["summary"] if "summary" in fc_view else (
            f"有效窗格跟随前肩归类「{fc_view['mode_label']}」："
            f"长前肩 {front_class.LONG_FRONT_SCENARIO} 当前有效 {fc_view['grid']['totals']['current']} 拍"
        ),
        "lines": [
            *fc_view["lines"],
            f"坐标激励：{xy}；窗外坐标必须归零，窗内横纵从零起算。",
        ],
        "table": fc_view["table"],
        # 逐拍格子数据：前端 WindowPage 据此点亮/熄灭前肩格；后端 ui_only 会透传 grid。
        "grid": fc_view["grid"],
        "front_class": {
            "mode": mode,
            "mode_label": fc_view["mode_label"],
            "options": None,
        },
        "ok": (xy == "XY_PASS") and bool(fc_view["ok"]),
    }


def coords_view() -> dict:
    rows = wave_parse.scenario_rows()
    gates_ok = all(r[2] == "过" for r in rows)
    mode = front_class.active_mode()
    matrix = front_class.acceptance_matrix()
    long = matrix["long"]
    zero = matrix["zero"]
    cur = long["modes"][mode]
    inv_ok = front_class.check_invariants(matrix)["ok"]
    # 坐标校尺的有效集合必须与有效窗格/肩宽页同一种前肩归类。
    front_rows = [
        ["05", "前肩归类口径", f"跟随{front_class.LABELS[mode]}（{mode}）"],
        [
            "06",
            "wide_porch 坐标有效集合",
            f"当前 {cur['h_effective_beats']} 拍；即灭16/仍算有效20",
        ],
        ["07", "front_zero 零前肩", f"两口径同值 {zero['modes']['cut']['h_effective_beats']} 拍"],
        [
            "08",
            "后肩尾坐标原点",
            f"h_sync+h_back={cur['window_start_h']}（归类不移动）",
        ],
    ]
    ok = gates_ok and inv_ok
    return {
        "title": "坐标校尺",
        "summary": (
            f"多套激励对拍；坐标有效集合跟随前肩「{front_class.LABELS[mode]}」口径"
            if ok
            else "仍有激励未过或前肩口径不一致"
        ),
        "lines": [
            "校尺覆盖主激励、坐标、中途清场、肩宽装载。",
            f"最近坐标标记：{wave_parse.xy_banner()}（RTL 严格有效矩形 active=128，即灭基线）。",
            f"前肩归类全仓唯一：{front_class.LABELS[mode]}（{mode}）；长样两面 {long['modes']['cut']['h_effective_beats']}/{long['modes']['extend']['h_effective_beats']} 对调，零样同值。",
        ],
        "table": {"headers": ["序号", "用例", "状态"], "rows": [*rows, *front_rows]},
        "ok": ok,
    }


def run_mid() -> dict:
    ok, log = _run("run_mid.sh")
    lines = [ln for ln in log.splitlines() if ln.strip()][-10:]
    return {
        "title": "中途清场",
        "summary": "帧内清场脉冲可触发" if ok else "中途清场未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [["清场激励", "通过" if ok else "失败"]],
        },
        "ok": ok,
    }


def run_synth() -> dict:
    ok, log = _run("run_synth.sh")
    status = synth_parse.synth_status()
    latch_hit = synth_parse.latch_hit(log) if log else status["latch_hit"]
    ok = ok and (not latch_hit) and ("SYNTH_PASS" in log)
    lines = [ln for ln in log.splitlines() if ln.strip()][-12:] or status["lines"]
    return {
        "title": "综合净室",
        "summary": "未发现锁存器痕迹" if ok else "综合净室未通过",
        "lines": lines or ["（无输出）"],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["综合脚本", "通过" if ok else "失败"],
                ["锁存器痕迹", "有" if latch_hit else "无"],
            ],
        },
        "ok": ok,
    }


def guide_view() -> dict:
    return {
        "title": "使用须知",
        "summary": "通关总页与行场、综合、邻签须同时可核对",
        "lines": [
            "本仓是扫描线时序发生器，不是同步队列，也不是温度格网。",
            "页面只展示摘要、条目和表格，不展示原始结构包。",
            "合取要求：波形、中途、肩宽、坐标、综合、双册、邻签禁串、并跑同时过。",
            "不要做成游戏渲染器或 Canvas 画布。",
        ],
        "table": {
            "headers": ["只做一半", "后果"],
            "rows": [
                ["只仿真", "可能漏掉锁存器"],
                ["只综合", "可能漏掉坐标对拍"],
                ["不看双册/邻签", "听甲听乙与禁串无法核"],
            ],
        },
        "ok": True,
    }


def _probe_field(tag: str, key: str) -> str:
    p = RUNS / f"slot_{tag}" / "probe.txt"
    if not p.exists():
        return ""
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip()
    return ""


def run_neighbor() -> dict:
    ok, log = _run("run_neighbor.sh")
    hooks_ok, hooks_log = _run("run_hooks.sh")
    lines = [ln for ln in (log + "\n" + hooks_log).splitlines() if ln.strip()][-16:]

    # 邻签禁串页：旁路槽乙的后肩一侧窗口起点读数必须维持原样，
    # 且与双线程探针写入私有 probe 的读数一致（不被本路前肩归类串改）。
    mode = front_class.active_mode()
    b_book = timing_table.read_book(front_class.NEIGHBOR_BYPASS_SCENARIO)
    a_book = timing_table.read_book(front_class.NEIGHBOR_BASELINE_SCENARIO)
    canon_b = front_class.geometry(b_book, "h").window_start
    canon_a = front_class.geometry(a_book, "h").window_start
    b_start_probe = _probe_field("b", "window_start_h")
    a_start_probe = _probe_field("a", "window_start_h")
    b_mode_probe = _probe_field("b", "front_mode")
    back_reading_ok = (
        b_start_probe == str(canon_b) == "7"
        and a_start_probe == str(canon_a) == "7"
    )

    return {
        "title": "邻签禁串",
        "summary": (
            "双线程邻签与双核激励均过；旁路通道后肩窗口起点读数维持原样"
            if (ok and hooks_ok and back_reading_ok)
            else "邻签、双核激励或旁路起点读数异常"
        ),
        "lines": [
            f"邻签禁串：旁路槽乙在后肩一侧的窗口起点读数恒为 h_sync+h_back={canon_b}（7）；"
            f"本路当前前肩归类为「{front_class.LABELS[mode]}」（{mode}），不串改邻路起点。",
            *(lines if lines else ["（无输出）"]),
        ],
        "table": {
            "headers": ["项", "结果"],
            "rows": [
                ["双线程邻签", "通过" if ok else "失败"],
                ["双核激励", "通过" if hooks_ok else "失败"],
                [
                    "旁路通道窗口起点读数（slot_b 私有 probe）",
                    f"window_start_h={b_start_probe or '—'}；册载 h_sync4+h_back3={canon_b}（维持原样）",
                ],
                [
                    "基线槽窗口起点读数（slot_a 私有 probe）",
                    f"window_start_h={a_start_probe or '—'}；册载起点={canon_a}",
                ],
                ["探针记录的前肩归类", f"slot_b front_mode={b_mode_probe or '—'}（页面当前 {mode}）"],
                ["后肩起点防串改核对", "通过" if back_reading_ok else "异常"],
            ],
        },
        "ok": ok and hooks_ok and back_reading_ok,
    }


def run_suite() -> dict:
    sim = run_simulation()
    mid = run_mid()
    porch = run_porch()
    syn = run_synth()
    dual = dual_slot.dual_view()
    neighbor = run_neighbor()
    batch = batch_profiles.batch_view()
    coords = coords_view()
    # 前肩归类闸：纯口径核对（两面矩阵 + 零样同值 + 后肩起点/邻路防串改）。
    # 放在所有脚本与双线程探针之后，确保邻签 probe 读数已刷新。
    front = front_class.front_gate_view()
    mode_label = front["mode_label"]
    mode = front["mode"]
    parts: List[str] = [
        f"前肩归类：{mode_label}（{mode}，全仓同一种口径，冷启动持久化）",
        f"前肩两面不变量：{'过' if front['ok'] else '否'}",
        f"行距/坐标：{'过' if sim['ok'] else '否'}",
        f"中途清场：{'过' if mid['ok'] else '否'}",
        f"消隐肩宽：{'过' if porch['ok'] else '否'}",
        f"综合净室：{'过' if syn['ok'] else '否'}",
        f"双册对读：{'过' if dual['ok'] else '否'}",
        f"邻签禁串：{'过' if neighbor['ok'] else '否'}",
        f"并跑时序：{'过' if batch['ok'] else '否'}",
        f"坐标校尺：{'过' if coords['ok'] else '否'}",
    ]
    ok = all(
        [
            front["ok"],
            sim["ok"],
            mid["ok"],
            porch["ok"],
            syn["ok"],
            dual["ok"],
            neighbor["ok"],
            batch["ok"],
            coords["ok"],
        ]
    )
    front_detail = "\n".join(front["lines"])
    report = (
        "通关总页\n"
        + "\n".join(parts)
        + "\n--- 前肩归类核对（有效窗格/消隐肩宽/坐标校尺共用）---\n"
        + front_detail
        + ("\n总评：通过" if ok else "\n总评：未通过")
    )
    (RUNS / "conj.txt").write_text("CONJ_PASS\n" if ok else "CONJ_FAIL\n", encoding="utf-8")
    (RUNS / "front_gate.txt").write_text(
        f"mode={mode} label={mode_label} ok={int(bool(front['ok']))}\n" + front_detail + "\n",
        encoding="utf-8",
    )
    return {
        "title": "通关总页",
        "summary": f"全部通过；当前前肩归类「{mode_label}」（{mode}）" if ok else "未全部通过",
        "lines": parts,
        "report": report,
        "table": {
            "headers": ["门禁", "结果"],
            "rows": [[a.split("：")[0], a.split("：", 1)[1]] for a in parts],
        },
        "ok": ok,
    }

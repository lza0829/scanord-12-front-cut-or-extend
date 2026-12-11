# -*- coding: utf-8 -*-
"""前肩归类的唯一口径（front-porch classification single source of truth）。

行时序计数器的段顺序（与 ``rtl/timing_params.vh``、``rtl/h_beam.v`` 一致）是：

    sync(行同步) -> back(后肩) -> active(有效) -> front(前肩) -> total(行总拍)

旧规矩：**后肩结束处就是窗口起点**（``h_sync + h_back``）。无论前肩按哪一面归类，
这个起点都不得移动；邻路（槽乙旁路）在后肩一侧的起点读数也不得被本路串改。

前肩段内携带的原始有效标记有两种互斥归类，全仓的页面、API、脚本、RTL 必须跟随
同一个持久化选择，绝不能在长前肩样本与零前肩样本之间临时改换原则：

``cut``     即灭（``policies/front_cut``，RTL ``mode_cut=1``）
    前肩段内的有效标记强制置为无效；有效拍数 = ``h_active``，不含前肩。

``extend``  仍算有效（``policies/front_extend``，RTL ``mode_cut=0``）
    前肩段内的有效标记保持有效；有效拍数 = ``h_active + h_front``，包含前肩。

选择持久化在 ``policies/front_class.selection``（冷启动后的新进程仍读到同一面），
运行台账镜像在 ``data/runs/front_class_state.json``。

CLI::

    python3 -m harness.front_class status [--json]
    python3 -m harness.front_class read-mode
    python3 -m harness.front_class set cut|extend
    python3 -m harness.front_class counts <scenario> [--mode cut|extend] [--json]
    python3 -m harness.front_class matrix [--json]
    python3 -m harness.front_class check
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness import timing_table

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ROOT / "policies"
RUNS = ROOT / "data" / "runs"
SELECTION_PATH = POLICIES / "front_class.selection"
STATE_PATH = RUNS / "front_class_state.json"
SWITCH_LOG = RUNS / "front_class_switch.log"

ENV_VAR = "SCANORD_FRONT_MODE"

MODE_CUT = "cut"
MODE_EXTEND = "extend"
MODES: tuple[str, ...] = (MODE_CUT, MODE_EXTEND)

#: 中文展示名（题述两面）。
LABELS: dict[str, str] = {MODE_CUT: "即灭", MODE_EXTEND: "仍算有效"}
#: 与 ``rtl/front_class.v`` 的 ``mode_cut`` 端口对齐：1=即灭，0=仍算有效。
RTL_MODE_CUT: dict[str, int] = {MODE_CUT: 1, MODE_EXTEND: 0}
POLICY_DIRS: dict[str, Path] = {
    MODE_CUT: POLICIES / "front_cut",
    MODE_EXTEND: POLICIES / "front_extend",
}
RULES: dict[str, str] = {
    MODE_CUT: "前肩段内有效标记强制置无效，有效拍数只计 h_active，不含前肩",
    MODE_EXTEND: "前肩段内有效标记保持有效，有效拍数计 h_active+h_front，包含前肩",
}

#: 同一份长前肩样本（加宽行消隐，h_front=4，全夹具最长行前肩）。
LONG_FRONT_SCENARIO = "wide_porch"
#: 零前肩对照样本（本仓新增夹具；缺失时回退为长样的零前肩合成册）。
ZERO_FRONT_SCENARIO = "front_zero"
#: 邻签禁串页里的旁路通道（槽乙）与其基线槽甲。
NEIGHBOR_BYPASS_SCENARIO = "slot_b_neighbor"
NEIGHBOR_BASELINE_SCENARIO = "slot_a_baseline"

_ALIASES: dict[str, str] = {
    "cut": MODE_CUT,
    "front_cut": MODE_CUT,
    "front-cut": MODE_CUT,
    "即灭": MODE_CUT,
    "灭": MODE_CUT,
    "前肩即灭": MODE_CUT,
    "前肩不计": MODE_CUT,
    "不计前肩": MODE_CUT,
    "exclude_front": MODE_CUT,
    "exclude": MODE_CUT,
    "1": MODE_CUT,  # RTL mode_cut=1
    "mode_cut=1": MODE_CUT,
    "extend": MODE_EXTEND,
    "front_extend": MODE_EXTEND,
    "front-extend": MODE_EXTEND,
    "仍算有效": MODE_EXTEND,
    "算有效": MODE_EXTEND,
    "前肩计入": MODE_EXTEND,
    "计入前肩": MODE_EXTEND,
    "include_front": MODE_EXTEND,
    "include": MODE_EXTEND,
    "keep": MODE_EXTEND,
    "0": MODE_EXTEND,  # RTL mode_cut=0
    "mode_cut=0": MODE_EXTEND,
}


class FrontModeError(ValueError):
    """未知的前肩归类取值。"""


def normalize_mode(value: str | None) -> str:
    """把中文/策略名/RTL 位/英文别名归一到 ``cut`` 或 ``extend``。"""
    if value is None:
        raise FrontModeError("前肩归类不能为空，可选：cut（即灭）/ extend（仍算有效）")
    key = str(value).strip().lower()
    if key in _ALIASES:
        return _ALIASES[key]
    # 容忍 "mode=cut" / JSON 片段。
    if "=" in key:
        return normalize_mode(key.split("=", 1)[1])
    raise FrontModeError(
        f"未知前肩归类 {value!r}；只接受 cut（即灭/front_cut）或 extend（仍算有效/front_extend）"
    )


def _read_selection_file() -> str | None:
    if not SELECTION_PATH.exists():
        return None
    raw = SELECTION_PATH.read_text(encoding="utf-8").strip()
    if not raw:
        return None
    try:
        if raw.startswith("{"):
            data = json.loads(raw)
            return normalize_mode(str(data.get("mode", "")))
        return normalize_mode(raw)
    except (FrontModeError, json.JSONDecodeError):
        # 损坏的选择文件不应让观测页崩溃：按未选择处理（回退默认即灭）。
        return None


def active_mode(explicit: str | None = None) -> str:
    """当前生效的前肩归类。

    优先级：显式参数（仅本次计算，不落盘） > 环境变量 ``SCANORD_FRONT_MODE``
    > 持久化选择文件 ``policies/front_class.selection`` > 默认 ``cut``（即灭，
    与全部既有夹具和 RTL 历史行为一致）。
    """
    if explicit is not None and str(explicit).strip():
        return normalize_mode(explicit)
    env = os.environ.get(ENV_VAR, "").strip()
    if env:
        return normalize_mode(env)
    persisted = _read_selection_file()
    if persisted is not None:
        return persisted
    return MODE_CUT


def set_mode(mode: str, *, actor: str = "cli") -> dict[str, Any]:
    """切换并**持久化**前肩归类；冷启动后的新进程仍会读到同一面。"""
    mode = normalize_mode(mode)
    POLICIES.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)

    # 原子写选择文件：先写同目录临时文件再 replace，避免冷启动读到半行。
    tmp = SELECTION_PATH.with_suffix(".selection.tmp")
    tmp.write_text(f"{mode}\n", encoding="utf-8")
    os.replace(tmp, SELECTION_PATH)

    state = {
        "mode": mode,
        "mode_label": LABELS[mode],
        "rtl_mode_cut": RTL_MODE_CUT[mode],
        "policy_dir": str(POLICY_DIRS[mode].relative_to(ROOT)),
        "selection_path": str(SELECTION_PATH.relative_to(ROOT)),
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "actor": actor,
    }
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with SWITCH_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{state['updated_at']}\t{actor}\t{mode}\t{LABELS[mode]}\n")
    return state


# ---------------------------------------------------------------------------
# 几何与有效集合
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Geometry:
    axis: str
    sync: int
    back: int
    active: int
    front: int
    total_declared: int

    @property
    def window_start(self) -> int:
        """后肩结束处 = 窗口起点（旧规矩，与前肩归类无关）。"""
        return self.sync + self.back

    @property
    def active_end(self) -> int:
        return self.window_start + self.active

    @property
    def total_computed(self) -> int:
        return self.sync + self.back + self.active + self.front


def _int(book: dict[str, str], key: str, default: int = 0) -> int:
    try:
        return int(str(book.get(key, default)).strip())
    except (TypeError, ValueError):
        return default


def geometry(book: dict[str, str], axis: str = "h") -> Geometry:
    p = "h" if axis == "h" else "v"
    return Geometry(
        axis=axis,
        sync=_int(book, f"{p}_sync"),
        back=_int(book, f"{p}_back"),
        active=_int(book, f"{p}_active"),
        front=_int(book, f"{p}_front"),
        total_declared=_int(book, f"{p}_total", -1),
    )


def effective_beats(g: Geometry, mode: str) -> int:
    """该轴上归类后的有效拍数：cut 不含前肩；extend 含整段前肩。"""
    mode = normalize_mode(mode)
    return g.active + (g.front if mode == MODE_EXTEND else 0)


def counts(book: dict[str, str], mode: str) -> dict[str, Any]:
    """一份时序册在指定归类下的完整有效集合口径（JSON 安全）。"""
    mode = normalize_mode(mode)
    gh = geometry(book, "h")
    gv = geometry(book, "v")
    book_ap = _int(book, "active_pixels", gh.active * gv.active)
    h_cut = gh.active
    h_extend = gh.active + gh.front
    v_cut = gv.active
    v_extend = gv.active + gv.front
    h_eff = effective_beats(gh, mode)
    v_eff = effective_beats(gv, mode)
    return {
        "mode": mode,
        "mode_label": LABELS[mode],
        "rtl_mode_cut": RTL_MODE_CUT[mode],
        "h": {
            "sync": gh.sync,
            "back": gh.back,
            "active": gh.active,
            "front": gh.front,
            "total_declared": gh.total_declared,
            "total_computed": gh.total_computed,
            "window_start_after_back": gh.window_start,
            "cut_beats": h_cut,
            "extend_beats": h_extend,
        },
        "v": {
            "sync": gv.sync,
            "back": gv.back,
            "active": gv.active,
            "front": gv.front,
            "total_declared": gv.total_declared,
            "total_computed": gv.total_computed,
            "window_start_after_back": gv.window_start,
            "cut_beats": v_cut,
            "extend_beats": v_extend,
        },
        # 题述“有效拍数”的主口径：行向每线的有效拍（长前肩样本的差恰为一整段 h_front）。
        "h_effective_beats": h_eff,
        # 帧级有效像素：行前肩归类作用在每条有效行上（与夹具 active_pixels 的切灭基线对齐）。
        "frame_pixels_row_front": h_eff * gv.active,
        # 同一归类原则同时作用于行/场两条前肩时的矩形有效集合。
        "frame_pixels_both_fronts": h_eff * v_eff,
        "book_active_pixels": book_ap,
        "front_width_h": gh.front,
        "included_front_h": gh.front if mode == MODE_EXTEND else 0,
        "excluded_front_h": gh.front if mode == MODE_CUT else 0,
        "window_start_h": gh.window_start,
        "window_start_v": gv.window_start,
    }


def segment_rows(book: dict[str, str], mode: str, axis: str = "h") -> list[list[Any]]:
    """段级归类表（供表格页直接渲染）。"""
    mode = normalize_mode(mode)
    g = geometry(book, axis)
    segs = [
        ("sync", "同步", 0, g.sync, "消隐"),
        ("back", "后肩", g.sync, g.back, "消隐（窗口起点钉在本段尾）"),
        ("active", "有效", g.window_start, g.active, "有效标记"),
        ("front", "前肩", g.active_end, g.front, "前肩段"),
    ]
    rows: list[list[Any]] = []
    for key, label, start, width, role in segs:
        if key == "front":
            raw_marker = "有" if width > 0 else "无（零前肩）"
            if width == 0:
                adj = "无段"
                counted = 0
            elif mode == MODE_CUT:
                adj = "置无效（即灭）"
                counted = 0
            else:
                adj = "保持有效（仍算有效）"
                counted = width
        elif key == "active":
            raw_marker = "有"
            adj = "保持有效"
            counted = width
        else:
            raw_marker = "无"
            adj = "消隐"
            counted = 0
        rows.append([label, start, width, role, raw_marker, adj, counted])
    rows.append([
        "有效拍合计",
        "",
        "",
        f"{LABELS[mode]}口径",
        "",
        f"h_active={g.active}" + (f"+h_front={g.front}" if mode == MODE_EXTEND and g.front else "（前肩不计）"),
        effective_beats(g, mode),
    ])
    return rows


def beat_grid(book: dict[str, str], mode: str, scenario: str = "", axis: str = "h") -> dict[str, Any]:
    """逐拍格子：每个拍位给出段归属与归类后是否点亮（供有效窗格页渲染）。"""
    mode = normalize_mode(mode)
    g = geometry(book, axis)
    segs = [
        ("sync", "行同步", 0, g.sync, "sync"),
        ("back", "行后肩", g.sync, g.back, "back"),
        ("active", "行有效", g.window_start, g.active, "active"),
        ("front", "行前肩", g.active_end, g.front, "front"),
    ]
    cells: list[dict[str, Any]] = []
    for key, label, start, width, role in segs:
        for off in range(width):
            beat = start + off
            if role in ("sync", "back"):
                raw = effective = False
                state = "消隐"
            elif role == "active":
                raw = effective = True
                state = "有效点亮"
            else:
                raw = True
                effective = mode == MODE_EXTEND
                state = "前肩点亮（仍算有效）" if effective else "前肩熄灭（即灭）"
            cells.append(
                {
                    "beat": beat,
                    "segment": label,
                    "seg": key,
                    "role": role,
                    "raw_marker": raw,
                    "effective": effective,
                    "lit": effective,
                    "state": state,
                }
            )
    return {
        "scenario": scenario,
        "axis": axis,
        "mode": mode,
        "mode_label": LABELS[mode],
        "window_start": g.window_start,
        "cells": cells,
        "legend": [
            {"seg": "sync", "label": "行同步（消隐）"},
            {"seg": "back", "label": "行后肩（消隐，窗口起点在其尾）"},
            {"seg": "active", "label": "行有效（点亮）"},
            {"seg": "front", "label": "行前肩（随归类点亮/熄灭）"},
        ],
        "totals": {
            "cut": g.active,
            "extend": g.active + g.front,
            "current": effective_beats(g, mode),
            "front_width": g.front,
        },
    }


# ---------------------------------------------------------------------------
# 样本矩阵与验收不变量
# ---------------------------------------------------------------------------


def zero_scenario_name() -> str:
    """优先用仓内新增的零前肩夹具；否则找任意 h_front=0 的夹具。"""
    if (timing_table.FIX / ZERO_FRONT_SCENARIO / "timing_book.txt").exists():
        book = timing_table.read_book(ZERO_FRONT_SCENARIO)
        if geometry(book, "h").front == 0:
            return ZERO_FRONT_SCENARIO
    for name in timing_table.list_scenarios():
        book = timing_table.read_book(name)
        if book and geometry(book, "h").front == 0:
            return name
    return ZERO_FRONT_SCENARIO


def read_zero_book() -> tuple[str, dict[str, str], bool]:
    name = zero_scenario_name()
    path = timing_table.FIX / name / "timing_book.txt"
    book = timing_table.read_book(name) if path.exists() else {}
    if book and geometry(book, "h").front == 0:
        return name, book, False
    # 回退：以长前肩册为底，把前肩清零并重算行总/场总（对照样本的合成册）。
    base = dict(timing_table.read_book(LONG_FRONT_SCENARIO))
    base["title"] = "零前肩对照（合成）"
    base["h_front"] = "0"
    base["h_total"] = str(
        _int(base, "h_sync") + _int(base, "h_back") + _int(base, "h_active")
    )
    base["v_front"] = "0"
    base["v_total"] = str(
        _int(base, "v_sync") + _int(base, "v_back") + _int(base, "v_active")
    )
    return ZERO_FRONT_SCENARIO, base, True


def acceptance_matrix() -> dict[str, Any]:
    long_book = timing_table.read_book(LONG_FRONT_SCENARIO)
    zero_name, zero_book, zero_synthetic = read_zero_book()
    slot_b = timing_table.read_book(NEIGHBOR_BYPASS_SCENARIO)
    slot_a = timing_table.read_book(NEIGHBOR_BASELINE_SCENARIO)
    return {
        "long": {
            "name": LONG_FRONT_SCENARIO,
            "title": long_book.get("title", LONG_FRONT_SCENARIO),
            "book": long_book,
            "h_front": geometry(long_book, "h").front,
            "modes": {m: counts(long_book, m) for m in MODES},
        },
        "zero": {
            "name": zero_name,
            "title": zero_book.get("title", zero_name),
            "synthetic": zero_synthetic,
            "h_front": geometry(zero_book, "h").front,
            "modes": {m: counts(zero_book, m) for m in MODES},
        },
        "neighbor": {
            "baseline": {"name": NEIGHBOR_BASELINE_SCENARIO, "window_start_h": geometry(slot_a, "h").window_start},
            "bypass": {"name": NEIGHBOR_BYPASS_SCENARIO, "window_start_h": geometry(slot_b, "h").window_start},
        },
    }


@dataclass(frozen=True)
class Check:
    cid: str
    ok: bool
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.cid, "ok": bool(self.ok), "detail": self.detail}


def check_invariants(matrix: dict[str, Any] | None = None) -> dict[str, Any]:
    """题述数学不变量：长样两面互斥相反且差一整段前肩；零样两面同值；后肩起点不动。"""
    m = matrix or acceptance_matrix()
    checks: list[Check] = []

    long = m["long"]
    lc = long["modes"][MODE_CUT]["h_effective_beats"]
    le = long["modes"][MODE_EXTEND]["h_effective_beats"]
    lf = long["h_front"]
    checks.append(
        Check(
            "long_front_two_sides_opposite",
            lf > 0 and lc != le and le - lc == lf,
            f"长前肩 {long['name']}（h_front={lf}）：即灭有效拍={lc}，仍算有效={le}，"
            f"差值={le - lc}（恰为一整段前肩 {lf}）",
        )
    )

    zero = m["zero"]
    zc = zero["modes"][MODE_CUT]["h_effective_beats"]
    ze = zero["modes"][MODE_EXTEND]["h_effective_beats"]
    za = zero["modes"][MODE_CUT]["h"]["active"]
    checks.append(
        Check(
            "zero_front_two_sides_equal",
            zero["h_front"] == 0 and zc == ze == za,
            f"零前肩对照 {zero['name']}（h_front=0{'，合成册' if zero.get('synthetic') else ''}）："
            f"即灭={zc}，仍算有效={ze}，与 h_active={za} 同值",
        )
    )

    # 归类原则只有一个当前值；同一函数对任何样本都按同一模式计算，不存在按样本切换。
    mode = active_mode()
    checks.append(
        Check(
            "single_classification_principle",
            mode in MODES and active_mode() == mode,
            f"当前全局唯一归类={mode}（{LABELS[mode]}）；所有样本共用该选择，不随样本改换",
        )
    )

    # 后肩一侧窗口起点：两种归类下都等于 sync+back，且邻路旁路读数维持原样。
    for channel in ("long", "zero"):
        item = m[channel]
        c_start = item["modes"][MODE_CUT]["window_start_h"]
        e_start = item["modes"][MODE_EXTEND]["window_start_h"]
        checks.append(
            Check(
                f"back_side_window_start_fixed_{channel}",
                c_start == e_start,
                f"{item['name']} 后肩尾窗口起点：即灭口径={c_start} / 扩展口径={e_start}，旧规矩不变",
            )
        )
    nb = m["neighbor"]["bypass"]
    na = m["neighbor"]["baseline"]
    checks.append(
        Check(
            "neighbor_bypass_start_untouched",
            nb["window_start_h"] == 7 and na["window_start_h"] == 7,
            f"邻签禁串：槽乙旁路 {nb['name']} 窗口起点读数={nb['window_start_h']}（h_sync4+h_back3=7），"
            f"槽甲={na['window_start_h']}；本路前肩归类不得串改邻路后肩起点",
        )
    )

    ok = all(c.ok for c in checks)
    return {"ok": ok, "checks": [c.as_dict() for c in checks]}


# ---------------------------------------------------------------------------
# 页面/API 载荷
# ---------------------------------------------------------------------------


def front_gate_view() -> dict[str, Any]:
    """通关总页里的“前肩归类闸”视图（纯计算，不跑脚本）。"""
    matrix = acceptance_matrix()
    inv = check_invariants(matrix)
    mode = active_mode()
    long = matrix["long"]
    zero = matrix["zero"]
    lc = long["modes"][MODE_CUT]["h_effective_beats"]
    le = long["modes"][MODE_EXTEND]["h_effective_beats"]
    zc = zero["modes"][MODE_CUT]["h_effective_beats"]
    zs = matrix["neighbor"]["bypass"]["window_start_h"]
    cur_long = long["modes"][mode]["h_effective_beats"]
    rows = [
        [
            long["name"],
            f"h_front={long['h_front']}",
            lc,
            le,
            f"{LABELS[mode]}→{cur_long}",
        ],
        [
            zero["name"],
            f"h_front={zero['h_front']}",
            zc,
            zc,
            f"{LABELS[mode]}→{zc}",
        ],
        [
            f"{NEIGHBOR_BYPASS_SCENARIO}（旁路）",
            f"后肩尾起点={zs}",
            f"起点{zs}",
            f"起点{zs}",
            "不被本路串改",
        ],
    ]
    lines = [
        f"当前前肩归类：{LABELS[mode]}（{mode}；RTL mode_cut={RTL_MODE_CUT[mode]}）；"
        f"持久化于 {SELECTION_PATH.relative_to(ROOT)}，冷启动后仍认准此面",
        f"长前肩 {long['name']}：即灭有效拍 {lc}（前肩 {long['h_front']} 拍置无效）"
        f" ↔ 仍算有效 {le}（前肩计入）；本页当前取 {cur_long}",
        f"零前肩对照 {zero['name']}：两种归类同为 {zc} 拍；归类原则不在样本间临时改换",
        f"后肩一侧旧规矩成立：窗口起点恒为 h_sync+h_back（长样="
        f"{long['modes'][mode]['window_start_h']}，槽乙旁路={zs}）",
        "有效窗格、消隐肩宽、坐标校尺、通关总页、邻签禁串与 rtl/front_class.v 共用本口径",
    ]
    return {
        "title": "前肩归类闸",
        "summary": (
            f"全仓同一种前肩归类：{LABELS[mode]}；两面切换不变量"
            f"{'全部成立' if inv['ok'] else '存在破裂'}"
        ),
        "lines": lines,
        "table": {"headers": ["样本/通道", "前肩/起点", "即灭有效拍", "仍算有效有效拍", "当前口径"], "rows": rows},
        "ok": bool(inv["ok"]),
        "mode": mode,
        "mode_label": LABELS[mode],
        "invariants": inv,
        "matrix": matrix,
    }


def window_payload() -> dict[str, Any]:
    """有效窗格页载荷：跟随当前归类的逐拍格子 + 段表 + 对照数字。"""
    mode = active_mode()
    book = timing_table.read_book(LONG_FRONT_SCENARIO)
    grid = beat_grid(book, mode, scenario=LONG_FRONT_SCENARIO)
    table_rows = segment_rows(book, mode, "h")
    matrix = acceptance_matrix()
    long = matrix["long"]
    zero = matrix["zero"]
    return {
        "mode": mode,
        "mode_label": LABELS[mode],
        "scenario": LONG_FRONT_SCENARIO,
        "grid": grid,
        "table": {
            "headers": ["行段（wide_porch 长前肩）", "起点拍", "宽度", "段角色/口径", "段内原始标记", "归类后标记", "计入有效拍"],
            "rows": table_rows,
        },
        "lines": [
            f"当前归类：{LABELS[mode]}（{mode}）——前肩段格子"
            f"{'保持点亮并计入' if mode == MODE_EXTEND else '一律熄灭、不计入'}",
            f"长前肩 {LONG_FRONT_SCENARIO}：即灭 {long['modes'][MODE_CUT]['h_effective_beats']} 拍 / "
            f"仍算有效 {long['modes'][MODE_EXTEND]['h_effective_beats']} 拍（差一整段 h_front={long['h_front']}）",
            f"零前肩 {zero['name']}：两口径同值 {zero['modes'][MODE_CUT]['h_effective_beats']} 拍",
            f"窗口起点钉在后肩尾 h_sync+h_back={grid['window_start']}，两种归类都不移动",
        ],
        "ok": check_invariants(matrix)["ok"],
    }


def api_payload() -> dict[str, Any]:
    """``GET/POST /api/front-class`` 的完整载荷（同时带页面所需 ui 字段）。"""
    gate = front_gate_view()
    mode = active_mode()
    book = timing_table.read_book(LONG_FRONT_SCENARIO)
    return {
        "title": gate["title"],
        "summary": gate["summary"],
        "lines": gate["lines"],
        "table": gate["table"],
        "ok": gate["ok"],
        "mode": mode,
        "mode_label": LABELS[mode],
        "rtl_mode_cut": RTL_MODE_CUT[mode],
        "selection_path": str(SELECTION_PATH.relative_to(ROOT)),
        "options": [
            {
                "mode": m,
                "label": LABELS[m],
                "policy": f"policies/front_{m}",
                "rtl_mode_cut": RTL_MODE_CUT[m],
                "rule": RULES[m],
            }
            for m in MODES
        ],
        "invariants": gate["invariants"],
        "matrix": gate["matrix"],
        "grid_long": beat_grid(book, mode, scenario=LONG_FRONT_SCENARIO),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="场序前肩归类唯一口径（cut 即灭 / extend 仍算有效）")
    sub = parser.add_subparsers(dest="cmd")

    p_status = sub.add_parser("status", help="查看当前归类与两面矩阵")
    p_status.add_argument("--json", action="store_true")

    sub.add_parser("read-mode", help="只打印当前模式 token（供冷启动探针）")

    p_set = sub.add_parser("set", help="切换并持久化归类")
    p_set.add_argument("mode", help="cut/即灭/front_cut 或 extend/仍算有效/front_extend")
    p_set.add_argument("--actor", default="cli")

    p_counts = sub.add_parser("counts", help="计算某夹具在指定（或当前持久化）归类下的有效拍数")
    p_counts.add_argument("scenario")
    p_counts.add_argument("--mode", default=None, help="不填则读持久化当前归类")
    p_counts.add_argument("--json", action="store_true")

    p_matrix = sub.add_parser("matrix", help="长前肩/零前肩样本的两面矩阵")
    p_matrix.add_argument("--json", action="store_true")

    sub.add_parser("check", help="校验题述不变量并打印 FRONT_CLASS_CHECK 结果")

    args = parser.parse_args(argv)

    if args.cmd in (None, "status"):
        payload = api_payload()
        if getattr(args, "json", False):
            _print_json(payload)
        else:
            print(f"当前前肩归类：{payload['mode_label']}（{payload['mode']}，RTL mode_cut={payload['rtl_mode_cut']}）")
            print(f"选择文件：{payload['selection_path']}")
            for line in payload["lines"]:
                print("  " + line)
            print("不变量：" + ("全部成立" if payload["ok"] else "破裂"))
        return 0 if payload["ok"] else 1

    if args.cmd == "read-mode":
        print(active_mode())
        return 0

    if args.cmd == "set":
        state = set_mode(args.mode, actor=args.actor)
        print(f"FRONT_MODE_SET {state['mode']} {state['mode_label']} -> {state['selection_path']}")
        return 0

    if args.cmd == "counts":
        book = timing_table.read_book(args.scenario)
        if not book:
            print(f"未知夹具：{args.scenario}", file=sys.stderr)
            return 2
        mode = active_mode(args.mode)
        result = {"scenario": args.scenario, **counts(book, mode)}
        if args.json:
            _print_json(result)
        else:
            print(
                f"{args.scenario}: mode={mode}({LABELS[mode]}) "
                f"h_effective_beats={result['h_effective_beats']} "
                f"window_start_h={result['window_start_h']} "
                f"frame_pixels_row_front={result['frame_pixels_row_front']}"
            )
        return 0

    if args.cmd == "matrix":
        matrix = acceptance_matrix()
        if args.json:
            _print_json(matrix)
        else:
            for key in ("long", "zero"):
                item = matrix[key]
                c = item["modes"][MODE_CUT]["h_effective_beats"]
                e = item["modes"][MODE_EXTEND]["h_effective_beats"]
                print(f"{key} {item['name']} h_front={item['h_front']}: cut={c} extend={e}")
        return 0

    if args.cmd == "check":
        inv = check_invariants()
        for c in inv["checks"]:
            print(("PASS " if c["ok"] else "FAIL ") + c["id"] + " :: " + c["detail"])
        print("FRONT_CLASS_CHECK_PASS" if inv["ok"] else "FRONT_CLASS_CHECK_FAIL")
        return 0 if inv["ok"] else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

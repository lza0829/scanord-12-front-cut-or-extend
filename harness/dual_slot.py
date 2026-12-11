# -*- coding: utf-8 -*-
"""真双线程邻签：并行探测槽甲/槽乙，禁串写到同一份 runs 元数据。"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from harness import front_class, timing_table

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
SLOT_A = "slot_a_baseline"
SLOT_B = "slot_b_neighbor"


def _window_start_h(book: dict) -> int:
    """后肩尾窗口起点 = h_sync + h_back（旧规矩，与前肩归类无关）。"""
    return front_class.geometry(book, "h").window_start


def _probe_slot(name: str, tag: str) -> dict:
    """Isolate one slot book into its own run dir; no shared mutable globals."""
    book = timing_table.read_book(name)
    out = RUNS / f"slot_{tag}"
    out.mkdir(parents=True, exist_ok=True)
    meta = out / "probe.txt"
    window_start = _window_start_h(book)
    lines = [
        f"slot={name}",
        f"title={book.get('title', name)}",
        f"h_total={book.get('h_total', '')}",
        f"v_total={book.get('v_total', '')}",
        f"active_pixels={book.get('active_pixels', '')}",
        # 邻路在后肩一侧的窗口起点读数：只由 h_sync+h_back 决定，
        # 本路切换前肩归类（cut/extend）时该值必须维持原样。
        f"window_start_h={window_start}",
        f"front_mode={front_class.active_mode()}",
        f"thread={threading.current_thread().name}",
    ]
    meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # also keep a private copy of the book so neighbor cannot overwrite
    (out / "timing_book.copy").write_text(
        (ROOT / "data" / "fixtures" / name / "timing_book.txt").read_text(encoding="utf-8")
        if (ROOT / "data" / "fixtures" / name / "timing_book.txt").exists()
        else "",
        encoding="utf-8",
    )
    return {
        "name": name,
        "tag": tag,
        "book": book,
        "meta": meta,
        "ok": bool(book.get("h_total")) and bool(book.get("active_pixels")),
    }


def run_dual() -> bool:
    """
    Launch two probes on real OS threads. Pass only if:
    - both slots ready
    - active pixels disagree (so dual-listen fork has opposite ledgers)
    - each slot's private meta still matches its own book (no cross-write)
    """
    RUNS.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="scanord-slot") as pool:
        futs = {
            pool.submit(_probe_slot, SLOT_A, "a"): "a",
            pool.submit(_probe_slot, SLOT_B, "b"): "b",
        }
        for fut in as_completed(futs):
            tag = futs[fut]
            results[tag] = fut.result()

    a = results.get("a", {})
    b = results.get("b", {})
    if not a.get("ok") or not b.get("ok"):
        (RUNS / "dual_meta.txt").write_text("DUAL_FAIL not_ready\n", encoding="utf-8")
        return False

    ap = a["book"].get("active_pixels")
    bp = b["book"].get("active_pixels")
    disagree = ap != bp and bool(ap) and bool(bp)

    # anti-cross: private metas must still quote their own active pixels
    a_meta = (RUNS / "slot_a" / "probe.txt").read_text(encoding="utf-8")
    b_meta = (RUNS / "slot_b" / "probe.txt").read_text(encoding="utf-8")
    isolated = (f"active_pixels={ap}" in a_meta) and (f"active_pixels={bp}" in b_meta)
    isolated = isolated and (f"active_pixels={bp}" not in a_meta) and (f"active_pixels={ap}" not in b_meta)

    ok = disagree and isolated
    (RUNS / "dual_meta.txt").write_text(
        f"alpha_active={ap}\nbeta_active={bp}\ndisagree={int(disagree)}\nisolated={int(isolated)}\n"
        f"threads=2\n",
        encoding="utf-8",
    )
    (RUNS / "dual.log").write_text("DUAL_PASS\n" if ok else "DUAL_FAIL\n", encoding="utf-8")
    return ok


def dual_view() -> dict:
    ok = run_dual()
    a = timing_table.read_book(SLOT_A)
    b = timing_table.read_book(SLOT_B)
    mode = front_class.active_mode()
    start_a = _window_start_h(a)
    start_b = _window_start_h(b)
    return {
        "title": "双册对读",
        "summary": "双线程邻签已对读且未串写" if ok else "双线程邻签未齐或已串写",
        "lines": [
            f"槽甲有效拍 {a.get('active_pixels', '—')} · 线程探测 · 后肩尾窗口起点 {start_a}",
            f"槽乙有效拍 {b.get('active_pixels', '—')} · 线程探测 · 旁路通道后肩尾窗口起点 {start_b}（维持原样）",
            "两槽有效拍必须不同；各自 probe 不得出现对方拍数。",
            f"当前前肩归类：{front_class.LABELS[mode]}（{mode}）；前肩归类只作用于前肩段，不移动任何一槽的后肩起点。",
            "选定听甲或听乙后，坐标校尺与通关总页必须跟同一册、同一种前肩归类。",
        ],
        "table": {
            "headers": ["册", "行总", "场总", "有效拍", "后肩尾窗口起点", "隔离"],
            "rows": [
                [
                    "甲",
                    a.get("h_total", "—"),
                    a.get("v_total", "—"),
                    a.get("active_pixels", "—"),
                    start_a,
                    "私有 runs/slot_a",
                ],
                [
                    "乙（旁路）",
                    b.get("h_total", "—"),
                    b.get("v_total", "—"),
                    b.get("active_pixels", "—"),
                    start_b,
                    "私有 runs/slot_b",
                ],
            ],
        },
        "ok": ok and start_a == 7 and start_b == 7,
    }

# -*- coding: utf-8 -*-
"""真双线程邻签：并行探测槽甲/槽乙，禁串写到同一份 runs 元数据。"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from harness import timing_table

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
SLOT_A = "slot_a_baseline"
SLOT_B = "slot_b_neighbor"


def _probe_slot(name: str, tag: str) -> dict:
    """Isolate one slot book into its own run dir; no shared mutable globals."""
    book = timing_table.read_book(name)
    out = RUNS / f"slot_{tag}"
    out.mkdir(parents=True, exist_ok=True)
    meta = out / "probe.txt"
    lines = [
        f"slot={name}",
        f"title={book.get('title', name)}",
        f"h_total={book.get('h_total', '')}",
        f"v_total={book.get('v_total', '')}",
        f"active_pixels={book.get('active_pixels', '')}",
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
    return {
        "title": "双册对读",
        "summary": "双线程邻签已对读且未串写" if ok else "双线程邻签未齐或已串写",
        "lines": [
            f"槽甲有效拍 {a.get('active_pixels', '—')} · 线程探测",
            f"槽乙有效拍 {b.get('active_pixels', '—')} · 线程探测",
            "两槽有效拍必须不同；各自 probe 不得出现对方拍数。",
            "选定听甲或听乙后，坐标校尺与通关总页必须跟同一册。",
        ],
        "table": {
            "headers": ["册", "行总", "场总", "有效拍", "隔离"],
            "rows": [
                [
                    "甲",
                    a.get("h_total", "—"),
                    a.get("v_total", "—"),
                    a.get("active_pixels", "—"),
                    "私有 runs/slot_a",
                ],
                [
                    "乙",
                    b.get("h_total", "—"),
                    b.get("v_total", "—"),
                    b.get("active_pixels", "—"),
                    "私有 runs/slot_b",
                ],
            ],
        },
        "ok": ok,
    }

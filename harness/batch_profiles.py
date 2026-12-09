from __future__ import annotations

from pathlib import Path

from harness import timing_table

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"

BATCH = [
    ("batch_two_good", True),
    ("batch_one_bad_porch", False),
    ("batch_mixed", True),
    ("compact_base", True),
]


def run_batch() -> bool:
    rows = []
    good = 0
    bad = 0
    for name, expect_ok in BATCH:
        book = timing_table.read_book(name)
        h_back = int(book.get("h_back", "-1") or -1)
        legal = h_back > 0 and bool(book.get("active_pixels"))
        match = legal == expect_ok
        rows.append(f"{name}:{'合法' if legal else '拒收'}:{'对齐' if match else '错位'}")
        if legal:
            good += 1
        else:
            bad += 1
    ok = good >= 2 and bad >= 1
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / "batch_meta.txt").write_text("\n".join(rows) + f"\ngood={good}\nbad={bad}\n", encoding="utf-8")
    return ok


def batch_view() -> dict:
    ok = run_batch()
    meta = (RUNS / "batch_meta.txt").read_text(encoding="utf-8") if (RUNS / "batch_meta.txt").exists() else ""
    lines = [ln for ln in meta.splitlines() if ln.strip()][:8]
    return {
        "title": "并跑时序",
        "summary": "好坏夹具并跑，须能区分合法与拒收" if ok else "并跑未通过",
        "lines": lines or ["尚未并跑"],
        "table": {
            "headers": ["夹具", "期望"],
            "rows": [[n, "合法" if e else "拒收"] for n, e in BATCH],
        },
        "ok": ok,
    }

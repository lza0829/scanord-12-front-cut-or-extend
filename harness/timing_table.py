from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "data" / "fixtures"


def list_scenarios() -> list[str]:
    names = FIX / "scenario_names.txt"
    if names.exists():
        return [ln.strip() for ln in names.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return sorted(p.name for p in FIX.iterdir() if p.is_dir())


def read_book(name: str) -> dict[str, str]:
    path = FIX / name / "timing_book.txt"
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def catalog_rows() -> list[list[str]]:
    rows = []
    for name in list_scenarios():
        book = read_book(name)
        rows.append(
            [
                name,
                book.get("title", name),
                book.get("h_total", "—"),
                book.get("v_total", "—"),
                book.get("active_pixels", "—"),
            ]
        )
    return rows


def truth_rows_hline() -> list[list[str]]:
    book = read_book("compact_base")
    return [
        ["行同步宽", book.get("h_sync", "—")],
        ["行后肩", book.get("h_back", "—")],
        ["行有效", book.get("h_active", "—")],
        ["行前肩", book.get("h_front", "—")],
        ["行总拍", book.get("h_total", "—")],
    ]


def truth_rows_vline() -> list[list[str]]:
    book = read_book("compact_base")
    return [
        ["场同步宽", book.get("v_sync", "—")],
        ["场后肩", book.get("v_back", "—")],
        ["场有效", book.get("v_active", "—")],
        ["场前肩", book.get("v_front", "—")],
        ["场总拍", book.get("v_total", "—")],
    ]

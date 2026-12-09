from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def _text(name: str) -> str:
    p = RUNS / name
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def sim_banner() -> str:
    log = _text("sim.log")
    for key in ("TB_PASS", "TB_FAIL", "SIM_SUITE_PASS"):
        if key in log:
            return key
    return "尚未跑波形"


def xy_banner() -> str:
    log = _text("xy.log")
    for key in ("XY_PASS", "XY_FAIL"):
        if key in log:
            return key
    return "尚未跑坐标"


def mid_banner() -> str:
    log = _text("mid.log")
    for key in ("MID_PASS", "MID_FAIL"):
        if key in log:
            return key
    return "尚未跑中途清场"


def porch_banner() -> str:
    log = _text("porch.log")
    for key in ("PORCH_PASS", "PORCH_FAIL"):
        if key in log:
            return key
    return "尚未跑肩宽装载"


def scenario_rows() -> list[list[str]]:
    rows = [
        ["01", "主激励行场", "过" if "TB_PASS" in _text("sim.log") else "未过"],
        ["02", "坐标对读", "过" if "XY_PASS" in _text("xy.log") else "未过"],
        ["03", "中途清场脉冲", "过" if "MID_PASS" in _text("mid.log") else "未过"],
        ["04", "肩宽装载", "过" if "PORCH_PASS" in _text("porch.log") else "未过"],
    ]
    return rows

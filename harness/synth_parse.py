from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"


def latch_hit(log: str) -> bool:
    return bool(re.search(r"\$_DLATCH|\$dlatch|inferred latch|latches were inferred", log, re.I))


def synth_status() -> dict:
    p = RUNS / "synth.log"
    log = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
    hit = latch_hit(log)
    lines = [ln for ln in log.splitlines() if ln.strip()][-10:]
    return {
        "latch_hit": hit,
        "pass": ("SYNTH_PASS" in log) and (not hit),
        "lines": lines or ["（尚无综合日志）"],
    }

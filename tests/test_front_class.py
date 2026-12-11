# -*- coding: utf-8 -*-
"""前肩归类唯一口径的单元测试（stdlib unittest，无第三方依赖）。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import front_class as fc, timing_table  # noqa: E402


class FrontClassificationMath(unittest.TestCase):
    def setUp(self) -> None:
        self.long_book = timing_table.read_book(fc.LONG_FRONT_SCENARIO)
        self.zero_name, self.zero_book, _ = fc.read_zero_book()

    def test_aliases(self) -> None:
        self.assertEqual(fc.normalize_mode("cut"), fc.MODE_CUT)
        self.assertEqual(fc.normalize_mode("即灭"), fc.MODE_CUT)
        self.assertEqual(fc.normalize_mode("front_cut"), fc.MODE_CUT)
        self.assertEqual(fc.normalize_mode("1"), fc.MODE_CUT)
        self.assertEqual(fc.normalize_mode("mode_cut=1"), fc.MODE_CUT)
        self.assertEqual(fc.normalize_mode("extend"), fc.MODE_EXTEND)
        self.assertEqual(fc.normalize_mode("仍算有效"), fc.MODE_EXTEND)
        self.assertEqual(fc.normalize_mode("front_extend"), fc.MODE_EXTEND)
        self.assertEqual(fc.normalize_mode("0"), fc.MODE_EXTEND)
        with self.assertRaises(fc.FrontModeError):
            fc.normalize_mode("both")

    def test_wide_porch_mutex_opposite_with_one_front_segment(self) -> None:
        g = fc.geometry(self.long_book, "h")
        self.assertEqual(g.front, 4)
        self.assertEqual(g.active, 16)
        cut = fc.counts(self.long_book, fc.MODE_CUT)
        ext = fc.counts(self.long_book, fc.MODE_EXTEND)
        self.assertEqual(cut["h_effective_beats"], 16)
        self.assertEqual(ext["h_effective_beats"], 20)
        self.assertEqual(ext["h_effective_beats"] - cut["h_effective_beats"], g.front)
        self.assertNotEqual(cut["h_effective_beats"], ext["h_effective_beats"])

    def test_zero_front_equal_in_both_modes(self) -> None:
        gz = fc.geometry(self.zero_book, "h")
        self.assertEqual(gz.front, 0, f"零前肩样本 {self.zero_name} 的 h_front 必须为 0")
        zc = fc.counts(self.zero_book, fc.MODE_CUT)
        ze = fc.counts(self.zero_book, fc.MODE_EXTEND)
        self.assertEqual(zc["h_effective_beats"], 16)
        self.assertEqual(ze["h_effective_beats"], 16)
        self.assertEqual(zc["h_effective_beats"], gz.active)

    def test_back_side_window_start_independent_of_mode(self) -> None:
        gl = fc.geometry(self.long_book, "h")
        self.assertEqual(gl.window_start, gl.sync + gl.back)
        self.assertEqual(gl.window_start, 9)  # wide_porch: 4 + 5
        sb = timing_table.read_book(fc.NEIGHBOR_BYPASS_SCENARIO)
        sa = timing_table.read_book(fc.NEIGHBOR_BASELINE_SCENARIO)
        self.assertEqual(fc.geometry(sb, "h").window_start, 7)
        self.assertEqual(fc.geometry(sa, "h").window_start, 7)
        for book in (self.long_book, self.zero_book, sb, sa):
            c = fc.counts(book, fc.MODE_CUT)["window_start_h"]
            e = fc.counts(book, fc.MODE_EXTEND)["window_start_h"]
            self.assertEqual(c, e)

    def test_grid_cells_follow_mode(self) -> None:
        cut_grid = fc.beat_grid(self.long_book, fc.MODE_CUT)
        ext_grid = fc.beat_grid(self.long_book, fc.MODE_EXTEND)
        front_cut = [c for c in cut_grid["cells"] if c["seg"] == "front"]
        front_ext = [c for c in ext_grid["cells"] if c["seg"] == "front"]
        self.assertEqual(len(front_cut), 4)
        self.assertTrue(all(not c["lit"] and not c["effective"] for c in front_cut))
        self.assertTrue(all(c["lit"] and c["effective"] for c in front_ext))
        # 有效段在两面下都亮；同步/后肩都不亮。
        for grid in (cut_grid, ext_grid):
            active = [c for c in grid["cells"] if c["seg"] == "active"]
            blank = [c for c in grid["cells"] if c["seg"] in ("sync", "back")]
            self.assertEqual(len(active), 16)
            self.assertTrue(all(c["lit"] for c in active))
            self.assertTrue(all(not c["lit"] for c in blank))
        self.assertEqual(cut_grid["totals"]["current"], 16)
        self.assertEqual(ext_grid["totals"]["current"], 20)

    def test_invariants_pass(self) -> None:
        inv = fc.check_invariants()
        self.assertTrue(inv["ok"], msg=json.dumps(inv["checks"], ensure_ascii=False))


class SelectionPersistence(unittest.TestCase):
    """set_mode 落盘 + 全新进程冷启动读到同一面；测试后恢复。"""

    def setUp(self) -> None:
        self._orig = fc.active_mode()

    def tearDown(self) -> None:
        fc.set_mode(self._orig, actor="unittest-restore")

    def test_set_mode_roundtrip_in_process_and_cold_subprocess(self) -> None:
        state = fc.set_mode(fc.MODE_EXTEND, actor="unittest")
        self.assertEqual(fc.active_mode(), "extend")
        self.assertEqual(state["rtl_mode_cut"], 0)
        self.assertEqual(fc.SELECTION_PATH.read_text(encoding="utf-8").strip(), "extend")

        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        env.pop("SCANORD_FRONT_MODE", None)
        proc = subprocess.run(
            [sys.executable, "-m", "harness.front_class", "read-mode"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stdout.strip(), "extend", "冷启动新进程必须读到持久化的 extend")

        counts_proc = subprocess.run(
            [sys.executable, "-m", "harness.front_class", "counts", fc.LONG_FRONT_SCENARIO, "--json"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
        )
        payload = json.loads(counts_proc.stdout)
        self.assertEqual(payload["h_effective_beats"], 20)
        self.assertEqual(payload["mode"], "extend")

        fc.set_mode(fc.MODE_CUT, actor="unittest")
        cold = subprocess.run(
            [sys.executable, "-m", "harness.front_class", "read-mode"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(cold.stdout.strip(), "cut")

    def test_env_override_takes_precedence_without_writing(self) -> None:
        fc.set_mode(fc.MODE_CUT, actor="unittest")
        self.assertEqual(fc.active_mode("extend"), "extend")  # 显式参数
        old_env = os.environ.get(fc.ENV_VAR)
        os.environ[fc.ENV_VAR] = "extend"
        try:
            self.assertEqual(fc.active_mode(), "extend")
        finally:
            if old_env is None:
                os.environ.pop(fc.ENV_VAR, None)
            else:
                os.environ[fc.ENV_VAR] = old_env
        self.assertEqual(fc.SELECTION_PATH.read_text(encoding="utf-8").strip(), "cut")


if __name__ == "__main__":
    unittest.main(verbosity=2)

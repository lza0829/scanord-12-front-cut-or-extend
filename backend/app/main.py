"""
场序控制面：只回 title/summary/lines/table/report/ok，禁止把原始结构包甩给页面。
前肩归类（cut 即灭 / extend 仍算有效）由 harness.front_class 统一裁决并持久化。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from harness import dual_slot, front_class, suite

app = FastAPI(title="场序", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class FrontModeBody(BaseModel):
    mode: str


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    # 有效窗格页的逐拍格子数据（前肩点亮/熄灭跟随当前归类）。
    if payload.get("grid") is not None:
        out["grid"] = payload["grid"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    return out


@app.get("/api/front-class")
def api_front_class():
    """前肩归类唯一口径状态：当前面、两面矩阵、样本不变量、长样逐拍格子。"""
    return front_class.api_payload()


@app.post("/api/front-class")
def api_front_class_set(body: FrontModeBody):
    """切换前肩归类（cut 即灭 / extend 仍算有效）并持久化；冷启动后仍认准此面。"""
    try:
        front_class.set_mode(body.mode, actor="api")
    except front_class.FrontModeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return front_class.api_payload()


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "场序控制面可用",
            "lines": ["扫描线时序观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/hline")
def api_hline():
    return ui_only(suite.run_simulation())


@app.get("/api/vline")
def api_vline():
    return ui_only(suite.vline_view())


@app.get("/api/sync")
def api_sync():
    return ui_only(suite.sync_view())


@app.post("/api/porch")
def api_porch():
    return ui_only(suite.run_porch())


@app.get("/api/window")
def api_window():
    return ui_only(suite.window_view())


@app.get("/api/coords")
def api_coords():
    return ui_only(suite.coords_view())


@app.post("/api/mid")
def api_mid():
    return ui_only(suite.run_mid())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.get("/api/dual")
def api_dual():
    return ui_only(dual_slot.dual_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.run_neighbor())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.run_suite())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())

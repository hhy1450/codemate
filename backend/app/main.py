"""CodeMate 后端入口：uvicorn app.main:app --port 8300"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import router

WEB_DIR = Path(__file__).resolve().parents[2] / "web"


def create_app() -> FastAPI:
    app = FastAPI(title="CodeMate API", version="0.1.0",
                  description="面向开发者的智能代码生成与辅助工具 — 核心服务")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8501", "http://127.0.0.1:8501",
                       "vscode-webview://*"],
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)

    # 原生 Web 前端（液态玻璃版）：静态托管，API 路由优先匹配
    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    from .config import get_settings
    uvicorn.run("app.main:app", host="127.0.0.1", port=get_settings().port,
                reload=False)

"""FastAPI 入口。

本地启动：
    . .\\env\\env.ps1
    uvicorn app.main:app --reload --reload-dir app --port 8000
"""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.queries import router as queries_router
from app.api.reports import router as reports_router
from app.api.summaries import router as summaries_router
from app.api.timeline import router as timeline_router
from app.core.config import settings
from app.core.errors import register_error_handlers


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """启动时确保运行目录存在（上传、导出、解析产物）。"""
    settings.ensure_dirs()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(documents_router)
    app.include_router(queries_router)
    app.include_router(summaries_router)
    app.include_router(reports_router)
    app.include_router(timeline_router)

    @app.get("/")
    def index() -> dict:
        return {
            "data": {
                "name": settings.app_name,
                "docs": "/docs",
                "health": "/api/health",
                "documents": "/api/documents",
            }
        }

    return app


app = create_app()

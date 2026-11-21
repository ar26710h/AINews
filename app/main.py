"""FastAPI 入口。

本地启动：
    . .\\env\\env.ps1
    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import settings


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.debug)
    app.include_router(health_router)

    @app.get("/")
    def index() -> dict:
        return {
            "data": {
                "name": settings.app_name,
                "docs": "/docs",
                "health": "/api/health",
            }
        }

    return app


app = create_app()

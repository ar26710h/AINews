"""健康检查：确认 API 进程活着、数据库连得上。"""

from fastapi import APIRouter, Response, status

from app.core.db import ping_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(response: Response) -> dict:
    """数据库不通时返回 503，便于部署时做探活。"""
    db_ok = ping_db()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "data": {
            "status": "ok" if db_ok else "degraded",
            "db": "ok" if db_ok else "down",
        }
    }

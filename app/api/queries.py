"""查询任务接口：提交问题、查看任务列表与命中事件。

对应任务书的 F3（查询事件区）与 F4（分析任务列表区）：
- POST /api/queries     提交一个问题，入队后立即返回 202
- GET  /api/tasks       任务列表（查询内容、事件数、事件名、时间、状态）
- GET  /api/tasks/{id}  任务详情 + 命中的事件
"""

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.service import query_service
from app.worker.queue import parse_queue
from app.worker.tasks import run_query_task

router = APIRouter(tags=["queries"])


class QueryRequest(BaseModel):
    query: str = Field(..., description="要查询的问题")
    document_ids: list[int] | None = Field(default=None, description="限定文档范围，空表示全部")


@router.post("/api/queries", status_code=status.HTTP_202_ACCEPTED)
def create_query(payload: QueryRequest, db: Session = Depends(get_db)) -> dict:
    task = query_service.create_task(db, payload.query, payload.document_ids)
    job = parse_queue.enqueue(run_query_task, task.id, job_timeout=600, result_ttl=600)
    return {
        "data": {
            "task_id": task.id,
            "status": task.status,
            "job_id": job.id,
            "queue": parse_queue.name,
        }
    }


@router.get("/api/tasks")
def list_tasks(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    tasks = query_service.list_tasks(db, limit=limit)
    return {"data": [query_service.to_dict(t) for t in tasks]}


@router.get("/api/tasks/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)) -> dict:
    task = query_service.get_task(db, task_id)
    return {
        "data": {
            "task": query_service.to_dict(task),
            "events": query_service.task_events(db, task),
        }
    }

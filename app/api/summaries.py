"""时间线摘要接口（F5）。

- POST /api/summaries            按范围生成摘要（同步，约 10–20 秒）
- GET  /api/summaries            历史摘要列表
- GET  /api/summaries/{id}       摘要详情
- GET  /api/summaries/{id}/md    下载 Markdown
"""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.service import summary_service

router = APIRouter(prefix="/api/summaries", tags=["summaries"])


class SummaryRequest(BaseModel):
    document_ids: list[int] | None = Field(default=None, description="限定文档范围，空表示全部")
    date_from: date | None = Field(default=None, description="起始日期")
    date_to: date | None = Field(default=None, description="结束日期")


@router.post("")
def create_summary(payload: SummaryRequest, db: Session = Depends(get_db)) -> dict:
    record = summary_service.generate(
        db,
        document_ids=payload.document_ids,
        date_from=payload.date_from,
        date_to=payload.date_to,
    )
    return {"data": summary_service.to_dict(record)}


@router.get("")
def list_summaries(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)) -> dict:
    rows = summary_service.list_summaries(db, limit=limit)
    return {
        "data": [
            {
                "id": r.id,
                "title": r.title,
                "event_count": r.event_count,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get("/{summary_id}")
def get_summary(summary_id: int, db: Session = Depends(get_db)) -> dict:
    return {"data": summary_service.to_dict(summary_service.get_summary(db, summary_id))}


@router.get("/{summary_id}/md", response_class=PlainTextResponse)
def download_summary(summary_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    record = summary_service.get_summary(db, summary_id)
    return PlainTextResponse(
        content=f"# {record.title}\n\n{record.content}\n",
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="summary-{record.id}.md"'},
    )

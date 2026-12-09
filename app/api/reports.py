"""分析报告接口（F6）。

- POST /api/reports          生成报告（同步）
- GET  /api/reports          历史列表
- GET  /api/reports/{id}     详情（含正文）
- PUT  /api/reports/{id}     保存编辑（标题 / 正文）
- GET  /api/reports/{id}/md  下载 Markdown（F7 之前先用它交付）
"""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.service import report_service

router = APIRouter(prefix="/api/reports", tags=["reports"])


class ReportRequest(BaseModel):
    document_ids: list[int] | None = Field(default=None, description="限定文档范围，空表示全部")
    date_from: date | None = None
    date_to: date | None = None


class ReportUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


@router.post("")
def create_report(payload: ReportRequest, db: Session = Depends(get_db)) -> dict:
    record = report_service.generate(
        db,
        document_ids=payload.document_ids,
        date_from=payload.date_from,
        date_to=payload.date_to,
    )
    return {"data": report_service.to_dict(record)}


@router.get("")
def list_reports(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)) -> dict:
    rows = report_service.list_reports(db, limit=limit)
    return {"data": [report_service.to_dict(r, with_content=False) for r in rows]}


@router.get("/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db)) -> dict:
    return {"data": report_service.to_dict(report_service.get_report(db, report_id))}


@router.put("/{report_id}")
def update_report(report_id: int, payload: ReportUpdate, db: Session = Depends(get_db)) -> dict:
    record = report_service.update(db, report_id, title=payload.title, content=payload.content)
    return {"data": report_service.to_dict(record)}


@router.get("/{report_id}/md", response_class=PlainTextResponse)
def download_report(report_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    record = report_service.get_report(db, report_id)
    return PlainTextResponse(
        content=record.content + "\n",
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="report-{record.id}.md"'},
    )

"""时间线接口：聚合事件、统计、导出 Markdown 报告。"""

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.service import timeline_service

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("")
def get_timeline(
    date_from: date | None = Query(default=None, description="起始日期 YYYY-MM-DD"),
    date_to: date | None = Query(default=None, description="结束日期 YYYY-MM-DD"),
    category: str | None = Query(default=None, description="按类别过滤"),
    include_planned: bool = Query(default=False, description="是否包含“计划/背景”事件"),
    db: Session = Depends(get_db),
) -> dict:
    events = timeline_service.list_timeline(
        db,
        date_from=date_from,
        date_to=date_to,
        category=category,
        include_planned=include_planned,
    )
    stats = timeline_service.build_stats(events)
    # 默认隐藏了多少条“计划/背景”，给前端一句提示
    stats["planned_hidden"] = 0 if include_planned else timeline_service.count_planned(db)
    return {"data": {"events": events, "stats": stats}}


@router.get("/report", response_class=PlainTextResponse)
def export_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category: str | None = Query(default=None),
    include_planned: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    events = timeline_service.list_timeline(
        db,
        date_from=date_from,
        date_to=date_to,
        category=category,
        include_planned=include_planned,
    )
    stats = timeline_service.build_stats(events)
    markdown = timeline_service.build_markdown(events, stats)
    return PlainTextResponse(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="timeline-report.md"'},
    )

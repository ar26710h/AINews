"""时间线摘要业务：取事件 → 生成叙述 → 落库。

摘要只吃"已发生"的事件（计划/背景不进时间线，也不该进摘要），
并复用时间线的合并逻辑，避免同一件事在摘要里说两遍。
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.model import TimelineSummary
from app.pipeline.summary import build_summary
from app.service import timeline_service

logger = logging.getLogger(__name__)


def _scope_ids(raw: list[int] | None) -> list[int] | None:
    return raw or None


def generate(
    db: Session,
    *,
    document_ids: list[int] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> TimelineSummary:
    ids = _scope_ids(document_ids)
    events = timeline_service.list_timeline(
        db, date_from=date_from, date_to=date_to, document_ids=ids, include_planned=False
    )
    # 无日期事件不进摘要（没法按时间叙述）
    events = [e for e in events if e.get("event_time")]
    if not events:
        raise ApiError(400, "no_events", "选定范围内没有已发生的事件，无法生成摘要")

    try:
        result = build_summary(events)
    except Exception as exc:  # noqa: BLE001
        logger.exception("摘要生成失败")
        raise ApiError(502, "summary_failed", f"摘要生成失败：{str(exc)[:200]}") from exc

    record = TimelineSummary(
        title=result["title"],
        document_ids=",".join(str(i) for i in ids) if ids else None,
        date_from=date_from,
        date_to=date_to,
        event_count=len(events),
        content=result["markdown"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("摘要完成 id=%s 事件数=%d", record.id, record.event_count)
    return record


def list_summaries(db: Session, limit: int = 20) -> list[TimelineSummary]:
    stmt = select(TimelineSummary).order_by(TimelineSummary.id.desc()).limit(limit)
    return list(db.scalars(stmt))


def get_summary(db: Session, summary_id: int) -> TimelineSummary:
    record = db.get(TimelineSummary, summary_id)
    if record is None:
        raise ApiError(404, "not_found", f"摘要 {summary_id} 不存在")
    return record


def to_dict(record: TimelineSummary) -> dict:
    return {
        "id": record.id,
        "title": record.title,
        "document_ids": record.document_ids,
        "event_count": record.event_count,
        "date_from": record.date_from.isoformat() if record.date_from else None,
        "date_to": record.date_to.isoformat() if record.date_to else None,
        "content": record.content,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }

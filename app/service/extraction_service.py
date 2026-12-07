"""抽取业务：读 Markdown → 调 pipeline → 覆盖写入 events。"""

import re
from datetime import date

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.core.errors import ApiError
from app.model import Document, DocumentStatus, Event
from app.pipeline.extract import extract_from_markdown

# 文件名里通常带发布日期，如 07_2026-01-14_价格承诺落地.pdf
_DATE_IN_NAME = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def _published_at(doc: Document) -> date | None:
    """文章发布日期：优先取文件名里的日期，退回上传时间。

    只写“4 月 10 日”的正文必须靠这个锚点补全年份，否则模型会拿文中出现的
    其他年份（比如“2024 年起加征”）当默认值，导致年份错。
    """
    match = _DATE_IN_NAME.search(doc.filename or "")
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            pass
    return doc.created_at.date() if doc.created_at else None

EVENT_FIELDS = (
    "title",
    "summary",
    "event_time",
    "time_precision",
    "location",
    "actors",
    "category",
    "importance",
    "event_status",
    "evidence",
    "confidence",
)


def extract_for_document(db: Session, doc: Document) -> int:
    """对已解析的文档抽取事件；重复抽取会先清空旧事件，避免叠加。"""
    if not doc.markdown_path:
        raise ApiError(409, "not_parsed", "文档还没有解析结果，请先触发解析")

    markdown_path = PROJECT_ROOT / doc.markdown_path
    if not markdown_path.exists():
        raise ApiError(409, "not_parsed", f"解析产物不存在：{doc.markdown_path}")

    events = extract_from_markdown(
        markdown_path.read_text(encoding="utf-8"),
        published_at=_published_at(doc),
        source_name=doc.filename,
    )

    db.execute(delete(Event).where(Event.document_id == doc.id))
    for item in events:
        db.add(Event(document_id=doc.id, **{k: item[k] for k in EVENT_FIELDS}))

    doc.status = DocumentStatus.EXTRACTED
    doc.error_message = None
    db.commit()
    return len(events)


def list_events(db: Session, document_id: int) -> list[Event]:
    from sqlalchemy import select

    stmt = (
        select(Event)
        .where(Event.document_id == document_id)
        .order_by(Event.event_time.is_(None), Event.event_time, Event.id)
    )
    return list(db.scalars(stmt))


def event_to_dict(event: Event) -> dict:
    return {
        "id": event.id,
        "document_id": event.document_id,
        "title": event.title,
        "summary": event.summary,
        "event_time": event.event_time.date().isoformat() if event.event_time else None,
        "time_precision": event.time_precision,
        "location": event.location,
        "actors": event.actors,
        "category": event.category,
        "importance": event.importance,
        "event_status": event.event_status or "已发生",
        "evidence": event.evidence,
        "confidence": round(event.confidence or 0.0, 3),
    }

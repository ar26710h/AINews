"""时间线聚合：把各文档的事件按时间排序，并给出统计与报告文本。"""

from collections import Counter
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.model import Document, Event

IMPORTANCE_LABEL = {1: "常规", 2: "局部", 3: "区域/行业", 4: "全国重要", 5: "重大"}


def list_timeline(
    db: Session,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    limit: int = 500,
) -> list[dict]:
    """按事件时间升序返回；没有时间的排在最后。"""
    stmt = select(Event, Document.filename).join(Document, Document.id == Event.document_id)
    if date_from:
        stmt = stmt.where(Event.event_time >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        stmt = stmt.where(Event.event_time <= datetime.combine(date_to, datetime.max.time()))
    if category:
        stmt = stmt.where(Event.category == category)

    stmt = stmt.order_by(Event.event_time.is_(None), Event.event_time, Event.id).limit(limit)

    rows = []
    for event, filename in db.execute(stmt):
        rows.append(
            {
                "id": event.id,
                "document_id": event.document_id,
                "filename": filename,
                "title": event.title,
                "summary": event.summary,
                "event_time": event.event_time.date().isoformat() if event.event_time else None,
                "time_precision": event.time_precision,
                "location": event.location,
                "actors": event.actors,
                "category": event.category or "其它",
                "importance": event.importance,
                "confidence": round(event.confidence or 0.0, 3),
                "evidence": event.evidence,
            }
        )
    return rows


def build_stats(events: list[dict]) -> dict:
    by_category = Counter(e["category"] for e in events)
    by_importance = Counter(str(e["importance"]) for e in events)
    dated = [e for e in events if e["event_time"]]
    return {
        "total": len(events),
        "dated": len(dated),
        "by_category": dict(by_category),
        "by_importance": dict(sorted(by_importance.items())),
        "earliest": dated[0]["event_time"] if dated else None,
        "latest": dated[-1]["event_time"] if dated else None,
    }


def build_markdown(events: list[dict], stats: dict) -> str:
    lines = [
        "# 事件时间线报告",
        "",
        f"- 事件总数：{stats['total']}（有时间信息的 {stats['dated']} 条）",
        f"- 时间跨度：{stats['earliest'] or '—'} ~ {stats['latest'] or '—'}",
        f"- 类别分布：{ '、'.join(f'{k} {v}' for k, v in stats['by_category'].items()) or '—'}",
        "",
        "| 时间 | 标题 | 类别 | 重要度 | 地点 | 来源文档 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for event in events:
        lines.append(
            "| {time} | {title} | {category} | {importance} | {location} | {filename} |".format(
                time=event["event_time"] or "—",
                title=event["title"].replace("|", "\\|"),
                category=event["category"],
                importance=f"{event['importance']}（{IMPORTANCE_LABEL.get(event['importance'], '')}）",
                location=event["location"] or "—",
                filename=event["filename"],
            )
        )

    lines += ["", "## 事件详情", ""]
    for event in events:
        lines.append(f"### {event['title']}")
        lines.append("")
        if event["summary"]:
            lines.append(f"{event['summary']}")
            lines.append("")
        lines.append(f"- 时间：{event['event_time'] or '未确定'}（{event['time_precision'] or 'unknown'}）")
        lines.append(f"- 类别 / 重要度：{event['category']} / {event['importance']}")
        lines.append(f"- 地点 / 参与方：{event['location'] or '—'} / {event['actors'] or '—'}")
        lines.append(f"- 置信度：{event['confidence']}")
        lines.append(f"- 来源：{event['filename']}")
        lines.append(f"- 证据：{event['evidence'] or '—'}")
        lines.append("")

    return "\n".join(lines)

"""报告业务：汇总时间线 → 生成叙述 → 拼 Markdown → 存库 / 编辑。

表格和统计由代码生成，只让模型写概述与分析，
这样报告里的数字永远和时间线一致，不会出现"模型复述错数字"。
"""

from __future__ import annotations

import logging
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.model import Report
from app.pipeline.report import build_narrative
from app.service import timeline_service

logger = logging.getLogger(__name__)


def _cell(text: str | None) -> str:
    """表格单元格转义：竖线会破坏 Markdown 表格。"""
    return (text or "").replace("|", "／").replace("\n", " ")


def _sources(row: dict) -> str:
    """来源只显示文档序号（01、07），完整文件名放进括号会有 6 个字符的干扰。"""
    names = [s.get("filename", "") for s in row.get("sources") or []]
    short = [n.split("_")[0] for n in names if n]
    if short:
        return "、".join(dict.fromkeys(short))
    return (row.get("filename") or "").split("_")[0]


def _render(narrative: dict, rows: list[dict], stats: dict, scope: str) -> str:
    lines: list[str] = [
        f"# {narrative['title']}",
        "",
        f"> 生成时间：{datetime.now():%Y-%m-%d %H:%M}　范围：{scope}　事件数：{len(rows)}",
        "",
        "## 一、概述",
        "",
        narrative["overview"] or "（未生成）",
        "",
        "## 二、时间线",
        "",
        "| 时间 | 事件 | 类别 | 重要度 | 来源 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['event_time']} | {_cell(row['title'])} | {row.get('category') or '其它'} "
            f"| {row.get('importance') or 1} | {_cell(_sources(row))} |"
        )

    lines += ["", "## 三、事件分析", ""]
    lines.append(narrative["analysis"] or "（未生成）")

    by_category = stats.get("by_category") or {}
    dist = "、".join(f"{name} {count} 个" for name, count in by_category.items()) or "—"
    lines += [
        "",
        "## 四、数据说明",
        "",
        f"- 有效事件：{len(rows)} 个（仅统计已发生事件）",
        f"- 时间跨度：{stats.get('earliest') or '—'} ~ {stats.get('latest') or '—'}",
        f"- 类别分布：{dist}",
        "- 事件由模型从新闻 PDF 中抽取，数字与日期以原文为准；本报告只做归纳，未补充外部信息。",
        "",
    ]
    return "\n".join(lines)


def generate(
    db: Session,
    *,
    document_ids: list[int] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Report:
    ids = document_ids or None
    rows = timeline_service.list_timeline(
        db, date_from=date_from, date_to=date_to, document_ids=ids, include_planned=False
    )
    rows = [r for r in rows if r.get("event_time")]
    if not rows:
        raise ApiError(400, "no_events", "选定范围内没有已发生的事件，无法生成报告")

    stats = timeline_service.build_stats(rows)
    scope = f"文档 {','.join(str(i) for i in ids)}" if ids else "全部文档"
    try:
        narrative = build_narrative(rows, scope=scope)
    except Exception as exc:  # noqa: BLE001
        logger.exception("报告生成失败")
        raise ApiError(502, "report_failed", f"报告生成失败：{str(exc)[:200]}") from exc

    content = _render(narrative, rows, stats, scope)

    record = Report(
        title=narrative["title"],
        document_ids=",".join(str(i) for i in ids) if ids else None,
        date_from=date_from,
        date_to=date_to,
        event_count=len(rows),
        content=content,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("报告生成 id=%s 事件数=%d", record.id, record.event_count)
    return record


def update(db: Session, report_id: int, *, title: str | None = None, content: str | None = None) -> Report:
    record = get_report(db, report_id)
    if title is not None:
        clean = title.strip()
        if not clean:
            raise ApiError(400, "empty_title", "标题不能为空")
        record.title = clean[:255]
        # 正文首行的 "# 标题" 跟着改，否则预览里标题和正文对不上
        if content is None:
            lines = record.content.split("\n")
            if lines and lines[0].startswith("# "):
                lines[0] = f"# {record.title}"
                record.content = "\n".join(lines)
    if content is not None:
        if not content.strip():
            raise ApiError(400, "empty_content", "正文不能为空")
        record.content = content
    db.commit()
    db.refresh(record)
    return record


def list_reports(db: Session, limit: int = 20) -> list[Report]:
    stmt = select(Report).order_by(Report.id.desc()).limit(limit)
    return list(db.scalars(stmt))


def get_report(db: Session, report_id: int) -> Report:
    record = db.get(Report, report_id)
    if record is None:
        raise ApiError(404, "not_found", f"报告 {report_id} 不存在")
    return record


def to_dict(record: Report, *, with_content: bool = True) -> dict:
    data = {
        "id": record.id,
        "title": record.title,
        "document_ids": record.document_ids,
        "event_count": record.event_count,
        "date_from": record.date_from.isoformat() if record.date_from else None,
        "date_to": record.date_to.isoformat() if record.date_to else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }
    if with_content:
        data["content"] = record.content
    return data

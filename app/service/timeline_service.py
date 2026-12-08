"""时间线聚合：把各文档的事件按时间排序，合并重复，并给出统计与报告文本。

为什么要在这里合并：事件是按文档抽的，同一个新闻节点往往在多篇稿子里各出现一次
（综述稿 + 当日稿），直接 union 会让时间线出现“同日重复”。
合并放在展示/聚合层而不是入库层，好处是每篇文档的事件保持独立、可单独重抽。
"""

import difflib
import re
from collections import Counter
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.model import Document, Event

IMPORTANCE_LABEL = {1: "常规", 2: "局部", 3: "区域/行业", 4: "全国重要", 5: "重大"}

# 同一天的事件是否算“同一件事”，用三个信号里任意一个：
#   1) 标题几乎一致（≥ MERGE_TITLE_SIM）；
#   2) 摘要几乎一致（≥ MERGE_SUMMARY_SIM）——同一事件换个标题写，摘要通常很像；
#   3) 摘要里的**实质数字**重合（≥2 个相同，或有小数点/百分数相同）——同一份税率表被抽了两次。
#
# 保护：两边都有实质数字、却一个都不相同 → 视为两件事，除非标题高度相似。
#   没有这条，248/258（“临时关税7月4日起实施” vs “不予追溯征收”，相似度 0.231）
#   会被误并；251/267（“终裁草案” vs “终裁税率披露”，标题 0.125 但税率全同）会被漏并。
MERGE_TITLE_SIM = 0.5
MERGE_SUMMARY_SIM = 0.45

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def _substantive_numbers(text: str, day: str) -> set[str]:
    """取文本里的数字，去掉年份和当天的月/日（同一天的事件必然共享这些）。"""
    numbers = set(_NUMBER_RE.findall(text or ""))
    month = str(int(day[5:7]))
    dom = str(int(day[8:10]))
    drop = {day[:4], day[:4][2:], day[5:7], month, day[8:10], dom}
    return {n for n in numbers if n not in drop}


def _norm(text: str) -> str:
    """去空白与标点、转小写，只用于相似度比较。"""
    return re.sub(r"[\s\W_]+", "", (text or "").lower())


def _actor_set(text: str | None) -> set[str]:
    if not text:
        return set()
    parts = re.split(r"[、,，;；/]", text)
    return {p.strip() for p in parts if p.strip()}


def _merge_duplicates(rows: list[dict]) -> list[dict]:
    """同一天、标题相似的事件合并成一条，来源收成列表。

    合并时保留信息更全的一条（summary 更长），重要度/置信度取高值，
    actors 取并集，sources 记录所有来源文档，便于报告里写“据某某报道”。
    """
    kept: list[dict] = []
    by_day: dict[str, list[dict]] = {}

    for row in rows:
        day = row["event_time"]
        if not day:
            kept.append(row)
            continue

        same_day = by_day.setdefault(day, [])
        row_numbers = _substantive_numbers(f"{row['title']} {row.get('summary') or ''}", day)
        row_title = _norm(row["title"])
        row_summary = _norm(row.get("summary") or "")

        target = None
        for cand in same_day:
            title_sim = difflib.SequenceMatcher(None, row_title, _norm(cand["title"])).ratio()
            summary_sim = difflib.SequenceMatcher(
                None, row_summary, _norm(cand.get("summary") or "")
            ).ratio()
            shared = row_numbers & _substantive_numbers(
                f"{cand['title']} {cand.get('summary') or ''}", day
            )

            same_fact = (
                title_sim >= MERGE_TITLE_SIM
                or summary_sim >= MERGE_SUMMARY_SIM
                or len(shared) >= 2
                or any("." in n for n in shared)
            )
            # 数字冲突保护：两边都有实质数字却毫无重合，视为不同事实
            if same_fact and row_numbers and cand["title"] and shared == set():
                cand_numbers = _substantive_numbers(
                    f"{cand['title']} {cand.get('summary') or ''}", day
                )
                if cand_numbers and title_sim < 0.7:
                    same_fact = False

            if same_fact:
                target = cand
                break

        if target is None:
            row["sources"] = [{"document_id": row["document_id"], "filename": row["filename"]}]
            same_day.append(row)
            kept.append(row)
            continue

        # 合并进已有节点
        if len(row.get("summary") or "") > len(target.get("summary") or ""):
            target["summary"] = row["summary"]
            target["title"] = row["title"]
            target["evidence"] = row["evidence"]
        target["importance"] = max(target["importance"], row["importance"])
        target["confidence"] = max(target["confidence"], row["confidence"])
        merged_actors = _actor_set(target.get("actors")) | _actor_set(row.get("actors"))
        if merged_actors:
            target["actors"] = "、".join(sorted(merged_actors))
        for src in row.get("sources") or [{"document_id": row["document_id"], "filename": row["filename"]}]:
            # 按文件名去重：同一份 PDF 被重复上传时，来源列表里只保留一条
            if src["filename"] not in {s["filename"] for s in target["sources"]}:
                target["sources"].append(src)

    return kept


def list_timeline(
    db: Session,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    document_ids: list[int] | None = None,
    include_planned: bool = False,
    limit: int = 500,
) -> list[dict]:
    """按事件时间升序返回；没有时间的排在最后。

    document_ids：只统计这几篇文档（None 或空 = 全部）。
    include_planned=False（默认）只返回模型判定为“已发生”的事件：
    “计划/背景”不删除、仍在库里，只是默认不进入时间线与报告。
    """
    stmt = select(Event, Document.filename).join(Document, Document.id == Event.document_id)
    if document_ids:
        stmt = stmt.where(Event.document_id.in_(document_ids))
    if not include_planned:
        stmt = stmt.where(Event.event_status == "已发生")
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
                "event_status": event.event_status or "已发生",
                "confidence": round(event.confidence or 0.0, 3),
                "evidence": event.evidence,
                # 统一初始化来源：无日期事件不会走合并分支，这里不填就会出现"无来源"
                "sources": [{"document_id": event.document_id, "filename": filename}],
            }
        )
    return _merge_duplicates(rows)


def count_planned(db: Session, document_ids: list[int] | None = None) -> int:
    """被默认过滤掉的“计划/背景”事件数，用于在界面上提示（跟随文档筛选）。"""
    stmt = select(Event.id).where(Event.event_status != "已发生")
    if document_ids:
        stmt = stmt.where(Event.document_id.in_(document_ids))
    return len(list(db.scalars(stmt)))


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
        sources = "、".join(s["filename"] for s in event.get("sources") or []) or event["filename"]
        # 精确到月的只写年月，避免读者把它当成当月 1 日
        if event["time_precision"] == "month" and event["event_time"]:
            time_text = f"{event['event_time'][:7]}（月）"
        else:
            time_text = event["event_time"] or "—"
        lines.append(
            "| {time} | {title} | {category} | {importance} | {location} | {filename} |".format(
                time=time_text,
                title=event["title"].replace("|", "\\|"),
                category=event["category"],
                importance=f"{event['importance']}（{IMPORTANCE_LABEL.get(event['importance'], '')}）",
                location=event["location"] or "—",
                filename=sources,
            )
        )

    lines += ["", "## 事件详情", ""]
    for event in events:
        lines.append(f"### {event['title']}")
        lines.append("")
        if event["summary"]:
            lines.append(f"{event['summary']}")
            lines.append("")
        # 精确到月的只写年月，避免被当成当月 1 日
        if event["time_precision"] == "month" and event["event_time"]:
            time_text = f"{event['event_time'][:7]}（精确到月）"
        elif event["time_precision"] == "unknown":
            time_text = event["event_time"] or "未确定"
        else:
            time_text = event["event_time"] or "未确定"
        sources = "、".join(s["filename"] for s in event.get("sources") or []) or event["filename"]
        lines.append(f"- 时间：{time_text}")
        lines.append(f"- 类别 / 重要度：{event['category']} / {event['importance']}")
        lines.append(f"- 地点 / 参与方：{event['location'] or '—'} / {event['actors'] or '—'}")
        lines.append(f"- 置信度：{event['confidence']}")
        lines.append(f"- 来源：{sources}")
        lines.append(f"- 证据：{event['evidence'] or '—'}")
        lines.append("")

    return "\n".join(lines)

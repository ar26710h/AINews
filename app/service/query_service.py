"""查询任务业务：创建、执行、查询列表与详情。

任务状态机：queued → running → succeeded / failed。
执行放在 worker 里（大模型调用有延迟），接口只入队。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.model import AnalysisTask, TaskStatus
from app.pipeline.query import grade_events
from app.service import timeline_service

logger = logging.getLogger(__name__)


def create_task(db: Session, query_text: str, document_ids: list[int] | None = None) -> AnalysisTask:
    text = (query_text or "").strip()
    if not text:
        raise ApiError(400, "empty_query", "查询内容不能为空")
    if len(text) > 500:
        raise ApiError(400, "query_too_long", "查询内容最多 500 字")

    task = AnalysisTask(
        query_text=text,
        status=TaskStatus.QUEUED,
        document_ids=",".join(str(i) for i in document_ids) if document_ids else None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def list_tasks(db: Session, limit: int = 50) -> list[AnalysisTask]:
    stmt = select(AnalysisTask).order_by(AnalysisTask.id.desc()).limit(limit)
    return list(db.scalars(stmt))


def get_task(db: Session, task_id: int) -> AnalysisTask:
    task = db.get(AnalysisTask, task_id)
    if task is None:
        raise ApiError(404, "not_found", f"任务 {task_id} 不存在")
    return task


def _scope_ids(task: AnalysisTask) -> list[int] | None:
    if not task.document_ids:
        return None
    ids = [int(p) for p in task.document_ids.split(",") if p.strip().isdigit()]
    return ids or None


def run_task(db: Session, task_id: int) -> dict:
    """执行一次查询：在候选事件里挑出相关事件并回写任务。"""
    task = db.get(AnalysisTask, task_id)
    if task is None:
        logger.warning("task %s 不存在", task_id)
        return {"ok": False, "error": "not found"}

    task.status = TaskStatus.RUNNING
    task.error_message = None
    db.commit()

    try:
        rows = timeline_service.list_timeline(db, document_ids=_scope_ids(task), include_planned=False)
        graded = grade_events(task.query_text, rows)
        levels = graded["levels"]

        # level=2 直接回答；level=1 作为"相关背景"一起存快照，前端折叠展示
        scores = graded.get("scores") or {}
        snapshot = []
        for row in rows:
            level = levels.get(row["id"], 0)
            if level == 0:
                continue
            snapshot.append({
                "id": row["id"],
                "event_time": row["event_time"],
                "title": row["title"],
                "summary": row.get("summary"),
                "category": row.get("category"),
                "importance": row.get("importance"),
                "level": level,
                "score": scores.get(row["id"], 0),
                "sources": row.get("sources") or [],
            })

        # 先按 level 降序，再按相关度降序，同分按日期（无分数时日期兜底）
        snapshot.sort(key=lambda x: (-x["level"], -x["score"], x["event_time"] or "9999"))
        direct = [item for item in snapshot if item["level"] == 2]

        task.event_count = len(direct)
        task.event_titles = "、".join(item["title"] for item in direct)[:2000] or None
        task.matched_event_ids = json.dumps([item["id"] for item in direct])
        task.answer_events = json.dumps(snapshot, ensure_ascii=False)
        task.answerable = bool(graded["answerable"])
        task.missing = graded["missing"] or None
        task.llm_reason = graded["reason"] or None
        task.status = TaskStatus.SUCCEEDED
        task.finished_at = datetime.now()
        db.commit()
        logger.info("查询完成 task=%s 直接命中 %d 条，背景 %d 条，answerable=%s",
                    task_id, len(direct), len(snapshot) - len(direct), task.answerable)
        return {"ok": True, "task_id": task_id, "events": len(direct)}

    except Exception as exc:  # noqa: BLE001  任何失败都要落库
        logger.exception("查询失败 task=%s", task_id)
        db.rollback()
        failed = db.get(AnalysisTask, task_id)
        if failed is not None:
            failed.status = TaskStatus.FAILED
            failed.error_message = str(exc)[:500]
            failed.finished_at = datetime.now()
            db.commit()
        return {"ok": False, "task_id": task_id, "error": str(exc)[:200]}


def task_events(db: Session, task: AnalysisTask) -> list[dict]:
    """任务命中的事件：优先读快照（重抽后 id 变了也不会空白），老任务回退到实时查询。"""
    if task.answer_events:
        try:
            return json.loads(task.answer_events)
        except json.JSONDecodeError:
            pass

    if not task.matched_event_ids:
        return []
    try:
        ids = set(json.loads(task.matched_event_ids))
    except json.JSONDecodeError:
        return []
    rows = timeline_service.list_timeline(db, document_ids=_scope_ids(task), include_planned=False)
    return [dict(row, level=2) for row in rows if row["id"] in ids]


def to_dict(task: AnalysisTask) -> dict:
    background = 0
    if task.answer_events:
        try:
            background = sum(1 for item in json.loads(task.answer_events) if item.get("level") == 1)
        except json.JSONDecodeError:
            background = 0
    return {
        "id": task.id,
        "query_text": task.query_text,
        "status": task.status,
        "document_ids": task.document_ids,
        "event_count": task.event_count,
        "event_titles": task.event_titles,
        "background_count": background,
        "answerable": task.answerable,
        "missing": task.missing,
        "llm_reason": task.llm_reason,
        "error_message": task.error_message,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "finished_at": task.finished_at.isoformat() if task.finished_at else None,
    }

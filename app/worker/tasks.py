"""后台任务：调用 MinerU 解析 PDF。

约定（风险 R5）：任务内部把结果写回数据库，**任何异常都落成 `failed` 并记录错误**，
不让文档卡在 `parsing`；异常同时写日志，便于排查。
"""

import logging

from app.core.config import PROJECT_ROOT, settings
from app.core.db import SessionLocal
from app.model import Document, DocumentStatus
from app.pipeline.mineru import parse_pdf

logger = logging.getLogger(__name__)


def _rel(path) -> str:
    return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")


def _compact_error(exc: Exception, limit: int = 800) -> str:
    """把异常压成一段可读文本：首行 + 日志最后几行，避免整段 traceback 入库。"""
    text = str(exc).strip()
    head, sep, tail = text.partition("--- mineru log tail ---")
    if sep:
        tail_lines = [ln for ln in tail.strip().splitlines() if ln.strip()][-3:]
        text = head.strip() + "\n" + "\n".join(tail_lines)
    return text[:limit]


def parse_document(document_id: int) -> dict:
    """把指定文档解析成 Markdown。

    返回 dict 用于 RQ 记录结果；真正的状态以数据库为准。
    """
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if doc is None:
            logger.warning("document %s 不存在", document_id)
            return {"ok": False, "document_id": document_id, "error": "not found"}

        doc.status = DocumentStatus.PARSING
        doc.error_message = None
        db.commit()

        pdf_path = PROJECT_ROOT / doc.stored_path
        out_dir = settings.parse_out_dir / str(doc.id)

        try:
            result = parse_pdf(pdf_path, out_dir)
        except Exception as exc:  # noqa: BLE001  任何失败都要落库，不能抛给队列后就不管
            logger.exception("解析失败 document_id=%s", document_id)
            db.rollback()
            failed = db.get(Document, document_id)
            if failed is not None:
                failed.status = DocumentStatus.FAILED
                failed.error_message = _compact_error(exc)
                db.commit()
            return {"ok": False, "document_id": document_id, "error": str(exc)[:1000]}

        doc.markdown_path = _rel(result.markdown_path)
        doc.status = DocumentStatus.PARSED
        db.commit()
        logger.info("解析完成 document_id=%s 耗时 %.1fs", document_id, result.elapsed)
        return {
            "ok": True,
            "document_id": document_id,
            "markdown_path": doc.markdown_path,
            "elapsed": round(result.elapsed, 1),
        }

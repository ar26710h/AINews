"""文档业务：接收上传 → 落盘 → 合理性检查 → 写库；以及删除文档。

本步只做“存下来并确认它能被处理”，不解析、不抽取。
"""

import re
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, settings
from app.core.errors import ApiError
from app.model import Document, DocumentStatus, Event
from app.pipeline.pdf_check import InvalidPdfError, ensure_acceptable

ALLOWED_SUFFIXES = {".pdf"}
MAX_UPLOAD_MB = 50
CHUNK_SIZE = 1024 * 1024

# 去掉路径分隔符和 Windows 不允许的字符，避免 ../ 之类的路径穿越
_ILLEGAL_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _safe_name(raw: str) -> str:
    """取纯文件名并清洗非法字符；后缀不对直接拒绝。"""
    name = Path(raw or "document.pdf").name
    name = _ILLEGAL_CHARS.sub("_", name).strip() or "document.pdf"
    if Path(name).suffix.lower() not in ALLOWED_SUFFIXES:
        raise ApiError(400, "unsupported_type", "只支持上传 PDF 文件")
    return name


def _to_rel(path: Path) -> str:
    """转成相对项目根的路径，换机器/搬目录都不受影响。"""
    return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")


def create_from_upload(db: Session, upload: UploadFile) -> Document:
    """把上传流分块写到 data/uploads/<uuid>/<原名>，并写入数据库。"""
    filename = _safe_name(upload.filename or "")
    doc_key = uuid.uuid4().hex
    target_dir = settings.upload_dir / doc_key
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename

    limit = MAX_UPLOAD_MB * 1024 * 1024
    written = 0
    try:
        with target.open("wb") as fh:
            while True:
                chunk = upload.file.read(CHUNK_SIZE)
                if not chunk:
                    break
                written += len(chunk)
                if written > limit:
                    raise ApiError(413, "file_too_large", f"文件超过 {MAX_UPLOAD_MB} MB")
                fh.write(chunk)
        if written == 0:
            raise ApiError(400, "empty_file", "上传的文件是空的")
    except ApiError:
        target.unlink(missing_ok=True)
        raise
    finally:
        upload.file.close()

    # 落盘后立刻做一次“是不是单篇新闻”的检查：不合格的文件当场拒绝，
    # 不进入解析队列，也就不会白跑几分钟 GPU 再报一个看不懂的错。
    try:
        info = ensure_acceptable(target)
    except InvalidPdfError as exc:
        target.unlink(missing_ok=True)
        try:
            target_dir.rmdir()
        except OSError:
            pass
        raise ApiError(400, exc.code, exc.message) from exc

    doc = Document(
        filename=filename,
        stored_path=_to_rel(target),
        status=DocumentStatus.UPLOADED,
        page_count=info.pages,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document(db: Session, document_id: int) -> Document:
    doc = db.get(Document, document_id)
    if doc is None:
        raise ApiError(404, "not_found", f"文档 {document_id} 不存在")
    return doc


def list_documents(db: Session, limit: int = 50) -> list[Document]:
    stmt = select(Document).order_by(Document.id.desc()).limit(limit)
    return list(db.scalars(stmt))


def delete_document(db: Session, document_id: int) -> dict:
    """删除文档及其事件、上传文件与解析产物。

    顺序：先删事件（外键约束），再删记录，最后清文件。
    文件清理是 best-effort：删不掉（比如正被占用）只跳过，不能因此回滚数据库删除，
    否则会留下“记录没了、文件还在”的更难处理的状态。
    """
    doc = get_document(db, document_id)
    stored_path = PROJECT_ROOT / doc.stored_path

    db.execute(delete(Event).where(Event.document_id == doc.id))
    db.delete(doc)
    db.commit()

    removed: list[str] = []
    for target in (stored_path.parent, settings.parse_out_dir / str(document_id)):
        try:
            resolved = target.resolve()
            # 只允许删 uploads/ 与 parse-out/ 内部目录，避免路径异常时误删别处
            inside = (
                settings.upload_dir.resolve() in resolved.parents
                or settings.parse_out_dir.resolve() in resolved.parents
            )
            if inside and resolved.is_dir():
                shutil.rmtree(resolved)
                removed.append(str(resolved))
        except OSError:
            continue

    return {"document_id": document_id, "removed_dirs": removed}


def to_dict(doc: Document) -> dict:
    """对外 JSON 形状，避免把 ORM 对象直接暴露出去。"""
    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "markdown_path": doc.markdown_path,
        "page_count": doc.page_count,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
    }

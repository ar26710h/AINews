"""文档接口：上传、列表、详情、触发解析。

路由层只做参数校验与编排，业务逻辑在 app/service/document_service.py。
"""

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ApiError
from app.model import DocumentStatus
from app.service import document_service, extraction_service
from app.worker.queue import parse_queue
from app.worker.tasks import extract_document, parse_document

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(..., description="待解析的新闻 PDF"),
    db: Session = Depends(get_db),
) -> dict:
    """上传 PDF，落盘并登记一条 documents 记录（状态 uploaded）。"""
    doc = document_service.create_from_upload(db, file)
    return {"data": document_service.to_dict(doc)}


@router.get("")
def list_documents(db: Session = Depends(get_db)) -> dict:
    docs = document_service.list_documents(db)
    return {"data": [document_service.to_dict(d) for d in docs]}


@router.get("/{document_id}")
def get_document(document_id: int, db: Session = Depends(get_db)) -> dict:
    doc = document_service.get_document(db, document_id)
    return {"data": document_service.to_dict(doc)}


@router.post("/{document_id}/parse", status_code=status.HTTP_202_ACCEPTED)
def start_parse(document_id: int, db: Session = Depends(get_db)) -> dict:
    """把解析任务放进队列，立即返回 202；进度通过 GET /{id} 轮询。"""
    doc = document_service.get_document(db, document_id)
    if doc.status in (DocumentStatus.PARSING, DocumentStatus.EXTRACTING):
        raise ApiError(409, "busy", "该文档正在处理中，请稍后再试")

    job = parse_queue.enqueue(parse_document, doc.id, job_timeout=3600, result_ttl=600)
    return {
        "data": {
            "document_id": doc.id,
            "job_id": job.id,
            "status": doc.status,
            "queue": parse_queue.name,
        }
    }


@router.post("/{document_id}/extract", status_code=status.HTTP_202_ACCEPTED)
def start_extract(document_id: int, db: Session = Depends(get_db)) -> dict:
    """把事件抽取任务放进队列（要求已有解析产物）。"""
    doc = document_service.get_document(db, document_id)
    if not doc.markdown_path:
        raise ApiError(409, "not_parsed", "文档还没有解析结果，请先调用 /parse")
    if doc.status in (DocumentStatus.PARSING, DocumentStatus.EXTRACTING):
        raise ApiError(409, "busy", "该文档正在处理中，请稍后再试")

    job = parse_queue.enqueue(extract_document, doc.id, job_timeout=1800, result_ttl=600)
    return {
        "data": {
            "document_id": doc.id,
            "job_id": job.id,
            "status": doc.status,
            "queue": parse_queue.name,
        }
    }


@router.get("/{document_id}/events")
def list_events(document_id: int, db: Session = Depends(get_db)) -> dict:
    """按时间顺序返回该文档抽出的事件。"""
    document_service.get_document(db, document_id)
    events = extraction_service.list_events(db, document_id)
    return {"data": [extraction_service.event_to_dict(e) for e in events]}


@router.delete("/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db)) -> dict:
    """删除文档：连带事件、上传文件与解析产物。不可恢复。"""
    return {"data": document_service.delete_document(db, document_id)}

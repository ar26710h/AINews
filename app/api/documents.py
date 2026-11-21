"""文档接口：上传、列表、详情。

路由层只做参数校验与编排，业务逻辑在 app/service/document_service.py。
"""

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.service import document_service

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

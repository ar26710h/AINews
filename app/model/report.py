"""分析报告表。

报告是"可编辑的产物"：生成一次后用户会改标题、改措辞，
所以正文存 Markdown 字符串，编辑就是整段替换，不做结构化的段落模型。
"""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), comment="报告标题（可编辑）")
    document_ids: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, comment="限定文档范围，逗号分隔"
    )
    date_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    date_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text, comment="Markdown 正文（可编辑）")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True, onupdate=func.now()
    )

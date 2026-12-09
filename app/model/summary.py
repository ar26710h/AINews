"""时间线摘要表。

为什么单独建表，不复用 analysis_tasks：
    查询任务是"问题 → 命中事件"，摘要是"时间线 → 一段叙述"，
    字段（范围、事件数、正文）和生命周期都不同，混在一起会让列表语义变乱。
"""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TimelineSummary(Base):
    __tablename__ = "timeline_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), comment="摘要标题")
    document_ids: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, comment="限定文档范围，逗号分隔；空表示全部"
    )
    date_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    date_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    event_count: Mapped[int] = mapped_column(Integer, default=0, comment="参与摘要的事件数")
    content: Mapped[str] = mapped_column(Text, comment="Markdown 正文")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

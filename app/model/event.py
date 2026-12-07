"""事件表：从文档中抽取出的结构化事件。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True, comment="来源文档"
    )

    title: Mapped[str] = mapped_column(String(200), comment="事件标题")
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="一句话摘要")
    event_time: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True, index=True, comment="事件发生时间（时间线排序用）"
    )
    time_precision: Mapped[Optional[str]] = mapped_column(
        String(16), nullable=True, comment="时间精度：day / month / year"
    )
    location: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    actors: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="参与方，逗号分隔")
    category: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, comment="事件类别")
    importance: Mapped[int] = mapped_column(
        Integer, default=1, comment="重要度 1-5，提示词必须给判据"
    )
    event_status: Mapped[str] = mapped_column(
        String(16),
        default="已发生",
        index=True,
        comment="已发生 / 计划 / 背景；展示层默认只显示“已发生”",
    )
    evidence: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="原文证据片段（入库前已归一化校验）"
    )
    confidence: Mapped[float] = mapped_column(Float, default=0.0, comment="0-1")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    document = relationship("Document", backref="events")

    def __repr__(self) -> str:
        return f"<Event id={self.id} title={self.title!r} importance={self.importance}>"

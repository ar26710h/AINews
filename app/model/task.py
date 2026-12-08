"""分析任务表：一次查询 = 一个任务。

为什么单独建表：任务书要求"分析任务列表区"展示查询内容、事件数量、事件名称、
查询时间、状态。这些字段不属于文档也不属于事件，必须有独立载体；
后续的报告编辑（F6）也挂在任务上，而不是文档上。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TaskStatus:
    """任务状态。与 DocumentStatus 一样用字符串常量，加状态不必改表。"""

    QUEUED = "queued"        # 已提交，等待 worker
    RUNNING = "running"      # 正在检索
    SUCCEEDED = "succeeded"  # 已得到相关事件
    FAILED = "failed"        # 失败


class AnalysisTask(Base):
    __tablename__ = "analysis_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_text: Mapped[str] = mapped_column(Text, comment="用户输入的问题")
    status: Mapped[str] = mapped_column(
        String(32), default=TaskStatus.QUEUED, index=True, comment="任务状态"
    )
    document_ids: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True, comment="限定文档范围，逗号分隔；空表示全部"
    )
    event_count: Mapped[int] = mapped_column(Integer, default=0, comment="命中事件数（level=2）")
    event_titles: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="命中事件标题，用「、」拼接，供列表区展示"
    )
    matched_event_ids: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="命中事件 id，JSON 数组字符串"
    )
    # 分级结果：事件快照 + 是否可回答。快照存标题/摘要/日期，避免重抽后 id 失效导致详情空白
    answer_events: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="命中事件快照 JSON（含 level）"
    )
    answerable: Mapped[Optional[bool]] = mapped_column(
        Boolean, nullable=True, comment="命中事件是否足以回答问题"
    )
    missing: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="不可回答时缺什么信息"
    )
    llm_reason: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="模型给出的筛选依据"
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<AnalysisTask id={self.id} status={self.status} query={self.query_text[:20]!r}>"

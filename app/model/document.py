"""文档表：一次上传对应一条记录，记录处理状态与产物路径。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DocumentStatus:
    """处理状态。

    用字符串常量而不是数据库 ENUM：以后加状态只改代码，不用改表结构。
    """

    UPLOADED = "uploaded"      # 已上传，等待解析
    PARSING = "parsing"        # 解析中（MinerU）
    PARSED = "parsed"          # 已得到 Markdown
    EXTRACTING = "extracting"  # 抽取中（大模型）
    EXTRACTED = "extracted"    # 已抽取出事件
    FAILED = "failed"          # 任一步失败


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), comment="上传时的原始文件名")
    stored_path: Mapped[str] = mapped_column(String(512), comment="相对项目根的存储路径")
    status: Mapped[str] = mapped_column(
        String(32), default=DocumentStatus.UPLOADED, index=True, comment="处理状态"
    )
    markdown_path: Mapped[Optional[str]] = mapped_column(
        String(512), nullable=True, comment="解析产物 .md 路径"
    )
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<Document id={self.id} filename={self.filename!r} status={self.status}>"

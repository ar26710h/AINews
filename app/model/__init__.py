"""ORM 模型统一出口。

新增模型后必须在这里 import 一次，否则 `Base.metadata` 里没有它的表，
`create_all` 不会建表。
"""

from app.model.document import Document, DocumentStatus
from app.model.event import Event
from app.model.report import Report
from app.model.summary import TimelineSummary
from app.model.task import AnalysisTask, TaskStatus

__all__ = [
    "Document",
    "DocumentStatus",
    "Event",
    "AnalysisTask",
    "TaskStatus",
    "TimelineSummary",
    "Report",
]

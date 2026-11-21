"""events 增加参与方与类别字段。

抽取结果里除了标题/时间，还需要「谁参与了」和「属于哪类事件」，
时间线分组和报告统计都要用。
"""

from sqlalchemy import inspect, text

VERSION = "001"
DESCRIPTION = "events 增加 actors / category"


def _has_column(engine, table: str, column: str) -> bool:
    return column in {c["name"] for c in inspect(engine).get_columns(table)}


def up(engine) -> None:
    if not _has_column(engine, "events", "actors"):
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE events ADD COLUMN actors TEXT NULL COMMENT '参与方'"))
    if not _has_column(engine, "events", "category"):
        with engine.begin() as conn:
            conn.execute(
                text("ALTER TABLE events ADD COLUMN category VARCHAR(32) NULL COMMENT '事件类别'")
            )

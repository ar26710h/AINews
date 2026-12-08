"""analysis_tasks 增加分级与可回答性字段。

004：llm_reason / answerable / missing / answer_events。
answer_events 存事件快照，而不是只存 id —— 重抽后事件 id 会全部变化，
只存 id 会让历史任务的详情变成空白。
"""

from sqlalchemy import inspect, text

VERSION = "004"
DESCRIPTION = "analysis_tasks 增加 llm_reason / answerable / missing / answer_events"

COLUMNS = {
    "llm_reason": "TEXT NULL COMMENT '模型筛选依据'",
    "answerable": "TINYINT(1) NULL COMMENT '是否足以回答'",
    "missing": "TEXT NULL COMMENT '缺什么信息'",
    "answer_events": "LONGTEXT NULL COMMENT '命中事件快照 JSON（含 level）'",
}


def up(engine) -> None:
    existing = {c["name"] for c in inspect(engine).get_columns("analysis_tasks")}
    with engine.begin() as conn:
        for name, ddl in COLUMNS.items():
            if name not in existing:
                conn.execute(text(f"ALTER TABLE analysis_tasks ADD COLUMN {name} {ddl}"))

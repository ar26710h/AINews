"""分析任务表 analysis_tasks。

一次查询一个任务，列表区要展示的查询内容、事件数、事件名、时间、状态都在这里。
"""

from sqlalchemy import inspect, text

VERSION = "003"
DESCRIPTION = "新建 analysis_tasks（分析任务）"


def up(engine) -> None:
    if "analysis_tasks" in inspect(engine).get_table_names():
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE analysis_tasks (
                    id INT NOT NULL AUTO_INCREMENT COMMENT '主键',
                    query_text TEXT NOT NULL COMMENT '用户输入的问题',
                    status VARCHAR(32) NOT NULL DEFAULT 'queued' COMMENT '任务状态',
                    document_ids VARCHAR(255) NULL COMMENT '限定文档范围，逗号分隔',
                    event_count INT NOT NULL DEFAULT 0 COMMENT '命中事件数',
                    event_titles TEXT NULL COMMENT '命中事件标题',
                    matched_event_ids TEXT NULL COMMENT '命中事件 id，JSON 数组',
                    error_message TEXT NULL COMMENT '失败原因',
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    finished_at DATETIME NULL,
                    PRIMARY KEY (id),
                    KEY ix_analysis_tasks_status (status),
                    KEY ix_analysis_tasks_created (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                COMMENT='分析任务：一次查询一条'
                """
            )
        )

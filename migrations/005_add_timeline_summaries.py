"""时间线摘要表 timeline_summaries。

摘要与查询任务分开存：字段与生命周期不同，混用会让任务列表语义混乱。
"""

from sqlalchemy import inspect, text

VERSION = "005"
DESCRIPTION = "新建 timeline_summaries（时间线摘要）"


def up(engine) -> None:
    if "timeline_summaries" in inspect(engine).get_table_names():
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE timeline_summaries (
                    id INT NOT NULL AUTO_INCREMENT COMMENT '主键',
                    title VARCHAR(255) NOT NULL COMMENT '摘要标题',
                    document_ids VARCHAR(255) NULL COMMENT '限定文档范围，逗号分隔',
                    date_from DATE NULL COMMENT '起始日期',
                    date_to DATE NULL COMMENT '结束日期',
                    event_count INT NOT NULL DEFAULT 0 COMMENT '参与摘要的事件数',
                    content TEXT NOT NULL COMMENT 'Markdown 正文',
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    KEY ix_timeline_summaries_created (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                COMMENT='时间线摘要'
                """
            )
        )

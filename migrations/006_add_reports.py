"""分析报告表 reports。

正文存 Markdown：生成后用户会改标题和措辞，整段替换比结构化段落更省事，
导出 DOCX 时也能直接按 Markdown 结构转。
"""

from sqlalchemy import inspect, text

VERSION = "006"
DESCRIPTION = "新建 reports（分析报告）"


def up(engine) -> None:
    if "reports" in inspect(engine).get_table_names():
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE reports (
                    id INT NOT NULL AUTO_INCREMENT COMMENT '主键',
                    title VARCHAR(255) NOT NULL COMMENT '报告标题',
                    document_ids VARCHAR(255) NULL COMMENT '限定文档范围',
                    date_from DATE NULL,
                    date_to DATE NULL,
                    event_count INT NOT NULL DEFAULT 0,
                    content TEXT NOT NULL COMMENT 'Markdown 正文',
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME NULL ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    KEY ix_reports_created (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                COMMENT='分析报告'
                """
            )
        )

"""events 增加 event_status：区分“已发生 / 计划 / 背景”。

为什么需要：新闻里常有“若磋商无果，关税将于 7 月 4 日起实施”“终裁最迟 11 月 4 日前作出”
这类计划或期限，也有“2024 年起加征”这种回顾性背景。它们被抽成事件后会让时间线变噪。
用关键词过滤会误伤（中文“将”既可表将来，也可作介词，如“将欧盟措施诉诸 WTO”），
所以改为让模型在抽取时逐条标注语义状态，展示层默认只显示“已发生”，数据不删除。
"""

from sqlalchemy import inspect, text

VERSION = "002"
DESCRIPTION = "events 增加 event_status（已发生/计划/背景）"


def up(engine) -> None:
    columns = {c["name"] for c in inspect(engine).get_columns("events")}
    if "event_status" not in columns:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE events ADD COLUMN event_status VARCHAR(16) "
                    "NOT NULL DEFAULT '已发生' COMMENT '已发生/计划/背景'"
                )
            )

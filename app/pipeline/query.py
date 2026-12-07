"""查询事件：把「一次提问」落到候选事件上。

为什么不直接用关键词/向量检索：
    课程语料只有几十条事件，把候选事件列给模型做语义筛选，准确率明显高于
    字面匹配（例如“欧盟加了多少关税”要能命中四五个不同表述的节点，
    而“关税”二字并不一定出现在标题里——税率数字在标题里，但“关税”可能在 summary）。
    事件量大到这个办法不可行时（比如上千条），再换 embedding 召回 + 模型重排。

输出：命中的事件 id 列表，按相关度从高到低。
"""

from __future__ import annotations

import json
import re

from openai import OpenAI

from app.core.config import settings
from app.pipeline.extract import _client  # 复用同一个 OpenAI 客户端配置

# 一次送给模型的事件条数上限，超了就分批问，避免上下文过长
BATCH_SIZE = 60

SYSTEM_PROMPT = """你是新闻事件的检索助手。用户会给出一个中文问题，以及一组候选事件
（每条带 id、日期、标题、摘要、类别）。请只挑选**确实与问题相关**的事件。

判断标准：
- 问题问“多少税率/什么措施”，就选带具体税率、措施的事件；
- 问题问“最后怎么解决的”，就选谈判、协议、指导文件这类收尾事件；
- **同一个主题往往分布在多个节点上，要全部选上，不要只选最相关的那一条**。
  例如问“加了多少关税”，初裁披露、临时税生效、终裁披露、终裁决定、正式生效
  这几个阶段都应命中；
- 问题里有“多少/哪些/几”这类词时，凡是标题或摘要里出现相关数字、阶段名称的都要选；
- 确实无关的不要硬凑，但不要因为“不够核心”而漏掉同主题的节点。

输出严格 JSON：{"event_ids": [173, 178, 185], "reason": "一句话说明筛选依据"}
event_ids 必须写候选事件里 **id= 后面的数字**（不是行号，列表没有行号）。
只输出 JSON，不要解释性文字。"""


def _event_line(event: dict) -> str:
    parts = [f"id={event['id']}"]
    if event.get("event_time"):
        parts.append(event["event_time"])
    parts.append(event.get("title") or "")
    if event.get("summary"):
        parts.append(f"（{event['summary'][:120]}）")
    if event.get("category"):
        parts.append(f"[{event['category']}]")
    if event.get("actors"):
        parts.append(f"<{event['actors'][:40]}>")
    return " ".join(parts)


def _ask(client: OpenAI, query: str, events: list[dict]) -> list[int]:
    # 只给 id、不给行号：行号和 id 同时出现时，模型会把行号当成 id 返回
    listing = "\n".join(_event_line(e) for e in events)
    user = f"【问题】{query}\n\n【候选事件】\n{listing}"
    resp = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ],
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return []

    by_id = {e["id"]: e for e in events}
    result: list[int] = []
    for raw in data.get("event_ids") or []:
        text = str(raw).strip()
        if not text.isdigit():
            continue
        value = int(text)
        if value in by_id:
            result.append(value)
        elif 1 <= value <= len(events):
            # 兜底：模型给的是行号，按位置映射回真实 id
            result.append(events[value - 1]["id"])
    return result


def select_events(query: str, events: list[dict]) -> list[int]:
    """返回与问题相关的事件 id（按相关度排序，去重）。"""
    query = (query or "").strip()
    if not query or not events:
        return []

    client = _client()
    by_id = {e["id"]: e for e in events}
    ranked: list[int] = []

    for start in range(0, len(events), BATCH_SIZE):
        batch = events[start:start + BATCH_SIZE]
        for event_id in _ask(client, query, batch):
            if event_id in by_id and event_id not in ranked:
                ranked.append(event_id)

    return ranked

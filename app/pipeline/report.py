"""分析报告：概述 + 时间线表格 + 事件分析 + 数据说明。

分工：
    表格与统计由本地代码生成（保证与时间线一致，不让模型复述数字）；
    概述与事件分析由模型写（这两段是叙述性的，代码写不出来）。

为什么报告要"可编辑"：老师/组员会改措辞，生成只是初稿；
正文存 Markdown，编辑即整段替换，导出时再按结构转 DOCX。
"""

from __future__ import annotations

import json

from openai import OpenAI

from app.core.config import settings
from app.pipeline.extract import _client
from app.pipeline.summary import _split_long_blocks

SYSTEM_PROMPT = """你是新闻事件分析报告的撰写者。用户会给出一串按时间排列的事件。
请写两段内容，供报告使用。

1. overview：一段话（80–120 字）概括这件事是什么、从哪开始、目前进展到哪一步。
2. analysis：2–3 段“事件分析”，每段 3–4 句，分别讲：
   - 关键转折：哪几个节点改变了事情走向；
   - 影响：对相关方（企业、行业、消费者、政府）的影响，只依据事件里写出的事实；
   - 待观察：目前仍未解决、值得继续关注的点（不要预测结果）。

硬性要求：
- 只用给定事件里的事实，不补充外部知识，不推测原因；
- 数字（税率、金额、票数、人数）保留原文写法，原文没有的数字不要出现；
- 不用项目符号，不写“综上所述”“本文”这类赘语；
- **如果事件明显分属多个互不相关的主题**（例如既有汽车贸易、又有航空事故、又有科技产品），
  标题必须概括这些主题（如“多主题新闻事件汇总：汽车贸易、航空安全与科技”），
  overview 要分别点明每个主题各讲什么，analysis 按主题分段；
  **绝对不允许只写其中一个主题、却对全部事件下结论**。

输出严格 JSON：{"title": "不超过 24 字的报告标题", "overview": "...", "analysis": "..."}
只输出 JSON。"""


def _event_line(event: dict) -> str:
    parts = [event.get("event_time") or "（无日期）", event.get("title") or ""]
    if event.get("summary"):
        parts.append(f"摘要：{event['summary']}")
    if event.get("actors"):
        parts.append(f"参与方：{event['actors']}")
    return " | ".join(parts)


def build_narrative(events: list[dict], *, scope: str = "全部文档") -> dict:
    """返回 {"title", "overview", "analysis"}。"""
    if not events:
        raise ValueError("没有可用于报告的事件")

    listing = "\n".join(f"{i + 1}. {_event_line(e)}" for i, e in enumerate(events))
    client: OpenAI = _client()
    resp = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"【范围】{scope}，共 {len(events)} 条事件\n\n【事件时间线】\n{listing}",
            },
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"报告返回不是合法 JSON：{content[:120]}") from exc

    return {
        "title": (data.get("title") or "事件分析报告").strip()[:200],
        "overview": (data.get("overview") or "").strip(),
        "analysis": _split_long_blocks((data.get("analysis") or "").strip()),
    }

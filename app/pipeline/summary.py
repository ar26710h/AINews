"""时间线摘要：把一串已发生事件写成连贯的中文叙述。

为什么单独一个 pipeline 而不是塞进 extract.py：
    抽取是"文档 → 结构化事件"，摘要是"事件 → 叙述文本"，输入输出方向相反，
    提示词的约束也完全不同（摘要要防编造、要保留数字，不能补充外部知识）。

格式要求（按实际产物迭代过）：
    - 必须有"## 概述"一句话，不能直接进入时间线；
    - 小标题要有阶段语义（立案/初裁/终裁/谈判），不能只有"某月至某月"；
    - 每段 2–3 句、不超过 150 字，避免一段塞五六个事件；
    - 同一事实只说一次（早期版本把"生效"和"45.3%"重复了两遍）。
"""

from __future__ import annotations

import json

from openai import OpenAI

from app.core.config import settings
from app.pipeline.extract import _client  # 复用同一个 OpenAI 客户端配置

SYSTEM_PROMPT = """你是新闻编辑。用户会给出一串按时间排列的事件（日期、标题、摘要、参与方），
请据此写一段中文时间线摘要，输出 Markdown。

结构要求：
## 概述
一句话说清这件事是什么、从什么时候开始、目前进展到哪一步，不超过 60 字。

## 阶段名
按事件实际发展分 **3–4 个阶段**，阶段名要有语义（例如“立案与初裁”“终裁与生效”
“谈判与价格承诺”），不要用“2024 年 8 月至 10 月”这种纯时间段当标题。
每个阶段 **最多 3 句、不超过 150 字**（按句号数句子，分号不算断句）；
句子超了就把这个阶段拆成两段，**宁可多分一段，也不要写成长段落**。

硬性要求：
1. **只用给定事件里的事实**，不补充外部知识，不推测原因或后果；
2. 日期首次出现写完整“YYYY 年 M 月 D 日”；同一阶段内后续可省略年份，但**不得跨年省略**；
3. 关键数字（税率、金额、票数、人数）保留原文写法；**原文没有的数字不要出现**；
4. **同一事实只说一次**，不要在不同段落重复（例如“措施生效”和“最高 45.3%”）；
5. 不用项目符号，不写“据报道”“综上”“本文”这类赘语。

输出严格 JSON：
{"title": "不超过 20 字的标题",
 "markdown": "## 概述\\n…\\n\\n## 阶段名\\n…"}

只输出 JSON，不要解释性文字。"""


BLOCK_LIMIT = 180


def _split_long_blocks(markdown: str, limit: int = BLOCK_LIMIT) -> str:
    """把超长段落按中文分号拆开。

    模型经常用“；”把四五个事实串在一个句子里，句号数看着合规、实际一坨。
    这里只做格式层面的事：超过 limit 字就按“；”切成多段，标题留在第一段。
    """
    blocks = [b.strip() for b in markdown.split("\n\n") if b.strip()]
    result: list[str] = []
    for block in blocks:
        if block.startswith("## "):
            head, _, body = block.partition("\n")
            body = body.strip()
        else:
            head, body = "", block

        if len(body) <= limit or "；" not in body:
            result.append(block)
            continue

        chunks: list[str] = []
        current = ""
        for part in body.split("；"):
            part = part.strip()
            if not part:
                continue
            candidate = f"{current}；{part}" if current else part
            if current and len(candidate) > limit:
                chunks.append(current)
                current = part
            else:
                current = candidate
        if current:
            chunks.append(current)

        for index, chunk in enumerate(chunks):
            text = chunk if chunk.endswith(("。", "！", "？")) else f"{chunk}。"
            result.append(f"{head}\n{text}" if index == 0 and head else text)

    return "\n\n".join(result)


def _event_line(event: dict) -> str:
    parts = [event.get("event_time") or "（无日期）", event.get("title") or ""]
    if event.get("summary"):
        parts.append(f"摘要：{event['summary']}")
    if event.get("actors"):
        parts.append(f"参与方：{event['actors']}")
    return " | ".join(parts)


def build_summary(events: list[dict]) -> dict:
    """返回 {"title": str, "markdown": str}。events 需按时间升序。"""
    if not events:
        raise ValueError("没有可用于摘要的事件")

    listing = "\n".join(f"{i + 1}. {_event_line(e)}" for i, e in enumerate(events))
    client: OpenAI = _client()
    resp = client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"【事件时间线】\n{listing}"},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"摘要返回不是合法 JSON：{content[:120]}") from exc

    title = (data.get("title") or "").strip() or "时间线摘要"
    markdown = _split_long_blocks((data.get("markdown") or "").strip())
    if not markdown:
        raise ValueError("摘要正文为空")
    return {"title": title[:200], "markdown": markdown}

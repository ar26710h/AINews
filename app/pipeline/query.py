"""查询事件：把「一次提问」落到候选事件上，并判断现有事件能否回答。

为什么用模型分级而不是关键词/规则：
    语料里"关税"可能只在摘要出现、税率数字在标题，字面匹配两头都漏；
    而"问措施只选措施类"这类规则依赖本语料的事件切分，换语料就失效。
    分级（2 直接回答 / 1 同主题背景 / 0 无关）只依赖"问题 ↔ 事件"的关系，
    与领域无关，同时解决了"宽问题全平铺"和"答不上却像答上了"两个问题。

输出：
    levels:     {event_id: 0|1|2}
    answerable: 是否存在能直接回答的事件
    missing:    answerable=False 时，说明已命中事件里缺什么
    reason:     一句话判断依据（落库供排查与演示）
"""

from __future__ import annotations

import json
import logging

from openai import OpenAI

from app.core.config import settings
from app.pipeline.extract import _client  # 复用同一个 OpenAI 客户端配置

logger = logging.getLogger(__name__)

# 一次送给模型的事件条数上限，超了就分批
BATCH_SIZE = 60
EVIDENCE_CHARS = 100

SYSTEM_PROMPT = """你是新闻事件的检索助手。用户会给出一个中文问题，以及一组候选事件
（每条带 id、日期、标题、摘要、类别、参与方）。请对**每一条**候选事件判断它与问题的关系，
并判断这些事件是否足以回答问题。

level 取值：
- 2 = 能直接回答问题（包含问题所问的主体，以及数值、票数、结论这类具体信息）；
- 1 = 同主题背景（相关，但不直接回答问题，例如铺垫、背景、前后阶段）；
- 0 = 无关。

判断要求：
1. **同一个主题往往分布在多个节点上，不要只挑最相关的一条**；凡标题或摘要里出现
   问题所指主体与具体信息的，都应给 2。
2. 只依据事件自带的标题、摘要、类别、参与方判断，不要用常识补全缺的信息。
3. 问题问某个具体数值/名单，而候选事件里都没有该数值/名单时，answerable 必须为 false，
   并在 missing 里写清"缺什么"（例如"缺投反对票的国家名单"）。
4. answerable 只有在**至少有一条 level=2** 时才为 true。
5. 所有候选 id 都要给出 level，不能漏。
6. 对每条 level=2 的事件再给一个 0–100 的相关度 score：直接给出问题所问的数值/结论、
   信息最完整者给高分（80–100）；只是同主题、信息不完整的给中等分（40–70）。

输出严格 JSON：
{"levels": {"<id>": 0, "<id>": 2},
 "scores": {"<id>": 88},
 "answerable": true,
 "missing": "answerable 为 false 时的一句话说明，否则为空字符串",
 "reason": "一句话说明判断依据"}

levels 与 scores 的键用事件里 id= 后面的数字。只输出 JSON，不要解释性文字。"""


def _event_line(event: dict) -> str:
    parts = [f"id={event['id']}"]
    if event.get("event_time"):
        parts.append(event["event_time"])
    parts.append(event.get("title") or "")
    if event.get("summary"):
        parts.append(f"（{event['summary'][:140]}）")
    if event.get("category"):
        parts.append(f"[{event['category']}]")
    if event.get("actors"):
        parts.append(f"<{event['actors'][:40]}>")
    # 不附 evidence：实测加入原文证据后分级明显变宽（M5 的 L2 从 4 条涨到 10 条），
    # 因为证据里常带数字，模型会把"提到该数字的过程节点"也判成能直接回答。
    return " ".join(parts)


RETRY_HINT = (
    "\n\n注意：上一轮的输出里有无法识别的 id。levels 的键**必须原样复制候选事件里 "
    "id= 后面的数字**，不要用序号，也不要编造。"
)


def _ask(client: OpenAI, query: str, events: list[dict], retry_hint: bool = False) -> dict:
    listing = "\n".join(_event_line(e) for e in events)
    user = f"【问题】{query}\n\n【候选事件】\n{listing}"
    if retry_hint:
        user += RETRY_HINT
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
        return json.loads(content)
    except json.JSONDecodeError:
        return {}


def _normalize(raw: dict, events: list[dict]) -> tuple[dict, dict, dict]:
    """把模型输出规整成 ({event_id: level}, {event_id: score}, 统计)。"""
    by_id = {e["id"]: e for e in events}
    levels: dict[int, int] = {}
    mapped = 0
    unknown = 0

    # 前置条件：真实 id 最小值大于候选条数时，1..N 才可能是行号；
    # 否则（例如 id 从 1 开始）位置映射会与真实 id 混淆，直接禁用。
    allow_positional = bool(by_id) and min(by_id) > len(events)

    data = raw.get("levels")
    if isinstance(data, dict):
        pairs = list(data.items())
    elif isinstance(data, list):
        pairs = [(item.get("id"), item.get("level")) for item in data if isinstance(item, dict)]
    else:
        pairs = []

    for key, value in pairs:
        try:
            event_id = int(key)
            level = int(value)
        except (TypeError, ValueError):
            continue
        level = min(max(level, 0), 2)
        if event_id in by_id:
            levels[event_id] = level
        elif allow_positional and 1 <= event_id <= len(events):
            # 兜底：模型把行号当 id。只在"真实 id 与 1..N 完全不重叠"时启用，
            # 且映射出来的最高只给 level=1 —— 错位也不会伪造"能直接回答"。
            levels[events[event_id - 1]["id"]] = min(level, 1)
            mapped += 1
        else:
            unknown += 1

    # 相关度分数：只对 level=2 有意义；缺失时记 0，由排序回退到日期
    raw_scores = raw.get("scores")
    scores: dict[int, int] = {}
    if isinstance(raw_scores, dict):
        for key, value in raw_scores.items():
            try:
                event_id = int(key)
                score = int(round(float(value)))
            except (TypeError, ValueError):
                continue
            if event_id in levels:
                scores[event_id] = min(max(score, 0), 100)

    return levels, scores, {"mapped": mapped, "unknown": unknown}


def grade_events(query: str, events: list[dict]) -> dict:
    """返回 {levels, scores, answerable, missing, reason}。"""
    query = (query or "").strip()
    if not query or not events:
        return {"levels": {}, "scores": {}, "answerable": False, "missing": "", "reason": ""}

    client = _client()
    levels: dict[int, int] = {}
    scores: dict[int, int] = {}
    answerable = False
    missing_parts: list[str] = []
    reasons: list[str] = []

    for start in range(0, len(events), BATCH_SIZE):
        batch = events[start:start + BATCH_SIZE]
        raw = _ask(client, query, batch)
        batch_levels, batch_scores, stats = _normalize(raw, batch)

        # 需要重问的两种情况：
        #   1) 一条 level 都没解析出来（空响应、JSON 解析失败、仍按旧格式返回 event_ids）；
        #   2) 有 id 是靠"位置映射"猜出来的 —— 说明模型没按我们的格式输出，猜出来的不可信。
        # 重问一次，只有结果更好（非空且映射更少）才采用。
        if not batch_levels or stats["mapped"] > 0:
            logger.warning(
                "批 %d 需要重问：levels=%d mapped=%d unknown=%d",
                start // BATCH_SIZE + 1, len(batch_levels), stats["mapped"], stats["unknown"],
            )
            retry_raw = _ask(client, query, batch, retry_hint=True)
            retry_levels, retry_scores, retry_stats = _normalize(retry_raw, batch)
            if retry_levels and retry_stats["mapped"] <= stats["mapped"]:
                raw, batch_levels, batch_scores, stats = retry_raw, retry_levels, retry_scores, retry_stats

        if stats["unknown"]:
            logger.warning("批 %d 有 %d 个 id 无法识别，已丢弃", start // BATCH_SIZE + 1, stats["unknown"])

        levels.update(batch_levels)
        scores.update(batch_scores)
        if raw.get("answerable"):
            answerable = True
        if raw.get("missing"):
            missing_parts.append(str(raw["missing"]).strip())
        if raw.get("reason"):
            reasons.append(str(raw["reason"]).strip())

    # 没有任何 level=2 时一律不可回答，防止模型自相矛盾
    if not any(level == 2 for level in levels.values()):
        answerable = False

    # 判为"答不了"时，把 level=2 全部降为背景。
    # 否则前端会同时出现"直接回答 1 条"和"信息不足"，自相矛盾。
    if not answerable:
        levels = {eid: (1 if level == 2 else level) for eid, level in levels.items()}

    return {
        "levels": levels,
        "scores": scores,
        "answerable": answerable,
        "missing": "；".join(dict.fromkeys(p for p in missing_parts if p))[:500],
        "reason": " ".join(dict.fromkeys(r for r in reasons if r))[:500],
    }


def select_events(query: str, events: list[dict], min_level: int = 2) -> list[int]:
    """返回达到 min_level 的事件 id，按相关度降序（无分数时按 id 升序）。"""
    result = grade_events(query, events)
    levels, scores = result["levels"], result["scores"]
    picked = [(eid, lv) for eid, lv in levels.items() if lv >= min_level]
    return [eid for eid, _ in sorted(picked, key=lambda x: (-scores.get(x[0], 0), -x[1], x[0]))]

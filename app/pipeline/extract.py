"""事件抽取：把 Markdown 切块，逐块交给大模型按固定范式抽事件。

两条来自实测的硬规则（见 AGENTS.md）：
1. `evidence` 不能做严格字符串匹配 —— 先 normalize 再判断包含，
   匹配不上就降置信度，**不要丢弃事件**；
2. `importance` 必须给 1–5 的具体判据，否则模型恒填 1。

命令行用法（项目根目录，可脱离服务单独验证）：
    python -m app.pipeline.extract data\\parse-out\\4\\sample\\auto\\sample.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from app.core.config import settings

MAX_CHUNK_CHARS = 2500

SYSTEM_PROMPT = """你是新闻事件抽取助手。输入是一段中文新闻文本（可能来自 PDF 解析，含图表说明等噪声），
请只抽取文本中**明确陈述**的事件，不要推测、不要补充常识。

输出严格 JSON，格式：
{"events":[{
  "title": "20 字以内的中文标题",
  "summary": "一句话概括，60 字以内",
  "event_time": "YYYY-MM-DD，无法确定给 null",
  "time_precision": "day|month|year|unknown",
  "location": "地点，没有给 null",
  "actors": ["主要参与方，最多 5 个"],
  "category": "政策|事故|会议|经济|科技|社会|军事|其它",
  "importance": 1,
  "evidence": "原文中支撑该事件的一句原话，必须逐字摘录",
  "confidence": 0.0
}]}

规则：
- 没有明确事件的文本，返回 {"events": []}，不要硬凑。
- importance 必须按这个标尺打分，不要一律填 1：
  1=常规通报/例行消息；2=局部影响；3=区域性影响或行业影响；
  4=全国性重要事件；5=全国性重大政策或重大事故。
- evidence 必须**逐字**来自原文，不要改写、不要补标点。
- confidence 用 0–1 表示你对这条事件判断的把握。
- 只输出 JSON，不要任何解释性文字。"""


class LLMError(RuntimeError):
    """大模型调用失败。"""


def _client() -> OpenAI:
    if not settings.dashscope_api_key or not settings.llm_base_url:
        raise LLMError("DASHSCOPE_API_KEY / LLM_BASE_URL 未配置，请检查 .env")
    return OpenAI(
        api_key=settings.dashscope_api_key,
        base_url=settings.llm_base_url,
        timeout=settings.llm_timeout,
    )


def normalize(text: str) -> str:
    """去空白与标点并转小写，用于 evidence 的宽松匹配。"""
    return re.sub(r"[\s\W_]+", "", (text or "").lower())


def chunk_markdown(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """按标题切段，超长的段按行再切，尽量不把一句话切断。"""
    parts = re.split(r"(?m)^(?=#{1,3}\s)", text)
    chunks: list[str] = []

    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(part) <= max_chars:
            chunks.append(part)
            continue

        buffer: list[str] = []
        size = 0
        for line in part.splitlines(keepends=True):
            if size + len(line) > max_chars and buffer:
                chunks.append("".join(buffer))
                buffer, size = [], 0
            buffer.append(line)
            size += len(line)
        if buffer:
            chunks.append("".join(buffer))

    return [c for c in chunks if len(c.strip()) >= 80]


def _ask(client: OpenAI, chunk: str) -> list[dict]:
    kwargs = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": chunk},
        ],
        "temperature": 0.1,
    }
    try:
        resp = client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"大模型调用失败：{exc}") from exc

    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMError(f"返回不是合法 JSON：{content[:200]}") from exc

    events = data.get("events", [])
    return events if isinstance(events, list) else []


def _parse_time(raw) -> tuple[datetime | None, str]:
    if not raw or not isinstance(raw, str):
        return None, "unknown"
    for fmt, precision in (("%Y-%m-%d", "day"), ("%Y-%m", "month"), ("%Y", "year")):
        try:
            return datetime.strptime(raw.strip(), fmt), precision
        except ValueError:
            continue
    return None, "unknown"


def _clean(event: dict, chunk: str) -> dict | None:
    """校验与归一化单条事件；不合格返回 None。"""
    title = str(event.get("title") or "").strip()
    evidence = str(event.get("evidence") or "").strip()
    if not title or not evidence:
        return None

    # 归一化后判断 evidence 是否真的来自原文
    hit = normalize(evidence) in normalize(chunk)
    try:
        confidence = float(event.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))
    if not hit:
        confidence = min(confidence, 0.3)  # 匹配不上不丢弃，只降置信度

    try:
        importance = int(event.get("importance", 1))
    except (TypeError, ValueError):
        importance = 1
    importance = max(1, min(5, importance))

    event_time, precision = _parse_time(event.get("event_time"))
    if precision == "unknown" and event.get("time_precision") in {"day", "month", "year"}:
        precision = event["time_precision"]

    actors = event.get("actors") or []
    if isinstance(actors, list):
        actors = "、".join(str(a).strip() for a in actors if str(a).strip())[:200]
    else:
        actors = str(actors)[:200]

    return {
        "title": title[:200],
        "summary": str(event.get("summary") or "").strip()[:1000] or None,
        "event_time": event_time,
        "time_precision": precision,
        "location": (str(event.get("location")).strip()[:128] if event.get("location") else None),
        "actors": actors or None,
        "category": (str(event.get("category")).strip()[:32] if event.get("category") else None),
        "importance": importance,
        "evidence": evidence[:2000],
        "confidence": confidence,
        "evidence_matched": hit,
    }


def extract_from_markdown(markdown: str, *, verbose: bool = False) -> list[dict]:
    """整篇 Markdown → 事件列表（已校验、时间去重）。"""
    client = _client()
    results: list[dict] = []

    for index, chunk in enumerate(chunk_markdown(markdown), start=1):
        if verbose:
            print(f"[chunk {index}] {len(chunk)} 字")
        started = time.time()
        for raw in _ask(client, chunk):
            cleaned = _clean(raw, chunk)
            if cleaned:
                results.append(cleaned)
        if verbose:
            print(f"[chunk {index}] done {time.time() - started:.1f}s")

    # 同一事件可能被相邻块重复抽到，按标题去重
    seen: set[str] = set()
    unique: list[dict] = []
    for item in results:
        key = normalize(item["title"])
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从 Markdown 抽取新闻事件")
    parser.add_argument("markdown", help="Markdown 文件路径")
    args = parser.parse_args(argv)

    path = Path(args.markdown)
    if not path.exists():
        print(f"[fail] 文件不存在：{path}", file=sys.stderr)
        return 1

    try:
        events = extract_from_markdown(path.read_text(encoding="utf-8"), verbose=True)
    except LLMError as exc:
        print(f"[fail] {exc}", file=sys.stderr)
        return 1

    print(f"[ok] 抽出 {len(events)} 个事件")
    for item in events:
        print(
            f"  - {item['title']} | importance={item['importance']} "
            f"| conf={item['confidence']:.2f} | evidence匹配={item['evidence_matched']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

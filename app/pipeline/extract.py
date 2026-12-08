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
import difflib
import json
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path

from openai import OpenAI

from app.core.config import settings

MAX_CHUNK_CHARS = 2500

SYSTEM_PROMPT = """你是新闻事件抽取助手。输入是一段中文新闻正文（可能来自 PDF 解析，含表格、图表说明等噪声），
以及这篇文章的文件名与发布日期。请抽取正文中**明确陈述**的事件，不要推测、不要补充常识。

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
  "status": "已发生|计划|背景",
  "evidence": "原文中支撑该事件的一句原话，必须逐字摘录",
  "confidence": 0.0
}]}

抽取规则：
1. **逐条穷举**：同一段里出现多个时间节点时，每个节点单独输出一条事件，
   禁止合并成一条，也禁止只挑“最重要”的一条。宁可多抽，也不要把原文写明的事件漏掉。
2. **时间归一化**：用户会给出【文章发布日期】。
   - 文中写“2025 年 4 月 10 日”这类带年份的，直接采用；
   - 只写“4 月 10 日”的，用发布日期推断年份：该月日不晚于发布日期就用发布年，
     晚于发布日期则用发布年减一（跨年报道）；
   - 只写“10 日”的，用发布年月的月份；
   - 实在推不出年份时 event_time 给 null、time_precision 给 unknown，不要瞎猜。
3. **表格不逐行拆事件**：表格用于补充事实细节，不要把表格每一行都当成独立事件；
   同一时点不同企业的税率差异，写进同一条事件的 summary，不要一家企业一条。
4. **只到月的不要补日**：原文只写“2024 年 5 月”“2024 年 10 月”时，
   event_time 写"YYYY-MM"、time_precision 写 month，**不要编造“-01”日**。
5. **期间/期限/计划不是事件**：调查期、补贴调查期、损害评估期、征求意见期、截止日、
   “最迟某日前作出”“计划于某时投产”这类时间范围、规定或预告，不要当成已发生事件输出。
6. **同一件事不要拆成多条**：同一时间、同一主体的同一件事只输出一条；
7. **标题带关键数字**：税率、票数、金额、期限等写进标题（如“终裁税率 17.0%/18.9%/35.3%”），
   便于后续按关键词检索。
8. **数字按原文写**：17.4%、45.3% 保持数字形式，不要改写成“十七点四”。
   摘要要尽量带上事件的关键数字与主体（税率、金额、票数、人数、日期），
   不要只写“发布决定”“采取措施”“作出裁定”这类无信息量的概括；
   **原文没有的数字不要编造，也不要推算**（例如原文只说“上线五天”，
   不等于事件发生在五天后；只写原文明确出现的日期）。
9. **importance 必须按标尺打分**，不要一律填同一个值：
   1=常规通报/例行消息；2=局部影响；3=区域性影响或行业影响；4=全国性重要事件；
   5=全国性重大政策或重大事故。
10. **status 逐条判断，不要一律填“已发生”**：
    - 已发生：原文明确写了时间，且动作已经完成（发布/公布/生效/决定/表决/签署/宣布）；
    - 计划：尚未发生——含“将/拟/计划/有望/预计/最迟…前作出/若…则…”等表述，
      或时间点晚于文章发布日期；
    - 背景：回顾、对比、铺垫性质，不属于本文报道的时间线
      （如“2024 年起加征的税”“相比之下，美国…”）。
11. **evidence 必须逐字摘自【正文】**中的一句话，不要改写、不要补标点，也不要引用【文章元信息】。
12. **confidence** 用 0–1 表示你对这条事件判断的把握；年份若是推断出来的，不要给太高。
13. 没有明确事件的文本，返回 {"events": []}，不要硬凑。
14. 只输出 JSON，不要任何解释性文字。"""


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


def _ask(client: OpenAI, chunk: str, context: str = "") -> list[dict]:
    # 元信息与正文分开传：模型看得到发布日期，但 evidence 只能摘自【正文】
    user_content = f"{context}\n\n【正文】\n{chunk}" if context else chunk
    kwargs = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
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

    # 模型很容易把“2024 年 5 月”补成 2024-05-01。原文里没有“1 日”出现时，
    # 说明这个“日”是编出来的，降级为月精度，避免时间线上出现凭空的 1 号节点。
    if precision == "day" and event_time and event_time.day == 1:
        if not re.search(r"(?<!\d)0?1\s*日", chunk):
            precision = "month"

    actors = event.get("actors") or []
    if isinstance(actors, list):
        actors = "、".join(str(a).strip() for a in actors if str(a).strip())[:200]
    else:
        actors = str(actors)[:200]

    # 语义状态由模型判断；缺失时不猜，按“已发生”处理（宁可多显示，不要误隐藏）
    status = str(event.get("status") or "").strip()
    if status not in {"已发生", "计划", "背景"}:
        status = "已发生"

    return {
        "title": title[:200],
        "summary": str(event.get("summary") or "").strip()[:1000] or None,
        "event_time": event_time,
        "time_precision": precision,
        "location": (str(event.get("location")).strip()[:128] if event.get("location") else None),
        "actors": actors or None,
        "category": (str(event.get("category")).strip()[:32] if event.get("category") else None),
        "importance": importance,
        "event_status": status,
        "evidence": evidence[:2000],
        "confidence": confidence,
        "evidence_matched": hit,
    }


def extract_from_markdown(
    markdown: str,
    *,
    published_at: date | None = None,
    source_name: str | None = None,
    verbose: bool = False,
) -> list[dict]:
    """整篇 Markdown → 事件列表（已校验、块内去重）。

    published_at：文章发布日期，用于把“4 月 10 日”这类相对日期补全年份。
    source_name：原始文件名，一并给模型做上下文（也方便日志排查）。
    """
    client = _client()

    meta = []
    if source_name:
        meta.append(f"文件名：{source_name}")
    if published_at:
        meta.append(f"发布日期：{published_at.isoformat()}")
    else:
        meta.append("发布日期：未知（无法推断年份的时间就留空，不要猜）")
    context = "【文章元信息】" + "；".join(meta)

    results: list[dict] = []

    for index, chunk in enumerate(chunk_markdown(markdown), start=1):
        if verbose:
            print(f"[chunk {index}] {len(chunk)} 字")
        started = time.time()
        for raw in _ask(client, chunk, context):
            cleaned = _clean(raw, chunk)
            if cleaned:
                results.append(cleaned)
        if verbose:
            print(f"[chunk {index}] done {time.time() - started:.1f}s")

    return _dedupe(results)


def _similar(a: str, b: str) -> float:
    """标题相似度（0–1），用于判断两条记录是不是同一件事的不同说法。"""
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def _dedupe(events: list[dict]) -> list[dict]:
    """文档内去重：同一天 + 标题相似 → 视为同一件事，合并成一条。

    为什么需要：模型常把同一件事写成两种说法（“启动调查”/“正式立案调查”），
    标题不完全相同，只按字符串去重拦不住，时间线上就会出现两个节点。
    合并时保留信息更全的一条（summary 更长者），actors 取并集，取较高的 importance/confidence。
    """
    kept: list[dict] = []
    for item in events:
        merged = False
        for exist in kept:
            same_day = item["event_time"] and exist["event_time"] and item["event_time"].date() == exist["event_time"].date()
            if not same_day:
                continue
            if _similar(item["title"], exist["title"]) < 0.55:
                continue
            # 合并：保留 summary 更长的，其余字段取更“强”的
            if len(item.get("summary") or "") > len(exist.get("summary") or ""):
                exist["summary"] = item["summary"]
                exist["title"] = item["title"]
            exist["importance"] = max(exist["importance"], item["importance"])
            exist["confidence"] = max(exist["confidence"], item["confidence"])
            exist["evidence_matched"] = exist["evidence_matched"] or item["evidence_matched"]
            exist["confidence"] = max(exist["confidence"], item["confidence"])
            if item.get("actors") and exist.get("actors"):
                exist["actors"] = "、".join(dict.fromkeys((exist["actors"] + "、" + item["actors"]).split("、")))
            merged = True
            break
        if not merged:
            kept.append(item)
    return kept


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从 Markdown 抽取新闻事件")
    parser.add_argument("markdown", help="Markdown 文件路径")
    parser.add_argument("--published", default=None, help="文章发布日期 YYYY-MM-DD，用于补全年份")
    parser.add_argument("--name", default=None, help="原始文件名（可选，仅作上下文）")
    args = parser.parse_args(argv)

    path = Path(args.markdown)
    if not path.exists():
        print(f"[fail] 文件不存在：{path}", file=sys.stderr)
        return 1

    published = None
    if args.published:
        try:
            published = date.fromisoformat(args.published)
        except ValueError:
            print(f"[fail] --published 格式应为 YYYY-MM-DD", file=sys.stderr)
            return 1

    try:
        events = extract_from_markdown(
            path.read_text(encoding="utf-8"),
            published_at=published,
            source_name=args.name or path.name,
            verbose=True,
        )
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

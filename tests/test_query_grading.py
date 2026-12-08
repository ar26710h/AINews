"""检索分级的关键行为：空响应重试、位置映射只给背景、答不了时不留"直接回答"。

跑法：python -m pytest tests/test_query_grading.py -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.pipeline.query as q  # noqa: E402


def events(n=3):
    return [{"id": 245 + i, "title": f"事件{i}", "summary": "", "category": "经济"} for i in range(n)]


def test_empty_response_triggers_retry(monkeypatch):
    """第一次返回 {}（解析失败/旧格式）：必须重问，而不是当成 0 事件。"""
    calls = []

    def fake_ask(client, query, batch, retry_hint=False):
        calls.append(retry_hint)
        if len(calls) == 1:
            return {}
        return {"levels": {"245": 2}, "scores": {"245": 90}, "answerable": True}

    monkeypatch.setattr(q, "_ask", fake_ask)
    monkeypatch.setattr(q, "_client", lambda: None)

    result = q.grade_events("问点什么", events())
    assert len(calls) == 2, "空响应没有触发重问"
    assert result["levels"] == {245: 2}
    assert result["answerable"] is True


def test_positional_mapping_capped_to_background():
    """模型返回行号时，映射出来的只能是背景，不能是"直接回答"。"""
    levels, scores, stats = q._normalize({"levels": {"1": 2, "2": 2}}, events(5))
    assert {245, 246} == set(levels)
    assert all(level == 1 for level in levels.values())
    assert stats["mapped"] == 2


def test_unanswerable_demotes_direct_answers(monkeypatch):
    """answerable=false 时不能留 level=2，否则界面自相矛盾。"""
    def fake_ask(client, query, batch, retry_hint=False):
        return {"levels": {"245": 2}, "scores": {"245": 60}, "answerable": False,
                "missing": "缺名单"}

    monkeypatch.setattr(q, "_ask", fake_ask)
    monkeypatch.setattr(q, "_client", lambda: None)

    result = q.grade_events("哪些国家投了反对票？", events())
    assert result["answerable"] is False
    assert 2 not in result["levels"].values()
    assert result["levels"] == {245: 1}

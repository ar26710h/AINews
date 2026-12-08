"""合并判据的回归测试：该合的合、不该合的分。

跑法：python -m pytest tests/test_timeline_merge.py -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.service.timeline_service import _merge_duplicates  # noqa: E402


def make(event_id: int, day: str, title: str, summary: str = "") -> dict:
    return {
        "id": event_id,
        "document_id": event_id,
        "filename": f"doc{event_id}.pdf",
        "title": title,
        "summary": summary,
        "event_time": day,
        "time_precision": "day",
        "location": None,
        "actors": None,
        "category": "经济",
        "importance": 4,
        "event_status": "已发生",
        "confidence": 1.0,
        "evidence": "",
        "sources": [{"document_id": event_id, "filename": f"doc{event_id}.pdf"}],
    }


def test_same_event_with_shared_rates_merges():
    """251 / 267：标题完全不同，但三个税率数字一致 → 应合并。"""
    rows = [
        make(251, "2024-08-20", "欧委会披露对华电动车反补贴终裁草案",
             "比亚迪17.0%、吉利19.3%、上汽36.3%，特斯拉9%"),
        make(267, "2024-08-20", "终裁税率披露（17.0%/19.3%/36.3%）",
             "调整为17.0%、19.3%和36.3%，特斯拉获9%单独税率"),
    ]
    assert len(_merge_duplicates(rows)) == 1


def test_different_facts_same_day_stay_separate():
    """248 / 258：同一天、标题相似 0.231，但讲的是两件事 → 不应合并。"""
    rows = [
        make(248, "2024-07-04", "临时关税最早7月4日起实施",
             "若磋商未果，临时关税将从2024年7月4日起实施，最长四个月"),
        make(258, "2024-07-04", "终裁明确临时税不予追溯征收",
             "终裁明确2024年7月4日起征收的临时反补贴税不予追溯征收"),
    ]
    assert len(_merge_duplicates(rows)) == 2


def test_wto_suit_not_merged_with_effect():
    """259 / 270：同一天，一个是起诉、一个是生效 → 不应合并。"""
    rows = [
        make(259, "2024-10-31", "中国商务部就终裁提起WTO诉讼",
             "中国商务部于2024年10月31日表示已提起诉讼"),
        make(270, "2024-10-31", "反补贴终裁措施生效（最高综合税率45.3%）",
             "措施正式生效，比亚迪、吉利、上汽税率分别为17.0%、18.8%、35.3%"),
    ]
    assert len(_merge_duplicates(rows)) == 2


def test_near_identical_titles_merge():
    """同一事实的两种措辞，标题几乎一样 → 应合并。"""
    rows = [
        make(301, "2024-10-31", "欧盟反补贴措施正式生效"),
        make(302, "2024-10-31", "欧盟反补贴措施正式生效（五年）"),
    ]
    assert len(_merge_duplicates(rows)) == 1


def test_no_date_rows_keep_source():
    """无日期事件不参与合并，但必须带来源。"""
    rows = [make(400, None, "全球20多国停飞737 MAX")]
    kept = _merge_duplicates(rows)
    assert len(kept) == 1
    assert kept[0]["sources"][0]["filename"] == "doc400.pdf"

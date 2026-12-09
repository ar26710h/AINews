"""摘要格式后处理：超长段落按分号拆开。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline.summary import _split_long_blocks  # noqa: E402


def test_short_block_untouched():
    text = "## 概述\n这是一句话。"
    assert _split_long_blocks(text) == text


def test_long_block_split_by_semicolon():
    body = "；".join([f"第{i}件事发生在这里并带来若干影响" for i in range(1, 7)])
    text = f"## 阶段\n{body}。"
    out = _split_long_blocks(text, limit=40)
    blocks = out.split("\n\n")
    assert blocks[0].startswith("## 阶段\n")
    assert len(blocks) > 1
    assert all(len(b) <= 60 for b in blocks)


def test_heading_kept_with_first_chunk():
    body = "；".join(["甲" * 30, "乙" * 30, "丙" * 30])
    out = _split_long_blocks(f"## 标题\n{body}。", limit=40)
    assert out.startswith("## 标题\n")

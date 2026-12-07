"""上传前 / 解析前的 PDF 合理性检查。

为什么要单独做这一层：
    本系统面向“单篇新闻 PDF”。如果把 65 页、4 万字的教材丢进来，MinerU 会跑 8 分钟，
    然后因为显存不足崩掉，报错还是一大段 CUDA 堆栈——对用户没有任何意义。
    这类输入应该在 1 秒内被拒绝，并明确说明哪里不合适。

检查手段全部基于 PyMuPDF 打开文件，纯 CPU、毫秒级，不占 GPU：
    1. 能否打开：损坏的文件、改了后缀的非 PDF 文件在这一步暴露；
    2. 页数上限：新闻通常 1–3 页，超过阈值说明不是单篇报道；
    3. 文字量下限：没有文字层说明是扫描件/图片型 PDF，抽不出正文。

阈值放在 .env（MAX_PDF_PAGES / MIN_PDF_TEXT_CHARS），不写死在代码里。
"""

from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.core.config import settings


class InvalidPdfError(ValueError):
    """输入文件不适合本系统处理。code 给前端判断，message 直接展示给用户。"""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass
class PdfInfo:
    """检查通过的 PDF 的基本信息，顺带用于填 documents.page_count。"""

    pages: int
    text_chars: int


def inspect_pdf(path: Path | str) -> PdfInfo:
    """只读取页数与文字量，不做判断。"""
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:  # noqa: BLE001  PyMuPDF 抛的异常类型不统一
        raise InvalidPdfError("bad_pdf", "文件无法打开，可能已损坏或不是真正的 PDF") from exc

    try:
        pages = doc.page_count
        text_chars = sum(len(page.get_text()) for page in doc)
    finally:
        doc.close()
    return PdfInfo(pages=pages, text_chars=text_chars)


def ensure_acceptable(path: Path | str) -> PdfInfo:
    """不满足“单篇新闻 PDF”的要求就抛 InvalidPdfError。"""
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:  # noqa: BLE001
        raise InvalidPdfError("bad_pdf", "文件无法打开，可能已损坏或不是真正的 PDF") from exc

    try:
        pages = doc.page_count
        if pages <= 0:
            raise InvalidPdfError("empty_pdf", "这个 PDF 没有页面")

        max_pages = settings.max_pdf_pages
        if pages > max_pages:
            # 先看页数再抽文字：超限的文件不必再花时间读全文
            raise InvalidPdfError(
                "too_many_pages",
                f"共 {pages} 页，超出单篇新闻的处理范围（最多 {max_pages} 页）。"
                "请上传单篇报道，或先把需要的页面拆出来再传。",
            )

        text_chars = sum(len(page.get_text()) for page in doc)
    finally:
        doc.close()

    min_chars = settings.min_pdf_text_chars
    if text_chars < min_chars:
        raise InvalidPdfError(
            "no_text_layer",
            f"只提取到 {text_chars} 个字，可能是扫描件或图片型 PDF。"
            "本系统需要带文字层的 PDF，请换用可直接选中文字的版本。",
        )

    return PdfInfo(pages=pages, text_chars=text_chars)

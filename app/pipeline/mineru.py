"""MinerU 解析：PDF → Markdown。

设计要点：
- 用 subprocess 调官方 CLI，解析崩了也不会拖垮 API 进程；
- **显式传入**模型配置与缓存相关的环境变量，不要求调用者先激活 env.ps1
  （换台电脑、或从 worker 里调用时都能工作）；
- 输出重定向到日志文件而不是管道，避免某些受限环境下管道创建失败；
- 同时提供命令行入口，方便在不启动服务的情况下单独验证。

命令行用法（项目根目录）：
    python -m app.pipeline.mineru data\\samples\\sample.pdf -o data\\parse-out\\manual
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.pipeline.pdf_check import InvalidPdfError, ensure_acceptable


class MinerUError(RuntimeError):
    """MinerU 调用失败，携带日志尾部便于排查。"""

    def __init__(self, message: str, tail: str = "") -> None:
        self.tail = tail
        super().__init__(message if not tail else f"{message}\n--- mineru log tail ---\n{tail}")


@dataclass
class ParseResult:
    markdown_path: Path
    elapsed: float
    command: list[str]


def _mineru_executable() -> Path:
    """从 MINERU_PYTHON 推出同目录下的 CLI 入口。"""
    if not settings.mineru_python:
        raise MinerUError("MINERU_PYTHON 未配置，请检查 .env")
    python = Path(settings.mineru_python)
    name = "mineru.exe" if os.name == "nt" else "mineru"
    exe = python.parent / name
    if not exe.exists():
        raise MinerUError(f"找不到 MinerU 入口：{exe}")
    return exe


def _env_root() -> Path:
    """env\\python-mineru\\Scripts\\python.exe → env\\"""
    return Path(settings.mineru_python).resolve().parents[2]


def build_env() -> dict[str, str]:
    """MinerU 需要的环境变量。

    已有值优先（调用者显式设置时不被覆盖），否则从 env/ 目录结构推导，
    这样即使没执行 env.ps1 也能找到模型配置。
    """
    root = _env_root()
    env = dict(os.environ)
    env.setdefault("MINERU_MODEL_SOURCE", settings.mineru_model_source)
    env.setdefault("MODELSCOPE_CACHE", str(root / "home" / "modelscope"))
    env.setdefault("MINERU_TOOLS_CONFIG_JSON", str(root / "home" / "mineru.json"))
    # Ultralytics / matplotlib / numba 默认写用户目录，受限环境会被拒绝
    env.setdefault("YOLO_CONFIG_DIR", str(root / "home" / "AppData" / "Roaming" / "Ultralytics"))
    env.setdefault("MPLCONFIGDIR", str(root / "home" / "matplotlib"))
    env.setdefault("NUMBA_CACHE_DIR", str(root / "home" / "numba"))
    return env


def _tail(path: Path, lines: int = 40) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(content[-lines:])


def _diagnose(tail: str) -> str:
    """把底层日志翻译成用户看得懂的一句话。

    MinerU 崩溃时日志里是几十行 PyTorch 堆栈，直接抛给用户等于没说；
    这里只识别最常见的几种，识别不出就给一句通用的。
    """
    low = tail.lower()
    if "out of memory" in low or "cuda error" in low:
        return "显存不足——这篇文档的版面/公式超出当前 GPU 能承受的范围，建议拆分页数或换更小的文档"
    if "timeout" in low or "timed out" in low:
        return "解析超时"
    if "no such file" in low or "not found" in low:
        return "解析过程中找不到输入文件"
    return "MinerU 没有给出可用的解析结果"


def parse_pdf(
    pdf_path: Path | str,
    out_dir: Path | str,
    *,
    language: str | None = None,
    device: str | None = None,
    formula: bool | None = None,
    timeout: int = 1800,
) -> ParseResult:
    """调用 MinerU 把 PDF 解析成 Markdown，返回产物路径与耗时。"""
    pdf = Path(pdf_path).resolve()
    out = Path(out_dir).resolve()
    if not pdf.exists():
        raise MinerUError(f"PDF 不存在：{pdf}")

    # 兜底检查：上传接口已经挡过一次，这里再挡一次，
    # 覆盖“改动前就存在的旧记录”和“直接调用本模块/命令行”的情况。
    try:
        ensure_acceptable(pdf)
    except InvalidPdfError as exc:
        raise MinerUError(exc.message) from exc

    exe = _mineru_executable()
    out.mkdir(parents=True, exist_ok=True)
    use_formula = settings.mineru_formula if formula is None else formula
    cmd = [
        str(exe),
        "-p", str(pdf),
        "-o", str(out),
        "-b", "pipeline",
        "-d", device or settings.mineru_device,
        "-l", language or settings.mineru_language,
        "--source", settings.mineru_model_source,
        # 新闻里的百分数会被公式模型当公式，转成 LaTeX 且极耗时间，默认关闭
        "-f", "True" if use_formula else "False",
    ]

    log_path = out / "mineru.log"
    started = time.time()
    try:
        with log_path.open("w", encoding="utf-8", errors="replace") as log_file:
            proc = subprocess.run(
                cmd,
                env=build_env(),
                stdout=log_file,
                stderr=subprocess.STDOUT,
                timeout=timeout,
            )
    except subprocess.TimeoutExpired as exc:
        raise MinerUError(f"解析超时（>{timeout}s）", _tail(log_path)) from exc

    elapsed = time.time() - started
    if proc.returncode != 0:
        tail = _tail(log_path)
        raise MinerUError(f"MinerU 解析失败（退出码 {proc.returncode}）：{_diagnose(tail)}", tail)

    # MinerU 输出结构：<out>/<pdf名>/auto/<pdf名>.md
    candidates = sorted(out.rglob("*.md"), key=lambda p: p.stat().st_size, reverse=True)
    if not candidates:
        tail = _tail(log_path)
        # 注意：MinerU 内部崩溃时进程仍可能返回 0，所以“没产出”必须结合日志判断原因
        raise MinerUError(f"解析没有产出 Markdown：{_diagnose(tail)}", tail)

    return ParseResult(markdown_path=candidates[0], elapsed=elapsed, command=cmd)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="用 MinerU 把 PDF 解析成 Markdown")
    parser.add_argument("pdf", help="PDF 路径")
    parser.add_argument("-o", "--out", default=str(settings.parse_out_dir / "manual"), help="输出目录")
    parser.add_argument("-l", "--language", default=None, help="语言，默认取 MINERU_LANGUAGE（ch）")
    parser.add_argument("-d", "--device", default=None, help="设备，默认取 MINERU_DEVICE（cuda）")
    args = parser.parse_args(argv)

    try:
        result = parse_pdf(args.pdf, args.out, language=args.language, device=args.device)
    except MinerUError as exc:
        print(f"[fail] {exc}", file=sys.stderr)
        return 1

    size = result.markdown_path.stat().st_size
    print(f"[ok] markdown : {result.markdown_path}")
    print(f"     size     : {size:,} bytes")
    print(f"     elapsed  : {result.elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

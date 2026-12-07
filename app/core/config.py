"""应用配置：统一从项目根目录的 .env 读取，任何地方都不写死绝对路径。"""

import os
from pathlib import Path

from dotenv import load_dotenv

# 本文件在 app/core/config.py，向上两级就是项目根
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 只加载一次；已有环境变量优先（便于在终端里临时覆盖）
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _path_from_env(key: str, default: Path) -> Path:
    """读取路径型配置；相对路径按项目根解析。"""
    raw = os.getenv(key)
    if not raw:
        return default
    path = Path(raw)
    return path if path.is_absolute() else (PROJECT_ROOT / path)


class Settings:
    """进程级配置，启动时读一次，之后只读。"""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "AINews")
        self.debug: bool = os.getenv("DEBUG", "true").strip().lower() == "true"

        self.database_url: str = os.getenv("DATABASE_URL", "")
        self.redis_url: str = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")

        self.upload_dir: Path = _path_from_env("UPLOAD_DIR", PROJECT_ROOT / "data" / "uploads")
        self.export_dir: Path = _path_from_env("EXPORT_DIR", PROJECT_ROOT / "data" / "exports")
        self.parse_out_dir: Path = PROJECT_ROOT / "data" / "parse-out"

        # MinerU：MINERU_PYTHON 指向 MinerU 独立 venv 里的 python，
        # 它旁边就是 mineru 命令行入口（见 app/pipeline/mineru.py）
        self.mineru_python: str = os.getenv("MINERU_PYTHON", "")
        self.mineru_device: str = os.getenv("MINERU_DEVICE", "cuda")
        self.mineru_model_source: str = os.getenv("MINERU_MODEL_SOURCE", "modelscope")
        self.mineru_language: str = os.getenv("MINERU_LANGUAGE", "ch")

        # 是否解析公式。新闻里的“17.4%”“9%”会被公式模型误判成公式、转成 LaTeX
        # （$1 7 . 4 \%$），既污染文本又拖慢解析（实测 175s → 36s），因此默认关闭。
        # 以后要处理学术论文再在 .env 里打开。
        self.mineru_formula: bool = os.getenv("MINERU_FORMULA", "false").strip().lower() == "true"

        # 输入合理性阈值：超出范围的 PDF 在解析前就被拒绝（见 app/pipeline/pdf_check.py）
        self.max_pdf_pages: int = int(os.getenv("MAX_PDF_PAGES", "30"))
        self.min_pdf_text_chars: int = int(os.getenv("MIN_PDF_TEXT_CHARS", "100"))

        # 大模型（阿里云百炼 OpenAI 兼容接口）
        self.llm_base_url: str = os.getenv("LLM_BASE_URL", "")
        self.llm_model: str = os.getenv("LLM_MODEL", "qwen-plus")
        self.dashscope_api_key: str = os.getenv("DASHSCOPE_API_KEY", "")
        self.llm_timeout: int = int(os.getenv("LLM_TIMEOUT", "120"))

    def ensure_dirs(self) -> None:
        """确保运行期目录存在（上传、导出、解析产物）。"""
        for directory in (self.upload_dir, self.export_dir, self.parse_out_dir):
            directory.mkdir(parents=True, exist_ok=True)


settings = Settings()

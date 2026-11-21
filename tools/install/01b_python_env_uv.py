"""安装后端依赖：优先用 uv（快且不依赖 HOME 缓存），失败回退 pip。

全部缓存/临时目录指向工作区内，规避沙箱对用户目录的写限制。
"""
import os
import subprocess
import sys

ROOT = r"D:\DSHworkspace\AINews\env"
VENV = os.path.join(ROOT, "python-venv")
VPY = os.path.join(VENV, "Scripts", "python.exe")
MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"
CACHE = os.path.join(ROOT, "pip-cache")
TMP = os.path.join(ROOT, "tmp-pip")

PKGS = [
    "fastapi",
    "uvicorn[standard]",
    "sqlalchemy>=2.0",
    "pymysql",
    "cryptography",
    "python-multipart",
    "passlib[bcrypt]",
    "python-jose[cryptography]",
    "pydantic-settings",
    "python-dotenv",
    "openai",
    "httpx",
    "loguru",
    "redis",
    "rq",
    "python-docx",
    "markdown",
    "pymupdf",
    "pillow",
    "pytest",
]

os.makedirs(CACHE, exist_ok=True)
os.makedirs(TMP, exist_ok=True)
ENV = dict(
    os.environ,
    PYTHONUNBUFFERED="1",
    PYTHONIOENCODING="utf-8",
    PIP_NO_CACHE_DIR="1",
    PIP_CACHE_DIR=CACHE,
    PIP_DISABLE_PIP_VERSION_CHECK="1",
    UV_CACHE_DIR=CACHE,
    TMP=TMP,
    TEMP=TMP,
)


def run(cmd):
    print(">>", " ".join(cmd), flush=True)
    rc = subprocess.call(cmd, env=ENV)
    if rc != 0:
        print(f"!! rc={rc}", flush=True)
    return rc


def main():
    if not os.path.exists(VPY):
        print("venv missing, abort", flush=True)
        sys.exit(1)

    # 1) 装 uv（走 pip，但只装一个纯 wheel，风险低）
    print("[1/3] bootstrap uv", flush=True)
    run([VPY, "-m", "pip", "install", "--no-cache-dir", "-q", "-i", MIRROR, "uv"])

    uv = os.path.join(VENV, "Scripts", "uv.exe")
    ok = False
    if os.path.exists(uv):
        print("[2/3] uv pip install", flush=True)
        rc = run([uv, "pip", "install", "--python", VPY, "--index-url", MIRROR,
                  "--no-cache"] + PKGS)
        ok = rc == 0

    if not ok:
        print("[2/3] fallback: pip install", flush=True)
        rc = run([VPY, "-m", "pip", "install", "--no-cache-dir", "--progress-bar", "off",
                  "-i", MIRROR, "--timeout", "60", "--retries", "3"] + PKGS)
        ok = rc == 0

    print("[3/3] verify imports", flush=True)
    rc = run([VPY, "-c",
              "import fastapi, sqlalchemy, pymysql, openai, redis, rq, docx, fitz, markdown;"
              "print('fastapi', fastapi.__version__);"
              "print('sqlalchemy', sqlalchemy.__version__);"
              "print('openai', openai.__version__)"])
    print("DONE" if rc == 0 else "FAILED", flush=True)
    sys.exit(0 if rc == 0 else 1)


if __name__ == "__main__":
    main()

"""创建 Python 后端虚拟环境并安装依赖（后台运行，日志即 stdout）。"""
import os
import subprocess
import sys

ROOT = r"D:\DSHworkspace\AINews\env"
VENV = os.path.join(ROOT, "python-venv")
SYS_PY = r"C:\Users\14278\AppData\Local\Programs\Python\Python311\python.exe"
MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"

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


def run(cmd, cwd=None):
    print(">>", " ".join(cmd), flush=True)
    p = subprocess.run(cmd, cwd=cwd)
    if p.returncode != 0:
        print(f"!! FAILED rc={p.returncode}: {' '.join(cmd)}", flush=True)
        sys.exit(p.returncode)


def main():
    os.makedirs(ROOT, exist_ok=True)
    if not os.path.exists(os.path.join(VENV, "Scripts", "python.exe")):
        print("[1/4] creating venv", VENV, flush=True)
        run([SYS_PY, "-m", "venv", VENV])
    else:
        print("[1/4] venv already exists", flush=True)

    vpy = os.path.join(VENV, "Scripts", "python.exe")
    print("[2/4] upgrade pip/setuptools/wheel", flush=True)
    run([vpy, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel",
         "-i", MIRROR, "--timeout", "60", "--retries", "3"])

    print("[3/4] install packages", flush=True)
    run([vpy, "-m", "pip", "install", "-i", MIRROR, "--timeout", "60", "--retries", "3"] + PKGS)

    print("[4/4] verify imports", flush=True)
    run([vpy, "-c",
         "import fastapi, sqlalchemy, pymysql, openai, redis, rq, docx, fitz, markdown;"
         "print('fastapi', fastapi.__version__);"
         "print('sqlalchemy', sqlalchemy.__version__);"
         "print('openai', openai.__version__);"
         "print('pymupdf', fitz.__doc__)"])
    print("DONE python env", flush=True)


if __name__ == "__main__":
    main()

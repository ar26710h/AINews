"""前端工具链冒烟：用官方模板建一个 Vue3 工程，install + build 跑通即视为可用。"""
import os
import shutil
import subprocess
import sys
import time

ROOT = r"D:\DSHworkspace\AINews\env"
NODE = os.path.join(ROOT, "node")
PROJ = os.path.join(ROOT, "scratch", "vite-check")
NPM = os.path.join(NODE, "npm.cmd")

ENV = dict(
    os.environ,
    PATH=NODE + os.pathsep + os.environ["PATH"],
    NPM_CONFIG_REGISTRY="https://registry.npmmirror.com",
    NPM_CONFIG_CACHE=os.path.join(ROOT, "npm-cache"),
    NPM_CONFIG_USERCONFIG=os.path.join(ROOT, "npmrc"),
    NPM_CONFIG_YES="true",
    NPM_CONFIG_FUND="false",
    NPM_CONFIG_AUDIT="false",
    COREPACK_HOME=os.path.join(ROOT, "corepack"),
)


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def run(cmd, cwd=None, timeout=1800):
    log(">> " + " ".join(cmd))
    p = subprocess.run(cmd, cwd=cwd, env=ENV, timeout=timeout,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    out = p.stdout or ""
    print(out[-2500:], flush=True)
    log(f"rc={p.returncode}")
    return p.returncode


def main():
    if os.path.isdir(PROJ):
        shutil.rmtree(PROJ, ignore_errors=True)
    os.makedirs(PROJ, exist_ok=True)

    rc = run([NPM, "create", "vite@latest", ".", "--", "--template", "vue"], cwd=PROJ)
    if rc != 0:
        sys.exit(1)

    rc = run([NPM, "install", "--no-fund", "--no-audit"], cwd=PROJ, timeout=1800)
    if rc != 0:
        sys.exit(1)

    rc = run([NPM, "run", "build"], cwd=PROJ, timeout=900)
    dist = os.path.join(PROJ, "dist", "index.html")
    log(f"dist exists: {os.path.exists(dist)}")
    if not os.path.exists(dist):
        sys.exit(1)

    run([NPM, "--version"])
    log("DONE frontend")
    print("DONE frontend", flush=True)


if __name__ == "__main__":
    main()

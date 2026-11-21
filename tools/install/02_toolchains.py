"""下载并解压绿色版工具链：Node 22 / Redis / Nginx / MySQL 8.0。

本机 Schannel 在沙箱下不可用，故统一用 urllib(OpenSSL) 下载；带断点续传与进度输出。
"""
import os
import shutil
import ssl
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = r"D:\DSHworkspace\AINews\env"
DL = os.path.join(ROOT, "downloads")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/140.0"}
CTX = ssl.create_default_context()

COMPONENTS = [
    # name, url, target dir, 解压后需存在的关键文件
    ("node", "https://registry.npmmirror.com/-/binary/node/v22.23.5/node-v22.23.5-win-x64.zip",
     "node", r"node.exe"),
    ("redis", "https://github.com/tporadowski/redis/releases/download/v5.0.14.1/Redis-x64-5.0.14.1.zip",
     "redis", r"redis-server.exe"),
    ("nginx", "https://nginx.org/download/nginx-1.31.8.zip", "nginx", r"nginx.exe"),
    ("mysql", "https://mirrors.huaweicloud.com/mysql/Downloads/MySQL-8.0/mysql-8.0.29-winx64.zip",
     "mysql", r"bin\mysqld.exe"),
]


def human(n):
    return f"{n / 1048576:.1f}MB"


def download(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for attempt in (1, 2, 3):
        pos = os.path.getsize(dest) if os.path.exists(dest) else 0
        headers = dict(UA)
        if pos:
            headers["Range"] = f"bytes={pos}-"
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                total = int(r.headers.get("Content-Length") or 0) + pos
                mode = "ab" if pos and r.status == 206 else "wb"
                if mode == "wb":
                    pos, total = 0, int(r.headers.get("Content-Length") or 0)
                t0 = time.time()
                last = 0
                with open(dest, mode) as f:
                    while True:
                        chunk = r.read(262144)
                        if not chunk:
                            break
                        f.write(chunk)
                        pos += len(chunk)
                        if time.time() - last > 5:
                            last = time.time()
                            speed = pos / max(time.time() - t0, 0.01) / 1048576
                            pct = (pos / total * 100) if total else 0
                            print(f"    {os.path.basename(dest)}: {pct:5.1f}%  {human(pos)}  {speed:.1f}MB/s", flush=True)
            if total and pos < total:
                raise IOError(f"incomplete {pos}/{total}")
            print(f"  downloaded {os.path.basename(dest)} ({human(pos)})", flush=True)
            return dest
        except Exception as e:
            print(f"  attempt {attempt} failed: {type(e).__name__} {str(e)[:120]}", flush=True)
            time.sleep(2 * attempt)
    raise SystemExit(f"download failed: {url}")


def extract(zip_path, target, marker):
    if os.path.exists(os.path.join(target, marker)):
        print(f"  already extracted: {target}", flush=True)
        return
    tmp = target + "_tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    print(f"  extracting -> {target}", flush=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(tmp)
    entries = os.listdir(tmp)
    src = tmp
    # 去掉 zip 里唯一的一层根目录
    if len(entries) == 1 and os.path.isdir(os.path.join(tmp, entries[0])):
        src = os.path.join(tmp, entries[0])
    shutil.rmtree(target, ignore_errors=True)
    shutil.move(src, target)
    shutil.rmtree(tmp, ignore_errors=True)
    if not os.path.exists(os.path.join(target, marker)):
        raise SystemExit(f"extract ok but marker missing: {os.path.join(target, marker)}")


def main():
    os.makedirs(DL, exist_ok=True)
    for name, url, sub, marker in COMPONENTS:
        print(f"=== {name} ===", flush=True)
        zpath = os.path.join(DL, url.split("/")[-1])
        if not (os.path.exists(zpath) and os.path.getsize(zpath) > 1048576):
            download(url, zpath)
        else:
            print(f"  cached {os.path.basename(zpath)} ({human(os.path.getsize(zpath))})", flush=True)
        extract(zpath, os.path.join(ROOT, sub), marker)

    print("=== versions ===", flush=True)
    node = os.path.join(ROOT, "node", "node.exe")
    npm = os.path.join(ROOT, "node", "npm.cmd")
    subprocess.run([node, "--version"])
    env = dict(os.environ, PATH=os.path.join(ROOT, "node") + os.pathsep + os.environ["PATH"])
    subprocess.run([npm, "config", "set", "registry", "https://registry.npmmirror.com"], env=env)
    subprocess.run([npm, "--version"], env=env)
    subprocess.run([node, os.path.join(ROOT, "node", "node_modules", "corepack", "dist", "corepack.js"),
                    "enable", "pnpm"], env=env)
    print("DONE toolchains", flush=True)


if __name__ == "__main__":
    main()

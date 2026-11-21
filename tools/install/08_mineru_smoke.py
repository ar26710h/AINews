"""MinerU 解析冒烟：对一篇真实 PDF 跑 pipeline+cuda，检查 Markdown 与图片产出。"""
import glob
import os
import shutil
import subprocess
import sys
import time

ROOT = r"D:\DSHworkspace\AINews\env"
MINERU = os.path.join(ROOT, "python-mineru", "Scripts", "mineru.exe")
HOME = os.path.join(ROOT, "home")
WORK = r"D:\DSHworkspace\AINews\data\samples"
OUT = r"D:\DSHworkspace\AINews\data\parse-out"

ENV = dict(
    os.environ,
    PYTHONUNBUFFERED="1",
    PYTHONIOENCODING="utf-8",
    HOME=HOME,
    USERPROFILE=HOME,
    MODELSCOPE_CACHE=os.path.join(HOME, "modelscope"),
    MINERU_MODEL_SOURCE="modelscope",
    TMP=os.path.join(ROOT, "tmp-pip"),
    TEMP=os.path.join(ROOT, "tmp-pip"),
)


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def main():
    os.makedirs(WORK, exist_ok=True)
    src = sys.argv[1] if len(sys.argv) > 1 else r"D:\resource\大学\数字信号处理\第7章 功率谱估计的经典方法.pdf"
    dst = os.path.join(WORK, "sample.pdf")
    shutil.copyfile(src, dst)
    log(f"sample: {src} -> {dst} ({os.path.getsize(dst)/1024:.0f} KB)")

    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    cmd = [MINERU, "-p", dst, "-o", OUT, "-b", "pipeline", "-d", "cuda", "-l", "ch",
           "--source", "modelscope"]
    log(">> " + " ".join(cmd))
    t0 = time.time()
    p = subprocess.run(cmd, env=ENV, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800)
    dt = time.time() - t0
    tail = (p.stdout or "")[-2500:]
    print(tail, flush=True)
    if p.stderr:
        print("STDERR tail:", (p.stderr or "")[-1500:], flush=True)
    log(f"rc={p.returncode} elapsed={dt:.1f}s")

    mds = glob.glob(os.path.join(OUT, "**", "*.md"), recursive=True)
    log(f"markdown files: {mds}")
    if mds:
        with open(mds[0], encoding="utf-8", errors="ignore") as f:
            content = f.read()
        log(f"md size={len(content)} chars")
        print("---- md head ----", flush=True)
        print(content[:800], flush=True)
        imgs = glob.glob(os.path.join(OUT, "**", "*.jpg"), recursive=True) + \
            glob.glob(os.path.join(OUT, "**", "*.png"), recursive=True)
        log(f"images: {len(imgs)}")
    print("DONE smoke", flush=True)
    return 0 if (mds and p.returncode == 0) else 1


if __name__ == "__main__":
    sys.exit(main())

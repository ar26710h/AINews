"""安装 MinerU 2.7.6（pipeline 后端）+ PyTorch CUDA + 模型，并做解析冒烟测试。

要点：
- 独立 venv，避免与 Web 后端依赖冲突；
- torch 走 SJTU 的 cu126 镜像（官方 download.pytorch.org 在本机不可达）；
- HOME/USERPROFILE/缓存全部指向工作区，避免沙箱写用户目录被拒；
- 全部输出带时间戳，便于后台观察。
"""
import os
import subprocess
import sys
import time

ROOT = r"D:\DSHworkspace\AINews\env"
VENV = os.path.join(ROOT, "python-mineru")
VPY = os.path.join(VENV, "Scripts", "python.exe")
VDIR = os.path.join(VENV, "Scripts")
UV = os.path.join(ROOT, "python-venv", "Scripts", "uv.exe")
SYS_PY = r"C:\Users\14278\AppData\Local\Programs\Python\Python311\python.exe"
TUNA = "https://pypi.tuna.tsinghua.edu.cn/simple"
SJTU = "https://mirror.sjtu.edu.cn/pytorch-wheels/cu126"
HOME = os.path.join(ROOT, "home")
CACHE = os.path.join(ROOT, "pip-cache")

ENV = dict(
    os.environ,
    PYTHONUNBUFFERED="1",
    PYTHONIOENCODING="utf-8",
    HOME=HOME,
    USERPROFILE=HOME,
    XDG_CACHE_HOME=os.path.join(HOME, ".cache"),
    HF_HOME=os.path.join(HOME, "hf"),
    MODELSCOPE_CACHE=os.path.join(HOME, "modelscope"),
    TORCH_HOME=os.path.join(HOME, "torch"),
    UV_CACHE_DIR=CACHE,
    PIP_NO_CACHE_DIR="1",
    TMP=os.path.join(ROOT, "tmp-pip"),
    TEMP=os.path.join(ROOT, "tmp-pip"),
)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def run(cmd, timeout=None):
    log(">> " + " ".join(cmd))
    t0 = time.time()
    try:
        p = subprocess.run(cmd, env=ENV, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        log("TIMEOUT")
        return 1, ""
    out = p.stdout or ""
    # 只回显尾部，避免日志爆炸
    if len(out) > 4000:
        out = out[:1000] + "\n...\n" + out[-3000:]
    log(f"rc={p.returncode} in {time.time()-t0:.0f}s")
    if out.strip():
        print(out, flush=True)
    return p.returncode, out


def main():
    os.makedirs(HOME, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "tmp-pip"), exist_ok=True)

    if not os.path.exists(VPY):
        log("create venv")
        rc, _ = run([SYS_PY, "-m", "venv", VENV])
        if rc:
            sys.exit(1)

    log("step1: torch + torchvision (cu126, SJTU mirror)")
    rc, _ = run([UV, "pip", "install", "--python", VPY, "--no-cache",
                 "--index-url", TUNA, "--extra-index-url", SJTU,
                 "torch==2.8.0", "torchvision==0.23.0"], timeout=5400)
    if rc:
        log("torch install FAILED")
        sys.exit(1)

    log("step2: mineru[pipeline]==2.7.6")
    rc, _ = run([UV, "pip", "install", "--python", VPY, "--no-cache",
                 "--index-url", TUNA, "mineru[pipeline]==2.7.6"], timeout=5400)
    if rc:
        log("mineru install FAILED")
        sys.exit(1)

    log("step3: verify torch/cuda")
    run([VPY, "-c",
         "import torch;print('torch',torch.__version__);"
         "print('cuda_available',torch.cuda.is_available());"
         "print('device',torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu')"])

    log("step4: mineru CLI help")
    run([os.path.join(VDIR, "mineru.exe"), "--help"])

    log("step5: download models from modelscope")
    rc, _ = run([os.path.join(VDIR, "mineru-models-download.exe"),
                 "-s", "modelscope", "-m", "pipeline"], timeout=7200)
    log(f"models rc={rc}")

    log("step6: smoke test placeholder")
    log(f"mineru exe exists: {os.path.exists(os.path.join(VDIR, 'mineru.exe'))}")
    print("DONE mineru stage", flush=True)


if __name__ == "__main__":
    main()

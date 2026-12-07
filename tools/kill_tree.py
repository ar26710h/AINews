"""按进程树终止：给定 PID，先杀其全部子孙，再杀自身。

为什么需要它：
    env\\python-venv\\Scripts\\python.exe 是启动器进程，真正跑服务的是它派生的
    系统 Python；前端则是 cmd.exe → npm → node → vite。只终止父进程会留下孤儿，
    端口仍被占用。这里用 psutil 一次性把整棵子树清干净。

用法：
    python tools\\kill_tree.py <pid> [<pid> ...]
"""

import sys
import time

import psutil


def collect(pid: int):
    """返回 [(depth, proc), ...]，深度大的在前（先杀叶子）。"""
    out = []

    def walk(proc, depth):
        for child in proc.children(recursive=False):
            walk(child, depth + 1)
        out.append((depth, proc))

    try:
        root = psutil.Process(pid)
        walk(root, 0)
    except psutil.NoSuchProcess:
        return []
    except psutil.AccessDenied:
        return []
    return out


def main(argv):
    pids = []
    for arg in argv:
        try:
            pids.append(int(arg))
        except ValueError:
            continue
    if not pids:
        print("no pid given")
        return 2

    victims = []
    seen = set()
    for pid in pids:
        for depth, proc in collect(pid):
            if proc.pid not in seen:
                seen.add(proc.pid)
                victims.append((depth, proc))

    if not victims:
        print("nothing to kill")
        return 0

    for _, proc in victims:
        try:
            proc.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    deadline = time.time() + 2.0
    while time.time() < deadline:
        if not any(p.is_running() and p.status() != psutil.STATUS_ZOMBIE for _, p in victims):
            break
        time.sleep(0.1)

    for _, proc in victims:
        try:
            if proc.is_running():
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    time.sleep(0.3)
    alive = [p.pid for _, p in victims if p.is_running()]
    print(f"killed={len(victims) - len(alive)} alive={len(alive)}")
    return 0 if not alive else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

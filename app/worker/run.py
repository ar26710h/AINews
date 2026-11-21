"""启动 RQ worker（单进程）。

为什么不用 `rqworker` 命令：
1. CLI 自己创建 Redis 连接，默认走 RESP3 的 HELLO 握手，本机 Redis 5.0 不支持，
   会直接报 `unknown command HELLO`；
2. RQ 默认的 Worker 在 Windows 上要 `os.fork`，而 Windows 没有这个调用。

因此这里显式建连接（protocol=2），并在 Windows 上改用 SimpleWorker：
它在当前进程内执行任务，不需要 fork。

代价（已知并接受）：
- 没有子进程隔离，任务把进程搞崩就需要重启 worker；
- `job_timeout` 没有被看门狗强制，靠 mineru.py 里 subprocess 的 timeout 兜底。

并发（风险 R3）：只创建一个 worker、监听一个队列，天然串行。
不要提高并发，否则两个 MinerU 任务会同时抢显存。

用法（项目根目录）：
    . .\\env\\env.ps1
    python -m app.worker.run
"""

import logging
import os

from rq import Worker
from rq.worker import SimpleWorker

from app.worker.queue import parse_queue, redis_conn

# Windows 没有 os.fork，只能用 SimpleWorker
WORKER_CLASS = SimpleWorker if os.name == "nt" else Worker


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    worker = WORKER_CLASS([parse_queue], connection=redis_conn)
    logging.getLogger(__name__).info(
        "worker 启动：队列=%s 类型=%s 并发=1",
        parse_queue.name,
        WORKER_CLASS.__name__,
    )
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()

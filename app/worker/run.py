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
from sqlalchemy import select

from app.core.db import SessionLocal
from app.model import AnalysisTask, Document, DocumentStatus, TaskStatus
from app.worker.queue import parse_queue, redis_conn
# 显式导入任务模块：RQ 在真正执行任务时才按函数名反查模块，
# 懒加载失败会被它包成一句 "Invalid attribute name"，掩盖真实 ImportError。
# 提前导入既能在启动时暴露问题，也保证 app.worker.tasks 已在 sys.modules 里。
from app.worker import tasks as _tasks  # noqa: F401

# Windows 没有 os.fork，只能用 SimpleWorker
WORKER_CLASS = SimpleWorker if os.name == "nt" else Worker

STUCK_MESSAGE = "worker 中断，处理未完成，请重新触发"


def reconcile_stuck_documents() -> int:
    """启动对账：清理上次进程被杀留下的“解析中”孤儿文档。

    单 worker 的前提下，启动时还停在 `parsing` 的文档必然是上一个进程
    在置 parsing 之后、写 parsed/failed 之前死掉的（风险 R5 的进程崩溃分支）。
    不清理的话它会永久卡住，前端既看不到结果也无法重试。
    """
    with SessionLocal() as db:
        stuck = list(
            db.scalars(
                select(Document).where(
                    Document.status.in_(
                        [DocumentStatus.PARSING, DocumentStatus.EXTRACTING]
                    )
                )
            )
        )
        for doc in stuck:
            doc.status = DocumentStatus.FAILED
            doc.error_message = STUCK_MESSAGE
        db.commit()
        return len(stuck)


def reconcile_stuck_tasks() -> int:
    """启动对账：把上次进程被杀时停在 queued/running 的查询任务标为 failed。

    与文档对账同理：SimpleWorker 没有子进程隔离，进程一死任务就丢了，
    不清理的话任务列表会永远显示“排队中”。
    """
    from datetime import datetime

    with SessionLocal() as db:
        stuck = list(
            db.scalars(
                select(AnalysisTask).where(
                    AnalysisTask.status.in_([TaskStatus.QUEUED, TaskStatus.RUNNING])
                )
            )
        )
        for task in stuck:
            task.status = TaskStatus.FAILED
            task.error_message = "worker 重启，任务中断，请重新提交查询"
            task.finished_at = datetime.now()
        db.commit()
        return len(stuck)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    log = logging.getLogger(__name__)

    recovered = reconcile_stuck_documents()
    if recovered:
        log.warning("启动对账：%d 个卡在 parsing 的文档已标记为 failed", recovered)

    recovered_tasks = reconcile_stuck_tasks()
    if recovered_tasks:
        log.warning("启动对账：%d 个中断的查询任务已标记为 failed", recovered_tasks)

    worker = WORKER_CLASS([parse_queue], connection=redis_conn)
    log.info(
        "worker 启动：队列=%s 类型=%s 并发=1",
        parse_queue.name,
        WORKER_CLASS.__name__,
    )
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()

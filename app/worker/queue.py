"""RQ 队列定义：与 Redis 的连接，以及解析任务用到的队列。

并发策略（风险 R3）：本机可用内存约 3 GB，MinerU 的 GPU 解析一次就吃满显存，
所以 **只允许一个 worker 进程**（RQ 默认并发就是 1，不要加 `-w`/`--concurrency`）。
"""

from redis import Redis
from rq import Queue

from app.core.config import settings

# protocol=2：本机 Redis 是 5.0，不支持 RESP3 的 HELLO 握手，
# 而 redis-py 8 默认走 RESP3，不指定会报 "unknown command HELLO"。
redis_conn = Redis.from_url(settings.redis_url, protocol=2)

# 解析专用队列；worker 只消费这个队列
parse_queue = Queue("parse", connection=redis_conn, default_timeout=3600)

"""建表脚本：按模型定义创建缺失的表。

幂等：只创建不存在的表，不会删数据、不会改已有表结构。
表结构后续有变更时，再补单独的迁移脚本，不要直接改这个脚本。

用法（在项目根目录）：
    . .\\env\\env.ps1
    python tools\\init_db.py
"""

import sys
from pathlib import Path

# 允许直接 `python tools\init_db.py` 运行：把项目根加进模块搜索路径
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import inspect, text  # noqa: E402

from app.core.db import Base, engine  # noqa: E402
import app.model  # noqa: F401,E402  导入模型，让 Base.metadata 收录表定义


def main() -> None:
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"[ok] tables in database: {tables}")

    with engine.connect() as conn:
        for name in ("documents", "events"):
            count = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            print(f"  - {name}: {count} rows")


if __name__ == "__main__":
    main()

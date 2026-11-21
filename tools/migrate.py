"""最小迁移执行器：按编号顺序执行 migrations/ 下未应用的迁移。

用法（项目根目录）：
    . .\\env\\env.ps1
    python tools\\migrate.py

设计取舍：不引入 Alembic。当前只有一个小项目、表结构简单，
Alembic 的 autogenerate 对我们反而是负担；这里只保留“有记录、可重复跑”两个能力。
等表结构复杂到需要降级/分支迁移时再换。
"""

import importlib
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import text  # noqa: E402

from app.core.db import engine  # noqa: E402

MIGRATIONS_DIR = PROJECT_ROOT / "migrations"


def ensure_table() -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version     VARCHAR(16)  NOT NULL PRIMARY KEY,
                    description VARCHAR(255) NULL,
                    applied_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            )
        )


def applied_versions() -> set[str]:
    with engine.connect() as conn:
        return {row[0] for row in conn.execute(text("SELECT version FROM schema_migrations"))}


def load_migrations() -> list[tuple[str, object]]:
    items = []
    for path in sorted(MIGRATIONS_DIR.glob("[0-9]*.py")):
        module = importlib.import_module(f"migrations.{path.stem}")
        items.append((getattr(module, "VERSION"), module))
    return sorted(items, key=lambda pair: pair[0])


def main() -> None:
    ensure_table()
    done = applied_versions()
    pending = [(v, m) for v, m in load_migrations() if v not in done]

    if not pending:
        print(f"[ok] 没有待执行的迁移（已应用 {len(done)} 个）")
        return

    for version, module in pending:
        print(f"[run] {version} {getattr(module, 'DESCRIPTION', '')}")
        module.up(engine)
        with engine.begin() as conn:
            conn.execute(
                text("INSERT INTO schema_migrations (version, description) VALUES (:v, :d)"),
                {"v": version, "d": getattr(module, "DESCRIPTION", "")},
            )

    print(f"[ok] 已应用 {len(pending)} 个迁移")


if __name__ == "__main__":
    main()

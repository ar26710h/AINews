"""数据库连接：SQLAlchemy 引擎、会话工厂与 ORM 基类。"""

from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

if not settings.database_url:
    raise RuntimeError("DATABASE_URL 未配置，请检查项目根目录的 .env")

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # 取连接前先探活，避免 MySQL 空闲断连后报错
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """所有 ORM 模型的基类（步骤 2 建表时使用）。"""


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：每个请求一个会话，请求结束自动关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ping_db() -> bool:
    """执行 SELECT 1，判断数据库当前是否可用。"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False

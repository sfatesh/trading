"""Database engine and session management."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config.logging_config import get_logger
from config.settings import settings
from database.models import Base

logger = get_logger("database")


def _make_engine() -> Engine:
    """Create the SQLAlchemy engine, applying SQLite-specific args when needed."""
    url = settings.database_url
    connect_args = {}
    if url.startswith("sqlite"):
        # Required so the engine is usable across APScheduler threads.
        connect_args = {"check_same_thread": False}
    return create_engine(
        url,
        echo=settings.db_echo,
        future=True,
        pool_pre_ping=not url.startswith("sqlite"),
        connect_args=connect_args,
    )


engine: Engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def init_db() -> None:
    """Create all tables if they do not yet exist."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database schema initialised (%s).", engine.url.get_backend_name())


def get_session() -> Session:
    """Return a new ORM session (caller is responsible for closing)."""
    return SessionLocal()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transactional scope around a series of operations."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# FastAPI dependency.
def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

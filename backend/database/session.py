"""SQLAlchemy engine, session management, PostgreSQL/SQLite fallback, and transaction helpers."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import BASE_DIR, settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def _build_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()
    return eng


def create_configured_engine() -> tuple[Engine, str]:
    """Create database engine, falling back to SQLite if PostgreSQL is unavailable."""
    primary_url = settings.database_url
    if primary_url.startswith("sqlite"):
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        return _build_engine(primary_url), "sqlite"

    try:
        pg_engine = _build_engine(primary_url)
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Connected to PostgreSQL database.")
        return pg_engine, "postgresql"
    except Exception as exc:
        logger.warning(
            "PostgreSQL unavailable (%s). Falling back to local SQLite database.",
            exc,
        )
        fallback_path = (BASE_DIR / "data" / "propertyops.db").as_posix()
        fallback_url = f"sqlite:///{fallback_path}"
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        return _build_engine(fallback_url), "sqlite_fallback"


engine, active_db_backend = create_configured_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_transaction(db: Session | None = None) -> Generator[Session, None, None]:
    """Explicit transaction context manager with automatic commit/rollback."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def init_db() -> None:
    """Import all models and create missing tables (for local bootstrap/testing)."""
    import backend.models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def check_db_connection() -> dict:
    """Return database connectivity status and active backend."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "backend": active_db_backend,
            "connected": True,
        }
    except Exception as exc:
        return {
            "status": "unhealthy",
            "backend": active_db_backend,
            "connected": False,
            "error": str(exc),
        }

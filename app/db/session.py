"""Database engine construction and session lifecycles."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.base import Base


def get_engine() -> Engine:
    """Create the process-wide synchronous engine with UTC connections.

    :returns: Configured SQLAlchemy engine.
    :rtype: Engine
    """
    settings = get_settings()
    engine = create_engine(
        str(settings.database_url),
        pool_size=settings.database.pool_size,
        max_overflow=settings.database.max_overflow,
        pool_timeout=settings.database.pool_timeout,
        pool_recycle=settings.database.pool_recycle,
        pool_pre_ping=True,
        echo=settings.debug,
    )

    @event.listens_for(engine, "connect")
    def set_timezone(dbapi_connection, connection_record) -> None:
        """Force every new connection to use UTC.

        :param dbapi_connection: Raw DB-API connection.
        :param connection_record: SQLAlchemy pool record.
        """
        cursor = dbapi_connection.cursor()
        cursor.execute("SET TIME ZONE 'UTC'")
        cursor.close()

    return engine


engine = get_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    """Yield a session and commit or roll back around the request.

    :returns: Session generator for FastAPI dependencies.
    :rtype: Generator[Session, None, None]
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager committing on success and rolling back on error.

    :returns: Context-managed session.
    :rtype: Generator[Session, None, None]
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    """Create all tables from metadata; intended for development only."""
    Base.metadata.create_all(bind=engine)


def drop_db() -> None:
    """Drop all tables from metadata; intended for development only."""
    Base.metadata.drop_all(bind=engine)

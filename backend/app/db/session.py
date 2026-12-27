"""Engine and session management.

Synchronous SQLAlchemy on purpose. FastAPI runs sync endpoints in a
threadpool, and the async session API costs more debugging time than it
saves at this scale.

SQLite is supported for local development and tests, which removes Docker
from the setup entirely. Two things differ from Postgres and are handled
here: SQLite refuses by default to share a connection across threads,
which FastAPI's threadpool does, and SQLite ignores foreign keys unless
told otherwise, which would silently disable every ON DELETE CASCADE.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()
_is_sqlite = settings.DATABASE_URL.startswith("sqlite")

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=not _is_sqlite,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    echo=False,
)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency. Yields a session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

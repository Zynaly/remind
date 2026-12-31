from functools import lru_cache

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from .config import get_config
from .models import Base


def normalize_url(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


@lru_cache
def get_engine():
    url = normalize_url(get_config().database_url)
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})
        event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
        return engine
    # Serverless friendly: no client-side pool, and no prepared statements so that
    # Supabase's transaction pooler (port 6543) works.
    return create_engine(url, poolclass=NullPool, connect_args={"prepare_threshold": None})


@lru_cache
def _factory():
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def new_session() -> Session:
    return _factory()()


def get_db():
    """One transaction per request: commit on success, rollback on error."""
    with new_session() as session:
        yield session

def ensure_tables() -> None:
    """Create tables added by a newer version, so a deploy never runs against a missing table.
    A brand-new database is left to `python -m app.seed`."""
    engine = get_engine()
    existing = set(inspect(engine).get_table_names())
    missing = [t for name, t in Base.metadata.tables.items() if name not in existing]
    if "users" not in existing or not missing:
        return
    Base.metadata.create_all(engine, tables=missing)
    if engine.dialect.name == "postgresql":  # as in seed: keep Supabase's REST API out
        with engine.begin() as conn:
            for table in missing:
                conn.execute(text(f'ALTER TABLE "{table.name}" ENABLE ROW LEVEL SECURITY'))

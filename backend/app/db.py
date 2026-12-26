"""Koneksi database dan konteks Row Level Security.

Setiap sesi membawa identitasnya di `session.info`:
  - user_id  : sesi milik satu pengguna, RLS membatasi baris miliknya
  - service  : sesi internal (worker, admin, autentikasi)
Pada PostgreSQL identitas itu diteruskan ke `app.user_id` / `app.role` per transaksi.
"""
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import JSON, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from .config import get_settings

EMBED_DIM = 384


class Base(DeclarativeBase):
    pass


class Embedding(TypeDecorator):
    """pgvector di PostgreSQL, JSON di SQLite."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(EMBED_DIM))
        return dialect.type_descriptor(JSON())

    def process_result_value(self, value, dialect):
        return None if value is None else [float(x) for x in value]


def _url() -> str:
    url = get_settings().DATABASE_URL
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


_is_sqlite = _url().startswith("sqlite")
engine = create_engine(
    _url(),
    pool_pre_ping=True,
    connect_args={"check_same_thread": False, "timeout": 30} if _is_sqlite else {},
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if _is_sqlite:

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()


@event.listens_for(Session, "after_begin")
def _apply_rls(session, _transaction, connection):
    if connection.dialect.name != "postgresql":
        return
    connection.execute(
        text("select set_config('app.user_id', :u, true), set_config('app.role', :r, true)"),
        {
            "u": session.info.get("user_id") or "",
            "r": "service" if session.info.get("service") else "user",
        },
    )


@contextmanager
def service_session() -> Iterator[Session]:
    with SessionLocal(info={"service": True}) as s:
        yield s


@contextmanager
def user_session(user_id: str) -> Iterator[Session]:
    with SessionLocal(info={"user_id": user_id}) as s:
        yield s

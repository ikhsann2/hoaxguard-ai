from alembic import context

from app import models  # noqa: F401  mendaftarkan semua tabel
from app.db import Base, engine

if context.is_offline_mode():
    raise SystemExit("Mode offline tidak didukung.")
with engine.connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata, render_as_batch=conn.dialect.name == "sqlite")
    with context.begin_transaction():
        context.run_migrations()
    conn.commit()

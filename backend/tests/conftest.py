import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    ENV="development", SECRET_KEY="uji-" + "x" * 40, DATA_DIR=_tmp, REDIS_URL="", SMTP_HOST="",
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db"),
)
for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "SERPER_API_KEY", "MIDTRANS_SERVER_KEY"):
    os.environ.pop(k, None)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import billing, jobs, settings_store  # noqa: E402
from app.config import BACKEND_DIR  # noqa: E402
from app.db import Base, service_session  # noqa: E402
from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402

settings_store.dotenv_values = lambda *_: {}  # .env milik pengembang tidak ikut terbaca
HEAD = {"X-Requested-With": "hoaxguard"}


@pytest.fixture(scope="session", autouse=True)
def schema():
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    limiter.reset()
    with service_session() as db:
        for t in reversed(Base.metadata.sorted_tables):
            db.execute(t.delete())
        db.commit()
        billing.seed_plans(db)
    monkeypatch.setattr(jobs, "start", lambda: None)
    monkeypatch.setattr(jobs, "enqueue", lambda *_: None)


@pytest.fixture
def make_user():
    clients = []

    def make(email="budi@contoh.id", verify=True) -> TestClient:
        c = TestClient(app, headers=HEAD, client=(f"10.0.0.{len(clients) + 1}", 5000))
        c.__enter__()
        clients.append(c)
        r = c.post("/api/auth/register", json={"name": "Budi", "email": email, "password": "rahasia-123", "accept_terms": True})
        assert r.status_code == 200, r.text
        if verify:
            token = r.json()["dev_link"].split("token=")[1]
            assert c.post("/api/auth/verify-email", json={"token": token}).status_code == 200
        return c

    yield make
    for c in clients:
        c.__exit__(None, None, None)

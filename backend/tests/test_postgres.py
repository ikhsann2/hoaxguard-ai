"""Uji isolasi RLS. Jalan hanya bila TEST_DATABASE_URL menunjuk ke PostgreSQL (peran bukan superuser)."""
import os

import pytest
from sqlalchemy import select, text

from app.db import service_session, user_session
from app.models import AdminSetting, Analysis, SubmittedNews, User

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL", "").startswith("postgres"), reason="butuh PostgreSQL")
NEWS = {"text": "Pemerintah Kota Makassar mengumumkan sekolah libur pada 12 Januari 2026 karena banjir."}


def test_rls_hides_other_users_rows(make_user):
    a, b = make_user("a@contoh.id"), make_user("b@contoh.id")
    a.post("/api/analyze/text", json=NEWS)
    ida, idb = (c.get("/api/user/profile").json()["id"] for c in (a, b))
    a.put("/api/admin/settings", json={"key": "GEMINI_MODEL", "value": "x"})
    with user_session(idb) as db:
        assert db.scalars(select(Analysis)).all() == [] and db.scalars(select(SubmittedNews)).all() == []
        assert [u.id for u in db.scalars(select(User))] == [idb]
        assert db.scalars(select(AdminSetting)).all() == []
        assert db.execute(text("update analysis_history set summary = 'x'")).rowcount == 0
    with user_session(ida) as db:
        assert len(db.scalars(select(Analysis)).all()) == 1
    with service_session() as db:
        assert len(db.scalars(select(User)).all()) == 2

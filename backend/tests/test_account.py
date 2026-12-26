import hashlib
from datetime import timedelta

import respx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import billing, jobs, settings_store
from app.ai import pipeline
from app.db import service_session
from app.main import app
from app.models import AdminSetting, Analysis, Subscription, User, UserProfile, now

NEWS = {"text": "Pemerintah Kota Makassar mengumumkan sekolah libur pada 12 Januari 2026 karena banjir."}


def test_first_local_user_is_admin_and_others_are_not(make_user):
    a, b = make_user("a@contoh.id"), make_user("b@contoh.id")
    assert a.get("/api/admin/analytics").status_code == 200
    for path in ("analytics", "users", "settings", "payments", "quality", "audit", "plans", "complaints"):
        assert b.get(f"/api/admin/{path}").status_code == 403


def test_csrf_header_required(make_user):
    c = make_user()
    assert c.post("/api/analyze/text", json=NEWS, headers={"X-Requested-With": ""}).status_code == 403


def test_login_wrong_password_and_unknown_email_look_the_same(make_user):
    c = make_user()
    r1 = c.post("/api/auth/login", json={"email": "budi@contoh.id", "password": "salah-salah"})
    r2 = c.post("/api/auth/login", json={"email": "tidakada@contoh.id", "password": "salah-salah"})
    assert (r1.status_code, r1.json()) == (r2.status_code, r2.json()) == (401, {"detail": "Email atau password salah."})


def test_email_alias_cannot_register_twice(make_user):
    c = make_user("nama.saya@gmail.com")
    r = c.post("/api/auth/register", json={"name": "Lain", "email": "namasaya+2@gmail.com", "password": "rahasia-123", "accept_terms": True})
    assert r.status_code == 409


def test_reset_password_revokes_sessions_and_token_is_single_use(make_user):
    c = make_user()
    link = c.post("/api/auth/forgot-password", json={"email": "budi@contoh.id"}).json()["dev_link"]
    body = {"token": link.split("token=")[1], "password": "password-baru-1"}
    assert c.post("/api/auth/reset-password", json=body).status_code == 200
    assert c.get("/api/user/profile").status_code == 401
    assert c.post("/api/auth/reset-password", json=body).status_code == 400
    assert c.post("/api/auth/login", json={"email": "budi@contoh.id", "password": "password-baru-1"}).status_code == 200


def test_unverified_user_cannot_analyze(make_user):
    assert make_user(verify=False).post("/api/analyze/text", json=NEWS).status_code == 403


def test_free_quota_is_enforced_by_backend(make_user):
    c = make_user()
    for _ in range(5):
        assert c.post("/api/analyze/text", json=NEWS).status_code == 202
    assert c.post("/api/analyze/text", json=NEWS).status_code == 402
    u = c.get("/api/user/usage").json()
    assert (u["used"], u["remaining"]) == (5, 0)
    assert c.get("/api/analysis/history").json()["total"] == 5  # permintaan yang ditolak tidak meninggalkan riwayat


def test_failed_analysis_refunds_quota_once(make_user, monkeypatch):
    c = make_user()
    aid = c.post("/api/analyze/text", json=NEWS).json()["id"]
    monkeypatch.setattr(pipeline, "run", lambda _: 1 / 0)
    jobs.execute(aid)
    jobs.execute(aid)
    assert c.get("/api/user/usage").json()["used"] == 0
    r = c.get(f"/api/analysis/{aid}").json()
    assert r["state"] == "failed" and "gangguan" in r["error"]


def test_users_cannot_see_each_others_reports(make_user):
    a, b = make_user("a@contoh.id"), make_user("b@contoh.id")
    aid = a.post("/api/analyze/text", json=NEWS).json()["id"]
    assert a.get(f"/api/analysis/{aid}").status_code == 200
    for method, path in (("GET", ""), ("DELETE", ""), ("GET", "/pdf"), ("GET", "/image"), ("POST", "/share")):
        assert b.request(method, f"/api/analysis/{aid}{path}").status_code == 404


def test_trial_once_then_expires(make_user):
    c = make_user()
    assert c.post("/api/subscription/trial").status_code == 200
    assert c.get("/api/user/usage").json()["plan"] == "trial"
    assert c.post("/api/subscription/trial").status_code == 409
    with service_session() as db:
        db.scalar(select(Subscription)).ends_at = now() - timedelta(minutes=1)
        db.commit()
        billing.roll_subscriptions(db)
    assert c.get("/api/user/usage").json()["plan"] == "free"
    assert c.post("/api/subscription/trial").status_code == 409


def _pay(c, monkeypatch, amount="299000.00", key="kunci-server", tamper=False):
    settings_store.put("MIDTRANS_SERVER_KEY", key)
    with respx.mock:
        respx.post("https://app.sandbox.midtrans.com/snap/v1/transactions").respond(201, json={"redirect_url": "https://app.sandbox.midtrans.com/x"})
        order = c.post("/api/subscription/checkout", json={"plan_id": "premium"}).json()["order_id"]
    sig = hashlib.sha512(f"{order}200{amount}{key}".encode()).hexdigest()
    return {"order_id": order, "status_code": "200", "gross_amount": amount, "transaction_status": "settlement", "signature_key": "0" * 128 if tamper else sig}


def test_payment_webhook_activates_once(make_user, monkeypatch):
    c = make_user()
    hook = _pay(c, monkeypatch)
    pub = TestClient(app)
    assert c.get("/api/user/usage").json()["plan"] == "free"  # belum aktif sebelum webhook
    assert pub.post("/api/payment/webhook", json=hook).json()["result"] == "activated"
    assert pub.post("/api/payment/webhook", json=hook).json()["result"] == "duplicate"
    assert pub.post("/api/payment/webhook", json={**hook, "x": 1}).json()["result"] == "no_change"
    assert c.get("/api/user/usage").json()["plan"] == "premium"
    inv = c.get("/api/subscription/payments").json()[0]
    assert c.get(f"/api/subscription/payments/{inv['id']}/invoice").content[:4] == b"%PDF"


def test_payment_webhook_rejects_bad_signature_and_amount(make_user, monkeypatch):
    c = make_user()
    pub = TestClient(app)
    assert pub.post("/api/payment/webhook", json=_pay(c, monkeypatch, tamper=True)).status_code == 403
    assert pub.post("/api/payment/webhook", json=_pay(c, monkeypatch, amount="1.00")).json()["result"] == "amount_mismatch"
    assert c.get("/api/user/usage").json()["plan"] == "free"


def test_renewal_extends_from_period_end(make_user):
    make_user()
    with service_session() as db:
        uid = db.scalar(select(User.id))
        plan = db.get(billing.SubscriptionPlan, "premium")
        first = billing.activate_paid(db, uid, plan)
        db.flush()
        second = billing.activate_paid(db, uid, plan)
        db.flush()
        assert second.starts_at == first.ends_at and second.status == "scheduled"


def test_api_keys_are_encrypted_and_never_returned(make_user):
    c = make_user()
    assert c.put("/api/admin/settings", json={"key": "GEMINI_API_KEY", "value": "rahasia-sekali"}).status_code == 200
    assert "rahasia-sekali" not in c.get("/api/admin/settings").text
    with service_session() as db:
        assert "rahasia-sekali" not in db.get(AdminSetting, "GEMINI_API_KEY").value
    assert settings_store.get("GEMINI_API_KEY") == "rahasia-sekali"


def test_admin_changes_quota_without_code(make_user):
    c = make_user()
    plan = next(p for p in c.get("/api/admin/plans").json() if p["id"] == "free")
    plan["quota"] = 1
    assert c.put("/api/admin/plans/free", json=plan).status_code == 200
    assert c.post("/api/analyze/text", json=NEWS).status_code == 202
    assert c.post("/api/analyze/text", json=NEWS).status_code == 402


def test_delete_account_removes_everything(make_user):
    make_user("admin@contoh.id")
    c = make_user("hapus@contoh.id")
    aid = c.post("/api/analyze/text", json=NEWS).json()["id"]
    assert c.request("DELETE", "/api/user", json={"confirm": "salah"}).status_code == 400
    assert c.request("DELETE", "/api/user", json={"confirm": "hapus@contoh.id"}).status_code == 409  # masih antre
    with service_session() as db:
        db.get(Analysis, aid).state = "failed"
        db.commit()
    assert c.request("DELETE", "/api/user", json={"confirm": "hapus@contoh.id"}).status_code == 200
    with service_session() as db:
        assert db.scalar(select(Analysis)) is None
        assert len(db.scalars(select(UserProfile)).all()) == 1

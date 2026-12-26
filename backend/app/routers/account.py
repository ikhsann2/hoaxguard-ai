"""Profil, pemakaian, langganan, pembayaran."""
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import billing, payments
from ..config import get_settings
from ..models import Analysis, Payment, Subscription, SubmittedNews, SubscriptionPlan, User, now
from ..pdf import invoice_pdf
from ..security import COOKIE, audit, client_ip, current_user, hash_password, rate_limit, service_db, set_session, user_db, verified_user, verify_password

router = APIRouter(prefix="/api", tags=["account"])


def iso(d):
    return d.isoformat(timespec="seconds") + "Z" if d else None


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    organization: str = Field("", max_length=160)


class PasswordIn(BaseModel):
    current: str = Field("", max_length=128)
    new: str = Field(min_length=8, max_length=128)


class CheckoutIn(BaseModel):
    plan_id: str = Field(max_length=32)


class DeleteIn(BaseModel):
    confirm: str


@router.get("/user/profile")
def profile(user: User = Depends(current_user)):
    return {
        "id": user.id, "email": user.email, "full_name": user.profile.full_name, "organization": user.profile.organization, "role": user.role,
        "email_verified": bool(user.email_verified_at), "has_password": bool(user.password_hash), "created_at": iso(user.created_at),
    }


@router.put("/user/profile")
def update_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(user_db)):
    p = db.get(User, user.id).profile
    p.full_name, p.organization = body.full_name.strip(), body.organization.strip()
    db.commit()
    return {"ok": True}


@router.put("/user/password", dependencies=[Depends(rate_limit("password", 5, 900))])
def change_password(body: PasswordIn, response: Response, user: User = Depends(current_user), db: Session = Depends(service_db)):
    if user.password_hash and not verify_password(user.password_hash, body.current):
        raise HTTPException(400, "Password saat ini salah.")
    u = db.get(User, user.id)
    u.password_hash = hash_password(body.new)
    u.token_version += 1
    audit(db, "password_changed", user.id)
    db.commit()
    set_session(response, u)
    return {"ok": True}


@router.delete("/user")
def delete_account(body: DeleteIn, response: Response, user: User = Depends(current_user), db: Session = Depends(service_db)):
    """Hapus akun beserta seluruh berita, laporan, dan gambar miliknya."""
    if body.confirm != user.email:
        raise HTTPException(400, "Ketik alamat email kamu untuk mengonfirmasi.")
    if user.role == "admin" and db.scalar(select(func.count(User.id)).where(User.role == "admin")) == 1:
        raise HTTPException(409, "Kamu admin terakhir. Angkat admin lain dulu.")
    if db.scalar(select(Analysis.id).where(Analysis.user_id == user.id, Analysis.state.in_(["queued", "running"])).limit(1)):
        raise HTTPException(409, "Tunggu analisis yang sedang berjalan selesai.")
    files = db.scalars(select(SubmittedNews.image_path).where(SubmittedNews.user_id == user.id, SubmittedNews.image_path != "")).all()
    db.delete(db.get(User, user.id))
    audit(db, "account_deleted", target=user.id)
    db.commit()
    for f in files:
        (get_settings().DATA_DIR / "uploads" / f).unlink(missing_ok=True)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/user/usage")
def usage(user: User = Depends(current_user), db: Session = Depends(user_db)):
    u = billing.usage(db, user.id)
    u["ends_at"] = iso(u["ends_at"])
    counts = dict(
        db.execute(
            select(Analysis.verification_status, func.count()).where(Analysis.user_id == user.id, Analysis.state == "done").group_by(Analysis.verification_status)
        ).all()
    )
    return {**u, "totals": {"all": sum(counts.values()), **{k: counts.get(k, 0) for k in ("TRUE", "FALSE", "MISLEADING", "UNVERIFIED", "MIXED")}}}


# ---------- langganan ----------
@router.get("/subscription/plans")
def plans(db: Session = Depends(service_db)):
    rows = db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active).order_by(SubscriptionPlan.sort)).all()
    return {
        "payment_ready": bool(payments.provider_ready()),
        "plans": [
            {"id": p.id, "name": p.name, "description": p.description, "price_idr": p.price_idr, "quota": p.quota, "quota_period": p.quota_period,
             "duration_days": p.duration_days, "features": p.features}
            for p in rows
        ],
    }


@router.post("/subscription/trial", dependencies=[Depends(rate_limit("trial", 5, 3600))])
def trial(request: Request, user: User = Depends(verified_user), db: Session = Depends(service_db)):
    try:
        sub = billing.start_trial(db, user)
    except ValueError as e:
        raise HTTPException(409, str(e))
    audit(db, "trial_started", user.id, ip=client_ip(request))
    db.commit()
    return {"ok": True, "ends_at": iso(sub.ends_at)}


@router.post("/subscription/checkout", dependencies=[Depends(rate_limit("checkout", 10, 3600))])
def checkout(body: CheckoutIn, user: User = Depends(verified_user), db: Session = Depends(service_db)):
    plan = db.get(SubscriptionPlan, body.plan_id)
    if not plan or not plan.is_active or plan.price_idr <= 0:
        raise HTTPException(404, "Paket tidak ditemukan.")
    provider = payments.provider_ready()
    if not provider:
        raise HTTPException(503, "Pembayaran belum diaktifkan. Admin perlu mengisi key Midtrans atau Xendit.")
    code = secrets.token_hex(5).upper()
    pay = Payment(
        user_id=user.id, plan_id=plan.id, provider=provider, amount=plan.price_idr, order_id=f"HG-{now():%Y%m%d}-{code}", invoice_no=f"INV/{now():%Y%m}/{code}"
    )
    db.add(pay)
    db.commit()
    try:
        pay.checkout_url = payments.create_checkout(pay, plan, db.get(User, user.id))
    except payments.PaymentUnavailable as e:
        pay.status = "failed"
        db.commit()
        raise HTTPException(502, str(e))
    db.commit()
    return {"order_id": pay.order_id, "checkout_url": pay.checkout_url}


@router.post("/subscription/cancel")
def cancel(user: User = Depends(current_user), db: Session = Depends(service_db)):
    sub = billing.active_subscription(db, user.id)
    if not sub or sub.status != "active":
        raise HTTPException(409, "Tidak ada langganan aktif.")
    sub = db.get(Subscription, sub.id)
    sub.cancel_at_period_end = True
    audit(db, "subscription_cancelled", user.id, target=sub.id)
    db.commit()
    return {"ok": True, "ends_at": iso(sub.ends_at)}


@router.get("/subscription/payments")
def my_payments(user: User = Depends(current_user), db: Session = Depends(user_db)):
    rows = db.scalars(select(Payment).where(Payment.user_id == user.id).order_by(Payment.created_at.desc()).limit(50)).all()
    return [
        {"id": p.id, "order_id": p.order_id, "invoice_no": p.invoice_no, "plan_id": p.plan_id, "amount": p.amount, "status": p.status,
         "created_at": iso(p.created_at), "checkout_url": p.checkout_url if p.status == "pending" else ""}
        for p in rows
    ]


@router.get("/subscription/payments/{payment_id}/invoice")
def invoice(payment_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    p = db.scalar(select(Payment).where(Payment.id == payment_id, Payment.user_id == user.id))
    if not p:
        raise HTTPException(404, "Invoice tidak ditemukan.")
    data = invoice_pdf(p, db.get(SubscriptionPlan, p.plan_id), user)
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{p.invoice_no.replace("/", "-")}.pdf"'})


@router.post("/payment/webhook")
async def webhook(request: Request, x_callback_token: str = Header(""), db: Session = Depends(service_db)):
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(400, "Isi webhook tidak valid.")
    if not isinstance(body, dict):
        raise HTTPException(400, "Isi webhook tidak valid.")
    if x_callback_token and payments.verify_xendit(x_callback_token):
        provider = "xendit"
    elif payments.verify_midtrans(body):
        provider = "midtrans"
    else:
        raise HTTPException(403, "Tanda tangan webhook tidak sah.")
    try:
        return {"result": payments.handle_webhook(db, provider, body)}
    except (TypeError, ValueError):
        raise HTTPException(400, "Isi webhook tidak valid.")

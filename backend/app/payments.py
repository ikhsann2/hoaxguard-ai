"""Integrasi Midtrans Snap dan Xendit Invoice.

Status pembayaran hanya berubah lewat webhook yang tanda tangannya sah dan
jumlahnya cocok dengan tagihan di database.
"""
import hashlib
import hmac
import json

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import billing
from . import settings_store as store
from .ai.http import tracked
from .config import get_settings
from .models import Payment, PaymentWebhook, SubscriptionPlan, User, now


class PaymentUnavailable(Exception):
    pass


def provider_ready() -> str | None:
    p = store.get("PAYMENT_PROVIDER")
    if p == "midtrans" and store.get("MIDTRANS_SERVER_KEY"):
        return p
    if p == "xendit" and store.get("XENDIT_SECRET_KEY") and store.get("XENDIT_CALLBACK_TOKEN"):
        return p
    return None


def create_checkout(p: Payment, plan: SubscriptionPlan, user: User) -> str:
    back = f"{get_settings().FRONTEND_URL}/app/langganan?order={p.order_id}"
    try:
        if p.provider == "midtrans":
            host = "app" if store.get("MIDTRANS_IS_PRODUCTION").lower() == "true" else "app.sandbox"
            with tracked("midtrans"):
                r = httpx.post(
                    f"https://{host}.midtrans.com/snap/v1/transactions", auth=(store.get("MIDTRANS_SERVER_KEY"), ""), timeout=20,
                    json={
                        "transaction_details": {"order_id": p.order_id, "gross_amount": p.amount},
                        "item_details": [{"id": plan.id, "price": p.amount, "quantity": 1, "name": f"HoaxGuard {plan.name}"[:50]}],
                        "customer_details": {"first_name": user.profile.full_name, "email": user.email},
                        "callbacks": {"finish": back},
                    },
                )
                r.raise_for_status()
            return r.json()["redirect_url"]
        with tracked("xendit"):
            r = httpx.post(
                "https://api.xendit.co/v2/invoices", auth=(store.get("XENDIT_SECRET_KEY"), ""), timeout=20,
                json={
                    "external_id": p.order_id, "amount": p.amount, "currency": "IDR", "payer_email": user.email,
                    "description": f"HoaxGuard {plan.name}", "success_redirect_url": back, "failure_redirect_url": back,
                },
            )
            r.raise_for_status()
        return r.json()["invoice_url"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        raise PaymentUnavailable("Payment gateway menolak atau tidak merespons.") from e


def verify_midtrans(d: dict) -> bool:
    key = store.get("MIDTRANS_SERVER_KEY")
    if not key:
        return False
    raw = f"{d.get('order_id', '')}{d.get('status_code', '')}{d.get('gross_amount', '')}{key}"
    return hmac.compare_digest(hashlib.sha512(raw.encode()).hexdigest(), str(d.get("signature_key", "")))


def verify_xendit(token: str) -> bool:
    expected = store.get("XENDIT_CALLBACK_TOKEN")
    return bool(expected) and hmac.compare_digest(expected.encode(), token.encode())


def _read(provider: str, d: dict) -> tuple[str, str, float]:
    """(order_id, status internal, jumlah)"""
    if provider == "midtrans":
        s, fraud = d.get("transaction_status"), d.get("fraud_status", "accept")
        status = (
            "paid" if s == "settlement" or (s == "capture" and fraud == "accept")
            else "expired" if s == "expire" else "refunded" if s in ("refund", "chargeback")
            else "failed" if s in ("deny", "cancel", "failure") else "pending"
        )
        return str(d.get("order_id", "")), status, float(d.get("gross_amount") or 0)
    status = {"PAID": "paid", "SETTLED": "paid", "EXPIRED": "expired"}.get(d.get("status", ""), "pending")
    return str(d.get("external_id", "")), status, float(d.get("amount") or 0)


def handle_webhook(db: Session, provider: str, body: dict) -> str:
    """Proses webhook yang sudah lolos verifikasi. Aman terhadap pengiriman berulang."""
    order_id, status, amount = _read(provider, body)
    digest = hashlib.sha256((provider + json.dumps(body, sort_keys=True)).encode()).hexdigest()
    keep = {k: body.get(k) for k in ("transaction_status", "status", "status_code", "gross_amount", "amount", "payment_type", "payment_method", "transaction_time", "paid_at", "fraud_status")}
    hook = PaymentWebhook(provider=provider, event_hash=digest, order_id=order_id[:64], payload=keep)
    try:
        with db.begin_nested():
            db.add(hook)
    except IntegrityError:
        return "duplicate"
    pay = db.scalar(select(Payment).where(Payment.order_id == order_id, Payment.provider == provider).with_for_update())
    if not pay:
        hook.result = "unknown_order"
    elif round(amount) != pay.amount and status == "paid":
        hook.result = "amount_mismatch"
    elif status == "paid" and pay.status not in ("paid", "refunded"):
        pay.status, pay.paid_at = "paid", now()
        billing.activate_paid(db, pay.user_id, db.get(SubscriptionPlan, pay.plan_id))
        hook.result = "activated"
    elif status in ("failed", "expired") and pay.status == "pending":
        pay.status = hook.result = status
    elif status == "refunded" and pay.status == "paid":
        pay.status = hook.result = "refunded"  # pencabutan akses diputuskan admin
    else:
        hook.result = "no_change"
    db.commit()
    return hook.result

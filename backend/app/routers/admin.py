"""Dashboard admin. Semua endpoint memerlukan peran admin dan tercatat di audit log."""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from .. import settings_store
from ..ai import deep
from ..ai.research import PROVIDERS
from ..evaluation import metrics
from ..models import (
    Analysis, ApiUsage, AuditLog, Complaint, ModelEvaluation, Payment, Subscription, SubscriptionPlan, User, UserProfile, now,
)
from ..security import admin_user, audit, service_db
from ..serialize import list_item, report

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])


def iso(d):
    return d.isoformat(timespec="seconds") + "Z" if d else None


@router.get("/analytics")
def analytics(db: Session = Depends(service_db)):
    t = now()
    count = lambda q: db.scalar(q) or 0  # noqa: E731
    live = lambda st: count(  # noqa: E731
        select(func.count(func.distinct(Subscription.user_id))).where(Subscription.status == st, Subscription.ends_at > t)
    )
    users, premium, trial = count(select(func.count(User.id))), live("active"), live("trialing")
    since = t - timedelta(days=29)
    daily: dict[str, int] = {(since + timedelta(days=i)).strftime("%Y-%m-%d"): 0 for i in range(30)}
    for (d,) in db.execute(select(Analysis.created_at).where(Analysis.created_at >= since.replace(hour=0, minute=0, second=0))):
        daily[d.strftime("%Y-%m-%d")] = daily.get(d.strftime("%Y-%m-%d"), 0) + 1
    api = db.execute(
        select(ApiUsage.provider, func.count(), func.sum(cast(ApiUsage.ok, Integer)), func.avg(ApiUsage.ms))
        .where(ApiUsage.created_at >= t - timedelta(days=7)).group_by(ApiUsage.provider).order_by(func.count().desc())
    ).all()
    errors = db.scalars(select(ApiUsage).where(ApiUsage.ok.is_(False)).order_by(ApiUsage.created_at.desc()).limit(10)).all()
    failed = db.scalars(select(Analysis).where(Analysis.state == "failed").order_by(Analysis.created_at.desc()).limit(10)).all()
    return {
        "users": {"total": users, "premium": premium, "trial": trial, "free": max(users - premium - trial, 0)},
        "analyses": {
            "total": count(select(func.count(Analysis.id))), "failed": count(select(func.count(Analysis.id)).where(Analysis.state == "failed")),
            "by_status": dict(db.execute(select(Analysis.verification_status, func.count()).where(Analysis.state == "done").group_by(Analysis.verification_status)).all()),
            "daily": [{"date": k, "count": v} for k, v in daily.items()],
        },
        "revenue": {
            "total": count(select(func.sum(Payment.amount)).where(Payment.status == "paid")),
            "last_30_days": count(select(func.sum(Payment.amount)).where(Payment.status == "paid", Payment.paid_at >= t - timedelta(days=30))),
        },
        "api": [{"provider": p, "calls": n, "ok": int(k or 0), "avg_ms": round(ms or 0)} for p, n, k, ms in api],
        "errors": [{"provider": e.provider, "error": e.error, "at": iso(e.created_at)} for e in errors]
        + [{"provider": "analisis", "error": a.error, "at": iso(a.created_at)} for a in failed],
        "open_complaints": count(select(func.count(Complaint.id)).where(Complaint.status == "open")),
        "providers": [{"name": p.name, "label": p.label, "group": p.group, "active": p.ready()} for p in PROVIDERS],
    }


# ---------- pengguna ----------
class UserPatch(BaseModel):
    is_active: bool | None = None
    role: Literal["user", "admin"] | None = None


@router.get("/users")
def users(q: str = Query("", max_length=100), page: int = Query(1, ge=1), db: Session = Depends(service_db)):
    base = select(User).join(UserProfile)
    if q:
        base = base.where(User.email.contains(q.lower(), autoescape=True) | UserProfile.full_name.icontains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(base.order_by(User.created_at.desc()).offset((page - 1) * 20).limit(20)).all()
    from ..billing import usage

    items = []
    for u in rows:
        s = usage(db, u.id)
        items.append({
            "id": u.id, "email": u.email, "name": u.profile.full_name, "role": u.role, "is_active": u.is_active, "verified": bool(u.email_verified_at),
            "plan": s["plan_name"], "used": s["used"], "quota": s["quota"], "created_at": iso(u.created_at),
        })
    return {"items": items, "total": total, "pages": max((total + 19) // 20, 1)}


@router.patch("/users/{user_id}")
def patch_user(user_id: str, body: UserPatch, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    if user_id == admin.id:
        raise HTTPException(409, "Kamu tidak bisa mengubah peran atau status akunmu sendiri.")
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Pengguna tidak ditemukan.")
    change = body.model_dump(exclude_none=True)
    for k, v in change.items():
        setattr(u, k, v)
    u.token_version += 1
    audit(db, "admin_user_update", admin.id, target=user_id, detail=change)
    db.commit()
    return {"ok": True}


# ---------- paket ----------
class PlanLimits(BaseModel):
    max_claims: int = Field(ge=1, le=20)
    max_sources: int = Field(ge=3, le=50)
    max_image_mb: int = Field(ge=1, le=15)
    history: int = Field(ge=0, le=10000)
    pdf: bool
    priority: int = Field(ge=1, le=9)


class PlanIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field("", max_length=400)
    price_idr: int = Field(ge=0, le=100_000_000)
    quota: int = Field(ge=0, le=1_000_000)
    duration_days: int | None = Field(None, ge=1, le=366)
    features: list[str] = Field(max_length=12)
    is_active: bool
    limits: PlanLimits


@router.get("/plans")
def list_plans(db: Session = Depends(service_db)):
    return [
        {k: getattr(p, k) for k in ("id", "name", "description", "price_idr", "quota", "quota_period", "duration_days", "features", "is_active", "limits")}
        for p in db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.sort))
    ]


@router.put("/plans/{plan_id}")
def save_plan(plan_id: str, body: PlanIn, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    p = db.get(SubscriptionPlan, plan_id)
    if not p:
        raise HTTPException(404, "Paket tidak ditemukan.")
    if plan_id == "free" and (not body.is_active or body.price_idr):
        raise HTTPException(409, "Paket gratis harus tetap aktif dan berharga Rp0.")
    if plan_id != "free" and not body.duration_days:
        raise HTTPException(422, "Isi masa berlaku paket dalam hari.")
    data = body.model_dump()
    if plan_id == "free":
        data["duration_days"] = None
    data["features"] = [f.strip() for f in data["features"] if f.strip()]
    for k, v in data.items():
        setattr(p, k, v)
    audit(db, "admin_plan_update", admin.id, target=plan_id, detail={"price_idr": body.price_idr, "quota": body.quota})
    db.commit()
    return {"ok": True}


# ---------- pengaturan dan API key ----------
class SettingIn(BaseModel):
    key: str
    value: str = Field(max_length=500)


@router.get("/settings")
def get_settings_list():
    return settings_store.describe()


@router.get("/deep-learning")
def deep_learning():
    return deep.status()


@router.put("/settings")
def put_setting(body: SettingIn, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    if body.key not in settings_store.KEYS:
        raise HTTPException(404, "Pengaturan tidak dikenal.")
    allowed = {"LLM_PROVIDER": {"auto", "gemini", "claude", ""}, "PAYMENT_PROVIDER": {"midtrans", "xendit", ""},
               "MIDTRANS_IS_PRODUCTION": {"true", "false", ""}, "TURNBACKHOAX_ENABLED": {"true", "false", ""}}
    if body.key in allowed and body.value.strip() not in allowed[body.key]:
        raise HTTPException(422, "Nilai tidak dikenal.")
    settings_store.put(body.key, body.value)
    audit(db, "admin_setting_update", admin.id, target=body.key)  # nilainya tidak dicatat
    db.commit()
    return {"ok": True}


# ---------- transaksi ----------
@router.get("/payments")
def list_payments(page: int = Query(1, ge=1), db: Session = Depends(service_db)):
    total = db.scalar(select(func.count(Payment.id))) or 0
    rows = db.execute(select(Payment, User.email).join(User, User.id == Payment.user_id).order_by(Payment.created_at.desc()).offset((page - 1) * 20).limit(20)).all()
    return {
        "items": [{"id": p.id, "email": e, "invoice_no": p.invoice_no, "plan_id": p.plan_id, "provider": p.provider, "amount": p.amount, "status": p.status, "created_at": iso(p.created_at)} for p, e in rows],
        "total": total, "pages": max((total + 19) // 20, 1),
    }


# ---------- kualitas ----------
class ReviewIn(BaseModel):
    human_label: Literal["TRUE", "FALSE", "MISLEADING", "UNVERIFIED", "MIXED"]
    notes: str = Field("", max_length=1000)


@router.get("/quality")
def quality(db: Session = Depends(service_db)):
    rows = db.scalars(select(ModelEvaluation)).all()
    data = [(r.kind, r.predicted, r.human_label, r.raw_score) for r in rows]
    queue = db.scalars(
        select(Analysis).where(Analysis.state == "done", Analysis.id.not_in(select(ModelEvaluation.analysis_id))).order_by(Analysis.created_at.desc()).limit(20)
    ).all()
    return {
        "overall": metrics([(p, h, s) for _, p, h, s in data]),
        "by_kind": {k: metrics([(p, h, s) for kk, p, h, s in data if kk == k]) for k in ("text", "image", "url")},
        "queue": [list_item(a) for a in queue],
    }


@router.get("/analysis/{analysis_id}")
def admin_report(analysis_id: str, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    a = db.get(Analysis, analysis_id)
    if not a:
        raise HTTPException(404, "Laporan tidak ditemukan.")
    audit(db, "admin_view_report", admin.id, target=analysis_id)
    out = report(a)
    db.commit()
    return out


@router.put("/quality/{analysis_id}")
def review(analysis_id: str, body: ReviewIn, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    a = db.get(Analysis, analysis_id)
    if not a or a.state != "done":
        raise HTTPException(404, "Laporan tidak ditemukan.")
    row = db.scalar(select(ModelEvaluation).where(ModelEvaluation.analysis_id == analysis_id))
    if not row:
        row = ModelEvaluation(analysis_id=analysis_id, kind=a.news.kind, predicted=a.verification_status, raw_score=a.raw_score or 0)
        db.add(row)
    row.human_label, row.notes, row.reviewer_id = body.human_label, body.notes, admin.id
    audit(db, "admin_review", admin.id, target=analysis_id, detail={"label": body.human_label})
    db.commit()
    return {"ok": True}


# ---------- pengaduan dan audit ----------
class ComplaintPatch(BaseModel):
    status: Literal["open", "resolved"]
    response: str = Field("", max_length=2000)


@router.get("/complaints")
def complaints(db: Session = Depends(service_db)):
    rows = db.execute(select(Complaint, User.email).join(User, User.id == Complaint.user_id).order_by(Complaint.status, Complaint.created_at.desc()).limit(100)).all()
    return [{"id": c.id, "analysis_id": c.analysis_id, "email": e, "message": c.message, "status": c.status, "response": c.response, "created_at": iso(c.created_at)} for c, e in rows]


@router.patch("/complaints/{complaint_id}")
def patch_complaint(complaint_id: str, body: ComplaintPatch, admin: User = Depends(admin_user), db: Session = Depends(service_db)):
    c = db.get(Complaint, complaint_id)
    if not c:
        raise HTTPException(404, "Pengaduan tidak ditemukan.")
    c.status, c.response = body.status, body.response
    audit(db, "admin_complaint_update", admin.id, target=complaint_id, detail={"status": body.status})
    db.commit()
    return {"ok": True}


@router.get("/audit")
def audit_log(db: Session = Depends(service_db)):
    rows = db.execute(select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.actor_id).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return [{"action": a.action, "actor": e or "", "target": a.target, "ip": a.ip, "at": iso(a.created_at)} for a, e in rows]

"""Paket, langganan, dan kuota. Kuota selalu dihitung di sini, tidak di frontend."""
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Subscription, SubscriptionPlan, UsageLimit, UsageLog, User, now, new_id

DEFAULT_PLANS = [
    dict(
        id="free", name="Gratis", description="Untuk mencoba verifikasi berita.", price_idr=0, quota=5,
        quota_period="lifetime", duration_days=None, sort=1,
        limits={"max_claims": 2, "max_sources": 8, "max_image_mb": 5, "history": 5, "pdf": False, "priority": 5},
        features=["5 kali analisis per akun", "Teks, gambar, dan URL", "Riset ke sumber daring", "Ringkasan dan daftar referensi", "5 riwayat terakhir"],
    ),
    dict(
        id="trial", name="Uji coba Premium", description="Semua fitur Premium selama 7 hari, tanpa kartu.", price_idr=0, quota=20,
        quota_period="period", duration_days=7, sort=2,
        limits={"max_claims": 5, "max_sources": 16, "max_image_mb": 15, "history": 0, "pdf": True, "priority": 3},
        features=["20 kali analisis selama 7 hari", "Fitur setara Premium", "Tidak ada penagihan otomatis"],
    ),
    dict(
        id="premium", name="Premium", description="Untuk redaksi, komunitas, dan pekerja informasi.", price_idr=299000, quota=300,
        quota_period="period", duration_days=30, sort=3,
        limits={"max_claims": 8, "max_sources": 24, "max_image_mb": 15, "history": 0, "pdf": True, "priority": 1},
        features=["300 kali analisis per 30 hari", "Hingga 8 klaim per berita", "Riset lebih banyak sumber", "Ekspor laporan PDF", "Riwayat lengkap", "Prioritas antrean"],
    ),
]


def seed_plans(db: Session) -> None:
    for data in DEFAULT_PLANS:
        if not db.get(SubscriptionPlan, data["id"]):
            db.add(SubscriptionPlan(**data))
    db.commit()


def active_subscription(db: Session, user_id: str) -> Subscription | None:
    rows = db.scalars(
        select(Subscription).where(Subscription.user_id == user_id, Subscription.status.in_(["active", "trialing"]))
    ).all()
    live = [s for s in rows if s.ends_at is None or s.ends_at > now()]
    # paket berbayar didahulukan atas trial
    return max(live, key=lambda s: (s.status == "active", s.starts_at), default=None)


def entitlement(db: Session, user_id: str) -> tuple[SubscriptionPlan, Subscription | None, str]:
    sub = active_subscription(db, user_id)
    if sub:
        return sub.plan, sub, f"sub:{sub.id}:{sub.starts_at:%Y%m%d%H%M%S}"
    return db.get(SubscriptionPlan, "free"), None, "free:lifetime"


def usage(db: Session, user_id: str) -> dict:
    plan, sub, key = entitlement(db, user_id)
    used = db.scalar(select(UsageLimit.used).where(UsageLimit.user_id == user_id, UsageLimit.period_key == key)) or 0
    had_trial = db.scalar(select(Subscription.id).where(Subscription.user_id == user_id, Subscription.plan_id == "trial").limit(1))
    return {
        "plan": plan.id,
        "plan_name": plan.name,
        "status": sub.status if sub else "free",
        "quota": plan.quota,
        "used": used,
        "remaining": max(plan.quota - used, 0),
        "ends_at": sub.ends_at if sub else None,
        "cancel_at_period_end": bool(sub and sub.cancel_at_period_end),
        "trial_available": not had_trial and not (sub and sub.status == "active"),
        "limits": plan.limits,
    }


def reserve(db: Session, user_id: str, analysis_id: str) -> bool:
    """Ambil satu kuota secara atomik. False bila kuota habis."""
    plan, _, key = entitlement(db, user_id)
    exists = db.scalar(select(UsageLimit.id).where(UsageLimit.user_id == user_id, UsageLimit.period_key == key))
    if not exists:
        try:
            with db.begin_nested():
                db.add(UsageLimit(id=new_id(), user_id=user_id, period_key=key, used=0))
        except IntegrityError:
            pass  # permintaan lain membuatnya lebih dulu
    done = db.execute(
        update(UsageLimit)
        .where(UsageLimit.user_id == user_id, UsageLimit.period_key == key, UsageLimit.used < plan.quota)
        .values(used=UsageLimit.used + 1)
    )
    if done.rowcount != 1:
        return False
    db.add(UsageLog(user_id=user_id, analysis_id=analysis_id, period_key=key))
    return True


def settle(db: Session, analysis_id: str, success: bool) -> None:
    """Pastikan pemakaian, atau kembalikan kuota bila analisis gagal."""
    log = db.scalar(select(UsageLog).where(UsageLog.analysis_id == analysis_id, UsageLog.state == "reserved"))
    if not log:
        return
    log.state = "consumed" if success else "refunded"
    if not success:
        db.execute(
            update(UsageLimit)
            .where(UsageLimit.user_id == log.user_id, UsageLimit.period_key == log.period_key, UsageLimit.used > 0)
            .values(used=UsageLimit.used - 1)
        )


def start_trial(db: Session, user: User) -> Subscription:
    # kunci baris pengguna supaya dua permintaan bersamaan tidak membuat dua trial
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    if not usage(db, user.id)["trial_available"]:
        raise ValueError("Masa uji coba hanya bisa dipakai satu kali per akun.")
    plan = db.get(SubscriptionPlan, "trial")
    if not plan.is_active:
        raise ValueError("Masa uji coba sedang tidak tersedia.")
    sub = Subscription(user_id=user.id, plan_id="trial", status="trialing", ends_at=now() + timedelta(days=plan.duration_days or 7))
    db.add(sub)
    return sub


def activate_paid(db: Session, user_id: str, plan: SubscriptionPlan) -> Subscription:
    """Aktifkan atau perpanjang. Perpanjangan menambah masa dari akhir periode berjalan."""
    days = timedelta(days=plan.duration_days or 30)
    current = active_subscription(db, user_id)
    if current and current.status == "active" and current.plan_id == plan.id and current.ends_at:
        start = current.ends_at
        # periode baru punya kuota sendiri
        sub = Subscription(user_id=user_id, plan_id=plan.id, status="scheduled", starts_at=start, ends_at=start + days)
        later = db.scalar(
            select(Subscription).where(Subscription.user_id == user_id, Subscription.status == "scheduled").order_by(Subscription.ends_at.desc())
        )
        if later:
            sub.starts_at, sub.ends_at = later.ends_at, later.ends_at + days
        current.cancel_at_period_end = False
    else:
        sub = Subscription(user_id=user_id, plan_id=plan.id, status="active", starts_at=now(), ends_at=now() + days)
        for old in db.scalars(select(Subscription).where(Subscription.user_id == user_id, Subscription.status == "trialing")):
            old.status = "expired"
    db.add(sub)
    return sub


def roll_subscriptions(db: Session) -> list[tuple[str, Subscription]]:
    """Akhiri yang lewat masa, aktifkan yang terjadwal, kembalikan yang perlu diingatkan."""
    t = now()
    for s in db.scalars(select(Subscription).where(Subscription.status.in_(["active", "trialing"]), Subscription.ends_at <= t)):
        s.status = "expired"
    for s in db.scalars(select(Subscription).where(Subscription.status == "scheduled", Subscription.starts_at <= t)):
        s.status = "active" if s.ends_at > t else "expired"
    remind = []
    for s in db.scalars(
        select(Subscription).where(
            Subscription.status.in_(["active", "trialing"]), Subscription.reminded_at.is_(None), Subscription.ends_at <= t + timedelta(days=2)
        )
    ):
        s.reminded_at = t
        remind.append((db.get(User, s.user_id).email, s))
    db.commit()
    return remind

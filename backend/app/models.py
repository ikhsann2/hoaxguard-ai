"""Skema database. Waktu disimpan sebagai UTC tanpa zona."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, Embedding


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_id() -> str:
    return str(uuid.uuid4())


def pk():
    return mapped_column(String(36), primary_key=True, default=new_id)


def user_fk(**kw):
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, **kw)


def analysis_fk(**kw):
    return mapped_column(ForeignKey("analysis_history.id", ondelete="CASCADE"), index=True, **kw)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str] = mapped_column(String(320), unique=True)
    email_normalized: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    role: Mapped[str] = mapped_column(String(16), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    profile: Mapped["UserProfile"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    organization: Mapped[str] = mapped_column(String(160), default="")
    user: Mapped[User] = relationship(back_populates="profile")


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    purpose: Mapped[str] = mapped_column(String(16))  # verify | reset
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")
    price_idr: Mapped[int] = mapped_column(Integer, default=0)
    quota: Mapped[int] = mapped_column(Integer)
    quota_period: Mapped[str] = mapped_column(String(16))  # lifetime | period
    duration_days: Mapped[int | None] = mapped_column(Integer)
    limits: Mapped[dict] = mapped_column(JSON, default=dict)
    features: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    plan_id: Mapped[str] = mapped_column(ForeignKey("subscription_plans.id"))
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)  # active | trialing | expired
    starts_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime)
    plan: Mapped[SubscriptionPlan] = relationship()


class UsageLimit(Base):
    __tablename__ = "usage_limits"
    __table_args__ = (UniqueConstraint("user_id", "period_key"),)
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    period_key: Mapped[str] = mapped_column(String(80))
    used: Mapped[int] = mapped_column(Integer, default=0)


class UsageLog(Base):
    __tablename__ = "usage_logs"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analysis_history.id", ondelete="SET NULL"), nullable=True, unique=True)
    period_key: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(16), default="reserved")  # reserved | consumed | refunded
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SubmittedNews(Base):
    __tablename__ = "submitted_news"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    kind: Mapped[str] = mapped_column(String(8))  # text | image | url
    title: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(Text, default="")
    image_path: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Analysis(Base):
    __tablename__ = "analysis_history"
    __table_args__ = (Index("ix_analysis_user_created", "user_id", "created_at"),)
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    news_id: Mapped[str] = mapped_column(ForeignKey("submitted_news.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(String(12), default="queued", index=True)  # queued | running | done | failed
    limits: Mapped[dict] = mapped_column(JSON, default=dict)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    verification_status: Mapped[str | None] = mapped_column(String(16), index=True)
    confidence_level: Mapped[str | None] = mapped_column(String(8))
    raw_score: Mapped[float | None] = mapped_column(Float)
    confidence_score: Mapped[int | None] = mapped_column(Integer)  # hanya bila sudah dikalibrasi
    evidence_strength: Mapped[str | None] = mapped_column(String(8))
    completeness: Mapped[dict] = mapped_column(JSON, default=dict)
    summary: Mapped[str] = mapped_column(Text, default="")
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    recommendation: Mapped[str] = mapped_column(Text, default="")
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    share_token: Mapped[str | None] = mapped_column(String(48), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

    news: Mapped[SubmittedNews] = relationship()
    claims: Mapped[list["Claim"]] = relationship(order_by="Claim.position", passive_deletes=True)
    sources: Mapped[list["Source"]] = relationship(passive_deletes=True)
    image: Mapped["ImageAnalysis"] = relationship(uselist=False, passive_deletes=True)


class Claim(Base):
    __tablename__ = "extracted_claims"
    id: Mapped[str] = pk()
    analysis_id: Mapped[str] = analysis_fk()
    user_id: Mapped[str] = user_fk()
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    central: Mapped[bool] = mapped_column(Boolean, default=False)
    entities: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="INSUFFICIENT")
    explanation: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[list["Evidence"]] = relationship(passive_deletes=True)


class Source(Base):
    __tablename__ = "research_sources"
    id: Mapped[str] = pk()
    analysis_id: Mapped[str] = analysis_fk()
    user_id: Mapped[str] = user_fk()
    provider: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str] = mapped_column(String(200), default="")
    domain: Mapped[str] = mapped_column(String(200), default="", index=True)
    url: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    accessed_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    tier: Mapped[str] = mapped_column(String(16), default="unknown")
    credibility: Mapped[dict] = mapped_column(JSON, default=dict)
    excerpt: Mapped[str] = mapped_column(Text, default="")
    relevance: Mapped[str] = mapped_column(Text, default="")
    rating: Mapped[str] = mapped_column(String(200), default="")
    cluster: Mapped[int] = mapped_column(Integer, default=0)
    embedding: Mapped[list | None] = mapped_column(Embedding)


class Evidence(Base):
    __tablename__ = "verification_evidence"
    id: Mapped[str] = pk()
    claim_id: Mapped[str] = mapped_column(ForeignKey("extracted_claims.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("research_sources.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = user_fk()
    stance: Mapped[str] = mapped_column(String(12))  # SUPPORT | CONTRADICT | NEUTRAL
    weight: Mapped[float] = mapped_column(Float, default=0)
    quote: Mapped[str] = mapped_column(Text, default="")
    explanation: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(String(24), default="")
    source: Mapped[Source] = relationship()


class ImageAnalysis(Base):
    __tablename__ = "image_analysis"
    id: Mapped[str] = pk()
    analysis_id: Mapped[str] = analysis_fk(unique=True)
    user_id: Mapped[str] = user_fk()
    verdict: Mapped[str] = mapped_column(String(24), default="UNVERIFIED")
    explanation: Mapped[str] = mapped_column(Text, default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    format: Mapped[str] = mapped_column(String(12), default="")
    phash: Mapped[str] = mapped_column(String(16), default="", index=True)
    exif: Mapped[dict] = mapped_column(JSON, default=dict)
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    ocr_method: Mapped[str] = mapped_column(String(24), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    web_matches: Mapped[list] = mapped_column(JSON, default=list)
    indicators: Mapped[list] = mapped_column(JSON, default=list)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    plan_id: Mapped[str] = mapped_column(ForeignKey("subscription_plans.id"))
    order_id: Mapped[str] = mapped_column(String(64), unique=True)
    invoice_no: Mapped[str] = mapped_column(String(40), unique=True)
    provider: Mapped[str] = mapped_column(String(12))
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending|paid|failed|expired|refunded
    checkout_url: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)


class PaymentWebhook(Base):
    __tablename__ = "payment_webhooks"
    id: Mapped[str] = pk()
    provider: Mapped[str] = mapped_column(String(12))
    event_hash: Mapped[str] = mapped_column(String(64), unique=True)
    order_id: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    result: Mapped[str] = mapped_column(String(40), default="")
    received_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AdminSetting(Base):
    __tablename__ = "admin_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"
    id: Mapped[str] = pk()
    analysis_id: Mapped[str] = analysis_fk(unique=True)
    kind: Mapped[str] = mapped_column(String(8))
    predicted: Mapped[str] = mapped_column(String(16))
    human_label: Mapped[str] = mapped_column(String(16))
    raw_score: Mapped[float] = mapped_column(Float, default=0)
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = pk()
    actor_id: Mapped[str | None] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    target: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class ApiUsage(Base):
    __tablename__ = "api_usage"
    id: Mapped[str] = pk()
    provider: Mapped[str] = mapped_column(String(32), index=True)
    ok: Mapped[bool] = mapped_column(Boolean)
    ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = user_fk()
    analysis_id: Mapped[str] = analysis_fk()
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="open")
    response: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

"""Daftar, masuk, Google OAuth, verifikasi email, dan reset password."""
import secrets
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import mailer
from ..config import get_settings
from ..models import User, UserProfile, now
from ..security import (
    COOKIE, audit, client_ip, consume_token, current_user, hash_password, ip_limit, issue_token, normalize_email, service_db, set_session,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    accept_terms: bool


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class EmailOnly(BaseModel):
    email: EmailStr


class TokenOnly(BaseModel):
    token: str = Field(max_length=200)


class Reset(TokenOnly):
    password: str = Field(min_length=8, max_length=128)


def _link(user_email: str, path: str, token: str, subject: str, intro: str) -> dict:
    """Kirim tautan lewat email. Tanpa SMTP di mode lokal, tautan dikembalikan ke layar."""
    url = f"{get_settings().FRONTEND_URL}/{path}?token={token}"
    sent = mailer.send(user_email, subject, f"{intro}\n\n{url}\n\nAbaikan email ini bila kamu tidak memintanya.")
    if not sent and not get_settings().is_production:
        return {"dev_link": f"/{path}?token={token}"}
    return {}


def _new_role(db: Session) -> str:
    """Di komputer lokal, akun pertama menjadi admin. Di produksi pakai scripts/make_admin.py."""
    first = not get_settings().is_production and db.scalar(select(func.count(User.id))) == 0
    return "admin" if first else "user"


@router.post("/register", dependencies=[Depends(ip_limit("register", 10, 3600))])
def register(body: Register, request: Request, response: Response, db: Session = Depends(service_db)):
    if not body.accept_terms:
        raise HTTPException(400, "Setujui syarat dan kebijakan privasi untuk mendaftar.")
    norm = normalize_email(body.email)
    if db.scalar(select(User.id).where(or_(User.email_normalized == norm, User.email == body.email.lower()))):
        raise HTTPException(409, "Email ini sudah terdaftar. Silakan masuk.")
    user = User(email=body.email.lower(), email_normalized=norm, password_hash=hash_password(body.password), role=_new_role(db))
    user.profile = UserProfile(full_name=body.name.strip())
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Email ini sudah terdaftar. Silakan masuk.")
    token = issue_token(db, user.id, "verify", 48)
    audit(db, "register", user.id, ip=client_ip(request))
    db.commit()
    set_session(response, user)
    return {"ok": True, **_link(user.email, "verifikasi-email", token, "Verifikasi email HoaxGuard", "Buka tautan ini untuk memverifikasi email kamu:")}


@router.post("/login", dependencies=[Depends(ip_limit("login", 20, 900))])
def login(body: Login, request: Request, response: Response, db: Session = Depends(service_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(user.password_hash if user else None, body.password) or not user.is_active:
        audit(db, "login_failed", user.id if user else None, ip=client_ip(request))
        db.commit()
        raise HTTPException(401, "Email atau password salah.")
    audit(db, "login", user.id, ip=client_ip(request))
    db.commit()
    set_session(response, user)
    return {"ok": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.post("/resend-verification", dependencies=[Depends(ip_limit("resend", 5, 3600))])
def resend(user: User = Depends(current_user), db: Session = Depends(service_db)):
    if user.email_verified_at:
        return {"ok": True}
    token = issue_token(db, user.id, "verify", 48)
    db.commit()
    return {"ok": True, **_link(user.email, "verifikasi-email", token, "Verifikasi email HoaxGuard", "Buka tautan ini untuk memverifikasi email kamu:")}


@router.post("/verify-email", dependencies=[Depends(ip_limit("verify", 30, 3600))])
def verify_email(body: TokenOnly, db: Session = Depends(service_db)):
    user = consume_token(db, body.token, "verify")
    user.email_verified_at = user.email_verified_at or now()
    db.commit()
    return {"ok": True}


@router.post("/forgot-password", dependencies=[Depends(ip_limit("forgot", 5, 3600))])
def forgot(body: EmailOnly, db: Session = Depends(service_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower(), User.is_active))
    extra = {}
    if user:
        token = issue_token(db, user.id, "reset", 1)
        db.commit()
        extra = _link(user.email, "reset-password", token, "Reset password HoaxGuard", "Buka tautan ini dalam 1 jam untuk membuat password baru:")
    return {"ok": True, **extra}


@router.post("/reset-password", dependencies=[Depends(ip_limit("reset", 10, 3600))])
def reset(body: Reset, request: Request, db: Session = Depends(service_db)):
    user = consume_token(db, body.token, "reset")
    user.password_hash = hash_password(body.password)
    user.email_verified_at = user.email_verified_at or now()
    user.token_version += 1  # keluarkan semua sesi lama
    audit(db, "password_reset", user.id, ip=client_ip(request))
    db.commit()
    return {"ok": True}


# ---------- Google OAuth ----------
def _redirect_uri() -> str:
    return f"{get_settings().FRONTEND_URL}/api/auth/google/callback"


@router.get("/google/status")
def google_status():
    s = get_settings()
    return {"enabled": bool(s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET)}


@router.get("/google")
def google_start():
    s = get_settings()
    if not (s.GOOGLE_CLIENT_ID and s.GOOGLE_CLIENT_SECRET):
        raise HTTPException(503, "Login Google belum dikonfigurasi.")
    state = secrets.token_urlsafe(24)
    q = urlencode({
        "client_id": s.GOOGLE_CLIENT_ID, "redirect_uri": _redirect_uri(), "response_type": "code", "scope": "openid email profile", "state": state,
        "prompt": "select_account",
    })
    r = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{q}")
    r.set_cookie("hg_oauth", state, max_age=600, httponly=True, samesite="lax", secure=s.is_production)
    return r


@router.get("/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", db: Session = Depends(service_db)):
    s = get_settings()
    fail = RedirectResponse(f"{s.FRONTEND_URL}/masuk?galat=google")
    if not code or not state or not secrets.compare_digest(state, request.cookies.get("hg_oauth", "")):
        return fail
    try:
        tok = httpx.post(
            "https://oauth2.googleapis.com/token", timeout=15,
            data={"code": code, "client_id": s.GOOGLE_CLIENT_ID, "client_secret": s.GOOGLE_CLIENT_SECRET, "redirect_uri": _redirect_uri(), "grant_type": "authorization_code"},
        )
        tok.raise_for_status()
        info = httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {tok.json()['access_token']}"}, timeout=15
        )
        info.raise_for_status()
        g = info.json()
    except (httpx.HTTPError, KeyError, ValueError):
        return fail
    if not g.get("email_verified") or not g.get("sub"):
        return fail
    email = g["email"].lower()
    user = db.scalar(select(User).where(User.google_sub == g["sub"])) or db.scalar(select(User).where(User.email_normalized == normalize_email(email)))
    if not user:
        user = User(email=email, email_normalized=normalize_email(email), role=_new_role(db))
        user.profile = UserProfile(full_name=(g.get("name") or email.split("@")[0])[:120])
        db.add(user)
    elif not user.is_active or (user.google_sub and user.google_sub != g["sub"]):
        return fail
    elif not user.email_verified_at:
        # akun dibuat orang yang belum membuktikan kepemilikan email: cabut password dan sesinya
        user.password_hash = None
        user.token_version = (user.token_version or 0) + 1
    user.google_sub = g["sub"]
    user.email_verified_at = user.email_verified_at or now()
    db.flush()
    audit(db, "login_google", user.id, ip=client_ip(request))
    db.commit()
    ok = RedirectResponse(f"{s.FRONTEND_URL}/app")
    set_session(ok, user)
    ok.delete_cookie("hg_oauth")
    return ok

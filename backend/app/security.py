"""Password, sesi, token email, rate limit, dan dependency autentikasi."""
import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, Request, Response

from .config import get_settings
from .db import service_session, user_session
from .models import AuditLog, AuthToken, User, now

COOKIE = "hg_session"
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash(secrets.token_hex(8))


def hash_password(pw: str) -> str:
    return _hasher.hash(pw)


def verify_password(hashed: str | None, pw: str) -> bool:
    """Tetap menghitung hash untuk akun yang tidak ada agar waktu respons serupa."""
    try:
        return _hasher.verify(hashed or _DUMMY_HASH, pw) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


def normalize_email(email: str) -> str:
    """Samakan alias agar satu kotak surat tidak dipakai untuk banyak trial."""
    local, _, domain = email.strip().lower().partition("@")
    local = local.split("+", 1)[0]
    if domain in {"gmail.com", "googlemail.com"}:
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def set_session(response: Response, user: User) -> None:
    s = get_settings()
    token = jwt.encode(
        {
            "sub": user.id,
            "v": user.token_version,
            "exp": datetime.now(timezone.utc) + timedelta(hours=s.SESSION_HOURS),
        },
        s.SECRET_KEY,
        algorithm="HS256",
    )
    response.set_cookie(
        COOKIE, token, max_age=s.SESSION_HOURS * 3600, httponly=True, samesite="lax", secure=s.is_production, path="/"
    )


def issue_token(db, user_id: str, purpose: str, hours: int) -> str:
    raw = secrets.token_urlsafe(32)
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=hashlib.sha256(raw.encode()).hexdigest(),
            expires_at=now() + timedelta(hours=hours),
        )
    )
    return raw


def consume_token(db, raw: str, purpose: str) -> User:
    row = (
        db.query(AuthToken)
        .filter_by(token_hash=hashlib.sha256(raw.encode()).hexdigest(), purpose=purpose, used_at=None)
        .with_for_update()
        .first()
    )
    if not row or row.expires_at < now():
        raise HTTPException(400, "Tautan sudah tidak berlaku. Minta tautan baru.")
    row.used_at = now()
    return db.get(User, row.user_id)


def current_user(request: Request) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Silakan masuk dulu.")
    try:
        data = jwt.decode(token, get_settings().SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Sesi berakhir. Silakan masuk lagi.")
    with service_session() as db:
        user = db.get(User, data.get("sub"))
        if not user or not user.is_active or user.token_version != data.get("v"):
            raise HTTPException(401, "Sesi berakhir. Silakan masuk lagi.")
        _ = user.profile
        return user


def verified_user(user: User = Depends(current_user)) -> User:
    if not user.email_verified_at:
        raise HTTPException(403, "Verifikasi email kamu dulu untuk memakai fitur ini.")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Halaman ini hanya untuk admin.")
    return user


def user_db(user: User = Depends(current_user)):
    """Sesi database yang terikat pada pengguna (RLS di PostgreSQL)."""
    with user_session(user.id) as db:
        yield db


def service_db():
    with service_session() as db:
        yield db


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def audit(db, action: str, actor: str | None = None, target: str = "", detail: dict | None = None, ip: str = "") -> None:
    db.add(AuditLog(action=action, actor_id=actor, target=target, detail=detail or {}, ip=ip))


class _Limiter:
    """Jendela geser. Memakai Redis bila tersedia agar berlaku lintas proses."""

    def __init__(self) -> None:
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
        self._redis = None
        if get_settings().REDIS_URL:
            import redis

            self._redis = redis.from_url(get_settings().REDIS_URL)

    def hit(self, key: str, limit: int, seconds: int) -> bool:
        if self._redis:
            bucket = f"rl:{key}:{int(time.time() // seconds)}"
            n = self._redis.incr(bucket)
            if n == 1:
                self._redis.expire(bucket, seconds)
            return n <= limit
        t = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and q[0] < t - seconds:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(t)
            return True

    def reset(self) -> None:
        self._hits.clear()


limiter = _Limiter()


def rate_limit(name: str, limit: int, seconds: int):
    def dep(request: Request) -> None:
        who = request.cookies.get(COOKIE) or client_ip(request)
        key = f"{name}:{hashlib.sha256(who.encode()).hexdigest()[:24]}"
        if not limiter.hit(key, limit, seconds):
            raise HTTPException(429, "Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.")

    return dep


def ip_limit(name: str, limit: int, seconds: int):
    def dep(request: Request) -> None:
        if not limiter.hit(f"{name}:{client_ip(request)}", limit, seconds):
            raise HTTPException(429, "Terlalu banyak percobaan. Tunggu sebentar lalu coba lagi.")

    return dep

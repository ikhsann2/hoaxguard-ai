"""Pengaturan yang bisa diubah admin, termasuk API key terenkripsi.

Nilai dari dashboard admin didahulukan, lalu environment variable.
Nilai rahasia tidak pernah dikirim balik ke frontend.
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken
from dotenv import dotenv_values

from .config import ROOT_DIR, get_settings
from .db import service_session
from .models import AdminSetting

# kunci: (keterangan, rahasia?)
KEYS: dict[str, tuple[str, bool]] = {
    "GEMINI_API_KEY": ("Gemini API, untuk memahami berita dan membandingkan bukti", True),
    "ANTHROPIC_API_KEY": ("Claude API, alternatif Gemini", True),
    "SERPER_API_KEY": ("Serper.dev, hasil pencarian Google", True),
    "BRAVE_API_KEY": ("Brave Search API", True),
    "TAVILY_API_KEY": ("Tavily Search API", True),
    "GOOGLE_FACTCHECK_API_KEY": ("Google Fact Check Tools API", True),
    "GOOGLE_VISION_API_KEY": ("Google Cloud Vision, OCR dan pencarian gambar serupa", True),
    "YOUTUBE_API_KEY": ("YouTube Data API v3", True),
    "X_BEARER_TOKEN": ("X API v2", True),
    "REDDIT_CLIENT_ID": ("Reddit API, client id", True),
    "REDDIT_CLIENT_SECRET": ("Reddit API, client secret", True),
    "MIDTRANS_SERVER_KEY": ("Midtrans server key", True),
    "XENDIT_SECRET_KEY": ("Xendit secret key", True),
    "XENDIT_CALLBACK_TOKEN": ("Xendit callback verification token", True),
    "LLM_PROVIDER": ("Model utama: auto, gemini, atau claude", False),
    "GEMINI_MODEL": ("Nama model Gemini", False),
    "CLAUDE_MODEL": ("Nama model Claude", False),
    "PAYMENT_PROVIDER": ("Payment gateway: midtrans atau xendit", False),
    "MIDTRANS_IS_PRODUCTION": ("Mode Midtrans: false untuk sandbox, true untuk produksi", False),
    "TURNBACKHOAX_ENABLED": ("Cari di TurnBackHoax.id: true atau false", False),
}
DEFAULTS = {
    "LLM_PROVIDER": "auto",
    "GEMINI_MODEL": "gemini-3.6-flash",
    "CLAUDE_MODEL": "claude-sonnet-5-6",
    "PAYMENT_PROVIDER": "midtrans",
    "MIDTRANS_IS_PRODUCTION": "false",
    "TURNBACKHOAX_ENABLED": "true",
}


def _fernet() -> Fernet:
    digest = hashlib.sha256(b"admin-settings:" + get_settings().SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _env(key: str) -> str:
    return os.environ.get(key) or dotenv_values(ROOT_DIR / ".env").get(key) or ""


def get(key: str) -> str:
    with service_session() as db:
        row = db.get(AdminSetting, key)
    if row and row.value:
        if not row.is_secret:
            return row.value
        try:
            return _fernet().decrypt(row.value.encode()).decode()
        except InvalidToken:
            return ""  # SECRET_KEY berubah, key perlu diisi ulang
    return _env(key) or DEFAULTS.get(key, "")


def put(key: str, value: str) -> None:
    if key not in KEYS:
        raise KeyError(key)
    secret = KEYS[key][1]
    value = value.strip()
    with service_session() as db:
        row = db.get(AdminSetting, key)
        if not value:
            if row:
                db.delete(row)
        else:
            stored = _fernet().encrypt(value.encode()).decode() if secret else value
            if row:
                row.value = stored
            else:
                db.add(AdminSetting(key=key, value=stored, is_secret=secret))
        db.commit()


def describe() -> list[dict]:
    out = []
    for key, (label, secret) in KEYS.items():
        value = get(key)
        out.append({"key": key, "label": label, "secret": secret, "filled": bool(value), "value": "" if secret else value})
    return out

"""Buat .env dengan SECRET_KEY acak bila belum ada. Berkas yang sudah ada tidak diubah."""
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[2]
env = root / ".env"
if not env.exists():
    text = (root / ".env.example").read_text(encoding="utf-8")
    env.write_text(text.replace("SECRET_KEY=ganti-kunci-ini", f"SECRET_KEY={secrets.token_hex(32)}"), encoding="utf-8")
    print("Berkas .env dibuat.")

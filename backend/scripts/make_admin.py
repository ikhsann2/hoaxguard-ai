"""Jadikan pengguna terdaftar sebagai admin: python -m scripts.make_admin email@contoh.com"""
import sys

from sqlalchemy import select

from app.db import service_session
from app.models import User
from app.security import audit


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Pakai: python -m scripts.make_admin email@contoh.com")
    with service_session() as db:
        user = db.scalar(select(User).where(User.email == sys.argv[1].lower()))
        if not user:
            raise SystemExit("Email itu belum terdaftar. Daftar dulu lewat website.")
        user.role = "admin"
        audit(db, "make_admin_cli", user.id, target=user.id)
        db.commit()
    print(f"{sys.argv[1]} sekarang admin.")


if __name__ == "__main__":
    main()

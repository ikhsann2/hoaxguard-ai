"""Pengiriman email lewat SMTP. Tanpa SMTP di mode lokal, isi email dicatat ke log."""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from .config import get_settings

log = logging.getLogger("hoaxguard.mail")


def send(to: str, subject: str, body: str) -> bool:
    s = get_settings()
    if not s.SMTP_HOST:
        log.warning("SMTP belum diisi. Email untuk %s tidak dikirim: %s", to, subject)
        return False
    msg = EmailMessage()
    msg["From"] = s.SMTP_FROM or s.SMTP_USER
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        ctx = ssl.create_default_context()
        if s.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(s.SMTP_HOST, s.SMTP_PORT, context=ctx, timeout=20)
        else:
            server = smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20)
            server.starttls(context=ctx)
        with server:
            if s.SMTP_USER:
                server.login(s.SMTP_USER, s.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as e:
        log.error("Gagal mengirim email: %s", e)
        return False

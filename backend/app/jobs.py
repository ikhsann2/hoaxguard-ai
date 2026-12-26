"""Antrean analisis dan tugas berkala.

Dengan REDIS_URL, pekerjaan dikirim ke Celery. Tanpa Redis, antrean prioritas
berjalan di dalam proses API, cukup untuk komputer lokal.
"""
import itertools
import logging
import queue
import threading
from datetime import timedelta

from sqlalchemy import select

from . import billing, mailer
from .ai import pipeline
from .ai.images import ImageError
from .config import get_settings
from .db import service_session
from .models import Analysis, now

log = logging.getLogger("hoaxguard.jobs")
_queue: "queue.PriorityQueue[tuple[int, int, str]]" = queue.PriorityQueue()
_seq = itertools.count()
_started = False


def execute(analysis_id: str) -> None:
    """Jalankan satu analisis. Kegagalan apa pun mengembalikan kuota pengguna."""
    message = ""
    try:
        pipeline.run(analysis_id)
    except (pipeline.UserFacingError, ImageError) as e:
        message = str(e)
    except Exception:
        log.exception("Analisis %s gagal", analysis_id)
        message = "Terjadi gangguan saat memproses. Coba lagi beberapa saat lagi."
    with service_session() as db:
        a = db.get(Analysis, analysis_id)
        if a and message:
            a.state, a.error, a.finished_at = "failed", message, now()
            a.steps = [{**s, "state": "failed"} if s["state"] == "running" else s for s in a.steps]
        billing.settle(db, analysis_id, success=not message)
        db.commit()


def enqueue(analysis_id: str, priority: int) -> None:
    if get_settings().REDIS_URL:
        from .worker import run_analysis

        run_analysis.apply_async(args=[analysis_id], queue="priority" if priority <= 2 else "default")
    else:
        _queue.put((priority, next(_seq), analysis_id))


def _loop() -> None:
    while True:
        _, _, analysis_id = _queue.get()
        try:
            execute(analysis_id)
        except Exception:
            log.exception("Pekerja antrean mengalami galat")


def maintenance() -> None:
    """Perbarui langganan, kirim pengingat, dan gagalkan analisis yang macet."""
    with service_session() as db:
        for email, sub in billing.roll_subscriptions(db):
            kind = "Masa uji coba" if sub.status == "trialing" else "Paket Premium"
            mailer.send(
                email, f"{kind} HoaxGuard berakhir {sub.ends_at:%d-%m-%Y}",
                f"{kind} kamu berakhir pada {sub.ends_at:%d-%m-%Y}. Tidak ada penagihan otomatis.\n\n"
                f"Untuk melanjutkan, buka {get_settings().FRONTEND_URL}/app/langganan",
            )
        stuck = db.scalars(select(Analysis).where(Analysis.state.in_(["queued", "running"]), Analysis.created_at < now() - timedelta(hours=1))).all()
        for a in stuck:
            a.state, a.error, a.finished_at = "failed", "Proses terhenti sebelum selesai. Kuota sudah dikembalikan.", now()
            billing.settle(db, a.id, success=False)
        db.commit()


def _maintenance_loop() -> None:
    wait = threading.Event()
    while True:
        try:
            maintenance()
        except Exception:
            log.exception("Tugas berkala gagal")
        wait.wait(1800)


def start() -> None:
    global _started
    if _started or get_settings().REDIS_URL:
        return
    _started = True
    with service_session() as db:  # sisa pekerjaan dari proses sebelumnya
        for a in db.scalars(select(Analysis).where(Analysis.state.in_(["queued", "running"]))):
            a.state, a.error, a.finished_at = "failed", "Server dimulai ulang sebelum analisis selesai. Kuota sudah dikembalikan.", now()
            billing.settle(db, a.id, success=False)
        db.commit()
    for _ in range(get_settings().WORKER_THREADS):
        threading.Thread(target=_loop, daemon=True).start()
    threading.Thread(target=_maintenance_loop, daemon=True).start()

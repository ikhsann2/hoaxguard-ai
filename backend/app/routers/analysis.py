"""Pengiriman berita, riwayat, laporan, PDF, berbagi, dan pengaduan."""
import secrets
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import billing, jobs
from ..ai.images import FORMATS, ImageError, open_image
from ..config import get_settings
from ..models import Analysis, Complaint, SubmittedNews, User, new_id
from ..pdf import report_pdf
from ..security import current_user, rate_limit, service_db, user_db, verified_user
from ..serialize import list_item, report

router = APIRouter(prefix="/api", tags=["analysis"])
submit_limit = Depends(rate_limit("analyze", 10, 60))


class TextIn(BaseModel):
    text: str = Field(min_length=20, max_length=15000)


class UrlIn(BaseModel):
    url: str = Field(min_length=8, max_length=2000, pattern=r"^https?://")


class ComplaintIn(BaseModel):
    message: str = Field(min_length=10, max_length=2000)


def _submit(db: Session, user: User, **news) -> dict:
    plan, _, _ = billing.entitlement(db, user.id)
    n = SubmittedNews(id=new_id(), user_id=user.id, **news)
    db.add(n)
    db.flush()
    a = Analysis(id=new_id(), user_id=user.id, news_id=n.id, limits=plan.limits)
    db.add(a)
    db.flush()
    if not billing.reserve(db, user.id, a.id):
        db.rollback()
        raise HTTPException(402, "Kuota analisis kamu sudah habis.")
    db.commit()
    jobs.enqueue(a.id, int(plan.limits.get("priority", 5)))
    return {"id": a.id, "state": "queued"}


@router.post("/analyze/text", status_code=202, dependencies=[submit_limit])
def analyze_text(body: TextIn, user: User = Depends(verified_user), db: Session = Depends(user_db)):
    text = body.text.strip()
    if len(text) < 20:
        raise HTTPException(422, "Tulis isi berita minimal 20 karakter.")
    return _submit(db, user, kind="text", body=text)


@router.post("/analyze/url", status_code=202, dependencies=[submit_limit])
def analyze_url(body: UrlIn, user: User = Depends(verified_user), db: Session = Depends(user_db)):
    return _submit(db, user, kind="url", url=body.url.strip())


@router.post("/analyze/image", status_code=202, dependencies=[submit_limit])
def analyze_image(
    file: UploadFile = File(...), caption: str = Form("", max_length=5000), user: User = Depends(verified_user), db: Session = Depends(user_db)
):
    plan, _, _ = billing.entitlement(db, user.id)
    cap = min(int(plan.limits.get("max_image_mb", 5)), get_settings().MAX_UPLOAD_MB)
    data = file.file.read(cap * 1024 * 1024 + 1)
    if len(data) > cap * 1024 * 1024:
        raise HTTPException(413, f"Ukuran gambar maksimal {cap} MB untuk paket kamu.")
    try:
        img = open_image(data)
    except ImageError as e:
        raise HTTPException(422, str(e))
    if billing.usage(db, user.id)["remaining"] <= 0:
        raise HTTPException(402, "Kuota analisis kamu sudah habis.")
    name = f"{uuid.uuid4().hex}.{FORMATS[img.format].split('/')[1]}"
    path = get_settings().DATA_DIR / "uploads" / name
    path.write_bytes(data)
    try:
        return _submit(db, user, kind="image", body=caption.strip(), image_path=name)
    except Exception:
        path.unlink(missing_ok=True)
        raise


def _own(db: Session, user: User, analysis_id: str) -> Analysis:
    a = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user.id))
    if not a:
        raise HTTPException(404, "Laporan tidak ditemukan.")
    return a


@router.get("/analysis/history")
def history(
    page: int = Query(1, ge=1, le=1000), status: str = Query("", max_length=16), q: str = Query("", max_length=100), shared: bool = False,
    user: User = Depends(current_user), db: Session = Depends(user_db),
):
    size = 15
    cap = int(billing.entitlement(db, user.id)[0].limits.get("history", 0))
    base = select(Analysis).where(Analysis.user_id == user.id)
    if cap:
        base = base.where(Analysis.id.in_(select(Analysis.id).where(Analysis.user_id == user.id).order_by(Analysis.created_at.desc()).limit(cap)))
    if status:
        base = base.where(Analysis.verification_status == status)
    if shared:
        base = base.where(Analysis.share_token.is_not(None))
    if q:
        safe = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        base = base.join(SubmittedNews).where(SubmittedNews.title.ilike(f"%{safe}%", escape="\\"))
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(base.order_by(Analysis.created_at.desc()).offset((page - 1) * size).limit(size)).all()
    return {"items": [list_item(a) for a in rows], "total": total, "page": page, "pages": max((total + size - 1) // size, 1), "history_limit": cap}


@router.get("/analysis/{analysis_id}")
def detail(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    return report(_own(db, user, analysis_id))


@router.delete("/analysis/{analysis_id}")
def remove(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    a = _own(db, user, analysis_id)
    if a.state in ("queued", "running"):
        raise HTTPException(409, "Tunggu analisis selesai sebelum menghapusnya.")
    news = a.news
    if news.image_path:
        (get_settings().DATA_DIR / "uploads" / news.image_path).unlink(missing_ok=True)
    db.delete(a)
    db.flush()
    db.delete(news)
    db.commit()
    return {"ok": True}


@router.get("/analysis/{analysis_id}/image")
def image(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    a = _own(db, user, analysis_id)
    path = get_settings().DATA_DIR / "uploads" / (a.news.image_path or "-")
    if not a.news.image_path or not path.is_file():
        raise HTTPException(404, "Gambar tidak ditemukan.")
    return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/analysis/{analysis_id}/pdf")
def pdf(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    a = _own(db, user, analysis_id)
    if a.state != "done":
        raise HTTPException(409, "Laporan belum selesai.")
    if not billing.entitlement(db, user.id)[0].limits.get("pdf"):
        raise HTTPException(402, "Ekspor PDF tersedia di paket Premium dan masa uji coba.")
    return Response(report_pdf(report(a)), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="hoaxguard-{a.id[:8]}.pdf"'})


@router.post("/analysis/{analysis_id}/share")
def share(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    a = _own(db, user, analysis_id)
    if a.state != "done":
        raise HTTPException(409, "Laporan belum selesai.")
    a.share_token = a.share_token or secrets.token_urlsafe(24)
    db.commit()
    return {"share_token": a.share_token}


@router.delete("/analysis/{analysis_id}/share")
def unshare(analysis_id: str, user: User = Depends(current_user), db: Session = Depends(user_db)):
    _own(db, user, analysis_id).share_token = None
    db.commit()
    return {"ok": True}


@router.post("/analysis/{analysis_id}/complaint", dependencies=[Depends(rate_limit("complaint", 5, 3600))])
def complain(analysis_id: str, body: ComplaintIn, user: User = Depends(current_user), db: Session = Depends(user_db)):
    a = _own(db, user, analysis_id)
    db.add(Complaint(user_id=user.id, analysis_id=a.id, message=body.message.strip()))
    db.commit()
    return {"ok": True}


@router.get("/shared/{token}", dependencies=[Depends(rate_limit("shared", 60, 60))])
def shared(token: str, db: Session = Depends(service_db)):
    a = db.scalar(select(Analysis).where(Analysis.share_token == token, Analysis.state == "done"))
    if not a:
        raise HTTPException(404, "Laporan ini tidak ada atau sudah tidak dibagikan.")
    return report(a, public=True)

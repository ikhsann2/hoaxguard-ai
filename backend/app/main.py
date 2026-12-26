"""Titik masuk API HoaxGuard AI."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from . import billing, jobs
from .config import get_settings
from .db import service_session
from .routers import account, admin, analysis, auth

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # URL provider bisa memuat API key
log = logging.getLogger("hoaxguard")


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().check()
    with service_session() as db:
        billing.seed_plans(db)
    jobs.start()
    yield


prod = get_settings().is_production
app = FastAPI(title="HoaxGuard AI", version="1.0.0", lifespan=lifespan, docs_url=None if prod else "/docs", redoc_url=None, openapi_url=None if prod else "/openapi.json")

FIELDS = {
    "email": "Alamat email tidak valid.", "password": "Password minimal 8 karakter.", "new": "Password baru minimal 8 karakter.",
    "text": "Tulis isi berita antara 20 dan 15.000 karakter.", "url": "Masukkan alamat lengkap yang diawali http:// atau https://.",
    "name": "Nama minimal 2 karakter.", "full_name": "Nama minimal 2 karakter.", "message": "Tulis pengaduan minimal 10 karakter.",
}


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    field = str(exc.errors()[0]["loc"][-1]) if exc.errors() else ""
    return JSONResponse({"detail": FIELDS.get(field, f"Isian tidak valid: {field}.")}, 422)


@app.exception_handler(Exception)
async def crashed(request: Request, exc: Exception):
    log.exception("Galat pada %s", request.url.path, exc_info=exc)
    return JSONResponse({"detail": "Terjadi gangguan di server. Coba lagi beberapa saat lagi."}, 500)


@app.middleware("http")
async def guard(request: Request, call_next):
    """CSRF: permintaan yang mengubah data wajib membawa header khusus dari frontend."""
    if (
        request.method in ("POST", "PUT", "PATCH", "DELETE")
        and request.url.path != "/api/payment/webhook"
        and request.headers.get("x-requested-with") != "hoaxguard"
    ):
        return JSONResponse({"detail": "Permintaan ditolak."}, 403)
    size = request.headers.get("content-length", "0")
    if size.isdigit() and int(size) > (get_settings().MAX_UPLOAD_MB + 1) * 1024 * 1024:
        return JSONResponse({"detail": "Berkas terlalu besar."}, 413)
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/"):
        r.headers.setdefault("Cache-Control", "no-store")
    return r


@app.get("/api/health")
def health():
    with service_session() as db:
        db.execute(text("select 1"))
    return {"status": "ok"}


for r in (auth, analysis, account, admin):
    app.include_router(r.router)

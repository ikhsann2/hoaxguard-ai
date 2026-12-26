"""Konfigurasi aplikasi. Semua nilai berasal dari environment / berkas .env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
DEFAULT_SECRET = "ganti-kunci-ini"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    ENV: str = "development"  # development | production
    SECRET_KEY: str = DEFAULT_SECRET
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'hoaxguard.db').as_posix()}"
    REDIS_URL: str = ""
    FRONTEND_URL: str = "http://localhost:3100"
    DATA_DIR: Path = BACKEND_DIR / "data"
    SESSION_HOURS: int = 24 * 7
    MAX_UPLOAD_MB: int = 15
    WORKER_THREADS: int = 2

    # Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    # Google OAuth (login)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # Model ML lokal, opsional (requirements-ml.txt)
    LOCAL_ML: bool = False
    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"
    NLI_MODEL: str = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgres")

    def check(self) -> None:
        if self.is_production:
            if self.SECRET_KEY == DEFAULT_SECRET or len(self.SECRET_KEY) < 32:
                raise RuntimeError("SECRET_KEY produksi harus acak dan minimal 32 karakter.")
            if not self.SMTP_HOST:
                raise RuntimeError("SMTP_HOST wajib diisi di produksi untuk verifikasi email.")
            if not self.FRONTEND_URL.startswith("https://"):
                raise RuntimeError("FRONTEND_URL produksi harus memakai https://")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.DATA_DIR.mkdir(parents=True, exist_ok=True)
    (s.DATA_DIR / "uploads").mkdir(exist_ok=True)
    return s

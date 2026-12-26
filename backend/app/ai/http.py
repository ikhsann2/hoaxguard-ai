"""Pencatatan pemakaian API luar untuk halaman pemantauan admin."""
import re
import time
from contextlib import contextmanager

import httpx

from ..db import service_session
from ..models import ApiUsage


def _describe(e: Exception) -> str:
    """Pesan galat tanpa URL, karena sebagian provider menaruh API key di query string."""
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code}"
    return re.sub(r"https?://\S+", "[url]", f"{type(e).__name__}: {e}")[:300]


@contextmanager
def tracked(provider: str):
    t, err = time.monotonic(), ""
    try:
        yield
    except Exception as e:
        err = _describe(e)
        raise
    finally:
        with service_session() as db:
            db.add(ApiUsage(provider=provider, ok=not err, ms=int((time.monotonic() - t) * 1000), error=err))
            db.commit()

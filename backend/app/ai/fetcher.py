"""Pengambilan halaman web yang aman dan ekstraksi artikel.

Alamat yang diperiksa berasal dari pengguna atau hasil pencarian, jadi dianggap tidak
tepercaya: hanya http/https port standar, IP publik, ukuran terbatas, dan setiap
pengalihan diperiksa ulang. Koneksi dikunci ke IP yang sudah diperiksa.
"""
import ipaddress
import json
import re
import socket
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from bs4 import BeautifulSoup

# Wikimedia menolak (HTTP 403) bot yang tidak mencantumkan alamat kontak
UA = "HoaxGuardBot/1.1 (+https://github.com/ikhsann2/hoaxguard-ai)"
MAX_BYTES = 3_000_000


class FetchError(Exception):
    pass


@dataclass
class Article:
    url: str
    title: str = ""
    publisher: str = ""
    author: str = ""
    text: str = ""
    published_at: datetime | None = None
    outbound: list[str] = field(default_factory=list)


def _public_ip(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise FetchError("Alamat situs tidak ditemukan.") from e
    ips = [ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos]
    if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
        raise FetchError("Alamat ini tidak boleh diakses.")
    v4 = [ip for ip in ips if ip.version == 4]
    return str((v4 or ips)[0])


def safe_get(url: str, timeout: float = 12, max_bytes: int = MAX_BYTES) -> tuple[str, str, bytes, str]:
    """Kembalikan (url akhir, content-type, isi, charset)."""
    for _ in range(5):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
            raise FetchError("Gunakan alamat http atau https yang lengkap.")
        try:
            port = parts.port or (443 if parts.scheme == "https" else 80)
            host = parts.hostname.encode("idna").decode()
        except (ValueError, UnicodeError) as e:
            raise FetchError("Alamat tidak valid.") from e
        if port not in (80, 443):
            raise FetchError("Port ini tidak boleh diakses.")
        ip = _public_ip(host, port)
        netloc = f"[{ip}]" if ":" in ip else ip
        pinned = urlunsplit((parts.scheme, f"{netloc}:{port}", parts.path or "/", parts.query, ""))
        try:
            with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as c:
                req = c.build_request(
                    "GET", pinned,
                    headers={"Host": host, "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml,image/*;q=0.8", "Accept-Language": "id,en;q=0.7"},
                    extensions={"sni_hostname": host},
                )
                r = c.send(req, stream=True)
                try:
                    if r.is_redirect:
                        url = urljoin(url, r.headers.get("location", ""))
                        continue
                    if r.status_code >= 400:
                        raise FetchError(f"Situs menolak permintaan (kode {r.status_code}).")
                    body = b""
                    for chunk in r.iter_bytes():
                        body += chunk
                        if len(body) > max_bytes:
                            body = body[:max_bytes]
                            break
                    return url, r.headers.get("content-type", ""), body, r.charset_encoding or ""
                finally:
                    r.close()
        except httpx.HTTPError as e:
            raise FetchError("Situs tidak merespons.") from e
    raise FetchError("Terlalu banyak pengalihan.")


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    value = str(value).strip()
    for fmt in ("%Y%m%dT%H%M%SZ", "%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        from email.utils import parsedate_to_datetime

        try:
            d = parsedate_to_datetime(value)
        except (ValueError, TypeError, IndexError):
            return None
    return d.astimezone(timezone.utc).replace(tzinfo=None) if d.tzinfo else d


def _json_ld(soup: BeautifulSoup) -> list[dict]:
    found: list[dict] = []

    def walk(node, depth=0):
        if depth > 6:
            return
        if isinstance(node, list):
            for n in node:
                walk(n, depth + 1)
        elif isinstance(node, dict):
            found.append(node)
            walk(node.get("@graph", []), depth + 1)

    for tag in soup.find_all("script", type="application/ld+json")[:10]:
        try:
            walk(json.loads(tag.string or ""))
        except (ValueError, TypeError):
            continue
    return found


def _name(v) -> str:
    if isinstance(v, list):
        v = v[0] if v else ""
    if isinstance(v, dict):
        v = v.get("name", "")
    return str(v or "").strip()


def parse_article(url: str, html: bytes, charset: str = "") -> Article:
    soup = BeautifulSoup(html, "html.parser", from_encoding=charset or None)

    def meta(*names: str) -> str:
        for n in names:
            t = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
            if t and t.get("content"):
                return t["content"].strip()
        return ""

    ld = _json_ld(soup)

    def from_ld(key: str):
        return next((d[key] for d in ld if d.get(key)), None)

    title = meta("og:title", "twitter:title") or (soup.title.get_text(" ", strip=True) if soup.title else "")
    art = Article(
        url=url,
        title=title[:400],
        publisher=(meta("og:site_name") or _name(from_ld("publisher")))[:200],
        author=(_name(from_ld("author")) or meta("author", "article:author"))[:200],
        published_at=parse_date(from_ld("datePublished") or meta("article:published_time", "publishdate", "date", "pubdate")),
    )
    for t in soup(["script", "style", "nav", "footer", "aside", "form", "noscript", "header"]):
        t.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in root.find_all(["p", "h2", "li", "blockquote"])]
    paras = [p for p in paras if len(p) > 40]
    text = "\n".join(dict.fromkeys(paras))
    if len(text) < 200:
        text = max(text, meta("og:description", "description"), re.sub(r"\s+", " ", root.get_text(" ", strip=True)), key=len)
    art.text = text[:20_000]
    host = urlsplit(url).hostname or ""
    art.outbound = list(
        dict.fromkeys(a["href"] for a in root.find_all("a", href=True) if a["href"].startswith("http") and host not in a["href"])
    )[:30]
    return art


def fetch_article(url: str) -> Article:
    final, ctype, body, charset = safe_get(url)
    if "html" not in ctype and "xml" not in ctype and ctype:
        raise FetchError("Alamat ini bukan halaman artikel.")
    return parse_article(final, body, charset)

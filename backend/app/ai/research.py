"""Research Engine: pencarian web, pemeriksa fakta, dan media sosial.

Setiap provider memanggil layanan nyata. Provider tanpa API key dilewati dan dicatat
sebagai "tidak aktif", tidak pernah diganti dengan data buatan.
"""
import html as htmllib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import quote

import httpx

from .. import settings_store as store
from .fetcher import UA, FetchError, parse_date, safe_get
from .http import tracked
from .text import keywords


@dataclass
class Hit:
    provider: str
    title: str
    url: str
    snippet: str = ""
    publisher: str = ""
    published_at: datetime | None = None
    rating: str = ""        # kesimpulan pemeriksa fakta, apa adanya
    verdict: str = ""       # FALSE | MISLEADING | TRUE | "" (tidak jelas)
    reviewed_claim: str = ""


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _get(provider: str, url: str, **kw):
    with tracked(provider):
        r = httpx.get(url, timeout=20, headers={"User-Agent": UA, **kw.pop("headers", {})}, **kw)
        r.raise_for_status()
        return r.json()


def _post(provider: str, url: str, **kw):
    with tracked(provider):
        r = httpx.post(url, timeout=20, headers={"User-Agent": UA, **kw.pop("headers", {})}, **kw)
        r.raise_for_status()
        return r.json()


# ---------- pencarian web ----------
def serper(q: str) -> list[Hit]:
    h = {"X-API-KEY": store.get("SERPER_API_KEY")}
    out = []
    for kind, key in (("search", "organic"), ("news", "news")):
        data = _post("serper", f"https://google.serper.dev/{kind}", headers=h, json={"q": q, "gl": "id", "hl": "id", "num": 10})
        out += [
            Hit("serper", clean(x.get("title", "")), x["link"], clean(x.get("snippet", "")), x.get("source", ""), parse_date(x.get("date")))
            for x in data.get(key, []) if x.get("link")
        ]
    return out


def brave(q: str) -> list[Hit]:
    data = _get(
        "brave", "https://api.search.brave.com/res/v1/web/search", params={"q": q, "country": "ID", "count": 12},
        headers={"X-Subscription-Token": store.get("BRAVE_API_KEY"), "Accept": "application/json"},
    )
    return [
        Hit("brave", clean(x.get("title", "")), x["url"], clean(x.get("description", "")), (x.get("profile") or {}).get("name", ""), parse_date(x.get("page_age")))
        for x in (data.get("web") or {}).get("results", [])
    ]


def tavily(q: str) -> list[Hit]:
    data = _post(
        "tavily", "https://api.tavily.com/search", headers={"Authorization": f"Bearer {store.get('TAVILY_API_KEY')}"},
        json={"query": q, "max_results": 10},
    )
    return [
        Hit("tavily", clean(x.get("title", "")), x["url"], clean(x.get("content", ""))[:600], "", parse_date(x.get("published_date")))
        for x in data.get("results", [])
    ]


_gdelt_lock = threading.Lock()
_gdelt_last = 0.0


def gdelt(q: str) -> list[Hit]:
    """GDELT DOC 2.0, tanpa key. Layanan ini meminta jeda 5 detik antar permintaan."""
    global _gdelt_last
    with _gdelt_lock:
        time.sleep(max(0, 5.5 - (time.monotonic() - _gdelt_last)))
        try:
            data = _get(
                "gdelt", "https://api.gdeltproject.org/api/v2/doc/doc",
                params={"query": f"{q} sourcelang:indonesian", "mode": "ArtList", "format": "json", "maxrecords": 15, "timespan": "3months"},
            )
        finally:
            _gdelt_last = time.monotonic()
    return [
        Hit("gdelt", clean(x.get("title", "")), x["url"], "", x.get("domain", ""), parse_date(x.get("seendate")))
        for x in data.get("articles", []) if x.get("url")
    ]


def wikipedia(q: str) -> list[Hit]:
    data = _get(
        "wikipedia", "https://id.wikipedia.org/w/api.php",
        params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 3},
    )
    return [
        Hit("wikipedia", x["title"], "https://id.wikipedia.org/wiki/" + quote(x["title"].replace(" ", "_")), clean(x.get("snippet", "")), "Wikipedia")
        for x in data.get("query", {}).get("search", [])
    ]


# ---------- pemeriksa fakta ----------
FALSE_WORDS = re.compile(r"\b(?:salah|hoaks|hoax|palsu|penipuan|fitnah|keliru|tidak benar|false|fake|fabricated|scam|pants on fire|incorrect)\b", re.I)
MISLEAD_WORDS = re.compile(r"\b(?:menyesatkan|misleading|sebagian|konteks|context|altered|partly|half|mixture|mixed|satire|satir)\b", re.I)
TRUE_WORDS = re.compile(r"^\W*(?:benar|fakta|true|correct|accurate|mostly true)\b", re.I)


def read_rating(rating: str) -> str:
    if not rating or re.search(r"belum terbukti|unproven|unverified", rating, re.I):
        return ""
    if MISLEAD_WORDS.search(rating):
        return "MISLEADING"
    if FALSE_WORDS.search(rating):
        return "FALSE"
    return "TRUE" if TRUE_WORDS.search(rating) else ""


def google_factcheck(q: str) -> list[Hit]:
    out = []
    for params in ({"languageCode": "id"}, {}):
        data = _get(
            "google_factcheck", "https://factchecktools.googleapis.com/v1alpha1/claims:search",
            params={"query": q, "pageSize": 10, "key": store.get("GOOGLE_FACTCHECK_API_KEY"), **params},
        )
        for c in data.get("claims", []):
            for r in c.get("claimReview", []):
                rating = clean(r.get("textualRating", ""))
                if r.get("url"):
                    out.append(
                        Hit(
                            "google_factcheck", clean(r.get("title") or c.get("text", "")), r["url"], clean(c.get("text", "")),
                            (r.get("publisher") or {}).get("name", ""), parse_date(r.get("reviewDate")), rating[:200], read_rating(rating), clean(c.get("text", "")),
                        )
                    )
        if out:
            break
    return out


TBH_LINK = re.compile(r"turnbackhoax\.id(?:\\?/)articles(?:\\?/)(\d+-[a-z0-9-]+)", re.I)
TBH_LABELS = [
    ("belum-terbukti", "BELUM TERBUKTI"), ("salah", "SALAH"), ("penipuan", "PENIPUAN"), ("fitnah", "FITNAH"), ("hoaks", "HOAKS"),
    ("hoax", "HOAX"), ("menyesatkan", "MENYESATKAN"), ("benar", "BENAR"), ("fakta", "FAKTA"), ("klarifikasi", "KLARIFIKASI"), ("berita", "BERITA"),
]


def parse_turnbackhoax(page: str) -> list[Hit]:
    """Baca hasil dari halaman pencarian. Label pemeriksa selalu ada di awal slug artikel."""
    hits = []
    for slug in dict.fromkeys(TBH_LINK.findall(page)):
        tail = re.sub(r"^\d+-", "", slug)
        label = next((lab for pre, lab in TBH_LABELS if tail.startswith(pre + "-")), "")
        name = tail[len(label) + 1:] if label else tail
        url = f"https://turnbackhoax.id/articles/{slug}"
        m = re.search(r"\[" + re.escape(label) + r"\]\s*([^\"<\\]{8,300})", page[max(page.find(slug), 0):][:4000]) if label else None
        title = clean(m.group(1)) if m else ""
        if not title or title.endswith("..."):
            title = name.replace("-", " ").capitalize()
        hits.append(
            Hit("turnbackhoax", f"[{label}] {title}" if label else title, url, "", "TurnBackHoax (MAFINDO)", None, label, read_rating(label), name.replace("-", " "))
        )
    return hits[:10]


def turnbackhoax(q: str) -> list[Hit]:
    with tracked("turnbackhoax"):
        _, _, body, _ = safe_get("https://turnbackhoax.id/search?query=" + quote(q))
    return parse_turnbackhoax(body.decode("utf-8", "replace"))


# ---------- media sosial (petunjuk peredaran, bukan bukti) ----------
def youtube(q: str) -> list[Hit]:
    data = _get(
        "youtube", "https://www.googleapis.com/youtube/v3/search",
        params={"part": "snippet", "q": q, "type": "video", "maxResults": 5, "regionCode": "ID", "key": store.get("YOUTUBE_API_KEY")},
    )
    return [
        Hit("youtube", clean(x["snippet"]["title"]), f"https://www.youtube.com/watch?v={x['id']['videoId']}", clean(x["snippet"].get("description", "")),
            x["snippet"].get("channelTitle", ""), parse_date(x["snippet"].get("publishedAt")))
        for x in data.get("items", []) if x.get("id", {}).get("videoId")
    ]


def x_search(q: str) -> list[Hit]:
    data = _get(
        "x", "https://api.x.com/2/tweets/search/recent",
        params={"query": f"{q} -is:retweet", "max_results": 10, "tweet.fields": "created_at"},
        headers={"Authorization": f"Bearer {store.get('X_BEARER_TOKEN')}"},
    )
    return [
        Hit("x", clean(t["text"])[:120], f"https://x.com/i/web/status/{t['id']}", clean(t["text"]), "X", parse_date(t.get("created_at")))
        for t in data.get("data", [])
    ]


def reddit(q: str) -> list[Hit]:
    with tracked("reddit"):
        r = httpx.post(
            "https://www.reddit.com/api/v1/access_token", data={"grant_type": "client_credentials"},
            auth=(store.get("REDDIT_CLIENT_ID"), store.get("REDDIT_CLIENT_SECRET")), headers={"User-Agent": UA}, timeout=15,
        )
        r.raise_for_status()
    data = _get("reddit", "https://oauth.reddit.com/search", params={"q": q, "limit": 5, "sort": "relevance"},
                headers={"Authorization": f"Bearer {r.json().get('access_token', '')}"})
    return [
        Hit("reddit", clean(c["data"]["title"]), "https://www.reddit.com" + c["data"]["permalink"], clean(c["data"].get("selftext", ""))[:400],
            c["data"].get("subreddit_name_prefixed", "Reddit"), datetime.fromtimestamp(c["data"]["created_utc"], timezone.utc).replace(tzinfo=None))
        for c in data.get("data", {}).get("children", [])
    ]


def strict_queries(queries: list[str], words: int, limit: int) -> list[str]:
    """Ringkas kueri untuk layanan yang mewajibkan semua kata muncul sekaligus."""
    return list(dict.fromkeys(q for q in (" ".join(keywords(q, words)) for q in queries) if q))[:limit]


@dataclass
class Provider:
    name: str
    label: str
    group: str  # web | factcheck | social
    run: Callable[[str], list[Hit]]
    ready: Callable[[], bool]


def _key(*names: str) -> Callable[[], bool]:
    return lambda: all(store.get(n) for n in names)


PROVIDERS = [
    Provider("serper", "Google (Serper)", "web", serper, _key("SERPER_API_KEY")),
    Provider("brave", "Brave Search", "web", brave, _key("BRAVE_API_KEY")),
    Provider("tavily", "Tavily", "web", tavily, _key("TAVILY_API_KEY")),
    Provider("gdelt", "Arsip berita GDELT", "web", gdelt, lambda: True),
    Provider("wikipedia", "Wikipedia", "web", wikipedia, lambda: True),
    Provider("google_factcheck", "Google Fact Check", "factcheck", google_factcheck, _key("GOOGLE_FACTCHECK_API_KEY")),
    Provider("turnbackhoax", "TurnBackHoax", "factcheck", turnbackhoax, lambda: store.get("TURNBACKHOAX_ENABLED").lower() == "true"),
    Provider("youtube", "YouTube", "social", youtube, _key("YOUTUBE_API_KEY")),
    Provider("x", "X", "social", x_search, _key("X_BEARER_TOKEN")),
    Provider("reddit", "Reddit", "social", reddit, _key("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET")),
]


@dataclass
class SearchReport:
    hits: list[Hit]
    checks: list[dict]  # {name,label,state: ok|failed|inactive,count}


def search(group: str, queries: list[str]) -> SearchReport:
    """Jalankan semua provider aktif dalam satu grup untuk beberapa kueri."""
    hits: list[Hit] = []
    checks: list[dict] = []

    def run(p: Provider):
        if not p.ready():
            return p, "inactive", []
        qs = queries
        if p.name == "gdelt":
            qs = strict_queries(queries, 3, 2)
        elif p.name == "wikipedia":
            qs = strict_queries(queries, 4, 3)
        got, ok = [], False
        for q in qs:
            try:
                got += p.run(q)
                ok = True
            except (httpx.HTTPError, FetchError, json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue  # sudah tercatat di api_usage
        return p, "ok" if ok else "failed", got

    with ThreadPoolExecutor(8) as ex:
        for p, state, got in ex.map(run, [p for p in PROVIDERS if p.group == group]):
            hits += got
            checks.append({"name": p.name, "label": p.label, "group": group, "state": state, "count": len({h.url for h in got})})
    seen: dict[str, Hit] = {}
    for h in hits:
        key = re.sub(r"[?#].*$", "", h.url) if "youtube.com" not in h.url else h.url
        old = seen.get(key)
        if not old or (h.verdict and not old.verdict):
            seen[key] = h
    return SearchReport(list(seen.values()), checks)

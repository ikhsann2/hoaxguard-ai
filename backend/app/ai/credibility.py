"""Penilaian sumber: jenis, bobot awal, transparansi, dan independensi."""
from urllib.parse import urlsplit

from .text import cosine

OFFICIAL_SUFFIX = (".go.id", ".gov", ".mil.id", ".gov.uk", ".europa.eu", ".gov.sg", ".gov.my")
OFFICIAL = {"who.int", "un.org", "bi.go.id", "bmkg.go.id", "unicef.org", "worldbank.org", "imf.org"}
RESEARCH_SUFFIX = (".ac.id", ".edu", ".ac.uk")
RESEARCH = {"nature.com", "science.org", "thelancet.com", "nejm.org", "bmj.com", "pubmed.ncbi.nlm.nih.gov", "doi.org", "cochrane.org"}
FACTCHECK = {
    "turnbackhoax.id", "cekfakta.com", "mafindo.or.id", "snopes.com", "factcheck.afp.com", "periksafakta.afp.com",
    "politifact.com", "factcheck.org", "fullfact.org", "leadstories.com",
}
MEDIA = {
    "antaranews.com", "kompas.com", "kompas.id", "tempo.co", "detik.com", "cnnindonesia.com", "liputan6.com", "tirto.id",
    "republika.co.id", "mediaindonesia.com", "bisnis.com", "kontan.co.id", "cnbcindonesia.com", "thejakartapost.com", "tvrinews.com",
    "rri.co.id", "katadata.co.id", "suara.com", "merdeka.com", "okezone.com", "sindonews.com", "jawapos.com", "kumparan.com",
    "beritasatu.com", "metrotvnews.com", "inews.id", "tribunnews.com", "viva.co.id", "idntimes.com",
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "afp.com", "theguardian.com", "nytimes.com", "aljazeera.com",
    "dw.com", "voaindonesia.com", "channelnewsasia.com", "straitstimes.com", "washingtonpost.com", "bloomberg.com",
}
SOCIAL = {
    "x.com", "twitter.com", "facebook.com", "instagram.com", "tiktok.com", "youtube.com", "youtu.be", "reddit.com",
    "threads.net", "threads.com", "t.me", "whatsapp.com", "quora.com", "kaskus.co.id", "medium.com", "blogspot.com", "wordpress.com",
}
WEIGHT = {"official": 1.0, "research": 0.9, "factcheck": 0.9, "media": 0.7, "reference": 0.35, "unknown": 0.3, "social": 0.0}
LABEL = {
    "official": "Lembaga resmi", "research": "Penelitian atau kampus", "factcheck": "Pemeriksa fakta", "media": "Media berita",
    "reference": "Ensiklopedia", "unknown": "Reputasi belum diketahui", "social": "Media sosial, hanya petunjuk",
}


def domain_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _in(domain: str, group: set[str]) -> bool:
    return any(domain == g or domain.endswith("." + g) for g in group)


def tier_of(url: str) -> str:
    d = domain_of(url)
    path = urlsplit(url).path.lower()
    if _in(d, SOCIAL):
        return "social"
    if _in(d, FACTCHECK):
        return "factcheck"
    if _in(d, MEDIA):
        if "cek-fakta" in path or "cekfakta" in d or "fact-check" in path or "cekfakta" in path:
            return "factcheck"
        return "media"
    if d.endswith(OFFICIAL_SUFFIX) or _in(d, OFFICIAL):
        return "official"
    if d.endswith(RESEARCH_SUFFIX) or _in(d, RESEARCH):
        return "research"
    if _in(d, {"wikipedia.org"}):
        return "reference"
    return "unknown"


def assess(url: str, publisher: str, author: str, dated: bool, outbound: list[str]) -> dict:
    tier = tier_of(url)
    primary = sorted({domain_of(u) for u in outbound if tier_of(u) in ("official", "research")})[:5]
    return {
        "label": LABEL[tier],
        "weight": WEIGHT[tier],
        "publisher_identified": bool(publisher) or tier not in ("unknown", "social"),
        "author_named": bool(author),
        "dated": dated,
        "cites_primary": primary,
    }


def cluster(items: list[tuple[str, str, list[float]]]) -> list[int]:
    """Kelompokkan sumber yang tidak independen.

    `items` berisi (domain, teks, embedding). Satu domain, atau teks yang nyaris sama
    (berita salinan), dihitung sebagai satu suara.
    """
    ids: list[int] = []
    for i, (dom, text, vec) in enumerate(items):
        found = None
        for j in range(i):
            dj, tj, vj = items[j]
            same_text = len(text) > 200 and len(tj) > 200 and cosine(vec, vj) > 0.93
            if dom == dj or same_text:
                found = ids[j]
                break
        ids.append(found if found is not None else (max(ids) + 1 if ids else 0))
    return ids

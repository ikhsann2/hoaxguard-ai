"""NLP dasar: tokenisasi, entitas, kemiripan, dan embedding.

Berjalan tanpa model besar. Bila LOCAL_ML=true dan requirements-ml.txt terpasang,
embedding memakai Sentence Transformers dan NLI memakai mDeBERTa multibahasa.
"""
import hashlib
import logging
import math
import re
from functools import lru_cache

from ..config import get_settings
from ..db import EMBED_DIM

log = logging.getLogger("hoaxguard.text")

STOP = set(
    """yang dan di ke dari untuk pada adalah ini itu dengan dalam akan telah sudah juga oleh karena atau tidak bisa ada
    sebagai para bahwa saat lebih secara antara hingga kepada serta agar bagi masih hanya dapat harus kami kita mereka ia dia
    anda saya nya lah pun sebuah suatu tersebut kata ujar menurut yaitu yakni jadi lagi baru sangat banyak setelah sebelum
    the a an of in on to is are was were and or that this it for with by as at from be has have had not
    faktanya salah video foto gambar narasi unggahan beredar""".split()
)
MONTHS = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
}
PLACES = set(
    """jakarta bandung surabaya medan makassar semarang yogyakarta palembang denpasar bali aceh padang pekanbaru jambi bengkulu
    lampung pontianak samarinda balikpapan banjarmasin manado palu kendari gorontalo mamuju ambon ternate jayapura papua mataram
    lombok kupang flores sulawesi kalimantan sumatera jawa maluku banten bogor depok tangerang bekasi cianjur garut malang solo
    surakarta indonesia malaysia singapura palestina israel gaza ukraina rusia china tiongkok jepang amerika""".split()
)
ORG_HINT = re.compile(
    r"\b(?:Kementerian|Kemen\w+|Badan|Dinas|Polda|Polres|Polri|TNI|KPK|BMKG|BNPB|BPBD|BPOM|WHO|PBB|Bank Indonesia|OJK|MUI|KPU|DPR|MPR|"
    r"Universitas|Rumah Sakit|RSUD|PT|Pemkot|Pemprov|Pemkab|Mahkamah|Istana)\b(?:\s+[A-Z][\w.-]+){0,4}"
)
DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+)?(?:%s)\s+\d{4}\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b" % "|".join(MONTHS), re.I
)
DEBUNK_RE = re.compile(r"\b(?:tidak benar|bukan fakta|hoaks|hoax|disinformasi|misinformasi|dibantah|membantah|klarifikasi)\b", re.I)


def stem(w: str) -> str:
    """Pemotongan imbuhan ringan, cukup untuk pencocokan (bukan stemmer linguistik)."""
    if len(w) > 6:
        w = re.sub(r"(?:nya|lah|kah|pun)$", "", w)
    if len(w) > 6:
        w = re.sub(r"^(?:meng|meny|men|mem|me|peng|peny|pen|pem|ber|ter|di|ke|se)", "", w)
    if len(w) > 6:
        w = re.sub(r"(?:kan|an|i)$", "", w)
    return w


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and (len(w) > 2 or w.isdigit())]


def keywords(text: str, n: int = 7) -> list[str]:
    """Kata penting dalam urutan aslinya: nama diri dan angka didahulukan."""
    words = re.findall(r"[A-Za-z0-9][\w-]*", text)
    score: dict[str, float] = {}
    for i, w in enumerate(words):
        low = w.lower()
        if low in STOP or len(w) < 3 and not w.isdigit():
            continue
        s = 1 + (1.5 if w[0].isupper() and i > 0 else 0) + (0.8 if low in PLACES else 0) + (0.6 if w.isdigit() else 0) + min(len(w), 12) / 24
        score[low] = max(score.get(low, 0), s)
    top = set(sorted(score, key=score.get, reverse=True)[:n])
    return [w for w in dict.fromkeys(w.lower() for w in words) if w in top]


def entities(text: str) -> dict[str, list[str]]:
    dates = list(dict.fromkeys(m.group(0) for m in DATE_RE.finditer(text)))
    orgs = list(dict.fromkeys(m.group(0).strip() for m in ORG_HINT.finditer(text)))
    places = list(dict.fromkeys(w for w in re.findall(r"\b[A-Z][a-z]+\b", text) if w.lower() in PLACES))
    people = []
    for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+(?:\s+[A-Z][a-z.]+){1,3}", text):
        name = m.group(0)
        parts = name.lower().split()
        if not any(p in PLACES or p in MONTHS or p in STOP for p in parts) and not any(name in o for o in orgs):
            people.append(name)
    return {"people": list(dict.fromkeys(people))[:8], "organizations": orgs[:8], "places": places[:8], "dates": dates[:8]}


def years(text: str) -> set[str]:
    return set(re.findall(r"\b(?:19|20)\d{2}\b", text))


# ---------- embedding ----------
@lru_cache
def _st_model():
    if not get_settings().LOCAL_ML:
        return None
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(get_settings().EMBEDDING_MODEL)
    except Exception as e:  # paket belum terpasang atau model gagal diunduh
        log.warning("Embedding semantik tidak aktif: %s", e)
        return None


def semantic_embeddings() -> bool:
    return _st_model() is not None


def _hash_embed(text: str) -> list[float]:
    vec = [0.0] * EMBED_DIM
    feats: list[tuple[str, float]] = []
    for t in tokens(text):
        feats.append((t, 1.0))
        padded = f"#{t}#"
        feats += [(padded[i:i + 4], 0.25) for i in range(max(len(padded) - 3, 0))]
    for f, w in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        vec[h % EMBED_DIM] += w if (h >> 40) & 1 else -w
    norm = math.sqrt(sum(v * v for v in vec)) or 1
    return [round(v / norm, 5) for v in vec]


def embed(texts: list[str], query: bool = False) -> list[list[float]]:
    model = _st_model()
    if model is None:
        return [_hash_embed(t) for t in texts]
    prefix = "query: " if query else "passage: "
    return [list(map(float, v)) for v in model.encode([prefix + t for t in texts], normalize_embeddings=True)]


def cosine(a: list[float], b: list[float]) -> float:
    return float(sum(x * y for x, y in zip(a, b)))


def coverage(claim: str, text: str) -> float:
    """Bagian kata penting klaim yang muncul di teks."""
    c = set(tokens(claim))
    return len(c & set(tokens(text))) / len(c) if c else 0.0


def topic_match(claim: str, title: str) -> float:
    """Kemiripan dua judul/klaim pendek, 0 sampai 1. Tahun yang berbeda menggugurkan kecocokan."""
    a, b = set(tokens(claim)), set(tokens(title))
    if not a or not b:
        return 0.0
    ya, yb = years(claim), years(title)
    if ya and yb and not ya & yb:
        return 0.0
    inter = len(a & b)
    if inter < 2:
        return 0.0
    return round(0.5 * inter / len(b) + 0.5 * (2 * inter / (len(a) + len(b))), 3)


def passages(text: str, size: int = 600) -> list[str]:
    out, buf = [], ""
    for s in re.split(r"(?<=[.!?])\s+|\n+", text):
        if len(buf) + len(s) > size and buf:
            out.append(buf.strip())
            buf = ""
        buf += s + " "
    if buf.strip():
        out.append(buf.strip())
    return out


def best_passages(claim: str, text: str, k: int = 3) -> list[tuple[float, str]]:
    """Hybrid search: gabungan kecocokan kata dan kemiripan vektor."""
    ps = passages(text)[:40]
    if not ps:
        return []
    q = embed([claim], query=True)[0]
    scored = [(round(0.5 * coverage(claim, p) + 0.5 * max(cosine(q, v), 0), 3), p) for p, v in zip(ps, embed(ps))]
    return sorted(scored, reverse=True)[:k]


# ---------- NLI lokal ----------
@lru_cache
def _nli_model():
    if not get_settings().LOCAL_ML:
        return None
    try:
        from transformers import pipeline

        return pipeline("text-classification", model=get_settings().NLI_MODEL, top_k=None)
    except Exception as e:
        log.warning("NLI lokal tidak aktif: %s", e)
        return None


def nli(claim: str, evidence: str) -> tuple[str, float] | None:
    """SUPPORT / CONTRADICT / NEUTRAL beserta skornya, atau None bila model tidak aktif."""
    model = _nli_model()
    if model is None:
        return None
    res = model({"text": evidence[:1500], "text_pair": claim}, truncation=True)
    res = res[0] if res and isinstance(res[0], list) else res
    best = max(res, key=lambda r: r["score"])
    label = {"entailment": "SUPPORT", "contradiction": "CONTRADICT"}.get(best["label"].lower(), "NEUTRAL")
    return (label, float(best["score"])) if best["score"] >= 0.7 else ("NEUTRAL", float(best["score"]))

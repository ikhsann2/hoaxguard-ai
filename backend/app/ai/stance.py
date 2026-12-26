"""Membandingkan klaim dengan bukti: mendukung, membantah, atau netral."""
import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from . import llm
from .research import Hit
from .text import DEBUNK_RE, best_passages, coverage, nli, tokens, topic_match

FACTCHECK_MATCH = 0.6
MEDIA_WORDS = re.compile(r"\b(?:video|foto|gambar|rekaman|tangkapan layar|poster)\b", re.I)


@dataclass
class Candidate:
    """Sumber yang sudah dibaca dan siap dibandingkan."""
    index: int
    hit: Hit
    text: str
    tier: str
    weight: float
    cluster: int


@dataclass
class Judgement:
    index: int
    stance: str
    weight: float
    quote: str
    explanation: str
    method: str
    context_issue: str = ""


@dataclass
class StanceResult:
    items: list[Judgement] = field(default_factory=list)
    method: str = "none"


class _Item(BaseModel):
    source: int = Field(description="Nomor sumber")
    stance: Literal["SUPPORT", "CONTRADICT", "NEUTRAL"]
    quote: str = Field(description="Kutipan persis dari sumber, 5-30 kata. Kosong bila NEUTRAL")
    explanation: str = Field(description="Satu kalimat alasan")
    context_issue: Literal["", "TIME", "PLACE", "EVENT"] = Field(
        "", description="Isi bila peristiwanya nyata tetapi waktu, tempat, atau kejadiannya berbeda dari klaim"
    )


class _Batch(BaseModel):
    items: list[_Item]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def quote_exists(quote: str, text: str) -> bool:
    """Kutipan LLM hanya diterima bila benar-benar ada di sumber."""
    q = _norm(quote)
    return len(q.split()) >= 3 and q in _norm(text)


def same_subject(claim: str, reviewed: str) -> bool:
    """Bantahan atas sebuah video atau foto tidak membantah peristiwanya sendiri."""
    return bool(MEDIA_WORDS.search(claim)) == bool(MEDIA_WORDS.search(reviewed))


def _from_factcheck(claim: str, c: Candidate) -> Judgement | None:
    """Cadangan tanpa LLM: pakai kesimpulan pemeriksa fakta bila judulnya nyaris sama dengan klaim."""
    if not c.hit.verdict or DEBUNK_RE.search(claim) or not same_subject(claim, f"{c.hit.title} {c.hit.reviewed_claim}"):
        return None
    if len(set(tokens(claim)) & set(tokens(f"{c.hit.title} {c.hit.reviewed_claim}"))) < 4:
        return None  # klaim terlalu umum untuk disamakan lewat judul saja
    m = max(topic_match(claim, c.hit.reviewed_claim or ""), topic_match(claim, re.sub(r"^\[[^\]]+\]\s*", "", c.hit.title)))
    if m < FACTCHECK_MATCH:
        return None
    label = c.hit.rating or c.hit.verdict
    if c.hit.verdict == "TRUE":
        return Judgement(c.index, "SUPPORT", c.weight * m, "", f"Pemeriksa fakta menilai klaim serupa: {label}.", "factcheck")
    return Judgement(
        c.index, "CONTRADICT", c.weight * min(1.0, m + 0.2), "", f"Klaim serupa sudah diperiksa dan dinilai: {label}.", "factcheck",
        "EVENT" if c.hit.verdict == "MISLEADING" else "",
    )


def judge(claim: str, candidates: list[Candidate]) -> StanceResult:
    res = StanceResult()
    todo: list[tuple[Candidate, str]] = []
    by_title: dict[int, Judgement] = {}
    has_llm = bool(llm.providers())
    for c in candidates:
        if c.tier == "social":
            continue  # viralitas bukan bukti
        fc = _from_factcheck(claim, c)
        if fc and not has_llm:
            res.items.append(fc)
            res.method = "factcheck"
            continue
        if fc:
            by_title[c.index] = fc  # dipakai hanya bila LLM gagal menjawab
        body = f"{c.hit.title}. {c.text or c.hit.snippet}"
        if coverage(claim, body) < 0.3:
            continue
        excerpt = "\n".join(p for _, p in best_passages(claim, body, 3))
        if excerpt:
            todo.append((c, excerpt))
    todo = sorted(todo, key=lambda t: (-t[0].weight, -coverage(claim, t[1])))[:12]
    if not todo:
        return res

    llm_items: dict[int, _Item] = {}
    prompt = (
        "Bandingkan KLAIM dengan setiap sumber. SUPPORT hanya bila sumber menyatakan hal yang sama, termasuk waktu, tempat, "
        "pelaku, dan angka. CONTRADICT bila sumber menyatakan hal yang bertentangan atau membantahnya. NEUTRAL bila sumber "
        "hanya membahas topik serupa atau tidak cukup jelas. Bantahan atas sebuah video atau foto tidak membantah peristiwanya "
        "kecuali klaimnya memang tentang video atau foto itu. Kutipan harus disalin persis.\n\nKLAIM:\n"
        + llm.data_block(claim, jenis="klaim") + "\n\n"
        + "\n\n".join(
            llm.data_block(ex, sumber=str(c.index), judul=c.hit.title, tanggal=f"{c.hit.published_at:%Y-%m-%d}" if c.hit.published_at else "tidak diketahui")
            for c, ex in todo
        )
    )
    try:
        batch, by = llm.ask(prompt, _Batch)
        llm_items = {i.source: i for i in batch.items}
        res.method = by
    except llm.LLMUnavailable:
        by = ""

    for c, excerpt in todo:
        item = llm_items.get(c.index)
        if not by and c.index in by_title:
            res.items.append(by_title[c.index])
            res.method = "factcheck"
            continue
        local = nli(claim, excerpt)
        stance, quote, why, issue, method = "NEUTRAL", "", "", "", ""
        if item:
            stance, why, issue, method = item.stance, item.explanation, item.context_issue, by
            if stance != "NEUTRAL":
                if quote_exists(item.quote, excerpt):
                    quote = item.quote
                else:
                    stance, why, issue = "NEUTRAL", "Kutipan pendukung tidak ditemukan di sumber, jadi tidak dihitung.", ""
        if local:
            if item and "NEUTRAL" not in (stance, local[0]) and stance != local[0]:
                stance, why, issue = "NEUTRAL", "Dua metode pembanding tidak sepakat, jadi tidak dihitung.", ""
            elif not item:
                stance, method = local[0], "nli"
                why = "Dinilai oleh model NLI lokal."
                quote = excerpt[:240] if stance != "NEUTRAL" else ""
                res.method = "nli"
        if not method:
            why = "Topiknya terkait, tetapi belum ada pembanding otomatis yang aktif untuk menilai isinya."
        res.items.append(Judgement(c.index, stance, c.weight if stance != "NEUTRAL" else 0, quote, why, method or "none", issue))
    return res

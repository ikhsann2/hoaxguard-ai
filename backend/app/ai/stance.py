"""Membandingkan klaim dengan bukti: mendukung, membantah, atau netral."""
import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from . import llm, reasoning
from .research import Hit
from .text import DEBUNK_RE, best_passages, coverage, tokens, topic_match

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
    trail: dict = field(default_factory=dict)  # suara tiap model, ditampilkan sebagai jejak penalaran


@dataclass
class StanceResult:
    items: list[Judgement] = field(default_factory=list)
    method: str = "none"


class _Item(BaseModel):
    source: int = Field(description="Nomor sumber")
    # Alasan ditulis sebelum sikap supaya model bernalar dulu, baru menyimpulkan.
    quote: str = Field(description="Kutipan persis dari sumber, 5-30 kata, yang paling menjawab klaim. Kosong bila tidak ada")
    explanation: str = Field(description="Satu kalimat: apa kata sumber, lalu cocok atau bedanya dengan klaim soal pelaku, waktu, tempat, dan angka")
    stance: Literal["SUPPORT", "CONTRADICT", "NEUTRAL"]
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


def _from_factcheck(claim: str, c: Candidate, same: bool | None = None) -> Judgement | None:
    """Pakai kesimpulan pemeriksa fakta bila klaim yang mereka periksa sama.

    `same` berasal dari model NLI: True bila maknanya sama walau kalimatnya beda.
    Tanpa model itu, judulnya harus nyaris sama kata demi kata.
    """
    if not c.hit.verdict or DEBUNK_RE.search(claim) or not same_subject(claim, f"{c.hit.title} {c.hit.reviewed_claim}"):
        return None
    m = max(topic_match(claim, c.hit.reviewed_claim or ""), topic_match(claim, _plain_title(c.hit)))
    if m < FACTCHECK_MATCH or len(set(tokens(claim)) & set(tokens(f"{c.hit.title} {c.hit.reviewed_claim}"))) < 4:
        if not same:
            return None  # klaim terlalu umum untuk disamakan lewat judul saja
        m = 0.8
    label = c.hit.rating or c.hit.verdict
    if c.hit.verdict == "TRUE":
        return Judgement(c.index, "SUPPORT", c.weight * m, "", f"Pemeriksa fakta menilai klaim serupa: {label}.", "factcheck")
    return Judgement(
        c.index, "CONTRADICT", c.weight * min(1.0, m + 0.2), "", f"Klaim serupa sudah diperiksa dan dinilai: {label}.", "factcheck",
        "EVENT" if c.hit.verdict == "MISLEADING" else "",
    )


def _plain_title(h: Hit) -> str:
    return re.sub(r"^\[[^\]]+\]\s*", "", h.title)


def judge(claim: str, candidates: list[Candidate]) -> StanceResult:
    res = StanceResult()
    todo: list[tuple[Candidate, str, str]] = []
    by_title: dict[int, Judgement] = {}
    has_llm = bool(llm.providers())
    pool = [c for c in candidates if c.tier != "social"]  # viralitas bukan bukti
    checked = [c for c in pool if c.hit.verdict]
    same = dict(zip((c.index for c in checked), reasoning.same_claims(claim, [c.hit.reviewed_claim or _plain_title(c.hit) for c in checked])))
    for c in pool:
        fc = _from_factcheck(claim, c, same.get(c.index))
        if fc:
            fc.trail = {"factcheck": fc.stance}
            by_title[c.index] = fc
            if not has_llm:
                res.items.append(fc)
                res.method = "factcheck"
                continue
        body = f"{c.hit.title}. {c.text or c.hit.snippet}"
        if coverage(claim, body) < 0.3:
            continue
        excerpt = "\n".join(p for _, p in best_passages(claim, body, 3))
        if excerpt:
            todo.append((c, excerpt, body))
    todo = sorted(todo, key=lambda t: (-t[0].weight, -coverage(claim, t[1])))[:12]
    if not todo:
        return res

    by, llm_items = _ask_llm(claim, todo)
    opinions = reasoning.read_sources(claim, [body for _, _, body in todo]) or [None] * len(todo)
    if by or opinions[0]:
        res.method = "+".join(filter(None, [by, "nli" if opinions[0] else ""]))
    for (c, excerpt, _), op in zip(todo, opinions):
        item = llm_items.get(c.index)
        if not item and c.index in by_title:
            res.items.append(by_title[c.index])  # LLM tidak menjawab, kesimpulan pemeriksa fakta dipakai
            res.method = res.method or "factcheck"
            continue
        if op and op.label == "SUPPORT" and c.tier == "factcheck" and c.hit.verdict != "TRUE":
            op = reasoning.Opinion(score=op.score, note="Artikel cek fakta mengulang kabarnya untuk diperiksa, bukan mendukungnya.")
        res.items.append(_weigh(c, item, by, op, excerpt))
    return res


def _ask_llm(claim: str, todo: list[tuple[Candidate, str, str]]) -> tuple[str, dict[int, _Item]]:
    prompt = (
        "Bandingkan KLAIM dengan setiap sumber. Untuk tiap sumber, cari dulu kalimat yang paling menjawab klaim, jelaskan cocok atau "
        "bedanya, baru tentukan sikapnya. SUPPORT hanya bila sumber menyatakan hal yang sama, termasuk waktu, tempat, pelaku, dan "
        "angka. CONTRADICT bila sumber menyatakan hal yang bertentangan atau membantahnya. NEUTRAL bila sumber hanya membahas topik "
        "serupa atau tidak cukup jelas. Sumber yang sekadar mengutip kabar yang beredar tidak berarti mendukungnya. Bantahan atas "
        "sebuah video atau foto tidak membantah peristiwanya kecuali klaimnya memang tentang video atau foto itu. Kutipan harus "
        "disalin persis.\n\nKLAIM:\n" + llm.data_block(claim, jenis="klaim") + "\n\n"
        + "\n\n".join(
            llm.data_block(ex, sumber=str(c.index), judul=c.hit.title, tanggal=f"{c.hit.published_at:%Y-%m-%d}" if c.hit.published_at else "tidak diketahui")
            for c, ex, _ in todo
        )
    )
    try:
        batch, by = llm.ask(prompt, _Batch)
        return by, {i.source: i for i in batch.items}
    except llm.LLMUnavailable:
        return "", {}


def _weigh(c: Candidate, item: _Item | None, by: str, op: reasoning.Opinion | None, excerpt: str) -> Judgement:
    vote, quote, why, issue = None, "", "", ""
    if item:
        vote, why, issue = item.stance, item.explanation, item.context_issue
        if vote != "NEUTRAL":
            if quote_exists(item.quote, excerpt):
                quote = item.quote
            else:
                vote, why, issue = "NEUTRAL", "Kutipan pendukung tidak ditemukan di sumber, jadi tidak dihitung.", ""
    stance, note = reasoning.combine(vote, op)
    weight, method = c.weight, by if item else ""
    if vote and op and stance == vote == op.label:
        method = f"{by}+nli"
    elif not item and op:
        method, quote, why = "nli", op.quote if stance != "NEUTRAL" else "", note
        weight *= reasoning.ALONE_WEIGHT
    elif stance != vote and vote:
        why, quote, issue = note, "", ""
    if not method:
        why = "Topiknya terkait, tetapi belum ada pembanding otomatis yang aktif untuk menilai isinya."
    trail = {"llm": vote if item else None, "nli": op.label if op else None, "note": note}
    return Judgement(c.index, stance, weight if stance != "NEUTRAL" else 0, quote[:400], why, method or "none", issue, trail)

"""Pemecahan berita menjadi klaim faktual yang bisa diperiksa satu per satu."""
import re

from pydantic import BaseModel, Field

from . import llm
from .text import MONTHS, PLACES, entities, keywords, tokens


class ClaimOut(BaseModel):
    text: str = Field(description="Satu klaim faktual yang berdiri sendiri, setia pada isi berita")
    central: bool = Field(description="true bila klaim ini inti berita")
    queries: list[str] = Field(default_factory=list, description="2-3 kueri pencarian singkat dengan variasi kata")
    people: list[str] = Field(default_factory=list)
    organizations: list[str] = Field(default_factory=list)
    places: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)


class ClaimSet(BaseModel):
    title: str = Field(description="Judul ringkas berita, maksimal 12 kata")
    claims: list[ClaimOut]


FACT_HINT = re.compile(
    r"\d|\b(?:meninggal|tewas|terjadi|mengumumkan|menetapkan|resmi|akan|telah|dibuka|ditutup|ditangkap|naik|turun|gratis|menyebabkan|"
    r"terbukti|menemukan|melarang|mewajibkan|memberikan|dibagikan|banjir|gempa|terbakar|dipecat|mundur|menang|kalah)\b",
    re.I,
)
NOISE = re.compile(r"^(?:sebarkan|bagikan|share|viralkan|tolong|mohon|info penting|klik|follow|subscribe|baca juga)\b", re.I)


def _heuristic(text: str, limit: int) -> ClaimSet:
    """Tanpa LLM: pilih kalimat yang paling mirip pernyataan fakta."""
    sents = [re.sub(r"\s+", " ", s).strip(" -*•\"'") for s in re.split(r"(?<=[.!?])\s+|\n+", text)]
    sents = [s for s in sents if 20 <= len(s) <= 400 and not NOISE.match(s) and not s.endswith("?")]
    if not sents:
        sents = [re.sub(r"\s+", " ", text).strip()[:400]]
    scored = []
    for i, s in enumerate(sents):
        low = s.lower()
        score = 2.0 / (i + 1) + 1.0 * bool(FACT_HINT.search(s)) + 0.6 * any(p in low.split() for p in PLACES)
        score += 0.4 * any(m in low for m in MONTHS) + 0.5 * bool(re.search(r"(?<!^)\b[A-Z][a-z]+", s))
        scored.append((score, i, s))
    picked = sorted(sorted(scored, reverse=True)[:limit], key=lambda x: x[1])
    best = max(picked)[1]
    out = []
    for _, i, s in picked:
        e = entities(s)
        kw = keywords(s, 8)
        out.append(ClaimOut(text=s, central=i == best, queries=[" ".join(kw[:6]), " ".join(kw[:4])], **e))
    return ClaimSet(title=" ".join(sents[0].split()[:12]), claims=out)


def extract(text: str, limit: int) -> tuple[ClaimSet, str]:
    prompt = (
        f"Uraikan berita berikut menjadi paling banyak {limit} klaim faktual independen, urut dari yang paling penting. "
        "Lewati opini, ajakan menyebarkan, dan pertanyaan. Jangan mengubah angka, nama, tempat, atau waktu. "
        "Tandai tepat satu klaim sebagai central.\n\n" + llm.data_block(text[:12000], jenis="berita")
    )
    try:
        res, by = llm.ask(prompt, ClaimSet)
        # buang klaim yang tidak berpijak pada teks asli
        src = set(tokens(text))
        res.claims = [c for c in res.claims if len(set(tokens(c.text)) & src) >= 0.5 * max(len(set(tokens(c.text))), 1)][:limit]
        if res.claims:
            if not any(c.central for c in res.claims):
                res.claims[0].central = True
            for c in res.claims:
                c.queries = [q for q in c.queries if q.strip()][:3] or [" ".join(keywords(c.text, 6))]
            return res, by
    except llm.LLMUnavailable:
        pass
    return _heuristic(text, limit), "heuristik"

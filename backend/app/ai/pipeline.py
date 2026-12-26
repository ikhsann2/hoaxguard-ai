"""Alur verifikasi dari berita masuk sampai laporan tersimpan.

Setiap langkah ditulis ke database saat benar-benar mulai dan selesai, sehingga
tampilan progres di frontend selalu mencerminkan proses nyata.
"""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import select

from ..config import get_settings
from ..db import service_session
from ..models import Analysis, Claim, Evidence, ImageAnalysis, Source, SubmittedNews, now
from . import claims as claims_mod
from . import credibility, deep, images, llm, research
from .decision import ClaimVerdict, decide, decide_claim
from .fetcher import Article, FetchError, fetch_article
from .research import Hit
from .stance import Candidate, judge
from .text import coverage, embed, entities, hash_embed, topic_match

log = logging.getLogger("hoaxguard.pipeline")

STEPS = [
    ("read", "Membaca berita"), ("claims", "Mengekstrak klaim"), ("search", "Mencari referensi di web"),
    ("factcheck", "Memeriksa arsip pemeriksa fakta"), ("sources", "Membaca dan menilai sumber"),
    ("social", "Melihat peredaran di media sosial"), ("compare", "Menalar dan membandingkan bukti"), ("decide", "Menyusun hasil"),
]


class UserFacingError(Exception):
    """Galat yang pesannya aman dan berguna untuk ditampilkan ke pengguna."""


class Progress:
    def __init__(self, analysis_id: str):
        self.id = analysis_id
        self.steps = [{"key": k, "label": label, "state": "waiting", "detail": ""} for k, label in STEPS]

    def _save(self) -> None:
        with service_session() as db:
            a = db.get(Analysis, self.id)
            if a:
                a.steps = [dict(s) for s in self.steps]
                db.commit()

    def set(self, key: str, state: str, detail: str = "") -> None:
        for s in self.steps:
            if s["key"] == key:
                s["state"], s["detail"] = state, detail
        self._save()


def _summary(checks: list[dict]) -> str:
    ok = [c for c in checks if c["state"] == "ok"]
    off = sum(c["state"] == "inactive" for c in checks)
    bad = [c["label"] for c in checks if c["state"] == "failed"]
    parts = [f"{sum(c['count'] for c in ok)} hasil dari {', '.join(c['label'] for c in ok)}" if ok else "Tidak ada layanan yang menjawab"]
    if bad:
        parts.append(f"gagal: {', '.join(bad)}")
    if off:
        parts.append(f"{off} layanan belum diaktifkan")
    return "; ".join(parts)


def _read_input(news: SubmittedNews) -> tuple[str, Article | None, images.ImageReport | None]:
    if news.kind == "url":
        try:
            art = fetch_article(news.url)
        except FetchError as e:
            raise UserFacingError(f"{e} Kamu bisa menyalin isi beritanya ke mode teks.") from e
        if len(art.text) < 80:
            raise UserFacingError("Isi artikel tidak terbaca dari alamat ini. Salin isi beritanya ke mode teks.")
        return f"{art.title}. {art.text}"[:15000], art, None
    if news.kind == "image":
        data = (get_settings().DATA_DIR / "uploads" / Path(news.image_path).name).read_bytes()
        rep = images.inspect(data)
        text = f"{news.body}\n{rep.ocr_text}".strip()
        if len(text) < 15:
            raise UserFacingError(
                "Teks di gambar tidak terbaca. Tambahkan keterangan yang menyertai gambar, atau minta admin mengaktifkan layanan pembaca gambar."
            )
        return text[:15000], None, rep
    return news.body, None, None


def _rank_hits(hits: list[Hit], claim_texts: list[str], limit: int) -> list[Hit]:
    def score(h: Hit) -> float:
        body = f"{h.title} {h.snippet} {h.reviewed_claim}"
        rel = max(max(coverage(c, body), topic_match(c, h.reviewed_claim or h.title)) for c in claim_texts)
        return rel + 0.35 * credibility.WEIGHT[credibility.tier_of(h.url)] + 0.2 * bool(h.verdict)

    ranked = sorted(((score(h), i, h) for i, h in enumerate(hits)), key=lambda t: (-t[0], t[1]))
    out, per_domain = [], {}
    for s, _, h in ranked:
        d = credibility.domain_of(h.url)
        if s < 0.45 or per_domain.get(d, 0) >= 3:
            continue
        per_domain[d] = per_domain.get(d, 0) + 1
        out.append(h)
        if len(out) >= limit:
            break
    return out


def _recall(db, vec: list[float], analysis_id: str, k: int = 5) -> list[Source]:
    """RAG lintas analisis: cari halaman publik yang pernah dibaca. Hanya di PostgreSQL + pgvector."""
    if db.bind.dialect.name != "postgresql":
        return []
    dist = Source.embedding.op("<=>")(vec)
    q = (
        select(Source)
        .where(Source.embedding.is_not(None), Source.analysis_id != analysis_id, Source.provider.not_in(["youtube", "x", "reddit"]))
        .order_by(dist).limit(k)
    )
    return list(db.scalars(q))


def run(analysis_id: str) -> None:
    p = Progress(analysis_id)
    with service_session() as db:
        a = db.get(Analysis, analysis_id)
        news, limits, user_id = a.news, a.limits, a.user_id
        a.state = "running"
        db.commit()

    # 1. baca
    p.set("read", "running")
    text, article, img = _read_input(news)
    p.set("read", "done", f"{len(text.split())} kata terbaca")

    # 2. klaim
    p.set("claims", "running")
    cs, claim_method = claims_mod.extract(text, int(limits.get("max_claims", 2)))
    claim_texts = [c.text for c in cs.claims]
    p.set("claims", "done", f"{len(claim_texts)} klaim ditemukan")

    # 3-4. riset
    queries = [q for c in cs.claims for q in c.queries]
    central = next(c for c in cs.claims if c.central)
    if len(claim_texts[0]) <= 160:
        queries.insert(0, central.text)
    queries = list(dict.fromkeys(q.strip() for q in queries if q.strip()))[:6]
    fc_queries = list(dict.fromkeys([" ".join(q.split()[:6]) for q in queries[1:] or queries]))[:4]
    p.set("search", "running")
    web = research.search("web", queries)
    p.set("search", "done" if any(c["state"] == "ok" for c in web.checks) else "failed", _summary(web.checks))
    p.set("factcheck", "running")
    fc = research.search("factcheck", fc_queries)
    p.set("factcheck", "done" if any(c["state"] == "ok" for c in fc.checks) else "failed", _summary(fc.checks))

    # 5. baca dan nilai sumber
    p.set("sources", "running")
    own = credibility.domain_of(news.url) if news.url else ""
    pool = [h for h in fc.hits + web.hits if not own or credibility.domain_of(h.url) != own]
    with service_session() as db:
        for s in _recall(db, embed([central.text], query=True)[0], analysis_id):
            if all(h.url != s.url for h in pool):
                pool.append(Hit(s.provider, s.title, s.url, s.excerpt, s.publisher, s.published_at, s.rating, research.read_rating(s.rating)))
    picked = _rank_hits(pool, claim_texts, int(limits.get("max_sources", 8)))

    def read(h: Hit) -> Article:
        try:
            return fetch_article(h.url)
        except (FetchError, ValueError):
            return Article(url=h.url)

    with ThreadPoolExecutor(6) as ex:
        arts = list(ex.map(read, picked))
    opened = sum(bool(x.text) for x in arts)
    bodies = [x.text or h.snippet or h.title for x, h in zip(arts, picked)]
    vecs = embed([f"{h.title}. {b[:1500]}" for h, b in zip(picked, bodies)])
    # Berita salinan dikenali dari kemiripan tulisan, bukan makna. Dua liputan berbeda tentang hal yang sama tetap dua sumber.
    clusters = credibility.cluster([(credibility.domain_of(h.url), b, hash_embed(f"{h.title}. {b[:1500]}")) for h, b in zip(picked, bodies)])
    cands, rows = [], []
    for i, (h, x, body, vec, cl) in enumerate(zip(picked, arts, bodies, vecs, clusters)):
        h.published_at = h.published_at or x.published_at
        cred = credibility.assess(h.url, h.publisher or x.publisher, x.author, bool(h.published_at), x.outbound)
        tier = credibility.tier_of(h.url)
        cands.append(Candidate(i, h, x.text, tier, cred["weight"], cl))
        rows.append(
            Source(
                analysis_id=analysis_id, user_id=user_id, provider=h.provider, title=(h.title or x.title or h.url)[:500],
                publisher=(h.publisher or x.publisher or credibility.domain_of(h.url))[:200], domain=credibility.domain_of(h.url)[:200], url=h.url,
                published_at=h.published_at, tier=tier, credibility=cred, excerpt=(h.snippet or body)[:400], rating=h.rating[:200], cluster=cl, embedding=vec,
            )
        )
    p.set("sources", "done", f"{opened} dari {len(picked)} halaman berhasil dibaca, {len(set(clusters))} sumber independen")

    # 6. media sosial
    p.set("social", "running")
    soc = research.search("social", queries[:1])
    social_state = {c["state"] for c in soc.checks}
    p.set("social", "done" if "ok" in social_state else "skipped" if social_state == {"inactive"} else "failed", _summary(soc.checks))
    social = [
        {"platform": h.provider, "title": h.title, "url": h.url, "account": h.publisher, "published_at": h.published_at.isoformat() + "Z" if h.published_at else None}
        for h in soc.hits if max(coverage(c, f"{h.title} {h.snippet}") for c in claim_texts) >= 0.4
    ][:8]

    # 7. bandingkan
    p.set("compare", "running")
    judged = [judge(c, cands) for c in claim_texts]
    tiers = {c.index: c.tier for c in cands}
    cl_map = {c.index: c.cluster for c in cands}
    verdicts: list[ClaimVerdict] = [decide_claim(j.items, tiers, cl_map) for j in judged]
    decisive = sum(i.stance != "NEUTRAL" for j in judged for i in j.items)
    models = [n for n, on in (("Gemini atau Claude", bool(llm.providers())), ("mDeBERTa", deep.nli_ready())) if on]
    p.set("compare", "done", f"{decisive} bukti yang mendukung atau membantah" + (f", dinilai oleh {' dan '.join(models)}" if models else ""))

    # 8. putuskan
    p.set("decide", "running")
    main_v = next(v for v, c in zip(verdicts, cs.claims) if c.central)
    img_v = img_why = None
    if img:
        img_v, img_why = images.verdict(img, text, news.created_at, main_v.status == "SUPPORTED")
    checks = web.checks + fc.checks + soc.checks + (img.checks if img else [])
    comparator = "llm" if llm.providers() else "nli" if deep.nli_ready() else "none"
    ok = sum(c["state"] == "ok" for c in checks)
    completeness = round(0.6 * ok / len(checks) + 0.2 * min(opened / 5, 1) + 0.2 * (comparator != "none"), 2)
    d = decide([(c.central, v) for c, v in zip(cs.claims, verdicts)], img_v, completeness, {"sources": len(picked), "clusters": len(set(clusters))})

    limitations = []
    if comparator == "none":
        limitations.append("Pembanding isi (Gemini atau Claude) belum aktif, jadi hanya kecocokan dengan arsip pemeriksa fakta yang bisa dinilai.")
    failed = [c["label"] for c in checks if c["state"] == "failed"]
    if failed:
        limitations.append(f"Layanan ini tidak menjawab saat pemeriksaan: {', '.join(failed)}.")
    inactive = [c["label"] for c in checks if c["state"] == "inactive"]
    if inactive:
        limitations.append(f"Belum diaktifkan: {', '.join(inactive)}.")
    if not picked:
        limitations.append("Tidak ada sumber relevan yang ditemukan. Itu bukan bukti bahwa beritanya salah.")
    if any(re.search(r"judi|obat|vaksin|kanker|diabetes", c, re.I) for c in claim_texts):
        limitations.append("Untuk keputusan kesehatan, tetap tanyakan kepada tenaga medis.")

    dates = sorted(s.published_at for s in rows if s.published_at)
    ents = entities(text)
    context = {
        "claimed_dates": list(dict.fromkeys(sum((c.dates for c in cs.claims), []) or ents["dates"])),
        "claimed_places": list(dict.fromkeys(sum((c.places for c in cs.claims), []) or ents["places"])),
        "oldest_source": dates[0].isoformat() + "Z" if dates else None,
        "newest_source": dates[-1].isoformat() + "Z" if dates else None,
        "issues": sorted({i.context_issue for j in judged for i in j.items if i.context_issue}),
        "social": social,
        "methods": {
            "claims": claim_method, "comparison": sorted({j.method for j in judged if j.method != "none"}) or ["none"],
            "embedding": "semantik" if deep.embed_ready() else "leksikal",
        },
    }
    if article:
        context["article"] = {
            "publisher": article.publisher or own, "author": article.author, "tier": credibility.LABEL[credibility.tier_of(news.url)],
            "published_at": article.published_at.isoformat() + "Z" if article.published_at else None,
        }

    with service_session() as db:
        a = db.get(Analysis, analysis_id)
        if a is None:
            return  # dihapus pengguna saat proses berjalan
        db.add_all(rows)
        db.flush()
        # Suara tiap model per sumber, supaya pembaca bisa menelusuri cara sistem sampai ke kesimpulan.
        context["reasoning"] = [
            [{"source_id": rows[i.index].id, "final": i.stance, **i.trail} for i in j.items if i.trail] for j in judged
        ]
        for pos, (c, v, j) in enumerate(zip(cs.claims, verdicts, judged)):
            row = Claim(
                analysis_id=analysis_id, user_id=user_id, position=pos, text=c.text, central=c.central, status=v.status, explanation=v.explanation,
                entities={"people": c.people, "organizations": c.organizations, "places": c.places, "dates": c.dates},
            )
            db.add(row)
            db.flush()
            for i in j.items:
                db.add(Evidence(claim_id=row.id, source_id=rows[i.index].id, user_id=user_id, stance=i.stance, weight=i.weight, quote=i.quote[:400], explanation=i.explanation[:600], method=i.method))
                if i.stance != "NEUTRAL" or not rows[i.index].relevance:
                    rows[i.index].relevance = i.explanation[:600]
        if img:
            db.add(ImageAnalysis(
                analysis_id=analysis_id, user_id=user_id, verdict=img_v, explanation=img_why, width=img.width, height=img.height, format=img.format,
                phash=img.phash, exif=img.exif, ocr_text=img.ocr_text[:8000], ocr_method=img.ocr_method, description=img.description,
                web_matches=img.web_matches, indicators=img.indicators,
            ))
        a.news.title = (article.title if article else cs.title)[:300] or claim_texts[0][:120]
        a.verification_status, a.confidence_level, a.raw_score = d.status, d.level, d.raw_score
        a.confidence_score, a.evidence_strength = d.confidence_score, d.strength
        a.completeness = {"score": completeness, "checks": checks, "opened": opened, "sources": len(picked), "independent": len(set(clusters))}
        a.reasons = d.reasons + [f"Klaim utama: {main_v.explanation}"]
        a.summary = _write_summary(d.status, central.text, main_v, len(picked), len(set(clusters)))
        a.context, a.limitations, a.recommendation, a.features = context, limitations, d.recommendation, d.features
        for s in p.steps:
            if s["key"] == "decide":
                s["state"], s["detail"] = "done", ""
        a.steps = [dict(s) for s in p.steps]
        a.state, a.finished_at = "done", now()
        db.commit()


def _write_summary(status: str, claim: str, v: ClaimVerdict, n: int, indep: int) -> str:
    short = claim if len(claim) <= 180 else claim[:177].rsplit(" ", 1)[0] + "..."
    head = {
        "TRUE": "didukung oleh bukti dari beberapa sumber independen",
        "FALSE": "dibantah oleh bukti yang ditemukan",
        "MISLEADING": "memuat unsur nyata, tetapi konteksnya tidak sesuai",
        "MIXED": "bercampur dengan klaim lain: sebagian didukung bukti dan sebagian dibantah",
        "UNVERIFIED": "belum bisa dipastikan dengan bukti yang tersedia",
    }[status]
    return f"Klaim “{short}” {head}. {v.explanation} Pemeriksaan membaca {n} sumber relevan dari {indep} penerbit independen."

"""Penalaran bukti: menggabungkan model NLI (mDeBERTa) dengan LLM.

Kedua model menilai setiap sumber secara terpisah. Suaranya digabung dengan aturan
yang memilih diam saat ragu:

1. Keduanya sepakat           -> bukti dipakai.
2. Keduanya bertentangan      -> bukti tidak dipakai.
3. LLM yakin, NLI netral      -> dipakai, karena kutipan LLM sudah dicek ke sumbernya.
4. LLM netral, NLI yakin      -> tidak dipakai, LLM melihat konteks lebih luas.
5. LLM tidak menjawab         -> NLI boleh menilai sendiri dengan syarat lebih ketat.
"""
import re
from dataclasses import dataclass

from . import deep
from .text import DEBUNK_RE, coverage, tokens, windows, years

# Ambang dipilih dari 400 contoh validasi IndoNLI, lalu dicek di 400 contoh uji yang terpisah.
# Model ini jauh lebih tepat saat membantah daripada saat mendukung, jadi ambangnya dibedakan.
SPEAK = {"SUPPORT": 0.70, "CONTRADICT": 0.50}   # batas bersuara, termasuk menahan suara LLM
ALONE = {"SUPPORT": 0.80, "CONTRADICT": 0.70}   # batas saat NLI menilai sendirian
SAME = 0.70     # batas dua klaim dianggap sama (diuji dua arah)
ALONE_WEIGHT = 0.9

# Artikel cek fakta sering mengutip hoaksnya dulu. Kalimat seperti ini bukan pernyataan sumber.
REPORTED = re.compile(
    r"\b(?:beredar|unggahan|mengunggah|diunggah|narasi|klaim|mengklaim|diklaim|pesan berantai|viral|isu|rumor|kabarnya|konon|dikabarkan|"
    r"disebut-sebut|tangkapan layar|akun|warganet|tudingan|menuding|dugaan|diduga)\b", re.I,
)
MONTH_NAMES = "januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember"


@dataclass
class Opinion:
    """Kesimpulan NLI atas satu sumber setelah semua pagar diperiksa."""
    label: str = "NEUTRAL"
    score: float = 0.0
    quote: str = ""
    note: str = ""


def numbers(text: str) -> set[str]:
    """Angka yang dinormalkan: 3.000.000 menjadi 3000000, 12,50 menjadi 12.5."""
    out = set()
    for n in re.findall(r"\d+(?:[.,]\d+)*", text):
        n = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", n).replace(",", ".")
        out.add(n.rstrip("0").rstrip(".") if "." in n else n.lstrip("0") or "0")
    return out


def details_missing(claim: str, evidence: str) -> str:
    """Model bahasa sering melewatkan beda angka dan bulan, jadi keduanya dicek langsung."""
    miss = numbers(claim) - numbers(evidence)
    if miss:
        return f"angka {', '.join(sorted(miss))} tidak ada di sumber"
    months = {m.lower() for m in re.findall(rf"\b(?:{MONTH_NAMES})\b", claim, re.I)}
    gone = [m for m in months if m not in evidence.lower()]
    return f"bulan {', '.join(sorted(gone))} tidak ada di sumber" if gone else ""


def _reported(sentence: str) -> bool:
    return bool(REPORTED.search(sentence))


def read_sources(claim: str, texts: list[str]) -> list[Opinion] | None:
    """Nilai banyak sumber sekaligus. None bila model NLI tidak aktif."""
    if not deep.nli_ready() or not texts:
        return None
    parts = [windows(claim, t, 6) for t in texts]
    votes = deep.nli([(w, claim) for ws in parts for w in ws]) if any(parts) else []
    out, k = [], 0
    for text, ws in zip(texts, parts):
        out.append(_opinion(claim, text, list(zip(ws, votes[k:k + len(ws)]))))
        k += len(ws)
    return out


def _opinion(claim: str, text: str, votes: list) -> Opinion:
    sup = max((v for v in votes if not _reported(v[0]) and not DEBUNK_RE.search(v[0])), key=lambda v: v[1].support, default=None)
    # Bantahan hanya masuk akal bila kalimatnya memang membahas hal yang sama.
    con = max((v for v in votes if coverage(claim, v[0]) >= 0.4), key=lambda v: v[1].contradict, default=None)
    s = sup[1].support if sup else 0.0
    c = con[1].contradict if con else 0.0
    if s < SPEAK["SUPPORT"] and c < SPEAK["CONTRADICT"]:
        return Opinion(score=round(max(s, c), 3), note="Tidak ada kalimat yang jelas menjawab klaim ini.")
    if s >= SPEAK["SUPPORT"] and c >= SPEAK["CONTRADICT"]:
        return Opinion(score=round(max(s, c), 3), note="Isi sumber memuat dua arah yang berbeda.")
    if s >= SPEAK["SUPPORT"]:
        miss = details_missing(claim, text)
        if miss:
            return Opinion(score=round(s, 3), note=f"Isinya mirip, tetapi {miss}.")
        return Opinion("SUPPORT", round(s, 3), sup[0])
    if DEBUNK_RE.search(claim):
        return Opinion(score=round(c, 3), note="Klaimnya sendiri sudah berupa bantahan, jadi arah penilaian tidak dipakai.")
    return Opinion("CONTRADICT", round(c, 3), con[0])


def same_claims(claim: str, others: list[str]) -> list[bool | None]:
    """Apakah klaim yang sudah diperiksa pihak lain bermakna sama? Diuji dua arah."""
    if not deep.nli_ready():
        return [None] * len(others)
    ask = [i for i, o in enumerate(others) if o.strip()]
    votes = deep.nli([p for i in ask for p in ((others[i], claim), (claim, others[i]))]) if ask else []
    out: list[bool | None] = [None] * len(others)
    for n, i in enumerate(ask):
        o = others[i]
        differ = years(claim) and years(o) and not years(claim) & years(o)
        out[i] = bool(
            min(votes[2 * n].support, votes[2 * n + 1].support) >= SAME and not differ
            and bool(DEBUNK_RE.search(claim)) == bool(DEBUNK_RE.search(o)) and len(set(tokens(claim)) & set(tokens(o))) >= 2
        )
    return out


def combine(llm_stance: str | None, op: Opinion | None) -> tuple[str, str]:
    """Gabungkan dua suara menjadi (sikap akhir, catatan)."""
    if op is None:
        return llm_stance or "NEUTRAL", ""
    if llm_stance is None:
        if op.label != "NEUTRAL" and op.score >= ALONE[op.label]:
            return op.label, "Dinilai oleh model NLI saja karena model utama tidak menjawab."
        return "NEUTRAL", op.note or "Model NLI kurang yakin, jadi tidak dihitung."
    if llm_stance == "NEUTRAL":
        return "NEUTRAL", "" if op.label == "NEUTRAL" else "Hanya satu model yang yakin, jadi tidak dihitung."
    if op.label == "NEUTRAL":
        return llm_stance, "Kutipannya terbukti ada di sumber. Model kedua tidak berpendapat."
    if op.label == llm_stance:
        return llm_stance, "Dua model sepakat."
    return "NEUTRAL", "Dua model tidak sepakat, jadi tidak dihitung."

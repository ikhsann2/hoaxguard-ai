"""AI Decision Engine.

Aturan transparan yang hanya melihat bukti tercatat. Bila bukti kurang, hasilnya
UNVERIFIED. Tidak ada jalur yang menghasilkan TRUE atau FALSE tanpa sumber.
"""
import json
from dataclasses import dataclass, field

from ..config import get_settings
from .stance import Judgement

STRONG_TIERS = {"official", "research", "factcheck"}


@dataclass
class ClaimVerdict:
    status: str  # SUPPORTED | CONTRADICTED | MISLEADING | CONFLICTING | INSUFFICIENT
    explanation: str
    support: float = 0
    contradict: float = 0
    support_n: int = 0
    contradict_n: int = 0
    strong: bool = False


def _side(items: list[Judgement], tiers: dict[int, str], clusters: dict[int, int], stance: str):
    """Satu kelompok sumber yang tidak independen hanya dihitung sekali, dengan bobot tertinggi."""
    best: dict[int, float] = {}
    strong = False
    for j in items:
        if j.stance == stance:
            c = clusters[j.index]
            best[c] = max(best.get(c, 0), j.weight)
            # Penilaian NLI tanpa LLM tidak pernah cukup kuat untuk memutuskan sendirian.
            strong = strong or tiers[j.index] in STRONG_TIERS and j.weight >= 0.65 and j.method != "nli"
    return sum(best.values()), len(best), strong


def decide_claim(items: list[Judgement], tiers: dict[int, str], clusters: dict[int, int]) -> ClaimVerdict:
    s, sn, s_strong = _side(items, tiers, clusters, "SUPPORT")
    c, cn, c_strong = _side(items, tiers, clusters, "CONTRADICT")
    base = dict(support=round(s, 2), contradict=round(c, 2), support_n=sn, contradict_n=cn)
    enough_c = (c_strong and c >= 0.65) or (cn >= 2 and c >= 1.2)
    enough_s = sn >= 2 and (s >= 1.3 or (s_strong and s >= 1.0))
    if enough_c and c >= 2 * s:
        issues = [j for j in items if j.stance == "CONTRADICT" and j.context_issue]
        votes = [j for j in items if j.stance == "CONTRADICT"]
        if issues and len(issues) * 2 >= len(votes):
            return ClaimVerdict("MISLEADING", f"{cn} sumber independen menunjukkan konteks yang berbeda dari klaim ini.", strong=c_strong, **base)
        return ClaimVerdict("CONTRADICTED", f"{cn} sumber independen membantah klaim ini.", strong=c_strong, **base)
    if enough_s and s >= 2 * c:
        return ClaimVerdict("SUPPORTED", f"{sn} sumber independen menyatakan hal yang sama.", strong=s_strong, **base)
    if s and c:
        return ClaimVerdict("CONFLICTING", f"Bukti berselisih: {sn} sumber mendukung, {cn} membantah.", **base)
    if s or c:
        side = "mendukung" if s else "membantah"
        return ClaimVerdict("INSUFFICIENT", f"Baru {sn or cn} sumber yang {side}, belum cukup untuk menyimpulkan.", **base)
    return ClaimVerdict("INSUFFICIENT", "Belum ada sumber yang secara langsung mendukung atau membantah klaim ini.", **base)


@dataclass
class Decision:
    status: str
    strength: str
    level: str
    raw_score: float
    confidence_score: int | None
    reasons: list[str] = field(default_factory=list)
    recommendation: str = ""
    features: dict = field(default_factory=dict)


RECOMMEND = {
    "TRUE": "Informasi ini didukung bukti. Saat membagikan, sertakan tautan sumber aslinya.",
    "FALSE": "Jangan sebarkan. Bila sudah telanjur, beri tahu penerimanya dan sertakan sumber bantahan di laporan ini.",
    "MISLEADING": "Jangan bagikan tanpa konteks yang benar. Sertakan waktu, tempat, dan sumber aslinya.",
    "MIXED": "Pisahkan bagian yang benar dari yang salah sebelum membagikan. Lihat status tiap klaim.",
    "UNVERIFIED": "Tahan dulu. Tunggu keterangan lembaga terkait atau periksa lagi setelah ada sumber baru.",
}


def _calibrated(raw: float) -> int | None:
    """Skor persen hanya muncul bila ada berkas kalibrasi hasil evaluasi (ml/evaluate.py)."""
    path = get_settings().DATA_DIR / "calibration.json"
    if not path.exists():
        return None
    try:
        bins = json.loads(path.read_text(encoding="utf-8"))["bins"]
        return next((round(b["accuracy"] * 100) for b in bins if b["low"] <= raw <= b["high"]), None)
    except (ValueError, KeyError, TypeError):
        return None


def _second_opinion(features: dict) -> str | None:
    """Classifier terlatih (XGBoost/LightGBM/Random Forest), bila sudah ada modelnya."""
    path = get_settings().DATA_DIR / "classifier.joblib"
    if not path.exists():
        return None
    try:
        import joblib

        pack = joblib.load(path)
        row = [[float(features.get(k, 0)) for k in pack["features"]]]
        return str(pack["labels"][int(pack["model"].predict(row)[0])])
    except Exception:
        return None


def decide(verdicts: list[tuple[bool, ClaimVerdict]], image_verdict: str | None, completeness: float, extra: dict) -> Decision:
    central = next((v for main, v in verdicts if main), verdicts[0][1])
    st = [v.status for _, v in verdicts]
    n = {k: st.count(k) for k in ("SUPPORTED", "CONTRADICTED", "MISLEADING", "CONFLICTING", "INSUFFICIENT")}
    reasons: list[str] = []

    if image_verdict == "AUTHENTIC_WRONG_CONTEXT":
        status = "MISLEADING"
        reasons.append("Gambar pernah terbit sebelum peristiwa yang diklaim, jadi konteksnya tidak sesuai.")
    elif n["SUPPORTED"] and n["CONTRADICTED"]:
        status = "MIXED"
        reasons.append(f"{n['SUPPORTED']} klaim didukung bukti dan {n['CONTRADICTED']} klaim dibantah bukti.")
    elif central.status == "CONTRADICTED":
        status = "FALSE"
        reasons.append("Klaim utama dibantah oleh bukti yang bisa ditelusuri.")
    elif central.status == "MISLEADING" or (n["MISLEADING"] and central.status == "SUPPORTED"):
        status = "MISLEADING"
        reasons.append("Ada bukti bahwa waktu, tempat, atau peristiwanya berbeda dari yang disampaikan.")
    elif central.status == "SUPPORTED":
        status = "TRUE"
        reasons.append("Klaim utama didukung beberapa sumber independen.")
        if n["INSUFFICIENT"]:
            reasons.append(f"{n['INSUFFICIENT']} klaim tambahan belum bisa dipastikan.")
    else:
        status = "UNVERIFIED"
        reasons.append("Klaim utama belum punya cukup bukti dari sumber independen.")
        if n["CONTRADICTED"] or n["MISLEADING"]:
            reasons.append("Sebagian klaim lain bermasalah. Periksa daftar klaim.")
    if image_verdict == "LIKELY_MANIPULATED":
        reasons.append("Beberapa indikator menunjukkan gambar kemungkinan disunting.")

    decisive = max(central.support, central.contradict)
    indep = max(central.support_n, central.contradict_n)
    features = {
        "support": central.support, "contradict": central.contradict, "support_n": central.support_n, "contradict_n": central.contradict_n,
        "strong": int(central.strong), "completeness": completeness, "claims": len(verdicts), "supported_share": n["SUPPORTED"] / len(verdicts),
        "contradicted_share": n["CONTRADICTED"] / len(verdicts), "image_wrong_context": int(image_verdict == "AUTHENTIC_WRONG_CONTEXT"), **extra,
    }
    second = _second_opinion(features)
    if second and status in ("TRUE", "FALSE") and second in ("TRUE", "FALSE") and second != status:
        status = "UNVERIFIED"
        reasons.append("Aturan bukti dan model klasifikasi tidak sepakat, jadi kesimpulan ditahan.")

    if status == "MISLEADING" and image_verdict == "AUTHENTIC_WRONG_CONTEXT" and not decisive:
        strength, raw = "MEDIUM", 0.6
    elif status == "UNVERIFIED":
        strength, raw = ("WEAK", 0.2) if decisive else ("NONE", 0.0)
    else:
        strength = "STRONG" if central.strong and indep >= 2 else "MEDIUM" if central.strong or indep >= 3 else "WEAK"
        raw = min(1.0, 0.45 * min(decisive / 2, 1) + 0.25 * min(indep / 3, 1) + 0.15 * central.strong + 0.15 * completeness)
    level = "LOW" if status == "UNVERIFIED" else "HIGH" if raw >= 0.7 else "MEDIUM" if raw >= 0.45 else "LOW"
    return Decision(
        status, strength, level, round(raw, 3), None if status == "UNVERIFIED" else _calibrated(raw), reasons, RECOMMEND[status], features
    )

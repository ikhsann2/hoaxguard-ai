"""Metrik evaluasi: confusion matrix, precision, recall, F1, akurasi, cakupan."""
LABELS = ["TRUE", "FALSE", "MISLEADING", "MIXED", "UNVERIFIED"]


def metrics(rows: list[tuple[str, str, float]]) -> dict:
    """`rows` berisi (prediksi, label manusia, skor mentah).

    UNVERIFIED berarti sistem abstain, jadi dilaporkan juga akurasi khusus pada
    laporan yang diputuskan beserta cakupannya.
    """
    n = len(rows)
    matrix = {h: {p: 0 for p in LABELS} for h in LABELS}
    for p, h, _ in rows:
        matrix[h][p] += 1
    per = {}
    for lab in LABELS:
        tp = matrix[lab][lab]
        pred = sum(matrix[h][lab] for h in LABELS)
        actual = sum(matrix[lab].values())
        prec = tp / pred if pred else None
        rec = tp / actual if actual else None
        f1 = 2 * prec * rec / (prec + rec) if prec and rec else (0.0 if prec is not None and rec is not None else None)
        per[lab] = {"precision": prec, "recall": rec, "f1": f1, "support": actual}
    decided = [(p, h) for p, h, _ in rows if p != "UNVERIFIED"]
    return {
        "n": n,
        "accuracy": sum(p == h for p, h, _ in rows) / n if n else None,
        "decided_accuracy": sum(p == h for p, h in decided) / len(decided) if decided else None,
        "coverage": len(decided) / n if n else None,
        "matrix": matrix,
        "per_label": per,
    }


def calibration_bins(rows: list[tuple[str, str, float]], bins: int = 5, minimum: int = 30) -> tuple[list[dict], float | None]:
    """Kelompokkan skor mentah dan ukur akurasi nyatanya. Kelompok kecil tidak dipakai."""
    decided = sorted((s, p == h) for p, h, s in rows if p != "UNVERIFIED")
    if len(decided) < minimum * 2:
        return [], None
    bins = min(bins, len(decided) // minimum)
    size = len(decided) / bins
    out, ece = [], 0.0
    for i in range(bins):
        part = decided[round(i * size):round((i + 1) * size)]
        acc = sum(ok for _, ok in part) / len(part)
        mean = sum(s for s, _ in part) / len(part)
        ece += abs(acc - mean) * len(part) / len(decided)
        out.append({"low": part[0][0], "high": part[-1][0], "accuracy": round(acc, 4), "n": len(part)})
    out[0]["low"], out[-1]["high"] = 0.0, 1.0
    for a, b in zip(out, out[1:]):
        a["high"] = b["low"]
    return out, round(ece, 4)

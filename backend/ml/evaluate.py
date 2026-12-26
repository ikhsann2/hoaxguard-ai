"""Evaluasi keputusan sistem terhadap label manusia, lalu tulis berkas kalibrasi.

python -m ml.evaluate              tampilkan metrik
python -m ml.evaluate --calibrate  tulis data/calibration.json bila datanya cukup
"""
import argparse
import json

from app.config import get_settings
from app.evaluation import LABELS, calibration_bins, metrics

from .data import load


def pct(v) -> str:
    return "  -  " if v is None else f"{v:6.1%}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    args = ap.parse_args()
    data = load()
    if not data:
        raise SystemExit("Belum ada laporan yang ditinjau. Beri label dulu di Admin > Kualitas.")
    for name, part in [("semua", data)] + [(k, [d for d in data if d["kind"] == k]) for k in ("text", "image", "url")]:
        if not part:
            continue
        m = metrics([(d["predicted"], d["label"], d["score"]) for d in part])
        print(f"\n== {name}: {m['n']} laporan ==")
        print(f"akurasi {pct(m['accuracy'])}  akurasi saat memutuskan {pct(m['decided_accuracy'])}  cakupan {pct(m['coverage'])}")
        for lab in LABELS:
            p = m["per_label"][lab]
            print(f"{lab:12} precision {pct(p['precision'])}  recall {pct(p['recall'])}  F1 {pct(p['f1'])}  n={p['support']}")
    bins, ece = calibration_bins([(d["predicted"], d["label"], d["score"]) for d in data])
    if not bins:
        print("\nKalibrasi: butuh minimal 60 laporan yang diputuskan dan ditinjau. Persentase keyakinan tetap disembunyikan.")
        return
    print(f"\nExpected calibration error sebelum kalibrasi: {ece:.3f}")
    if args.calibrate:
        path = get_settings().DATA_DIR / "calibration.json"
        path.write_text(json.dumps({"n": len(data), "ece_before": ece, "bins": bins}, indent=2), encoding="utf-8")
        print(f"Ditulis: {path}")


if __name__ == "__main__":
    main()

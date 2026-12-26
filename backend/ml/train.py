"""Latih XGBoost, LightGBM, dan Random Forest sebagai pembanding.

python -m ml.train --minimum 300

Data uji selalu dari periode terbaru dan teks yang nyaris sama tidak boleh berada di
kedua sisi. Model hanya disimpan bila lebih baik dari aturan keputusan pada data uji.
"""
import argparse

from app.ai.text import cosine, embed
from app.config import get_settings
from app.evaluation import LABELS

from .data import load


def split(data: list[dict], test_share: float = 0.25) -> tuple[list[dict], list[dict]]:
    cut = int(len(data) * (1 - test_share))
    train, test = data[:cut], data[cut:]
    vt = embed([d["text"][:1500] for d in test])
    keep = [d for d, v in zip(train, embed([d["text"][:1500] for d in train])) if all(cosine(v, t) < 0.9 for t in vt)]
    return keep, test


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minimum", type=int, default=300)
    args = ap.parse_args()
    data = [d for d in load() if d["features"]]
    if len(data) < args.minimum:
        raise SystemExit(f"Baru ada {len(data)} laporan berlabel, butuh minimal {args.minimum}. Model tidak dilatih.")
    try:
        import joblib
        from lightgbm import LGBMClassifier
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import f1_score
        from xgboost import XGBClassifier
    except ImportError as e:
        raise SystemExit(f"Pasang dulu: pip install -r requirements-ml.txt ({e})")
    train, test = split(data)
    feats = sorted({k for d in train for k in d["features"]})
    labels = [lab for lab in LABELS if any(d["label"] == lab for d in train)]
    test = [d for d in test if d["label"] in labels]
    x = lambda rows: [[float(d["features"].get(k, 0)) for k in feats] for d in rows]  # noqa: E731
    y = lambda rows: [labels.index(d["label"]) for d in rows]  # noqa: E731
    models = {
        "random_forest": RandomForestClassifier(300, class_weight="balanced", random_state=7),
        "xgboost": XGBClassifier(n_estimators=250, max_depth=4, learning_rate=0.06, random_state=7),
        "lightgbm": LGBMClassifier(n_estimators=250, learning_rate=0.05, class_weight="balanced", random_state=7, verbose=-1),
    }
    base = f1_score([d["label"] for d in test], [d["predicted"] for d in test], average="macro")
    print(f"latih {len(train)}, uji {len(test)}\naturan keputusan  macro-F1 {base:.3f}")
    best = ("", 0.0, None)
    for name, model in models.items():
        model.fit(x(train), y(train))
        score = f1_score(y(test), model.predict(x(test)), average="macro")
        print(f"{name:17} macro-F1 {score:.3f}")
        if score > best[1]:
            best = (name, score, model)
    if best[1] <= base:
        print("Tidak ada model yang mengalahkan aturan keputusan. Tidak ada yang disimpan.")
        return
    path = get_settings().DATA_DIR / "classifier.joblib"
    joblib.dump({"model": best[2], "features": feats, "labels": labels, "name": best[0], "macro_f1": best[1]}, path)
    print(f"Disimpan: {best[0]} ke {path}")


if __name__ == "__main__":
    main()

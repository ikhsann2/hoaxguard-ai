"""Model deep learning lokal (transformer), dijalankan dengan ONNX Runtime di CPU.

- NLI: mDeBERTa-v3 multibahasa. Membaca bukti dan klaim sekaligus, lalu menilai
  apakah bukti itu mendukung, membantah, atau tidak menjawab klaim.
- Embedding: multilingual-E5. Mengubah kalimat menjadi vektor makna.

Berkas model diunduh oleh scripts/pasang_model.py. Tanpa berkas itu aplikasi tetap
berjalan dengan cara lama, dan halaman admin menyebutkan bahwa modelnya belum aktif.
"""
import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..config import get_settings

log = logging.getLogger("hoaxguard.deep")

HF = "https://huggingface.co"
NLI_REPO = "Xenova/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
E5_REPO = "Xenova/multilingual-e5-small"
# nama lokal: (alamat, ukuran, sha256). Berkas yang sidik jarinya berbeda ditolak.
FILES = {
    "nli/tokenizer.json": (f"{HF}/{NLI_REPO}/resolve/main/tokenizer.json", 16316151, "e23095eb61ba944c7be3a5d3e8ec19e37ce7ced0daa03550bde03e83c21b3f8a"),
    "nli/model.onnx": (f"{HF}/{NLI_REPO}/resolve/main/onnx/model_quantized.onnx", 338679132, "ccb655bf617edf1d3b0ccdc5b4576a4322e28cee5ce9ab8cd21af4b1f13e6836"),
    "e5/tokenizer.json": (f"{HF}/{E5_REPO}/resolve/main/tokenizer.json", 17082730, "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
    "e5/model.onnx": (f"{HF}/{E5_REPO}/resolve/main/onnx/model_quantized.onnx", 118308185, "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193"),
}
NLI_LABELS = ("SUPPORT", "NEUTRAL", "CONTRADICT")  # entailment, neutral, contradiction
READY = "siap.json"  # ditulis setelah unduhan lengkap dan uji diri selesai


@dataclass(frozen=True)
class Vote:
    """Pendapat model NLI untuk satu pasang bukti dan klaim."""
    support: float
    neutral: float
    contradict: float

    @property
    def label(self) -> str:
        return NLI_LABELS[int(np.argmax([self.support, self.neutral, self.contradict]))]

    @property
    def score(self) -> float:
        return max(self.support, self.neutral, self.contradict)


def model_dir() -> Path:
    return get_settings().DATA_DIR / "models"


def report() -> dict:
    """Isi siap.json: hasil uji diri di komputer ini. Kosong bila belum dipasang."""
    try:
        return json.loads((model_dir() / READY).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class _Encoder:
    def __init__(self, name: str, max_len: int):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = model_dir() / name
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        pad = next(((t, i) for t in ("[PAD]", "<pad>") if (i := self.tok.token_to_id(t)) is not None), ("[PAD]", 0))
        self.tok.enable_padding(pad_id=pad[1], pad_token=pad[0])
        self.tok.enable_truncation(max_len, strategy="longest_first")
        self.session = ort.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def run(self, batch: list) -> tuple[np.ndarray, np.ndarray]:
        enc = self.tok.encode_batch(batch)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {
            "input_ids": np.array([e.ids for e in enc], dtype=np.int64), "attention_mask": mask,
            "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64),
        }
        return self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0], mask


_lock = threading.Lock()
_loaded: dict[str, _Encoder | None] = {}


def _get(name: str, max_len: int) -> _Encoder | None:
    if name in _loaded:
        return _loaded[name]
    with _lock:
        if name not in _loaded:
            enc = None
            if get_settings().DEEP_LEARNING and (model_dir() / READY).exists() and report().get(name, {}).get("ok"):
                try:
                    enc = _Encoder(name, max_len)
                except Exception as e:  # paket belum ada, berkas rusak, atau memori kurang
                    log.warning("Model %s tidak bisa dimuat: %s", name, e)
            _loaded[name] = enc
    return _loaded[name]


def reset() -> None:
    with _lock:
        _loaded.clear()


def nli_ready() -> bool:
    return _get("nli", 320) is not None


def embed_ready() -> bool:
    return _get("e5", 256) is not None


def _in_batches(enc: _Encoder, items: list, size: int, finish) -> list:
    """Teks yang panjangnya mirip dikerjakan bersama supaya hemat waktu."""
    order = sorted(range(len(items)), key=lambda i: len("".join(items[i])))
    out: list = [None] * len(items)
    for k in range(0, len(order), size):
        part = order[k:k + size]
        for i, v in zip(part, finish(*enc.run([items[i] for i in part]))):
            out[i] = v
    return out


def nli(pairs: list[tuple[str, str]]) -> list[Vote] | None:
    """Setiap pasangan berisi (bukti, klaim). None bila model tidak aktif."""
    enc = _get("nli", 320)
    if enc is None:
        return None

    def finish(logits, _mask):
        e = np.exp(logits - logits.max(axis=1, keepdims=True))
        return [Vote(*map(float, row)) for row in e / e.sum(axis=1, keepdims=True)]

    return _in_batches(enc, pairs, 8, finish)


def embed(texts: list[str], query: bool = False) -> list[list[float]] | None:
    enc = _get("e5", 256)
    if enc is None:
        return None

    def finish(hidden, mask):
        m = mask[:, :, None]
        v = (hidden * m).sum(axis=1) / m.sum(axis=1)
        return (v / np.linalg.norm(v, axis=1, keepdims=True)).tolist()

    prefix = "query: " if query else "passage: "
    return _in_batches(enc, [prefix + t for t in texts], 16, finish)


def status() -> dict:
    r = report()
    return {
        "enabled": get_settings().DEEP_LEARNING, "installed": bool(r), "tested_at": r.get("tested_at"),
        "nli": {**r.get("nli", {}), "active": nli_ready()}, "embedding": {**r.get("e5", {}), "active": embed_ready()},
    }

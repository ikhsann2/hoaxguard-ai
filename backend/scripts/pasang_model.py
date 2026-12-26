"""Unduh model deep learning (sekitar 490 MB), lalu uji di komputer ini.

    python scripts/pasang_model.py            pasang bila belum ada
    python scripts/pasang_model.py --uji      jalankan ujiannya lagi

Model hanya diaktifkan bila lulus ujian. Hasilnya ditulis ke data/models/siap.json
dan ditampilkan di Admin > Layanan. Kegagalan di sini tidak menghentikan aplikasi.
"""
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from app.ai import deep  # noqa: E402
from app.ai.reasoning import ALONE  # noqa: E402
from app.ai.text import cosine  # noqa: E402
from app.config import get_settings  # noqa: E402

INDONLI = "https://raw.githubusercontent.com/ir-nlp-csui/indonli/main/data/indonli/{}.jsonl"
GOLD = {"e": "SUPPORT", "n": "NEUTRAL", "c": "CONTRADICT"}
VERSI_UJI = 3  # dinaikkan bila soal atau ambang berubah, supaya ujian diulang
UJI = Path(__file__).with_name("uji_nalar.json")


def fetch(name: str, url: str, size: int, sha: str) -> None:
    dest = deep.model_dir() / name
    if dest.exists() and dest.stat().st_size == size:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(4):
        have = part.stat().st_size if part.exists() else 0
        try:
            with httpx.stream("GET", url, follow_redirects=True, timeout=60, headers={"Range": f"bytes={have}-"} if have else {}) as r:
                if r.status_code == 416:  # potongan lama lebih besar dari berkasnya
                    part.unlink()
                    continue
                r.raise_for_status()
                if r.status_code != 206:
                    have = 0
                shown = -1
                with part.open("ab" if have else "wb") as f:
                    for chunk in r.iter_bytes(1 << 20):
                        f.write(chunk)
                        have += len(chunk)
                        if have * 20 // size != shown:
                            shown = have * 20 // size
                            print(f"\r  {name}: {min(have * 100 // size, 100)}% dari {size // 1_000_000} MB", end="", flush=True)
            print()
            break
        except httpx.HTTPError as e:
            print(f"\n  Koneksi terputus ({type(e).__name__}), dilanjutkan...")
            time.sleep(3 * (attempt + 1))
    digest = hashlib.sha256()
    with part.open("rb") as f:
        while block := f.read(1 << 22):
            digest.update(block)
    if digest.hexdigest() != sha:
        part.unlink()
        raise RuntimeError(f"Berkas {name} tidak utuh atau berubah dari aslinya, jadi tidak dipakai.")
    part.replace(dest)


SUARA: dict[str, list] = {}  # skor mentah, disimpan ke suara.json untuk menentukan ambang


def score(rows: list[dict], name: str = "") -> dict:
    """Akurasi, dan ketepatan saat model sangat yakin (di atas ambang ALONE)."""
    votes = deep.nli([(r["premise"], r["hypothesis"]) for r in rows])
    gold = [GOLD[r["label"]] for r in rows]
    SUARA[name] = [[g, round(v.support, 4), round(v.neutral, 4), round(v.contradict, 4)] for v, g in zip(votes, gold)]
    out = {"n": len(rows), "accuracy": round(sum(v.label == g for v, g in zip(votes, gold)) / len(rows), 3)}
    for label in ("SUPPORT", "CONTRADICT"):
        sure = [g == label for v, g in zip(votes, gold) if v.label == label and v.score >= ALONE[label]]
        out[f"{label.lower()}_when_sure"] = {"n": len(sure), "precision": round(sum(sure) / len(sure), 3) if sure else None}
    return out


def indonli(split: str, n: int) -> list[dict]:
    """Contoh acak tetap dari IndoNLI, dataset NLI Bahasa Indonesia buatan manusia (Mahendra dkk., 2021)."""
    r = httpx.get(INDONLI.format(split), timeout=30, follow_redirects=True)
    r.raise_for_status()
    return random.Random(7).sample([json.loads(x) for x in r.text.splitlines() if x.strip()], n)


def passed(res: dict) -> bool:
    """Lulus bila cukup akurat dan bisa dipercaya saat yakin. IndoNLI diutamakan karena soalnya jauh lebih banyak."""
    if "test_lay" not in res or "test_expert" not in res:
        return res["own"]["accuracy"] >= 0.65
    sure = [res[t][k]["precision"] or 0 for t in ("test_lay", "test_expert") for k in ("support_when_sure", "contradict_when_sure")]
    return res["test_lay"]["accuracy"] >= 0.65 and res["test_expert"]["accuracy"] >= 0.5 and min(sure) >= 0.8


def test_nli() -> dict:
    deep._loaded["nli"] = deep._Encoder("nli", 320)
    start = time.perf_counter()
    res = {"own": score(json.loads(UJI.read_text(encoding="utf-8"))["nli"], "own")}
    for split, n in (("test_lay", 200), ("test_expert", 200)):
        try:
            res[split] = score(indonli(split, n), split)
        except httpx.HTTPError:
            print("  Dataset IndoNLI tidak terjangkau, jadi hanya soal bawaan yang dipakai.")
    ms = round((time.perf_counter() - start) * 1000 / sum(v["n"] for v in res.values()))
    return {**res, "ok": passed(res), "ms_per_pair": ms}


def test_e5() -> dict:
    deep._loaded["e5"] = deep._Encoder("e5", 256)
    rows = json.loads(UJI.read_text(encoding="utf-8"))["makna"]
    right = 0
    for r in rows:
        q = deep.embed([r["klaim"]], query=True)[0]
        near, far = deep.embed([r["dekat"], r["jauh"]])
        right += cosine(q, near) > cosine(q, far)
    return {"n": len(rows), "accuracy": round(right / len(rows), 3), "ok": right / len(rows) >= 0.8}


def main() -> int:
    if not get_settings().DEEP_LEARNING:
        print("Model deep learning dimatikan lewat DEEP_LEARNING=false.")
        return 0
    if deep.report().get("version") == VERSI_UJI and "--uji" not in sys.argv:
        return 0
    print("Menyiapkan model deep learning (sekitar 490 MB, sekali saja)")
    for name, (url, size, sha) in deep.FILES.items():
        fetch(name, url, size, sha)
    print("Menguji model dengan soal Bahasa Indonesia, sekitar 1 sampai 3 menit...")
    result = {"nli": test_nli(), "e5": test_e5(), "version": VERSI_UJI, "tested_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (deep.model_dir() / deep.READY).write_text(json.dumps(result, indent=2), encoding="utf-8")
    (deep.model_dir() / "suara.json").write_text(json.dumps(SUARA), encoding="utf-8")
    for name, r in (("mDeBERTa (penalaran)", result["nli"]), ("E5 (makna kalimat)", result["e5"])):
        print(f"  {name}: {'aktif' if r['ok'] else 'tidak lulus uji, jadi tidak dipakai'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"Model deep learning belum terpasang: {e}")
        print("HoaxGuard tetap bisa dipakai. Pemasangan dicoba lagi saat start.bat dijalankan berikutnya.")
        sys.exit(1)

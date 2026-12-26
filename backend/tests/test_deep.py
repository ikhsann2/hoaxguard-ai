"""Uji penalaran deep learning. Modelnya ditiru; ketepatan model asli diukur oleh scripts/pasang_model.py."""
import hashlib
import json

import httpx
import numpy as np
import pytest
import respx

from app import settings_store
from app.ai import deep, llm, reasoning
from app.ai.deep import Vote
from app.ai.decision import decide_claim
from app.ai.research import Hit
from app.ai.stance import Candidate, Judgement, judge
from scripts import pasang_model

from .test_engine import _gemini, run, world  # noqa: F401

YES, NO, IDK = Vote(0.97, 0.02, 0.01), Vote(0.01, 0.02, 0.97), Vote(0.05, 0.9, 0.05)


@pytest.fixture
def fake_nli(monkeypatch):
    """NLI tiruan: aturan (potongan kalimat bukti -> suara)."""
    rules: dict[str, Vote] = {}
    monkeypatch.setattr(deep, "nli_ready", lambda: True)
    monkeypatch.setattr(deep, "nli", lambda pairs: [next((v for k, v in rules.items() if k in p), IDK) for p, _ in pairs])
    monkeypatch.setattr(llm, "BUSY_WAIT", 0)
    return rules


def tiny_model(folder, hidden: bool):
    """Model ONNX mini sungguhan supaya jalur ONNX Runtime dan tokenizer ikut teruji."""
    import onnx
    from onnx import TensorProto as T
    from onnx import helper as h
    from tokenizers import Tokenizer, models, pre_tokenizers, processors

    folder.mkdir(parents=True)
    vocab = {"[PAD]": 0, "[CLS]": 1, "[SEP]": 2, "ya": 3, "tidak": 4, "mungkin": 5, "[UNK]": 6}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]", pair="[CLS] $A [SEP] $B:1 [SEP]:1", special_tokens=[("[CLS]", 1), ("[SEP]", 2)])
    tok.save(str(folder / "tokenizer.json"))
    table = np.zeros((7, 3), np.float32)
    table[3], table[4], table[5] = (9, 0, 0), (0, 0, 9), (0, 9, 0)
    nodes = [h.make_node("Gather", ["table", "input_ids"], ["vecs"])]
    if not hidden:
        nodes.append(h.make_node("ReduceSum", ["vecs", "axis"], ["logits"], keepdims=0))
    out = h.make_tensor_value_info("vecs" if hidden else "logits", T.FLOAT, ["b", "s", 3] if hidden else ["b", 3])
    ids = [h.make_tensor_value_info(n, T.INT64, ["b", "s"]) for n in ("input_ids", "attention_mask")]
    init = [h.make_tensor("table", T.FLOAT, (7, 3), table.ravel()), h.make_tensor("axis", T.INT64, (1,), [1])]
    onnx.save(h.make_model(h.make_graph(nodes, "g", ids, [out], init), opset_imports=[h.make_opsetid("", 13)], ir_version=8), str(folder / "model.onnx"))


@pytest.fixture
def tiny(monkeypatch, tmp_path):
    monkeypatch.setattr(deep, "model_dir", lambda: tmp_path)
    tiny_model(tmp_path / "nli", False)
    tiny_model(tmp_path / "e5", True)
    deep.reset()
    yield tmp_path
    deep.reset()


def test_models_stay_off_until_they_pass_the_self_test(tiny):
    assert deep.nli([("ya", "x")]) is None
    (tiny / deep.READY).write_text(json.dumps({"nli": {"ok": False}, "e5": {"ok": True}}))
    deep.reset()
    assert not deep.nli_ready() and deep.embed_ready()


def test_onnx_runtime_keeps_order_and_ignores_padding(tiny):
    (tiny / deep.READY).write_text(json.dumps({"nli": {"ok": True}, "e5": {"ok": True}}))
    texts = ["ya", "tidak " * 30, "mungkin mungkin", "ya " * 12] * 5
    votes = deep.nli([(t, "x") for t in texts])
    assert [v.label for v in votes] == ["SUPPORT", "CONTRADICT", "NEUTRAL", "SUPPORT"] * 5
    assert all(abs(v.support + v.neutral + v.contradict - 1) < 1e-5 for v in votes)
    a, b = deep.embed(["ya", "ya"], query=True), deep.embed(["ya", "tidak " * 40])
    assert np.allclose(np.linalg.norm(b, axis=1), 1) and np.dot(a[0], b[0]) > np.dot(a[0], b[1])


def test_broken_model_file_does_not_crash(tiny):
    (tiny / deep.READY).write_text(json.dumps({"nli": {"ok": True}}))
    (tiny / "nli" / "model.onnx").write_bytes(b"rusak")
    assert deep.nli([("ya", "x")]) is None


@respx.mock
def test_download_resumes_and_rejects_changed_files(tiny, monkeypatch):
    data = b"isi model" * 1000
    (tiny / "x.bin.part").write_bytes(data[:4000])
    route = respx.get("https://huggingface.co/x").mock(side_effect=lambda r: httpx.Response(206, content=data[int(r.headers["range"][6:-1]):]))
    pasang_model.fetch("x.bin", "https://huggingface.co/x", len(data), hashlib.sha256(data).hexdigest())
    assert (tiny / "x.bin").read_bytes() == data and route.calls[0].request.headers["range"] == "bytes=4000-"
    respx.get("https://huggingface.co/y").respond(content=b"diganti orang")
    with pytest.raises(RuntimeError, match="tidak utuh"):
        pasang_model.fetch("y.bin", "https://huggingface.co/y", 13, "0" * 64)
    assert not (tiny / "y.bin").exists()


def test_model_must_be_reliable_when_sure():
    part = lambda acc, p: {"accuracy": acc, "support_when_sure": {"precision": p}, "contradict_when_sure": {"precision": 1.0}}  # noqa: E731
    own = {"accuracy": 0.73}
    assert pasang_model.passed({"own": own, "test_lay": part(0.76, 0.9), "test_expert": part(0.6, 0.9)})
    assert not pasang_model.passed({"own": own, "test_lay": part(0.76, 0.6), "test_expert": part(0.6, 0.9)})
    assert not pasang_model.passed({"own": own, "test_lay": part(0.5, 0.9), "test_expert": part(0.6, 0.9)})


# ---------- aturan penalaran ----------
def test_numbers_and_months_are_checked_outside_the_model():
    assert reasoning.numbers("Rp3.000.000 dan 12,50 persen") == {"3000000", "12.5"}
    assert "3000000" in reasoning.details_missing("Peserta 3.000.000 orang", "Peserta mencapai 2.000.000 orang")
    assert "maret" in reasoning.details_missing("Tol dibuka Maret", "Tol dibuka pada April")
    assert reasoning.details_missing("Peserta 3 juta orang", "Ada 3 juta peserta") == ""


def test_support_needs_matching_numbers(fake_nli):
    fake_nli["2 juta"] = YES
    op = reasoning.read_sources("Pelamar CPNS mencapai 3 juta orang", ["Pelamar CPNS mencapai 2 juta orang menurut BKN."])[0]
    assert op.label == "NEUTRAL" and "angka 3" in op.note


def test_repeating_a_rumour_is_not_support(fake_nli):
    fake_nli["microchip"] = YES
    text = "Beredar unggahan yang menyebut vaksin mengandung microchip. Unggahan itu dibagikan ribuan kali."
    assert reasoning.read_sources("Vaksin mengandung microchip", [text])[0].label == "NEUTRAL"


def test_disagreement_means_silence():
    yes, no = reasoning.Opinion("SUPPORT", 0.95, "k"), reasoning.Opinion("CONTRADICT", 0.95, "k")
    assert reasoning.combine("SUPPORT", yes)[0] == "SUPPORT"
    assert reasoning.combine("SUPPORT", no)[0] == "NEUTRAL"
    assert reasoning.combine("NEUTRAL", no)[0] == "NEUTRAL"
    assert reasoning.combine("SUPPORT", reasoning.Opinion())[0] == "SUPPORT"
    assert reasoning.combine(None, yes)[0] == "SUPPORT"
    assert reasoning.combine(None, reasoning.Opinion("SUPPORT", 0.75, "k"))[0] == "NEUTRAL"
    assert reasoning.combine(None, reasoning.Opinion("CONTRADICT", 0.75, "k"))[0] == "CONTRADICT"


def test_nli_alone_cannot_decide_from_one_strong_source():
    one = [Judgement(0, "CONTRADICT", 0.9, "", "", "nli")]
    assert decide_claim(one, {0: "official"}, {0: 0}).status == "INSUFFICIENT"
    two = one + [Judgement(1, "CONTRADICT", 0.63, "", "", "nli")]
    assert decide_claim(two, {0: "official", 1: "media"}, {0: 0, 1: 1}).status == "CONTRADICTED"


def test_same_hoax_in_different_words_is_recognised(fake_nli):
    claim = "Vaksin corona ditanami chip pelacak manusia"
    reviewed = "Ada chip di dalam vaksin corona untuk melacak orang"
    fake_nli.update({reviewed: YES, claim: YES})
    hit = Hit("googlefact", "Cek fakta vaksin", "https://cekfakta.com/1", reviewed_claim=reviewed, rating="Salah", verdict="FALSE")
    res = judge(claim, [Candidate(0, hit, "", "factcheck", 0.9, 0)])
    assert [i.stance for i in res.items] == ["CONTRADICT"]
    fake_nli[claim] = IDK  # searah saja tidak cukup: klaim yang lebih umum bukan klaim yang sama
    assert all(i.stance == "NEUTRAL" for i in judge(claim, [Candidate(0, hit, "", "factcheck", 0.9, 0)]).items)


def _news(world, sentence):  # noqa: F811
    urls = ["https://www.bmkg.go.id/1", "https://www.kompas.com/2", "https://www.detik.com/3"]
    world["web"] = [Hit("tavily", "Gempa Makassar dan potensi tsunami", u) for u in urls]
    world["articles"] = {u: f"{sentence} Keterangan itu disampaikan petugas nomor {i} kepada wartawan di lokasi." for i, u in enumerate(urls)}


def test_busy_llm_no_longer_stops_the_analysis(make_user, world, fake_nli, monkeypatch):  # noqa: F811
    calls = []

    def busy(*_):
        calls.append(1)
        raise httpx.HTTPStatusError("sibuk", request=httpx.Request("POST", "https://x"), response=httpx.Response(503))

    _gemini(monkeypatch, busy)
    _news(world, "Gempa Makassar tidak berpotensi tsunami.")
    fake_nli["tidak berpotensi"] = NO
    r = run(make_user(), "Gempa Makassar berpotensi tsunami besar menurut petugas.")
    assert r["verification_status"] == "FALSE" and len(calls) == 4  # dua langkah, masing-masing dicoba dua kali
    trail = r["context"]["reasoning"][0]
    assert len(trail) == 3 and {t["nli"] for t in trail} == {"CONTRADICT"} and {t["llm"] for t in trail} == {None}
    assert {t["source_id"] for t in trail} == {s["id"] for s in r["sources"]}


@respx.mock
def test_full_gemini_moves_to_backup_model():
    settings_store.put("GEMINI_API_KEY", "uji")
    base = "https://generativelanguage.googleapis.com/v1beta/models/"
    respx.post(f"{base}gemini-3.6-flash:generateContent").respond(503)
    ok = respx.post(f"{base}{llm.GEMINI_BACKUP}:generateContent").respond(json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})
    assert llm._gemini("s", "p", []) == "{}" and ok.called


def test_llm_is_held_back_when_nli_disagrees(make_user, world, fake_nli, monkeypatch):  # noqa: F811
    claim, quote = "Gempa Makassar berpotensi tsunami besar menurut petugas.", "Gempa Makassar tidak berpotensi tsunami"

    def answer(_s, prompt, _i):
        if "Uraikan berita" in prompt:
            return json.dumps({"title": "Gempa", "claims": [{"text": claim, "central": True, "queries": ["gempa makassar tsunami"]}]})
        ids = [int(p.split('"')[1]) for p in prompt.split("<data sumber=")[1:]]
        return json.dumps({"items": [{"source": i, "quote": quote, "explanation": "keliru", "stance": "SUPPORT"} for i in ids]})

    _gemini(monkeypatch, answer)
    _news(world, quote + ".")
    fake_nli["tidak berpotensi"] = NO
    r = run(make_user(), claim)
    assert r["verification_status"] == "UNVERIFIED"
    assert all("tidak sepakat" in e["explanation"] for e in r["claims"][0]["evidence"])


def test_admin_sees_model_status(make_user):
    s = make_user().get("/api/admin/deep-learning").json()
    assert s["installed"] is False and s["nli"]["active"] is False

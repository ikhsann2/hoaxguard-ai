"use client";

import { useState, type FormEvent } from "react";
import { Button, Loading, Notice, PageHead } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";

type Setting = { key: string; label: string; secret: boolean; filled: boolean; value: string };
type Sure = { n: number; precision: number | null };
type Score = { n: number; accuracy: number; support_when_sure?: Sure; contradict_when_sure?: Sure };
type Deep = {
  enabled: boolean; installed: boolean; tested_at: string | null;
  nli: { active: boolean; ok?: boolean; own?: Score; test_lay?: Score; test_expert?: Score; ms_per_pair?: number };
  embedding: { active: boolean; ok?: boolean; n?: number; accuracy?: number };
};
const GROUPS: [string, string, string[]][] = [
  ["Model AI", "Isi minimal satu. Tanpa ini, isi sumber tidak bisa dibandingkan dan banyak berita berakhir belum terverifikasi.", ["GEMINI_API_KEY", "ANTHROPIC_API_KEY", "LLM_PROVIDER", "GEMINI_MODEL", "CLAUDE_MODEL"]],
  ["Pencarian web", "Isi minimal satu supaya pencarian lebih luas dari arsip berita GDELT.", ["SERPER_API_KEY", "BRAVE_API_KEY", "TAVILY_API_KEY"]],
  ["Pemeriksa fakta dan gambar", "", ["GOOGLE_FACTCHECK_API_KEY", "GOOGLE_VISION_API_KEY", "TURNBACKHOAX_ENABLED"]],
  ["Media sosial", "Opsional. Hanya dipakai untuk melihat peredaran.", ["YOUTUBE_API_KEY", "X_BEARER_TOKEN", "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"]],
  ["Pembayaran", "Mulai dari mode sandbox. Alamat webhook: /api/payment/webhook di domain kamu.", ["PAYMENT_PROVIDER", "MIDTRANS_SERVER_KEY", "MIDTRANS_IS_PRODUCTION", "XENDIT_SECRET_KEY", "XENDIT_CALLBACK_TOKEN"]],
];

function Row({ s, reload }: { s: Setting; reload: () => void }) {
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  async function save(value: string, done: string) {
    try {
      await api("/admin/settings", { method: "PUT", body: { key: s.key, value } });
      setMsg({ tone: "ok", text: done });
      reload();
    } catch (e) {
      setMsg({ tone: "error", text: (e as ApiError).message });
    }
  }
  return (
    <form
      className="grid gap-x-6 gap-y-2 border-b border-line py-4 lg:grid-cols-[1fr_1.4fr]"
      onSubmit={(e: FormEvent<HTMLFormElement>) => {
        e.preventDefault();
        const f = e.currentTarget;
        const v = String(new FormData(f).get("value")).trim();
        if (s.secret && !v) return setMsg({ tone: "error", text: "Isi key dulu." });
        save(v, "Disimpan dan langsung dipakai.").then(() => s.secret && f.reset());
      }}
    >
      <label htmlFor={s.key}>
        <span className="font-semibold">{s.label}</span>
        {s.secret && <span className={`block text-sm ${s.filled ? "text-ok" : "text-slate"}`}>{s.filled ? "Sudah terisi" : "Belum diisi"}</span>}
      </label>
      <div>
        <div className="flex gap-3">
          <input id={s.key} name="value" className="field" type={s.secret ? "password" : "text"} autoComplete="off" defaultValue={s.value} placeholder={s.filled && s.secret ? "Tempel key baru untuk mengganti" : ""} />
          <Button type="submit" look="outline">Simpan</Button>
        </div>
        {s.secret && s.filled && <Button type="button" look="quiet" className="min-h-9!" onClick={() => save("", "Key dari halaman ini dihapus. Nilai di berkas .env tetap berlaku bila ada.")}>Hapus key</Button>}
        {msg && <div className="mt-2"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      </div>
    </form>
  );
}

function DeepLearning() {
  const { data: d } = useApi<Deep>("/admin/deep-learning");
  if (!d) return null;
  const pct = (s?: Score) => (s ? `${Math.round(s.accuracy * 100)}% dari ${s.n} soal` : "belum diuji");
  const sure = (k: "support_when_sure" | "contradict_when_sure") => {
    const parts = [d.nli.test_lay?.[k], d.nli.test_expert?.[k]].filter((x): x is Sure => !!x?.n);
    const n = parts.reduce((a, x) => a + x.n, 0);
    return n ? `tepat ${parts.reduce((a, x) => a + Math.round((x.precision ?? 0) * x.n), 0)} dari ${n}` : "belum diuji";
  };
  const state = (active: boolean, ok?: boolean) => (active ? "Aktif" : ok === false ? "Tidak lulus uji, jadi tidak dipakai" : "Belum aktif");
  return (
    <section className="mb-12">
      <h2 className="headline text-4xl">Model deep learning</h2>
      <p className="mb-3 max-w-[70ch] text-slate">
        Berjalan di komputer ini tanpa API key. Angka di bawah mengukur kemampuan membandingkan dua kalimat, bukan ketepatan HoaxGuard menilai berita.
      </p>
      {!d.enabled && <Notice>Dimatikan lewat DEEP_LEARNING di berkas .env.</Notice>}
      {d.enabled && !d.installed && <Notice>Belum terpasang. Tutup HoaxGuard, lalu jalankan start.bat dengan internet menyala.</Notice>}
      {d.installed && (
        <dl className="divide-y divide-line border-y border-line">
          <div className="grid gap-x-6 py-4 lg:grid-cols-[1fr_1.4fr]">
            <dt className="font-semibold">mDeBERTa, menalar bukti<span className={`block text-sm font-normal ${d.nli.active ? "text-ok" : "text-slate"}`}>{state(d.nli.active, d.nli.ok)}</span></dt>
            <dd>
              IndoNLI soal umum: {pct(d.nli.test_lay)}<br />
              IndoNLI soal sulit: {pct(d.nli.test_expert)}<br />
              Saat yakin membantah: {sure("contradict_when_sure")}<br />
              Saat yakin mendukung: {sure("support_when_sure")}
            </dd>
          </div>
          <div className="grid gap-x-6 py-4 lg:grid-cols-[1fr_1.4fr]">
            <dt className="font-semibold">E5, mencari kalimat yang semakna<span className={`block text-sm font-normal ${d.embedding.active ? "text-ok" : "text-slate"}`}>{state(d.embedding.active, d.embedding.ok)}</span></dt>
            <dd>Soal bawaan HoaxGuard: {pct(d.embedding.n ? { n: d.embedding.n, accuracy: d.embedding.accuracy! } : undefined)}</dd>
          </div>
        </dl>
      )}
    </section>
  );
}

export default function Page() {
  const { data, error, reload } = useApi<Setting[]>("/admin/settings");
  const by = new Map(data?.map((s) => [s.key, s]));
  return (
    <>
      <PageHead title="Layanan dan API key" />
      <p className="mb-8 max-w-[70ch]">Key disimpan terenkripsi di server dan tidak pernah ditampilkan lagi. Cara mendapatkan setiap key ada di docs/API_KEYS.md.</p>
      {error && <Notice tone="error">{error.message}</Notice>}
      {!data && !error && <Loading />}
      <DeepLearning />
      {data && GROUPS.map(([title, note, keys]) => (
        <section key={title} className="mb-12">
          <h2 className="headline text-4xl">{title}</h2>
          {note && <p className="mb-2 max-w-[70ch] text-slate">{note}</p>}
          {keys.map((k) => by.get(k) && <Row key={k} s={by.get(k)!} reload={reload} />)}
        </section>
      ))}
    </>
  );
}

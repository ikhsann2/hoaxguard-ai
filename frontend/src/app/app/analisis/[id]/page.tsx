"use client";

import { Check, Minus, X } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ReportView } from "@/components/ReportView";
import { useSession } from "@/components/Shell";
import { Button, Field, LinkButton, Loading, Notice } from "@/components/ui";
import { api, ApiError, download, useApi } from "@/lib/api";
import { asText } from "@/lib/format";
import type { Report, Step } from "@/lib/types";

const STATE_TEXT = { waiting: "menunggu", running: "sedang berjalan", done: "selesai", failed: "gagal", skipped: "dilewati" };

function StepRow({ s }: { s: Step }) {
  const run = s.state === "running";
  return (
    <li className={`grid grid-cols-[1.75rem_1fr] gap-x-3 border-b border-line py-3 ${s.state === "waiting" ? "text-slate" : ""}`}>
      <span className="pt-0.5" aria-hidden="true">
        {s.state === "done" && <Check size={20} className="text-ok" strokeWidth={2.8} />}
        {s.state === "failed" && <X size={20} className="text-bad" strokeWidth={2.8} />}
        {s.state === "skipped" && <Minus size={20} className="text-slate" />}
      </span>
      <div>
        <p className={run ? "font-semibold" : ""}>
          {s.label}
          <span className="sr-only">, {STATE_TEXT[s.state]}</span>
        </p>
        {run && (
          <div className="mt-2 h-1 max-w-60 overflow-hidden rounded-full bg-line">
            <div className="sweep h-full w-2/5 bg-blue" />
          </div>
        )}
        {s.detail && <p className="text-sm text-slate">{s.detail}</p>}
      </div>
    </li>
  );
}

function Actions({ r, set }: { r: Report; set: (r: Report) => void }) {
  const { usage } = useSession();
  const router = useRouter();
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [form, setForm] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const link = r.share_token ? `${location.origin}/laporan/${r.share_token}` : "";

  async function run(fn: () => Promise<string>) {
    try {
      setMsg({ tone: "ok", text: await fn() });
    } catch (e) {
      setMsg({ tone: "error", text: e instanceof ApiError ? e.message : "Browser menolak tindakan ini. Salin secara manual." });
    }
  }
  return (
    <div className="mt-6 space-y-4 print:hidden">
      <div className="flex flex-wrap gap-3">
        {usage.limits.pdf ? (
          <Button onClick={() => run(async () => (await download(`/analysis/${r.id}/pdf`, `hoaxguard-${r.id.slice(0, 8)}.pdf`), "PDF diunduh."))}>Unduh laporan PDF</Button>
        ) : (
          <LinkButton href="/app/langganan" look="outline">PDF di paket Premium</LinkButton>
        )}
        <Button look="outline" onClick={() => run(async () => (await navigator.clipboard.writeText(asText(r)), "Hasil disalin."))}>Salin hasil</Button>
        <Button
          look="outline"
          onClick={() =>
            run(async () => {
              const t = r.share_token ?? (await api<{ share_token: string }>(`/analysis/${r.id}/share`, { method: "POST" })).share_token;
              set({ ...r, share_token: t });
              await navigator.clipboard.writeText(`${location.origin}/laporan/${t}`).catch(() => null);
              return "Tautan laporan disalin. Siapa pun yang memilikinya bisa membuka laporan ini.";
            })
          }
        >
          Bagikan laporan
        </Button>
        <LinkButton href="/app/verifikasi" look="outline">Periksa berita lainnya</LinkButton>
      </div>
      {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
      {link && (
        <p className="[overflow-wrap:anywhere]">
          Tautan berbagi: <a href={link} className="text-blue underline underline-offset-4">{link}</a>{" "}
          <Button look="quiet" className="ml-2" onClick={() => run(async () => (await api(`/analysis/${r.id}/share`, { method: "DELETE" }), set({ ...r, share_token: null }), "Tautan dicabut."))}>Cabut tautan</Button>
        </p>
      )}
      <div className="flex flex-wrap gap-6">
        <Button look="quiet" aria-expanded={form} onClick={() => setForm(!form)}>Laporkan hasil keliru</Button>
        <Button look="quiet" className="text-bad!" onClick={() => dialog.current?.showModal()}>Hapus laporan</Button>
      </div>
      {form && (
        <form
          className="max-w-xl space-y-3"
          onSubmit={(e: FormEvent<HTMLFormElement>) => {
            e.preventDefault();
            const message = new FormData(e.currentTarget).get("message");
            run(async () => (await api(`/analysis/${r.id}/complaint`, { body: { message } }), setForm(false), "Pengaduan terkirim ke admin."));
          }}
        >
          <Field label="Bagian mana yang keliru?">
            <textarea name="message" className="field min-h-28" minLength={10} maxLength={2000} required />
          </Field>
          <Button type="submit">Kirim pengaduan</Button>
        </form>
      )}
      <dialog ref={dialog} aria-labelledby="hapus" className="m-auto max-w-md rounded-md p-7 text-navy backdrop:bg-navy/60">
        <h2 id="hapus" className="text-xl font-bold">Hapus laporan ini?</h2>
        <p className="mt-2 mb-6">Berita, gambar, dan laporannya dihapus permanen. Kuota yang sudah dipakai tidak kembali.</p>
        <div className="flex gap-3">
          <Button look="danger" onClick={() => run(async () => (await api(`/analysis/${r.id}`, { method: "DELETE" }), router.push("/app/riwayat"), "Laporan dihapus."))}>Hapus laporan</Button>
          <Button look="outline" onClick={() => dialog.current?.close()}>Batal</Button>
        </div>
      </dialog>
    </div>
  );
}

export default function Page() {
  const { id } = useParams<{ id: string }>();
  const { refresh } = useSession();
  const { data: r, error, reload, setData } = useApi<Report>(`/analysis/${id}`);
  const active = r?.state === "queued" || r?.state === "running";
  const was = useRef(false);

  useEffect(() => {
    if (active) {
      was.current = true;
      const t = setTimeout(reload, 1500);
      return () => clearTimeout(t);
    }
    if (r && was.current) {
      was.current = false;
      refresh();
    }
  }, [r, active, reload, refresh]);

  if (error && !r) return <Notice tone="error">{error.message}</Notice>;
  if (!r) return <Loading />;
  if (r.state === "done") return <ReportView r={r} actions={<Actions r={r} set={setData} />} />;
  return (
    <div className="max-w-2xl">
      <h1 className="text-3xl font-bold tracking-tight">{r.state === "failed" ? "Analisis tidak selesai" : r.state === "queued" ? "Menunggu giliran" : "Sedang diperiksa"}</h1>
      <p className="mt-3 line-clamp-3 font-news text-xl [overflow-wrap:anywhere]">{r.title}</p>
      {r.state === "failed" ? (
        <div className="mt-6 space-y-5">
          <Notice tone="error">{r.error}</Notice>
          <p>Kuota kamu tidak berkurang.</p>
          <LinkButton href="/app/verifikasi">Coba lagi</LinkButton>
        </div>
      ) : (
        <p className="mt-4 text-slate">Halaman ini diperbarui sendiri. Kamu boleh menutupnya dan membuka hasilnya nanti dari riwayat.</p>
      )}
      {r.steps.length > 0 && (
        <ol className="mt-7 border-t border-line" aria-live="polite">
          {r.steps.map((s) => (
            <StepRow key={s.key} s={s} />
          ))}
        </ol>
      )}
    </div>
  );
}

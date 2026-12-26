"use client";

import { ImageUp } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import { useSession } from "@/components/Shell";
import { Button, Field, LinkButton, Loading, Notice, PageHead } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

const MODES = [["teks", "Teks"], ["gambar", "Gambar"], ["url", "URL"]] as const;

function Form() {
  const router = useRouter();
  const { usage, profile } = useSession();
  const raw = useSearchParams().get("mode");
  const mode = raw === "gambar" || raw === "url" ? raw : "teks";
  const [text, setText] = useState(() => (typeof window === "undefined" ? "" : (sessionStorage.getItem("hg_draft") ?? "")));
  const [url, setUrl] = useState("");
  const [caption, setCaption] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const cap = usage.limits.max_image_mb;

  useEffect(() => {
    if (!file) return setPreview("");
    const u = URL.createObjectURL(file);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  useEffect(() => setError(""), [mode]);
  useEffect(() => sessionStorage.removeItem("hg_draft"), []);

  function pick(f?: File) {
    if (!f) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(f.type)) return setError("Pilih gambar JPG, PNG, atau WebP.");
    if (f.size > cap * 1024 * 1024) return setError(`Ukuran gambar maksimal ${cap} MB untuk paket kamu.`);
    setError("");
    setFile(f);
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    if (mode === "gambar" && !file) return setError("Pilih gambar yang ingin diperiksa.");
    setBusy(true);
    setError("");
    try {
      let body: unknown = { text };
      if (mode === "url") body = { url: /^https?:\/\//i.test(url.trim()) ? url.trim() : `https://${url.trim()}` };
      if (mode === "gambar") {
        const f = new FormData();
        f.append("file", file!);
        f.append("caption", caption);
        body = f;
      }
      const r = await api<{ id: string }>(`/analyze/${{ teks: "text", gambar: "image", url: "url" }[mode]}`, { body });
      router.push(`/app/analisis/${r.id}`);
    } catch (err) {
      setError((err as ApiError).message);
      setBusy(false);
    }
  }

  if (usage.remaining <= 0)
    return (
      <div className="border-y-2 border-ink py-10">
        <h2 className="headline text-4xl">Kuota analisis kamu sudah habis</h2>
        <p className="mt-2 mb-6 max-w-[60ch]">
          Kamu sudah memakai {usage.used} dari {usage.quota} analisis di paket {usage.plan_name}. {usage.trial_available ? "Kamu masih bisa mencoba Premium selama 7 hari tanpa kartu." : "Pilih Premium untuk melanjutkan."}
        </p>
        <LinkButton href="/app/langganan">Lihat paket</LinkButton>
      </div>
    );

  return (
    <form onSubmit={send}>
      <nav aria-label="Jenis verifikasi" className="mb-7 flex gap-2 border-b-2 border-ink">
        {MODES.map(([k, label]) => (
          <Link key={k} href={`?mode=${k}`} replace scroll={false} aria-current={mode === k ? "page" : undefined} className={`headline rounded-t-md px-6 pt-3 pb-2 text-3xl transition-[background-color,padding] duration-200 ${mode === k ? "bg-ink text-white" : "hover:bg-marker"}`}>
            {label}
          </Link>
        ))}
      </nav>

      {mode === "teks" && (
        <Field label="Isi berita atau pesan" hint={`${text.length.toLocaleString("id-ID")} dari 15.000 karakter`}>
          <textarea className="field min-h-64 font-news text-xl leading-relaxed" value={text} onChange={(e) => setText(e.target.value)} minLength={20} maxLength={15000} required placeholder="Tempel teksnya di sini, apa adanya" />
        </Field>
      )}
      {mode === "url" && (
        <Field label="Alamat artikel" hint="Bila situsnya menolak dibaca otomatis, salin isi artikelnya ke mode teks.">
          <input className="field text-lg" inputMode="url" value={url} onChange={(e) => setUrl(e.target.value)} required placeholder="https://" />
        </Field>
      )}
      {mode === "gambar" && (
        <div className="space-y-5">
          <div
            onDragOver={(e: DragEvent) => (e.preventDefault(), setOver(true))}
            onDragLeave={() => setOver(false)}
            onDrop={(e: DragEvent) => (e.preventDefault(), setOver(false), pick(e.dataTransfer.files[0]))}
            className={`grid min-h-60 place-items-center rounded-md border-2 border-dashed p-6 text-center transition-colors duration-200 ${over ? "border-ink bg-marker" : "border-edge bg-tint"}`}
          >
            <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" aria-label="Pilih gambar" onChange={(e) => pick(e.target.files?.[0])} />
            {preview ? (
              <div>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={preview} alt="Pratinjau gambar yang akan diperiksa" className="pop mx-auto max-h-80 rotate-[-1.5deg] border-8 border-white" />
                <p className="mt-3 [overflow-wrap:anywhere]">{file!.name}</p>
                <Button type="button" look="quiet" onClick={() => input.current?.click()}>
                  Ganti gambar
                </Button>
              </div>
            ) : (
              <div>
                <ImageUp size={34} className={`mx-auto mb-3 transition-transform duration-300 ${over ? "-translate-y-2 scale-125" : ""}`} aria-hidden="true" />
                <p className="mb-3">Seret gambar ke sini, atau</p>
                <Button type="button" look="outline" onClick={() => input.current?.click()}>
                  Pilih gambar
                </Button>
                <p className="mt-3 text-sm text-slate">JPG, PNG, atau WebP, maksimal {cap} MB</p>
              </div>
            )}
          </div>
          <Field label="Keterangan yang menyertai gambar" hint="Salin pesan yang dikirim bersama gambarnya. Ini membantu memeriksa waktu dan tempat.">
            <textarea className="field min-h-24 font-news text-lg" value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={5000} />
          </Field>
        </div>
      )}

      {error && (
        <div className="mt-5">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
      <div className="mt-6 flex flex-wrap items-center gap-5">
        <Button type="submit" busy={busy} disabled={!profile.email_verified} className="min-h-13! px-7 text-lg">
          {busy ? "Mengirim" : "Mulai Verifikasi"}
        </Button>
        <span className="text-slate">{usage.remaining} analisis tersisa</span>
      </div>
    </form>
  );
}

export default function Page() {
  return (
    <>
      <PageHead title="Verifikasi" />
      <Suspense fallback={<Loading />}>
        <Form />
      </Suspense>
    </>
  );
}

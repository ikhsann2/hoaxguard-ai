"use client";

import { useState } from "react";
import { ActionForm } from "@/components/AuthForm";
import { Field, Loading, Notice, PageHead } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import type { Plan } from "@/lib/types";

type Limits = { max_claims: number; max_sources: number; max_image_mb: number; history: number; pdf: boolean; priority: number };
type Full = Plan & { is_active: boolean; limits: Limits };

function Editor({ p }: { p: Full }) {
  const [saved, setSaved] = useState(false);
  const num = (label: string, name: string, value: number, min: number, max: number, hint?: string) => (
    <Field label={label} hint={hint}>
      <input className="field" type="number" name={name} defaultValue={value} min={min} max={max} required />
    </Field>
  );
  return (
    <section className="border-t border-navy py-8">
      <h2 className="mb-5 text-xl font-bold">{p.name}</h2>
      <ActionForm
        submit="Simpan paket"
        action={async (d) => {
          setSaved(false);
          const n = (k: string) => Number(d.get(k));
          await api(`/admin/plans/${p.id}`, {
            method: "PUT",
            body: {
              name: d.get("name"), description: d.get("description"), price_idr: p.id === "premium" ? n("price_idr") : 0, quota: n("quota"),
              duration_days: p.duration_days ? n("duration_days") : null, features: String(d.get("features")).split("\n"),
              is_active: p.id === "free" || d.get("is_active") === "on",
              limits: { max_claims: n("max_claims"), max_sources: n("max_sources"), max_image_mb: n("max_image_mb"), history: n("history"), priority: n("priority"), pdf: d.get("pdf") === "on" },
            },
          });
          setSaved(true);
        }}
      >
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Nama"><input className="field" name="name" defaultValue={p.name} required /></Field>
          {p.id === "premium" && num("Harga (Rp)", "price_idr", p.price_idr, 1000, 100_000_000)}
          {num("Kuota analisis", "quota", p.quota, 0, 1_000_000)}
          {p.duration_days ? num("Masa berlaku (hari)", "duration_days", p.duration_days, 1, 366) : null}
          {num("Klaim per berita", "max_claims", p.limits.max_claims, 1, 20)}
          {num("Sumber yang dibaca", "max_sources", p.limits.max_sources, 3, 50)}
          {num("Ukuran gambar (MB)", "max_image_mb", p.limits.max_image_mb, 1, 15)}
          {num("Riwayat ditampilkan", "history", p.limits.history, 0, 10000, "0 berarti semua.")}
          {num("Prioritas antrean", "priority", p.limits.priority, 1, 9, "1 paling didahulukan.")}
        </div>
        <Field label="Deskripsi"><input className="field" name="description" defaultValue={p.description} /></Field>
        <Field label="Daftar fitur" hint="Satu fitur per baris. Tampil di halaman harga."><textarea className="field min-h-36" name="features" defaultValue={p.features.join("\n")} /></Field>
        <div className="flex flex-wrap gap-6">
          <label className="flex items-center gap-2"><input type="checkbox" name="pdf" defaultChecked={p.limits.pdf} className="size-5 accent-blue" /> Ekspor PDF</label>
          {p.id !== "free" && <label className="flex items-center gap-2"><input type="checkbox" name="is_active" defaultChecked={p.is_active} className="size-5 accent-blue" /> Paket ditawarkan</label>}
        </div>
        {saved && <Notice tone="ok">Paket disimpan dan langsung berlaku.</Notice>}
      </ActionForm>
    </section>
  );
}

export default function Page() {
  const { data, error } = useApi<Full[]>("/admin/plans");
  return (
    <>
      <PageHead title="Paket dan harga" />
      {error && <Notice tone="error">{error.message}</Notice>}
      {!data && !error && <Loading />}
      {data?.map((p) => <Editor key={p.id} p={p} />)}
    </>
  );
}

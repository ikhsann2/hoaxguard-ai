"use client";

import { useState } from "react";
import { ActionForm } from "@/components/AuthForm";
import { useSession } from "@/components/Shell";
import { Field, Notice, PageHead } from "@/components/ui";
import { api } from "@/lib/api";
import { date } from "@/lib/format";

export default function Page() {
  const { profile, refresh } = useSession();
  const [saved, setSaved] = useState("");
  return (
    <>
      <PageHead title="Pengaturan Akun" />
      {saved && (
        <div className="mb-6">
          <Notice tone="ok">{saved}</Notice>
        </div>
      )}
      <div className="grid gap-14 lg:grid-cols-2">
        <section>
          <h2 className="headline text-4xl">Profil</h2>
          <p className="mt-1 mb-5 text-slate">
            {profile.email}, terdaftar sejak {date(profile.created_at)}
          </p>
          <ActionForm
            submit="Simpan profil"
            action={async (d) => {
              await api("/user/profile", { method: "PUT", body: { full_name: d.get("full_name"), organization: d.get("organization") } });
              setSaved("Profil disimpan.");
              refresh();
            }}
          >
            <Field label="Nama">
              <input className="field" name="full_name" defaultValue={profile.full_name} minLength={2} required />
            </Field>
            <Field label="Organisasi" hint="Boleh dikosongkan.">
              <input className="field" name="organization" defaultValue={profile.organization} />
            </Field>
          </ActionForm>
        </section>
        <section>
          <h2 className="headline mb-5 text-4xl">{profile.has_password ? "Ubah password" : "Buat password"}</h2>
          <ActionForm
            submit="Simpan password"
            action={async (d) => {
              await api("/user/password", { method: "PUT", body: { current: d.get("current") ?? "", new: d.get("new") } });
              setSaved("Password disimpan. Perangkat lain sudah dikeluarkan.");
              refresh();
            }}
          >
            {profile.has_password && (
              <Field label="Password saat ini">
                <input className="field" name="current" type="password" autoComplete="current-password" required />
              </Field>
            )}
            <Field label="Password baru" hint="Minimal 8 karakter.">
              <input className="field" name="new" type="password" autoComplete="new-password" minLength={8} required />
            </Field>
          </ActionForm>
        </section>
      </div>
      <details className="mt-16 max-w-xl border-t border-line pt-6">
        <summary className="font-semibold text-bad">Hapus akun</summary>
        <p className="mt-3 mb-5">Semua berita, gambar, laporan, dan sisa langganan dihapus permanen. Tindakan ini tidak bisa dibatalkan.</p>
        <ActionForm
          submit="Hapus akun saya"
          action={async (d) => {
            await api("/user", { method: "DELETE", body: { confirm: d.get("confirm") } });
            location.href = "/";
          }}
        >
          <Field label={`Ketik ${profile.email} untuk mengonfirmasi`}>
            <input className="field" name="confirm" autoComplete="off" required />
          </Field>
        </ActionForm>
      </details>
    </>
  );
}

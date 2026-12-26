"use client";

import Link from "next/link";
import { useState } from "react";
import { ActionForm, AuthShell } from "@/components/AuthForm";
import { Field, LinkButton, Notice } from "@/components/ui";
import { api } from "@/lib/api";

export default function Page() {
  const [sent, setSent] = useState<{ dev_link?: string } | null>(null);
  return (
    <AuthShell title="Lupa password" intro="Kami kirim tautan untuk membuat password baru." foot={<Link href="/masuk" className="text-blue underline underline-offset-4">Kembali ke halaman masuk</Link>}>
      {sent ? (
        <div className="space-y-4">
          <Notice tone="ok">Bila email itu terdaftar, tautannya sudah dikirim. Tautan berlaku 1 jam.</Notice>
          {sent.dev_link && (
            <Notice>
              <p className="mb-3">Mode lokal: pengiriman email belum diatur, jadi tautannya ditampilkan di sini.</p>
              <LinkButton href={sent.dev_link}>Buat password baru</LinkButton>
            </Notice>
          )}
        </div>
      ) : (
        <ActionForm submit="Kirim tautan" action={async (d) => setSent(await api<{ dev_link?: string }>("/auth/forgot-password", { body: { email: d.get("email") } }))}>
          <Field label="Email">
            <input className="field" name="email" type="email" autoComplete="email" required />
          </Field>
        </ActionForm>
      )}
    </AuthShell>
  );
}

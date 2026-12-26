"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ActionForm, AuthShell } from "@/components/AuthForm";
import { GoogleButton } from "@/components/GoogleButton";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";

function Form() {
  const router = useRouter();
  const q = useSearchParams();
  const next = q.get("lanjut") ?? "";
  return (
    <>
      {q.get("galat") === "google" && (
        <div className="mb-5">
          <Notice tone="error">Masuk dengan Google tidak berhasil. Coba lagi atau pakai email dan password.</Notice>
        </div>
      )}
      <ActionForm
        submit="Masuk"
        action={async (d) => {
          await api("/auth/login", { body: { email: d.get("email"), password: d.get("password") } });
          router.push(/^\/(app|admin)(\/|$|\?)/.test(next) ? next : "/app");
        }}
      >
        <Field label="Email">
          <input className="field" name="email" type="email" autoComplete="email" required />
        </Field>
        <Field label="Password">
          <input className="field" name="password" type="password" autoComplete="current-password" required />
        </Field>
        <Link href="/lupa-password" className="inline-block text-blue underline underline-offset-4">
          Lupa password
        </Link>
      </ActionForm>
      <GoogleButton />
    </>
  );
}

export default function Page() {
  return (
    <AuthShell title="Masuk" foot={<>Belum punya akun? <Link href="/daftar" className="text-blue underline underline-offset-4">Buat akun</Link></>}>
      <Suspense>
        <Form />
      </Suspense>
    </AuthShell>
  );
}

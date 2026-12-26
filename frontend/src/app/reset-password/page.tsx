"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ActionForm, AuthShell } from "@/components/AuthForm";
import { Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";

function Form() {
  const router = useRouter();
  const token = useSearchParams().get("token");
  if (!token) return <Notice tone="error">Tautan tidak lengkap. Minta tautan baru dari halaman lupa password.</Notice>;
  return (
    <ActionForm
      submit="Simpan password"
      action={async (d) => {
        await api("/auth/reset-password", { body: { token, password: d.get("password") } });
        router.push("/masuk");
      }}
    >
      <Field label="Password baru" hint="Minimal 8 karakter. Semua sesi lama akan dikeluarkan.">
        <input className="field" name="password" type="password" autoComplete="new-password" minLength={8} required />
      </Field>
    </ActionForm>
  );
}

export default function Page() {
  return (
    <AuthShell title="Buat password baru">
      <Suspense>
        <Form />
      </Suspense>
    </AuthShell>
  );
}

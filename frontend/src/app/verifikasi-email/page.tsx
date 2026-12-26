"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ActionForm, AuthShell } from "@/components/AuthForm";
import { Notice } from "@/components/ui";
import { api } from "@/lib/api";

function Form() {
  const token = useSearchParams().get("token");
  if (!token) return <Notice tone="error">Tautan tidak lengkap. Buka lagi tautan dari email kamu.</Notice>;
  return (
    <ActionForm
      submit="Verifikasi email"
      action={async () => {
        await api("/auth/verify-email", { body: { token } });
        sessionStorage.removeItem("hg_dev_link");
        location.href = "/app";
      }}
    >
      <p>Tekan tombol di bawah untuk memastikan email ini milik kamu.</p>
    </ActionForm>
  );
}

export default function Page() {
  return (
    <AuthShell title="Verifikasi email">
      <Suspense>
        <Form />
      </Suspense>
    </AuthShell>
  );
}

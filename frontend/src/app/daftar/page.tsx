"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ActionForm, AuthShell } from "@/components/AuthForm";
import { GoogleButton } from "@/components/GoogleButton";
import { Field } from "@/components/ui";
import { api } from "@/lib/api";

export default function Page() {
  const router = useRouter();
  return (
    <AuthShell
      title="Buat akun"
      intro="Akun gratis mendapat 5 kali analisis."
      foot={<>Sudah punya akun? <Link href="/masuk" className="text-blue underline underline-offset-4">Masuk</Link></>}
    >
      <ActionForm
        submit="Buat akun"
        action={async (d) => {
          const r = await api<{ dev_link?: string }>("/auth/register", {
            body: { name: d.get("name"), email: d.get("email"), password: d.get("password"), accept_terms: d.get("terms") === "on" },
          });
          if (r.dev_link) sessionStorage.setItem("hg_dev_link", r.dev_link);
          router.push("/app");
        }}
      >
        <Field label="Nama">
          <input className="field" name="name" autoComplete="name" minLength={2} required />
        </Field>
        <Field label="Email">
          <input className="field" name="email" type="email" autoComplete="email" required />
        </Field>
        <Field label="Password" hint="Minimal 8 karakter.">
          <input className="field" name="password" type="password" autoComplete="new-password" minLength={8} required />
        </Field>
        <label className="flex gap-3">
          <input type="checkbox" name="terms" required className="mt-1 size-5 shrink-0 accent-blue" />
          <span>
            Saya menyetujui <Link href="/syarat" className="text-blue underline underline-offset-4">syarat layanan</Link> dan{" "}
            <Link href="/privasi" className="text-blue underline underline-offset-4">kebijakan privasi</Link>.
          </span>
        </label>
      </ActionForm>
      <GoogleButton />
    </AuthShell>
  );
}

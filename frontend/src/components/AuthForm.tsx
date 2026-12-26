"use client";

import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "@/lib/api";
import { Button, Logo, Notice } from "./ui";

export function AuthShell({ title, intro, children, foot }: { title: string; intro?: string; children: ReactNode; foot?: ReactNode }) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-[1fr_1.1fr]">
      <aside className="flex flex-col justify-between bg-navy px-6 py-6 text-white sm:px-10 lg:py-10">
        <Link href="/" aria-label="HoaxGuard, beranda">
          <Logo light />
        </Link>
        <p className="max-w-[18ch] font-news text-4xl leading-tight max-lg:hidden">“Katanya sih begitu” bukan sumber.</p>
      </aside>
      <section className="px-6 py-10 sm:px-12 lg:self-center">
        <div className="mx-auto max-w-md">
          <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
          {intro && <p className="mt-2 text-slate">{intro}</p>}
          <div className="mt-7">{children}</div>
          {foot && <p className="mt-6 text-slate">{foot}</p>}
        </div>
      </section>
    </main>
  );
}

/** Formulir dengan status memproses dan pesan galat yang seragam. */
export function ActionForm({ action, submit, children }: { action: (d: FormData) => Promise<void>; submit: string; children: ReactNode }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function go(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await action(new FormData(e.currentTarget));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Terjadi gangguan. Coba lagi.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={go} className="space-y-5">
      {children}
      {error && <Notice tone="error">{error}</Notice>}
      <Button type="submit" busy={busy} className="w-full">
        {busy ? "Memproses" : submit}
      </Button>
    </form>
  );
}

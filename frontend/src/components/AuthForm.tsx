"use client";

import Link from "next/link";
import { useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { ApiError } from "@/lib/api";
import { Button, Logo, Notice, Stamp } from "./ui";

const CHAIN = ["Info A1, tolong sebarkan", "Kata teman saudara saya begitu", "Mohon maaf sekadar meneruskan"];

export function AuthShell({ title, intro, children, foot }: { title: string; intro?: string; children: ReactNode; foot?: ReactNode }) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-[1fr_1.1fr]">
      <aside className="flex flex-col justify-between overflow-hidden bg-marker px-6 py-6 sm:px-10 lg:py-10">
        <Link href="/" aria-label="HoaxGuard, beranda">
          <Logo />
        </Link>
        <div className="max-lg:hidden" aria-hidden="true">
          {CHAIN.map((t, i) => (
            <p key={t} className="pop mb-3 w-fit max-w-[24rem] rounded-[1.2rem] rounded-tl-none bg-white px-5 py-3 font-news text-xl leading-snug" style={{ "--d": `${0.2 + i * 0.35}s`, marginLeft: `${i * 1.6}rem` } as CSSProperties}>
              {t}
            </p>
          ))}
          <div className="slam mt-2 ml-28 w-fit" style={{ "--d": "1.5s" } as CSSProperties}>
            <Stamp status="UNVERIFIED" className="text-5xl" />
          </div>
        </div>
        <p className="headline text-6xl max-lg:hidden xl:text-7xl">“Katanya sih begitu” bukan sumber.</p>
      </aside>
      <section className="px-6 py-10 sm:px-12 lg:self-center">
        <div className="mx-auto max-w-md">
          <h1 className="headline text-5xl">{title}</h1>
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

"use client";

import { AlertTriangle, Check, CircleHelp, Split, X } from "lucide-react";
import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";
import { STATUS } from "@/lib/format";
import type { Status } from "@/lib/types";

const LOOK = {
  primary: "bg-ink [--base:#fff] [--fill:var(--color-marker)] [--on-fill:var(--color-ink)]",
  dark: "bg-ink [--base:#fff] [--fill:var(--color-marker)] [--on-fill:var(--color-ink)]",
  light: "bg-marker [--base:var(--color-ink)] [--fill:#fff] [--on-fill:var(--color-ink)]",
  outline: "border-2 border-ink bg-white [--base:var(--color-ink)] [--fill:var(--color-marker)] [--on-fill:var(--color-ink)]",
  danger: "border-2 border-bad bg-white [--base:var(--color-bad)] [--fill:var(--color-bad)] [--on-fill:#fff]",
};
type Look = keyof typeof LOOK | "quiet";
const cls = (look: Look, extra: string) =>
  look === "quiet" ? `inline-flex min-h-11 items-center disabled:opacity-50 ${extra}` : `btn ${LOOK[look]} ${extra}`;

export function Button({ look = "primary", className = "", busy, children, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { look?: Look; busy?: boolean }) {
  return (
    <button {...p} disabled={p.disabled || busy} aria-busy={busy} className={cls(look, className)}>
      {look === "quiet" ? <span className="link text-inherit! [color:inherit]">{children}</span> : children}
    </button>
  );
}
export function LinkButton({ look = "primary", className = "", ...p }: ComponentProps<typeof Link> & { look?: Look }) {
  return <Link {...p} className={cls(look, className)} />;
}

export function Logo({ light }: { light?: boolean }) {
  return (
    <span className={`group/logo inline-flex items-center gap-2 text-[1.45rem] leading-none font-extrabold [font-stretch:76%] ${light ? "text-white" : "text-ink"}`}>
      {/* Gelembung pesan yang distabilo lalu dicentang */}
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true" className="transition-transform duration-300 group-hover/logo:-rotate-8">
        <path d="M4 4h24v18H15l-7 7v-7H4z" fill={light ? "#fff" : "#0f3a2d"} />
        <path d="M8 13.6h16v5H8z" fill="#ffd23f" />
        <path d="m11 12 4 4.4L23 7" fill="none" stroke={light ? "#0f3a2d" : "#fff"} strokeWidth="3.2" />
      </svg>
      HoaxGuard
    </span>
  );
}

const ICON: Record<Status, typeof Check> = { TRUE: Check, FALSE: X, MISLEADING: AlertTriangle, UNVERIFIED: CircleHelp, MIXED: Split };
export function StatusIcon({ status, size = 18 }: { status: Status; size?: number }) {
  const I = ICON[status];
  return <I size={size} strokeWidth={2.8} aria-hidden="true" />;
}
export function StatusTag({ status }: { status: Status }) {
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 text-[0.95rem] font-bold ${STATUS[status].text}`}>
      <StatusIcon status={status} size={17} />
      {STATUS[status].label}
    </span>
  );
}
export function Stamp({ status, className = "" }: { status: Status; className?: string }) {
  return <span className={`stamp ${STATUS[status].text} ${className}`}>{STATUS[status].stamp}</span>;
}

export function Notice({ tone = "info", children }: { tone?: "info" | "error" | "ok" | "warn"; children: ReactNode }) {
  const look = { info: "bg-tint", error: "bg-blush", ok: "bg-[#d5eedd]", warn: "bg-[#ffeeb0]" }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`turn rounded-md px-4 py-3 ${look}`}>
      {children}
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block font-bold">{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-sm text-slate">{hint}</span>}
    </label>
  );
}

export function PageHead({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <h1 className="headline text-5xl">{title}</h1>
      {children}
    </header>
  );
}

export function Loading({ label = "Memuat data" }: { label?: string }) {
  return (
    <p role="status" className="py-10">
      <span className="scan px-1 py-0.5 font-semibold">{label}</span>
    </p>
  );
}

export function Pager({ page, pages, go }: { page: number; pages: number; go: (n: number) => void }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Halaman" className="mt-6 flex flex-wrap items-center gap-4">
      <Button look="outline" disabled={page <= 1} onClick={() => go(page - 1)}>
        Sebelumnya
      </Button>
      <span className="text-slate">
        Halaman {page} dari {pages}
      </span>
      <Button look="outline" disabled={page >= pages} onClick={() => go(page + 1)}>
        Berikutnya
      </Button>
    </nav>
  );
}

"use client";

import { AlertTriangle, Check, CircleHelp, Split, X } from "lucide-react";
import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";
import { STATUS } from "@/lib/format";
import type { Status } from "@/lib/types";

const LOOK = {
  primary: "bg-blue text-white hover:bg-deep",
  dark: "bg-navy text-white hover:bg-deep",
  light: "bg-white text-navy hover:bg-ice",
  outline: "border border-[#8a9bb5] bg-white text-navy hover:border-navy",
  danger: "border border-bad bg-white text-bad hover:bg-bad hover:text-white",
  quiet: "text-blue underline underline-offset-4 hover:text-navy px-0!",
};
const BASE =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-55";

type Look = keyof typeof LOOK;
export function Button({ look = "primary", className = "", busy, children, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { look?: Look; busy?: boolean }) {
  return (
    <button {...p} disabled={p.disabled || busy} aria-busy={busy} className={`${BASE} ${LOOK[look]} ${className}`}>
      {children}
    </button>
  );
}
export function LinkButton({ look = "primary", className = "", ...p }: ComponentProps<typeof Link> & { look?: Look }) {
  return <Link {...p} className={`${BASE} ${LOOK[look]} ${className}`} />;
}

export function Logo({ light }: { light?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-2 text-lg font-bold tracking-tight ${light ? "text-white" : "text-navy"}`}>
      {/* Tanda kutip di dalam bingkai periksa: ucapan yang sedang diteliti */}
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
        <path d="M2 8V2h6M18 2h6v6M24 18v6h-6M8 24H2v-6" fill="none" stroke={light ? "#fff" : "#0b1f3f"} strokeWidth="2.6" />
        <path d="M7.5 17v-4.6c0-2.5 1.2-4 3.6-4.6v2c-1 .4-1.5 1.1-1.5 2h1.6V17zm7.2 0v-4.6c0-2.5 1.2-4 3.6-4.6v2c-1 .4-1.5 1.1-1.5 2h1.6V17z" fill="#19b3cf" />
      </svg>
      HoaxGuard
    </span>
  );
}

const ICON: Record<Status, typeof Check> = { TRUE: Check, FALSE: X, MISLEADING: AlertTriangle, UNVERIFIED: CircleHelp, MIXED: Split };
export function StatusIcon({ status, size = 18 }: { status: Status; size?: number }) {
  const I = ICON[status];
  return <I size={size} strokeWidth={2.6} aria-hidden="true" />;
}
export function StatusTag({ status }: { status: Status }) {
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold ${STATUS[status].text}`}>
      <StatusIcon status={status} size={16} />
      {STATUS[status].label}
    </span>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "error" | "ok" | "warn"; children: ReactNode }) {
  const look = {
    info: "border-blue bg-ice",
    error: "border-bad bg-[#fdf0ef]",
    ok: "border-ok bg-[#eaf6f2]",
    warn: "border-warn bg-[#fdf3e7]",
  }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded-sm border-l-4 px-4 py-3 text-[0.95rem] ${look}`}>
      {children}
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1.5 block font-semibold">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-sm text-slate">{hint}</span>}
    </label>
  );
}

export function PageHead({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      {children}
    </header>
  );
}

export function Loading({ label = "Memuat data" }: { label?: string }) {
  return (
    <div role="status" className="py-10 text-slate">
      <div className="mb-3 h-1 w-40 overflow-hidden rounded-full bg-line">
        <div className="sweep h-full w-2/5 bg-blue" />
      </div>
      {label}
    </div>
  );
}

export function Pager({ page, pages, go }: { page: number; pages: number; go: (n: number) => void }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Halaman" className="mt-6 flex items-center gap-4">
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

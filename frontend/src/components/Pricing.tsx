"use client";

import { Check } from "lucide-react";
import { useApi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import type { Plan } from "@/lib/types";
import { LinkButton, Loading, Notice } from "./ui";

/** Harga dan kuota dibaca dari server, sehingga selalu sama dengan pengaturan admin. */
export function Pricing() {
  const { data, error } = useApi<{ plans: Plan[] }>("/subscription/plans");
  if (error) return <Notice tone="error">Daftar paket belum bisa dimuat. {error.message}</Notice>;
  if (!data) return <Loading label="Memuat paket" />;
  return (
    <div className="grid border-y border-line md:grid-cols-3">
      {data.plans.map((p) => {
        const main = p.id === "premium";
        return (
          <article key={p.id} className={`flex flex-col px-6 py-8 max-md:border-b max-md:border-line md:border-l md:border-line md:first:border-l-0 ${main ? "bg-navy text-white" : ""}`}>
            <h3 className="text-xl font-semibold">{p.name}</h3>
            <p className="mt-3 text-4xl font-bold tracking-tight">{rupiah(p.price_idr)}</p>
            <p className={main ? "text-[#b9c9e2]" : "text-slate"}>
              {p.price_idr ? `per ${p.duration_days} hari` : p.duration_days ? `selama ${p.duration_days} hari` : "selamanya"}
            </p>
            <p className="mt-4">{p.description}</p>
            <ul className="mt-5 mb-7 space-y-2">
              {p.features.map((f) => (
                <li key={f} className="flex gap-2.5">
                  <Check size={18} strokeWidth={2.6} className={`mt-1 shrink-0 ${main ? "text-cyan" : "text-blue"}`} aria-hidden="true" />
                  {f}
                </li>
              ))}
            </ul>
            <LinkButton look={main ? "light" : "outline"} href={p.id === "free" ? "/daftar" : "/app/langganan"} className="mt-auto self-start">
              {p.id === "free" ? "Buat akun gratis" : p.id === "trial" ? "Mulai uji coba" : "Pilih Premium"}
            </LinkButton>
          </article>
        );
      })}
    </div>
  );
}

"use client";

import { useApi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import type { Plan } from "@/lib/types";
import { useSeen } from "./motion";
import { LinkButton, Loading, Notice } from "./ui";

/** Harga ditulis di nota warung. Isinya dibaca dari server, jadi selalu sama dengan pengaturan admin. */
export function Pricing() {
  const { data, error } = useApi<{ plans: Plan[] }>("/subscription/plans");
  const [ref, seen] = useSeen<HTMLDivElement>();
  return (
    <div ref={ref}>
      {error && <Notice tone="error">Daftar paket belum bisa dimuat. {error.message}</Notice>}
      {!data && !error && <Loading label="Memuat paket" />}
      <div className="grid items-start gap-x-6 gap-y-8 md:grid-cols-3">
        {data?.plans.map((p, i) => {
          const main = p.id === "premium";
          return (
            <article
              key={p.id}
              className={`torn flex flex-col px-6 pt-7 transition-[translate,rotate,opacity] duration-500 ease-(--ease-slide) hover:-translate-y-2 hover:rotate-0 ${main ? "on-dark bg-ink text-white md:-mt-6" : "bg-blush"} ${["md:rotate-[-1.3deg]", "md:rotate-[0.8deg]", "md:rotate-[-0.5deg]"][i % 3]} ${seen ? "" : "translate-y-10 opacity-0"}`}
              style={{ transitionDelay: seen ? "0ms" : `${i * 90}ms` }}
            >
              <h3 className="text-xl font-bold">{p.name}</h3>
              <p className="mt-1 min-h-[3.2em]">{p.description}</p>
              <ul className={`mt-4 border-y-2 border-dashed py-4 ${main ? "border-white/50" : "border-ink/50"}`}>
                {p.features.map((f) => (
                  <li key={f} className="py-1">
                    {f}
                  </li>
                ))}
              </ul>
              <p className="mt-4 flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="font-bold">Total</span>
                <span className={`headline text-5xl ${main ? "text-marker" : ""}`}>{rupiah(p.price_idr)}</span>
              </p>
              <p className="text-right">{p.price_idr ? `untuk ${p.duration_days} hari` : p.duration_days ? `selama ${p.duration_days} hari` : "selamanya"}</p>
              <LinkButton look={main ? "light" : "primary"} href={p.id === "free" ? "/daftar" : "/app/langganan"} className="mt-6 mb-7">
                {p.id === "free" ? "Buat akun gratis" : p.id === "trial" ? "Mulai uji coba" : "Pilih Premium"}
              </LinkButton>
            </article>
          );
        })}
      </div>
    </div>
  );
}

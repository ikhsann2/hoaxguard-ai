"use client";

import Link from "next/link";
import { AnalysisList } from "@/components/AnalysisList";
import { useSession } from "@/components/Shell";
import { LinkButton, Loading, Notice, PageHead } from "@/components/ui";
import { useApi } from "@/lib/api";
import { date, STATUS } from "@/lib/format";
import type { ListItem, Paged, Status } from "@/lib/types";

const ORDER: Status[] = ["FALSE", "MISLEADING", "MIXED", "UNVERIFIED", "TRUE"];

export default function Page() {
  const { profile, usage } = useSession();
  const { data, error } = useApi<Paged<ListItem>>("/analysis/history");
  const t = usage.totals;
  return (
    <>
      <PageHead title={`Halo, ${profile.full_name.split(" ")[0]}`}>
        <LinkButton href="/app/verifikasi">Mulai Verifikasi</LinkButton>
      </PageHead>

      <div className="grid gap-px overflow-hidden rounded-md border border-line bg-line lg:grid-cols-[1.6fr_1fr]">
        <section className="bg-white p-6" aria-labelledby="hasil">
          <h2 id="hasil" className="font-semibold">
            {t.all} analisis selesai
          </h2>
          {t.all > 0 && (
            <div className="mt-4 flex h-4 gap-0.5 overflow-hidden rounded-sm" aria-hidden="true">
              {ORDER.filter((s) => t[s]).map((s) => (
                <i key={s} className={STATUS[s].tone} style={{ flexGrow: t[s] }} />
              ))}
            </div>
          )}
          <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
            {ORDER.map((s) => (
              <div key={s} className="flex flex-col-reverse">
                <dt className={`text-sm font-semibold ${STATUS[s].text}`}>{STATUS[s].label}</dt>
                <dd className="text-2xl font-bold tabular-nums">{t[s]}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="bg-ice p-6" aria-labelledby="kuota">
          <h2 id="kuota" className="font-semibold">
            Paket {usage.plan_name}
          </h2>
          <p className="mt-3 text-4xl font-bold tabular-nums">{usage.remaining}</p>
          <p>dari {usage.quota} analisis tersisa</p>
          <div className="mt-4 h-2 overflow-hidden rounded-full bg-white" role="progressbar" aria-label="Kuota terpakai" aria-valuemin={0} aria-valuemax={usage.quota} aria-valuenow={usage.used}>
            <div className="h-full bg-blue" style={{ width: `${Math.min((usage.used / Math.max(usage.quota, 1)) * 100, 100)}%` }} />
          </div>
          <p className="mt-3 text-sm text-slate">{usage.ends_at ? `Berlaku sampai ${date(usage.ends_at)}` : "Berlaku selama akun aktif"}</p>
          <Link href="/app/langganan" className="mt-3 inline-block font-semibold text-blue underline underline-offset-4">
            {usage.trial_available ? "Coba Premium 7 hari" : "Kelola langganan"}
          </Link>
        </section>
      </div>

      <h2 className="mt-12 mb-4 text-xl font-bold">Aktivitas terakhir</h2>
      {error ? (
        <Notice tone="error">{error.message}</Notice>
      ) : !data ? (
        <Loading />
      ) : data.items.length ? (
        <AnalysisList items={data.items.slice(0, 5)} />
      ) : (
        <p className="border-y border-line py-8 text-slate">Belum ada analisis. Tempel pesan yang ingin kamu periksa untuk memulai.</p>
      )}
    </>
  );
}

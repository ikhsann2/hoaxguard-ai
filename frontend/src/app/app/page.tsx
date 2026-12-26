"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { AnalysisList } from "@/components/AnalysisList";
import { Count } from "@/components/motion";
import { useSession } from "@/components/Shell";
import { Button, LinkButton, Loading, Notice } from "@/components/ui";
import { useApi } from "@/lib/api";
import { date, STATUS } from "@/lib/format";
import type { ListItem, Paged, Status, Usage } from "@/lib/types";

const ORDER: Status[] = ["FALSE", "MISLEADING", "MIXED", "UNVERIFIED", "TRUE"];

function greeting(): string {
  const h = new Date().getHours();
  return h < 4 ? "Belum tidur" : h < 11 ? "Pagi" : h < 15 ? "Siang" : h < 18 ? "Sore" : "Malam";
}

/** Kuota kecil digambar sebagai karcis yang disobek satu per satu, kuota besar sebagai batang. */
function Quota({ usage }: { usage: Usage }) {
  if (usage.quota > 20)
    return (
      <div className="h-4 overflow-hidden rounded-[1px] bg-white/70" aria-hidden="true">
        <div className="grow-x h-full bg-ink" style={{ width: `${(usage.remaining / Math.max(usage.quota, 1)) * 100}%` }} />
      </div>
    );
  return (
    <div className="flex flex-wrap gap-1.5" aria-hidden="true">
      {Array.from({ length: usage.quota }, (_, i) => {
        const left = i < usage.remaining;
        return (
          <i
            key={i}
            className={`pop h-9 w-6 rounded-[2px] bg-[radial-gradient(circle_at_0_50%,var(--color-marker)_4px,transparent_4.5px),radial-gradient(circle_at_100%_50%,var(--color-marker)_4px,transparent_4.5px)] ${left ? "bg-ink" : "translate-y-1 rotate-12 bg-ink/20"}`}
            style={{ "--d": `${i * 0.035}s` } as CSSProperties}
          />
        );
      })}
    </div>
  );
}

export default function Page() {
  const { profile, usage } = useSession();
  const router = useRouter();
  const { data, error } = useApi<Paged<ListItem>>("/analysis/history");
  const [hello, setHello] = useState("Halo");
  useEffect(() => setHello(greeting()), []);
  const t = usage.totals;

  function start(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    sessionStorage.setItem("hg_draft", String(new FormData(e.currentTarget).get("draft") ?? ""));
    router.push("/app/verifikasi?mode=teks");
  }
  return (
    <>
      <h1 className="headline text-6xl">
        {hello}, {profile.full_name.split(" ")[0]}
      </h1>
      <form onSubmit={start} className="mt-6 mb-10">
        <label htmlFor="draft" className="mb-2 block text-lg">
          Ada pesan yang bikin ragu? Tempel di sini.
        </label>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch">
          <textarea id="draft" name="draft" rows={2} maxLength={15000} className="field grow resize-none font-news text-xl" required />
          <Button type="submit" className="px-7 text-lg">
            Periksa
          </Button>
        </div>
      </form>

      <div className="grid gap-5 lg:grid-cols-[1.7fr_1fr]">
        <section aria-labelledby="hasil" className="border-y-2 border-ink py-6">
          <h2 id="hasil" className="flex items-baseline gap-3">
            <span className="headline text-7xl">
              <Count to={t.all} />
            </span>
            <span className="text-lg font-bold">analisis selesai</span>
          </h2>
          {t.all > 0 && (
            <div className="grow-x mt-4 flex h-7 gap-1" aria-hidden="true">
              {ORDER.filter((s) => t[s]).map((s) => (
                <i key={s} className={STATUS[s].tone} style={{ flexGrow: t[s] }} />
              ))}
            </div>
          )}
          <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-2">
            {ORDER.map((s) => (
              <div key={s} className={`flex items-baseline gap-2 font-bold ${t[s] ? STATUS[s].text : "text-slate"}`}>
                <dd className="text-xl tabular-nums">{t[s]}</dd>
                <dt className="text-[0.95rem]">{STATUS[s].label}</dt>
              </div>
            ))}
          </dl>
        </section>
        <section aria-labelledby="kuota" className="torn bg-marker px-6 pt-6">
          <h2 id="kuota" className="font-bold">
            Paket {usage.plan_name}
          </h2>
          <p className="mb-4 text-lg">
            Sisa <strong>{usage.remaining}</strong> dari {usage.quota} analisis
          </p>
          <Quota usage={usage} />
          <p className="mt-4 text-[0.95rem]">{usage.ends_at ? `Berlaku sampai ${date(usage.ends_at)}` : "Tidak ada batas waktu"}</p>
          <LinkButton href="/app/langganan" className="mt-3 mb-6 [--fill:#fff]!">
            {usage.trial_available ? "Coba Premium 7 hari" : "Kelola langganan"}
          </LinkButton>
        </section>
      </div>

      <h2 className="headline mt-14 mb-5 text-4xl">Terakhir diperiksa</h2>
      {error ? (
        <Notice tone="error">{error.message}</Notice>
      ) : !data ? (
        <Loading />
      ) : data.items.length ? (
        <AnalysisList items={data.items.slice(0, 5)} />
      ) : (
        <p className="border-y-2 border-ink py-8 text-lg">Masih kosong. Pesan pertama yang kamu periksa akan muncul di sini.</p>
      )}
    </>
  );
}

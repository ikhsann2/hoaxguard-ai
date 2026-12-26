"use client";

import Link from "next/link";
import { Table } from "@/components/Table";
import { Loading, Notice, PageHead } from "@/components/ui";
import { useApi } from "@/lib/api";
import { dateTime, percent, rupiah, STATUS } from "@/lib/format";
import type { Status } from "@/lib/types";

type Data = {
  users: { total: number; premium: number; trial: number; free: number };
  analyses: { total: number; failed: number; by_status: Partial<Record<Status, number>>; daily: { date: string; count: number }[] };
  revenue: { total: number; last_30_days: number };
  api: { provider: string; calls: number; ok: number; avg_ms: number }[];
  errors: { provider: string; error: string; at: string }[];
  open_complaints: number;
  providers: { name: string; label: string; group: string; active: boolean }[];
};
const GROUP: Record<string, string> = { web: "Pencarian web", factcheck: "Pemeriksa fakta", social: "Media sosial" };

function Figure({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="flex flex-col-reverse justify-end bg-white p-5">
      <dt className="text-slate">
        {label}
        {sub && <span className="block text-sm">{sub}</span>}
      </dt>
      <dd className="text-3xl font-bold tabular-nums">{value}</dd>
    </div>
  );
}

export default function Page() {
  const { data: d, error } = useApi<Data>("/admin/analytics");
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!d) return <Loading />;
  const max = Math.max(...d.analyses.daily.map((x) => x.count), 1);
  return (
    <>
      <PageHead title="Ringkasan admin" />
      {d.open_complaints > 0 && (
        <div className="mb-6">
          <Notice tone="warn">
            {d.open_complaints} pengaduan belum ditangani. <Link href="/admin/pengaduan" className="font-semibold text-blue underline underline-offset-4">Buka pengaduan</Link>
          </Notice>
        </div>
      )}
      <dl className="grid gap-px overflow-hidden rounded-md border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
        <Figure label="Pengguna" value={d.users.total} sub={`${d.users.free} gratis, ${d.users.trial} uji coba, ${d.users.premium} Premium`} />
        <Figure label="Analisis" value={d.analyses.total} sub={`${d.analyses.failed} gagal`} />
        <Figure label="Pendapatan 30 hari" value={rupiah(d.revenue.last_30_days)} />
        <Figure label="Total pendapatan" value={rupiah(d.revenue.total)} />
      </dl>

      <h2 className="mt-12 mb-1 text-xl font-bold">Analisis per hari, 30 hari terakhir</h2>
      <p className="mb-4 text-slate">Terbanyak {max} dalam sehari.</p>
      <div className="flex h-36 items-end gap-1 border-b border-navy" role="img" aria-label={`Grafik batang analisis per hari, total ${d.analyses.daily.reduce((a, x) => a + x.count, 0)}`}>
        {d.analyses.daily.map((x) => (
          <div key={x.date} title={`${x.date}: ${x.count}`} className="grow rounded-t-sm bg-blue" style={{ height: `${(x.count / max) * 100}%` }} />
        ))}
      </div>
      <p className="mt-1 flex justify-between text-sm text-slate">
        <span>{d.analyses.daily[0]?.date}</span>
        <span>{d.analyses.daily.at(-1)?.date}</span>
      </p>

      <div className="mt-12 grid gap-12 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 text-xl font-bold">Hasil analisis</h2>
          <dl className="border-t border-line">
            {(Object.keys(STATUS) as Status[]).map((s) => (
              <div key={s} className="flex justify-between border-b border-line py-2.5">
                <dt className={`font-semibold ${STATUS[s].text}`}>{STATUS[s].label}</dt>
                <dd className="tabular-nums">{d.analyses.by_status[s] ?? 0}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section>
          <h2 className="mb-3 text-xl font-bold">Sumber riset</h2>
          <ul className="border-t border-line">
            {d.providers.map((p) => (
              <li key={p.name} className="flex justify-between gap-4 border-b border-line py-2.5">
                <span>
                  {p.label} <span className="text-sm text-slate">{GROUP[p.group]}</span>
                </span>
                <span className={`font-semibold ${p.active ? "text-ok" : "text-slate"}`}>{p.active ? "Aktif" : "Belum diisi"}</span>
              </li>
            ))}
          </ul>
          <Link href="/admin/layanan" className="mt-3 inline-block font-semibold text-blue underline underline-offset-4">Atur API key</Link>
        </section>
      </div>

      <h2 className="mt-12 mb-3 text-xl font-bold">Pemakaian API, 7 hari terakhir</h2>
      {d.api.length ? (
        <Table head={["Layanan", "Panggilan", "Berhasil", "Rata-rata"]}>
          {d.api.map((a) => (
            <tr key={a.provider}>
              <td>{a.provider}</td>
              <td className="tabular-nums">{a.calls}</td>
              <td className="tabular-nums">{percent(a.ok / a.calls)}</td>
              <td className="tabular-nums">{a.avg_ms.toLocaleString("id-ID")} ms</td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="text-slate">Belum ada panggilan API.</p>
      )}
      <h2 className="mt-12 mb-3 text-xl font-bold">Galat terbaru</h2>
      {d.errors.length ? (
        <Table head={["Waktu", "Asal", "Pesan"]}>
          {d.errors.map((e, i) => (
            <tr key={i}>
              <td className="whitespace-nowrap">{dateTime(e.at)}</td>
              <td>{e.provider}</td>
              <td>{e.error}</td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="text-slate">Tidak ada galat.</p>
      )}
    </>
  );
}

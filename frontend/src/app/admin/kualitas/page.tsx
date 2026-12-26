"use client";

import { AnalysisList } from "@/components/AnalysisList";
import { Table } from "@/components/Table";
import { Loading, Notice, PageHead } from "@/components/ui";
import { useApi } from "@/lib/api";
import { KIND, percent, STATUS } from "@/lib/format";
import type { ListItem, Status } from "@/lib/types";

type M = {
  n: number; accuracy: number | null; decided_accuracy: number | null; coverage: number | null;
  matrix: Record<Status, Record<Status, number>>; per_label: Record<Status, { precision: number | null; recall: number | null; f1: number | null; support: number }>;
};
const ORDER: Status[] = ["TRUE", "FALSE", "MISLEADING", "MIXED", "UNVERIFIED"];

export default function Page() {
  const { data: d, error } = useApi<{ overall: M; by_kind: Record<"text" | "image" | "url", M>; queue: ListItem[] }>("/admin/quality");
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!d) return <Loading />;
  return (
    <>
      <PageHead title="Kualitas hasil" />
      <Notice>
        {d.overall.n < 100 ? `Baru ${d.overall.n} laporan yang ditinjau manusia. Angka di bawah belum cukup untuk mengklaim tingkat akurasi apa pun.` : `Dihitung dari ${d.overall.n} laporan yang ditinjau manusia. Lakukan pengujian independen sebelum mempublikasikan angka akurasi.`}
      </Notice>
      <h2 className="mt-10 mb-3 text-xl font-bold">Akurasi menurut jenis</h2>
      <Table head={["Jenis", "Ditinjau", "Akurasi", "Akurasi saat memutuskan", "Cakupan"]}>
        {([["Semua", d.overall], [KIND.text, d.by_kind.text], [KIND.image, d.by_kind.image], [KIND.url, d.by_kind.url]] as [string, M][]).map(([k, m]) => (
          <tr key={k}><td className="font-semibold">{k}</td><td>{m.n}</td><td>{percent(m.accuracy)}</td><td>{percent(m.decided_accuracy)}</td><td>{percent(m.coverage)}</td></tr>
        ))}
      </Table>
      <h2 className="mt-10 mb-3 text-xl font-bold">Ketepatan tiap status</h2>
      <Table head={["Status", "Precision", "Recall", "F1", "Jumlah label"]}>
        {ORDER.map((s) => {
          const p = d.overall.per_label[s];
          return <tr key={s}><td className={`font-semibold ${STATUS[s].text}`}>{STATUS[s].label}</td><td>{percent(p.precision)}</td><td>{percent(p.recall)}</td><td>{percent(p.f1)}</td><td>{p.support}</td></tr>;
        })}
      </Table>
      <h2 className="mt-10 mb-1 text-xl font-bold">Confusion matrix</h2>
      <p className="mb-3 text-slate">Baris adalah penilaian manusia, kolom adalah hasil sistem.</p>
      <Table head={["", ...ORDER.map((s) => STATUS[s].label)]}>
        {ORDER.map((h) => <tr key={h}><td className="font-semibold">{STATUS[h].label}</td>{ORDER.map((p) => <td key={p} className={`tabular-nums ${h === p ? "font-bold text-ok" : ""}`}>{d.overall.matrix[h][p]}</td>)}</tr>)}
      </Table>
      <h2 className="mt-12 mb-3 text-xl font-bold">Menunggu ditinjau</h2>
      {d.queue.length ? <AnalysisList items={d.queue} base="/admin/kualitas" /> : <p className="text-slate">Semua laporan sudah ditinjau.</p>}
    </>
  );
}

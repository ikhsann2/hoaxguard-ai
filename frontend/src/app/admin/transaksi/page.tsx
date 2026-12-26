"use client";

import { useState } from "react";
import { Table } from "@/components/Table";
import { Loading, Notice, PageHead, Pager } from "@/components/ui";
import { useApi } from "@/lib/api";
import { dateTime, rupiah } from "@/lib/format";
import type { Paged } from "@/lib/types";

type Row = { id: string; email: string; invoice_no: string; provider: string; amount: number; status: string; created_at: string };
const PAY: Record<string, string> = { paid: "Lunas", pending: "Menunggu", failed: "Gagal", expired: "Kedaluwarsa", refunded: "Dikembalikan" };

export default function Page() {
  const [page, setPage] = useState(1);
  const { data, error } = useApi<Paged<Row>>(`/admin/payments?page=${page}`);
  return (
    <>
      <PageHead title="Transaksi" />
      {error && <Notice tone="error">{error.message}</Notice>}
      {!data ? !error && <Loading /> : data.items.length ? (
        <>
          <Table head={["Waktu", "Invoice", "Pengguna", "Gateway", "Jumlah", "Status"]}>
            {data.items.map((p) => (
              <tr key={p.id}>
                <td className="whitespace-nowrap">{dateTime(p.created_at)}</td><td>{p.invoice_no}</td><td>{p.email}</td><td className="capitalize">{p.provider}</td>
                <td className="tabular-nums">{rupiah(p.amount)}</td><td className="font-semibold">{PAY[p.status]}</td>
              </tr>
            ))}
          </Table>
          <Pager page={page} pages={data.pages} go={setPage} />
        </>
      ) : <p className="border-y border-line py-8 text-slate">Belum ada transaksi. Isi key Midtrans atau Xendit di Layanan dan API key untuk menerima pembayaran.</p>}
    </>
  );
}

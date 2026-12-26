"use client";

import { useState, type FormEvent } from "react";
import { useSession } from "@/components/Shell";
import { Table } from "@/components/Table";
import { Button, Loading, Notice, PageHead, Pager } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import { date } from "@/lib/format";
import type { Paged } from "@/lib/types";

type Row = { id: string; email: string; name: string; role: string; is_active: boolean; verified: boolean; plan: string; used: number; quota: number; created_at: string };

export default function Page() {
  const { profile } = useSession();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [err, setErr] = useState("");
  const { data, error, reload } = useApi<Paged<Row>>(`/admin/users?page=${page}&q=${encodeURIComponent(q)}`);
  async function patch(id: string, body: object) {
    setErr("");
    await api(`/admin/users/${id}`, { method: "PATCH", body }).catch((e: ApiError) => setErr(e.message));
    reload();
  }
  return (
    <>
      <PageHead title="Pengguna" />
      <form className="mb-6 flex gap-3" role="search" onSubmit={(e: FormEvent<HTMLFormElement>) => (e.preventDefault(), setPage(1), setQ(String(new FormData(e.currentTarget).get("q"))))}>
        <input name="q" type="search" className="field max-w-sm" placeholder="Cari nama atau email" aria-label="Cari nama atau email" />
        <Button type="submit" look="outline">Cari</Button>
      </form>
      {(err || error) && <Notice tone="error">{err || error!.message}</Notice>}
      {!data ? !error && <Loading /> : (
        <>
          <Table head={["Pengguna", "Paket", "Terpakai", "Terdaftar", "Tindakan"]}>
            {data.items.map((u) => (
              <tr key={u.id} className={u.is_active ? "" : "text-slate"}>
                <td>
                  <span className="font-semibold">{u.name}</span> {u.role === "admin" && "(admin)"}
                  <span className="block">{u.email}</span>
                  {(!u.verified || !u.is_active) && <span className="text-sm">{u.is_active ? "Email belum diverifikasi" : "Dinonaktifkan"}</span>}
                </td>
                <td>{u.plan}</td>
                <td className="tabular-nums">{u.used} dari {u.quota}</td>
                <td className="whitespace-nowrap">{date(u.created_at)}</td>
                <td>
                  {u.id === profile.id ? <span className="text-slate">Akun kamu</span> : (
                    <span className="flex gap-5">
                      <Button look="quiet" className="min-h-0!" onClick={() => patch(u.id, { is_active: !u.is_active })}>{u.is_active ? "Nonaktifkan" : "Aktifkan"}</Button>
                      <Button look="quiet" className="min-h-0!" onClick={() => patch(u.id, { role: u.role === "admin" ? "user" : "admin" })}>{u.role === "admin" ? "Cabut admin" : "Jadikan admin"}</Button>
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </Table>
          <Pager page={page} pages={data.pages} go={setPage} />
        </>
      )}
    </>
  );
}

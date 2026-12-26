"use client";

import Link from "next/link";
import { ActionForm } from "@/components/AuthForm";
import { Field, Loading, Notice, PageHead } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { dateTime } from "@/lib/format";

type Row = { id: string; analysis_id: string; email: string; message: string; status: "open" | "resolved"; response: string; created_at: string };

export default function Page() {
  const { data, error, reload } = useApi<Row[]>("/admin/complaints");
  return (
    <>
      <PageHead title="Pengaduan" />
      {error && <Notice tone="error">{error.message}</Notice>}
      {!data ? !error && <Loading /> : !data.length ? <p className="border-y border-line py-8 text-slate">Belum ada pengaduan.</p> : (
        <ul className="divide-y divide-line border-y border-line">
          {data.map((c) => (
            <li key={c.id} className="grid gap-6 py-6 lg:grid-cols-2">
              <div>
                <p className="text-sm text-slate">{c.email}, {dateTime(c.created_at)}</p>
                <p className="mt-1 whitespace-pre-wrap [overflow-wrap:anywhere]">{c.message}</p>
                <Link href={`/admin/kualitas/${c.analysis_id}`} className="mt-2 inline-block font-semibold text-blue underline underline-offset-4">Buka laporan</Link>
              </div>
              {c.status === "resolved" ? <p><strong className="text-ok">Selesai.</strong> {c.response}</p> : (
                <ActionForm submit="Tandai selesai" action={async (d) => { await api(`/admin/complaints/${c.id}`, { method: "PATCH", body: { status: "resolved", response: d.get("response") } }); reload(); }}>
                  <Field label="Catatan penanganan"><textarea name="response" className="field" maxLength={2000} /></Field>
                </ActionForm>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

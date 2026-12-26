"use client";

import { useParams, useRouter } from "next/navigation";
import { ActionForm } from "@/components/AuthForm";
import { ReportView } from "@/components/ReportView";
import { Field, Loading, Notice } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { STATUS } from "@/lib/format";
import type { Report, Status } from "@/lib/types";

export default function Page() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data: r, error } = useApi<Report>(`/admin/analysis/${id}`);
  if (error) return <Notice tone="error">{error.message}</Notice>;
  if (!r) return <Loading />;
  if (r.state !== "done") return <Notice>Laporan ini tidak selesai: {r.error || "masih diproses"}</Notice>;
  return (
    <>
      <section className="mb-12 max-w-2xl rounded-md bg-tint p-6">
        <h2 className="headline mb-1 text-4xl">Peninjauan manusia</h2>
        <p className="mb-5">Periksa sumbernya sendiri, lalu pilih status yang seharusnya.</p>
        <ActionForm
          submit="Simpan peninjauan"
          action={async (d) => {
            await api(`/admin/quality/${id}`, { method: "PUT", body: { human_label: d.get("label"), notes: d.get("notes") } });
            router.push("/admin/kualitas");
          }}
        >
          <Field label="Status yang benar">
            <select name="label" className="field" required defaultValue="">
              <option value="" disabled>Pilih status</option>
              {(Object.keys(STATUS) as Status[]).map((s) => <option key={s} value={s}>{STATUS[s].label}</option>)}
            </select>
          </Field>
          <Field label="Catatan"><textarea name="notes" className="field" maxLength={1000} /></Field>
        </ActionForm>
      </section>
      {r.submitted_text && <details className="mb-8"><summary className="font-semibold text-pen">Teks yang dikirim pengguna</summary><p className="mt-2 font-news text-lg whitespace-pre-wrap">{r.submitted_text}</p></details>}
      <ReportView r={r} />
    </>
  );
}

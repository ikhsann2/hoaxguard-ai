"use client";

import { useParams } from "next/navigation";
import { ReportView } from "@/components/ReportView";
import { SiteFooter, SiteNav } from "@/components/Site";
import { LinkButton, Loading, Notice } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Report } from "@/lib/types";

export default function Page() {
  const { token } = useParams<{ token: string }>();
  const { data, error } = useApi<Report>(`/shared/${token}`);
  return (
    <>
      <SiteNav />
      <main className="mx-auto min-h-[60vh] max-w-[1000px] px-5 py-12 sm:px-8">
        {error ? <Notice tone="error">{error.message}</Notice> : data ? <ReportView r={data} actions={<LinkButton href="/daftar" className="mt-6">Periksa berita lain</LinkButton>} /> : <Loading label="Memuat laporan" />}
      </main>
      <SiteFooter />
    </>
  );
}

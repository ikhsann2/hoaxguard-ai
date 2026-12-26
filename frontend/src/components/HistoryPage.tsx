"use client";

import { useState, type FormEvent } from "react";
import { useApi } from "@/lib/api";
import { STATUS } from "@/lib/format";
import type { ListItem, Paged, Status } from "@/lib/types";
import { AnalysisList } from "./AnalysisList";
import { Button, Loading, Notice, PageHead, Pager } from "./ui";

export function HistoryPage({ title, shared = false, empty }: { title: string; shared?: boolean; empty: string }) {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const { data, error } = useApi<Paged<ListItem> & { history_limit: number }>(`/analysis/history?page=${page}&status=${status}&q=${encodeURIComponent(q)}&shared=${shared}`);
  return (
    <>
      <PageHead title={title} />
      <form
        role="search"
        className="mb-6 flex flex-wrap gap-3"
        onSubmit={(e: FormEvent<HTMLFormElement>) => {
          e.preventDefault();
          setPage(1);
          setQ(String(new FormData(e.currentTarget).get("q") ?? ""));
        }}
      >
        <input name="q" type="search" className="field max-w-sm" placeholder="Cari judul" aria-label="Cari judul" />
        <select className="field w-auto!" aria-label="Status" value={status} onChange={(e) => (setPage(1), setStatus(e.target.value))}>
          <option value="">Semua status</option>
          {(Object.keys(STATUS) as Status[]).map((s) => (
            <option key={s} value={s}>
              {STATUS[s].label}
            </option>
          ))}
        </select>
        <Button type="submit" look="outline">
          Cari
        </Button>
      </form>
      {error ? (
        <Notice tone="error">{error.message}</Notice>
      ) : !data ? (
        <Loading />
      ) : (
        <>
          {data.items.length ? <AnalysisList items={data.items} /> : <p className="border-y border-line py-8 text-slate">{q || status ? "Tidak ada yang cocok dengan pencarian ini." : empty}</p>}
          {data.history_limit > 0 && data.items.length > 0 && <p className="mt-4 text-slate">Paket gratis menampilkan {data.history_limit} analisis terakhir.</p>}
          <Pager page={page} pages={data.pages} go={setPage} />
        </>
      )}
    </>
  );
}

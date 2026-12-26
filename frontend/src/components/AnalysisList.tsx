import Link from "next/link";
import { dateTime, KIND } from "@/lib/format";
import type { ListItem } from "@/lib/types";
import { StatusTag } from "./ui";

const STATE = { queued: "Menunggu giliran", running: "Sedang diperiksa", done: "", failed: "Gagal, kuota dikembalikan" };

export function AnalysisList({ items, base = "/app/analisis" }: { items: ListItem[]; base?: string }) {
  return (
    <ul className="divide-y divide-line border-y-2 border-ink">
      {items.map((a) => (
        <li key={a.id}>
          <Link href={`${base}/${a.id}`} className="group grid gap-x-6 gap-y-1 py-4 transition-[padding] duration-300 sm:grid-cols-[1fr_13rem] sm:items-center sm:hover:pl-3">
            <span className="min-w-0">
              <span className="line-clamp-2 font-news text-[1.3rem] leading-snug [overflow-wrap:anywhere]">
                <span className="bg-[linear-gradient(var(--color-marker),var(--color-marker))] bg-[length:0_100%] bg-no-repeat transition-[background-size] duration-400 group-hover:bg-[length:100%_100%]">{a.title}</span>
              </span>
              <span className="text-sm text-slate">
                {KIND[a.kind]}, {dateTime(a.created_at)}
                {a.shared && ", dibagikan"}
              </span>
            </span>
            {a.verification_status ? <StatusTag status={a.verification_status} /> : <span className="text-sm font-semibold text-slate">{STATE[a.state]}</span>}
          </Link>
        </li>
      ))}
    </ul>
  );
}

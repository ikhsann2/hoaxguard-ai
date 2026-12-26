"use client";

import { useState, type CSSProperties } from "react";
import type { Status } from "@/lib/types";
import { Stamp } from "./ui";

type Part = string | { text: string; note: string };
const SAMPLES: { tab: string; from: string; parts: Part[]; status: Status }[] = [
  {
    tab: "Foto banjir",
    from: "Grup keluarga besar",
    parts: [{ text: "Foto ini", note: "Pernah terbit empat tahun lalu" }, " banjir di Makassar ", { text: "pagi ini", note: "Tanggalnya tidak cocok" }, ", semua sekolah libur sampai minggu depan!! Sebarkan ya"],
    status: "MISLEADING",
  },
  {
    tab: "Kuota gratis",
    from: "Info RT 04",
    parts: ["Pemerintah bagi-bagi ", { text: "kuota 100 GB gratis", note: "Dibantah lembaga terkait" }, " untuk semua nomor. ", { text: "Klik tautan ini", note: "Alamatnya bukan situs resmi" }, " sebelum jam 12 malam, nanti hangus!!"],
    status: "FALSE",
  },
  {
    tab: "Jembatan ditutup",
    from: "Ojek pangkalan",
    parts: ["Jembatan Kali Merah ", { text: "ditutup mulai Senin", note: "Ada di pengumuman dinas" }, " buat perbaikan. Lewat jalan lingkar dulu, ", { text: "kira-kira dua minggu", note: "Sesuai dengan dua media lokal" }],
    status: "TRUE",
  },
];
const at = (s: number) => ({ "--d": `${s}s` }) as CSSProperties;

/** Pesan masuk, distabilo, diberi catatan, lalu dicap. Seluruh urutan memakai CSS dan diputar ulang saat contoh diganti. */
export function HeroMessage() {
  const [play, setPlay] = useState({ i: 0, run: 0 });
  const m = SAMPLES[play.i];
  let k = 0;
  const notes = m.parts.filter((p): p is { text: string; note: string } => typeof p !== "string");
  return (
    <figure>
      <div key={play.run} className="thud relative min-h-[29rem] sm:min-h-[31.5rem]" style={at(3)}>
        <div className="pop relative rounded-[1.4rem] rounded-tl-none bg-white px-6 pt-5 pb-7 sm:px-8" style={at(0.15)}>
          <p className="mb-2 flex flex-wrap justify-between gap-x-4 text-sm text-slate">
            <span className="font-bold text-moss">{m.from}</span>
            <em>Diteruskan berkali-kali</em>
          </p>
          <p className="font-news text-[1.5rem] leading-[1.5] sm:text-[1.95rem]">
            {m.parts.map((p, n) =>
              typeof p === "string" ? (
                p
              ) : (
                <mark key={n} className="hl text-inherit" style={at(0.8 + k++ * 0.9)}>
                  {p.text}
                </mark>
              ),
            )}
          </p>
        </div>
        <ul className="mt-4 space-y-1.5 pl-1 text-lg">
          {notes.map((n, i) => (
            <li key={n.note} className="pop flex gap-2 leading-snug font-semibold text-pen" style={at(1.2 + i * 0.9)}>
              <svg width="18" height="18" viewBox="0 0 18 18" className="mt-0.5 shrink-0" aria-hidden="true">
                <path d="M3 2v8h11m-4-4 4 4-4 4" fill="none" stroke="currentColor" strokeWidth="2" />
              </svg>
              {n.note}
            </li>
          ))}
        </ul>
        <div className="absolute right-0 bottom-0 sm:right-2 sm:bottom-1">
          <div className="slam" style={at(3)}>
            <Stamp status={m.status} className="text-[2.4rem] sm:text-[3.6rem]" />
          </div>
        </div>
      </div>
      <figcaption className="mt-6">
        <div className="flex flex-wrap gap-2" role="group" aria-label="Pilih pesan contoh">
          {SAMPLES.map((s, i) => (
            <button
              key={s.tab}
              type="button"
              aria-pressed={play.i === i}
              onClick={() => setPlay({ i, run: play.run + 1 })}
              className={`min-h-11 rounded-full border-2 border-ink px-4 font-bold transition-colors ${play.i === i ? "bg-ink text-white" : "hover:bg-white"}`}
            >
              {s.tab}
            </button>
          ))}
        </div>
        <p className="mt-2 text-sm">Pesan contoh, bukan berita nyata.</p>
      </figcaption>
    </figure>
  );
}

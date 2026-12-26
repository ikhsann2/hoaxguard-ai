"use client";

import { useState } from "react";
import { STATUS } from "@/lib/format";
import type { Status } from "@/lib/types";
import { Stamp, StatusIcon } from "./ui";

const MEANING: [Status, string][] = [
  ["TRUE", "Beberapa sumber kredibel yang tidak saling menyalin mendukung klaim utamanya."],
  ["FALSE", "Klaim utamanya dibantah bukti kuat yang bisa kamu buka sendiri."],
  ["MISLEADING", "Ada yang benar, tapi waktu, tempat, gambar, atau penyajiannya membuat orang salah paham."],
  ["MIXED", "Sebagian klaim benar, sebagian lagi salah. Lihat hasil tiap klaim sebelum membagikan."],
  ["UNVERIFIED", "Buktinya belum cukup. Ini bukan berarti hoaks, tapi tahan dulu jempolnya."],
];

/** Pilih satu cap, lalu cap itu dihantamkan ke kertas beserta artinya. */
export function StampDesk() {
  const [s, setS] = useState<Status>("UNVERIFIED");
  return (
    <div className="grid gap-8 lg:grid-cols-[17rem_1fr] lg:gap-14">
      <div role="group" aria-label="Pilih cap" className="flex flex-wrap gap-2 lg:flex-col">
        {MEANING.map(([k]) => (
          <button
            key={k}
            type="button"
            aria-pressed={k === s}
            onClick={() => setS(k)}
            className={`flex min-h-12 items-center gap-2.5 rounded-md px-4 text-left font-bold transition-[background-color,color,translate] duration-200 ${k === s ? `${STATUS[k].tone} text-white lg:translate-x-3` : "bg-white hover:bg-marker"}`}
          >
            <StatusIcon status={k} /> {STATUS[k].label}
          </button>
        ))}
      </div>
      <div key={s} className="thud torn bg-white px-6 pt-8 sm:px-12 sm:pt-12" aria-live="polite">
        <div className="slam origin-left">
          <Stamp status={s} className="text-[clamp(2.4rem,8.5vw,6.2rem)]" />
        </div>
        <p className="mt-8 max-w-[36ch] pb-8 text-xl leading-snug sm:text-2xl">{MEANING.find(([k]) => k === s)![1]}</p>
      </div>
    </div>
  );
}

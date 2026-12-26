"use client";

import { Pause, Play } from "lucide-react";
import { useState } from "react";

const LINES = [
  "Sebarkan sebelum dihapus!!", "Info A1 dari orang dalam", "Kata teman saudara saya yang kerja di sana", "Tolong viralkan", "Mohon maaf sekadar meneruskan",
  "Tidak ada ruginya dibagikan", "Copas dari grup sebelah", "Katanya sih begitu",
];

/** Kalimat khas pesan berantai yang lewat di ban berjalan, bisa dihentikan. */
export function ChainBelt() {
  const [stop, setStop] = useState(false);
  const row = LINES.map((l, i) => (
    <span key={l} className={`mx-5 ${i % 3 === 1 ? "text-marker line-through decoration-stamp decoration-4" : ""}`}>
      {l}
    </span>
  ));
  return (
    <div className={`on-dark relative overflow-hidden bg-ink py-4 text-white ${stop ? "belt-stop" : ""}`}>
      <div className="belt flex w-max font-news text-2xl whitespace-nowrap italic" aria-hidden="true">
        <div>{row}</div>
        <div>{row}</div>
      </div>
      <button type="button" onClick={() => setStop(!stop)} aria-label={stop ? "Jalankan teks berjalan" : "Hentikan teks berjalan"} className="absolute top-1/2 right-3 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-ink text-white hover:bg-moss motion-reduce:hidden">
        {stop ? <Play size={18} /> : <Pause size={18} />}
      </button>
    </div>
  );
}

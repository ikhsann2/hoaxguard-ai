"use client";

import { useEffect, useRef, useState } from "react";
import { Stamp } from "./ui";

const STEPS = [
  ["Berita dipecah jadi klaim", "Satu pesan sering memuat beberapa klaim. Masing-masing diperiksa sendiri, tanpa mengubah angka, nama, atau tanggalnya."],
  ["Dicari ke banyak tempat", "Mesin pencari, arsip berita, dan arsip pemeriksa fakta ditanya dengan beberapa variasi kata. Media sosial hanya dilihat untuk tahu peredarannya."],
  ["Sumber dibaca dan dinilai", "Penerbit, penulis, dan tanggal terbit dicatat. Berita yang cuma menyalin digabung, jadi tetap dihitung satu suara."],
  ["Klaim diadu dengan bukti", "AI menunjuk kutipan yang mendukung atau membantah. Kutipan yang tidak ada di sumber aslinya dibuang."],
  ["Disimpulkan, atau ditahan", "Aturan bukti menentukan hasilnya, bukan pendapat model. Kalau bukti kurang, capnya tetap “belum terbukti”."],
] as const;
const move = "transition-all duration-700 ease-(--ease-slide)";

function Board({ step }: { step: number }) {
  const show = (n: number, from = "translate-y-4") => `${move} ${step >= n ? "opacity-100" : `opacity-0 ${from}`}`;
  return (
    <div className="relative h-full overflow-hidden rounded-md bg-tint p-5 sm:p-8" aria-hidden="true">
      <div className={`${move} rounded-md bg-white px-4 py-3 font-news text-lg leading-snug sm:text-[1.4rem] ${step >= 0 ? "rotate-[-1.2deg]" : ""}`}>
        “Foto ini <b className={`font-[inherit] ${step >= 3 ? "hl" : ""}`}>banjir di Makassar pagi ini</b>”
        <span className={`block text-sm font-bold text-warn ${show(3, "")}`}>Foto yang sama terbit 2022</span>
      </div>
      <div className={`${move} mt-3 rounded-md bg-white px-4 py-3 font-news text-lg leading-snug sm:text-[1.4rem] ${step >= 0 ? "translate-x-4 rotate-[0.9deg]" : ""}`}>
        “Semua sekolah diliburkan”
        <span className={`block text-sm font-bold text-slate ${show(3, "")}`}>Belum ada pengumuman resmi</span>
      </div>
      <div className="mt-4 flex flex-wrap gap-2 text-sm font-semibold sm:mt-5 sm:text-base">
        {["banjir makassar", "foto banjir 2022", "libur sekolah makassar"].map((q, i) => (
          <span key={q} className={`rounded-full border-2 border-ink bg-white px-3 py-0.5 ${i === 1 ? "max-sm:hidden" : ""} ${show(1, "scale-75")}`} style={{ transitionDelay: step >= 1 ? `${i * 110}ms` : "0ms" }}>
            {q}
          </span>
        ))}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs leading-tight font-semibold sm:mt-6 sm:gap-3 sm:text-[0.95rem]">
        <div className="relative">
          <div className={`absolute inset-0 rounded-sm bg-blush p-3 ${move} ${step >= 2 ? "translate-x-1.5 translate-y-1.5 opacity-60" : "translate-x-6 opacity-0"}`} />
          <div className={`relative h-24 rounded-sm bg-blush p-2.5 sm:h-24 sm:p-3 ${show(2)}`}>
            Media berita
            <span className="mt-1 block font-normal">2022, disalin 1 situs</span>
          </div>
        </div>
        <div className={`h-24 rounded-sm bg-blush p-2.5 sm:h-24 sm:p-3 ${show(2)}`} style={{ transitionDelay: "120ms" }}>
          Arsip cek fakta
          <span className="mt-1 block font-normal">Foto serupa, 2023</span>
        </div>
        <div className={`h-24 rounded-sm bg-blush p-2.5 sm:h-24 sm:p-3 ${show(2)}`} style={{ transitionDelay: "240ms" }}>
          Dinas pendidikan
          <span className={`mt-1 block font-normal ${move} ${step >= 3 ? "opacity-50" : ""}`}>Tidak menyebut libur</span>
        </div>
      </div>
      <div className="absolute right-3 bottom-6 sm:right-8 sm:bottom-8">{step >= 4 && <div className="slam"><Stamp status="MISLEADING" className="bg-tint text-[2rem] sm:text-[3.4rem]" /></div>}</div>
    </div>
  );
}

/** Papan kasus menempel di layar dan berubah mengikuti langkah yang sedang dibaca. */
export function CaseBoard() {
  const [step, setStep] = useState(0);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && setStep(Number((e.target as HTMLElement).dataset.i))), { rootMargin: "-62% 0px -30% 0px" });
    list.current?.querySelectorAll("li").forEach((li) => io.observe(li));
    return () => io.disconnect();
  }, []);
  return (
    <div className="grid gap-x-14 lg:grid-cols-[1fr_1.25fr]">
      <div className="sticky top-3 z-10 h-[25.5rem] bg-white sm:h-[29rem] lg:top-[calc(50vh-15.5rem)] lg:col-start-2 lg:row-start-1 lg:h-[31rem] lg:self-start">
        <Board step={step} />
      </div>
      <ol ref={list} className="lg:col-start-1 lg:row-start-1 lg:py-[14vh]">
        {STEPS.map(([t, d], i) => (
          <li key={t} data-i={i} className="flex min-h-[46vh] flex-col justify-center py-8 lg:min-h-[52vh]">
            <h3 className="headline text-4xl">
              <span className={i === step ? "hl" : ""}>{t}</span>
            </h3>
            <p className="mt-3 max-w-[42ch] text-lg text-soft">{d}</p>
          </li>
        ))}
      </ol>
      <p className="text-sm text-slate lg:col-start-2 lg:row-start-2">Kasus contoh untuk menunjukkan caranya, bukan pemeriksaan berita nyata.</p>
    </div>
  );
}

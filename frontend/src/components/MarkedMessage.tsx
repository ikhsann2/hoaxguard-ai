"use client";

import { useState } from "react";

const CHECKS = [
  {
    phrase: "Foto ini",
    title: "Apakah fotonya memang dari kejadian itu?",
    body: "Gambar dicari jejaknya di web. Bila pernah terbit jauh sebelum tanggal yang diklaim, statusnya menjadi konteks salah.",
  },
  {
    phrase: "banjir di Makassar",
    title: "Adakah laporan tentang peristiwanya?",
    body: "Klaim dibandingkan dengan media, lembaga resmi, dan arsip pemeriksa fakta. Salinan dari satu berita dihitung sebagai satu sumber.",
  },
  {
    phrase: "pagi ini",
    title: "Apakah waktunya cocok?",
    body: "Tanggal terbit setiap sumber dicatat. Berita lama yang diedarkan lagi sebagai kejadian baru akan terlihat di sini.",
  },
  {
    phrase: "semua sekolah diliburkan",
    title: "Siapa yang mengumumkan?",
    body: "Pengumuman seperti ini perlu sumber resmi. Tanpa itu, klaimnya tetap berstatus belum terverifikasi.",
  },
] as const;

/** Pesan berantai contoh yang bisa disentuh per frasa, menunjukkan apa yang diperiksa. */
export function MarkedMessage() {
  const [on, setOn] = useState(0);
  const mark = (i: number) => (
    <button type="button" className="mark" aria-pressed={on === i} onClick={() => setOn(i)}>
      {CHECKS[i].phrase}
    </button>
  );
  return (
    <figure className="text-navy">
      <div className="rounded-md rounded-bl-none bg-white px-6 pt-5 pb-6 sm:px-8">
        <p className="mb-3 text-sm text-slate italic">Diteruskan berkali-kali</p>
        <p className="font-news text-[1.45rem] leading-[1.6] sm:text-[1.7rem]">
          {mark(0)} {mark(1)} {mark(2)}, {mark(3)} sampai minggu depan!! Sebarkan ke grup keluarga.
        </p>
      </div>
      <div className="mt-px min-h-36 rounded-b-md bg-[#d6eff5] px-6 py-5 sm:px-8" aria-live="polite">
        <p className="font-semibold">{CHECKS[on].title}</p>
        <p className="mt-1 max-w-[52ch] text-[0.97rem]">{CHECKS[on].body}</p>
      </div>
      <figcaption className="mt-3 text-sm text-[#b9c9e2]">Pesan contoh, bukan berita nyata. Sentuh frasa yang ditandai.</figcaption>
    </figure>
  );
}

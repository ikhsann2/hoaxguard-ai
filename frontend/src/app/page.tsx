import { CaseBoard } from "@/components/CaseBoard";
import { ChainBelt } from "@/components/ChainBelt";
import { HeroMessage } from "@/components/HeroMessage";
import { WhenSeen } from "@/components/motion";
import { Pricing } from "@/components/Pricing";
import { SiteFooter, SiteNav } from "@/components/Site";
import { StampDesk } from "@/components/StampDesk";
import { LinkButton } from "@/components/ui";

const INPUTS = [
  ["Pesan berantai", "Tempel isinya apa adanya, termasuk tanda serunya. Yang diperiksa klaimnya, bukan gaya tulisnya."],
  ["Foto atau tangkapan layar", "Teks di gambar dibaca, lalu jejak fotonya dicari. Foto lama yang diaku baru biasanya ketahuan di sini."],
  ["Tautan berita", "Cukup alamatnya. Isi artikelnya diambil lalu dibandingkan dengan penerbit lain."],
];
const TECH = [
  ["Gemini atau Claude", "membaca berita dan gambar, lalu menunjuk kutipan yang relevan"],
  ["Pencarian hybrid", "mencari bagian artikel lewat kecocokan kata dan makna"],
  ["Sidik gambar", "mengenali foto yang sama walau sudah dikompresi WhatsApp"],
  ["Aturan bukti", "memutuskan hasil akhir dari sumber yang tercatat"],
];
const FAQ = [
  ["Hasilnya pasti benar?", "Tidak. HoaxGuard mempercepat pencarian bukti dan menunjukkan alasannya, tapi bisa keliru. Karena itu semua sumber ditampilkan supaya kamu bisa memeriksanya sendiri."],
  ["Kenapa tidak ada persentase keyakinan?", "Angka persen baru berarti kalau sudah diuji ke banyak contoh nyata. Sebelum itu selesai, kami hanya menampilkan rendah, sedang, atau tinggi."],
  ["Berita saya belum terverifikasi. Berarti hoaks?", "Bukan. Artinya buktinya belum cukup untuk mendukung atau membantah. Tahan dulu, lalu periksa lagi nanti."],
  ["Yang membagikan sudah ribuan orang, masa salah?", "Bisa saja. Ramai dibagikan hanya menunjukkan pesannya beredar. Sebagai bukti, bobotnya nol."],
  ["Kalau analisisnya gagal, kuota saya hilang?", "Tidak. Kuotanya dikembalikan otomatis."],
  ["Uji coba 7 hari akan menagih saya diam-diam?", "Tidak. Uji coba berakhir sendiri dan kami tidak meminta data kartu."],
];

export default function Landing() {
  return (
    <>
      <SiteNav />
      <main>
        <section className="overflow-hidden bg-marker">
          <div className="wrap grid gap-x-12 gap-y-12 pt-8 pb-14 lg:grid-cols-[1.02fr_1fr] lg:pt-12 lg:pb-20">
            <div>
              <h1 className="headline text-[clamp(4rem,17.5vw,8.6rem)] leading-[0.86]! lg:text-[clamp(6rem,10.4vw,8.6rem)]">Jangan Percaya Sebelum Terverifikasi.</h1>
              <p className="mt-7 max-w-[40ch] text-xl leading-snug">Ada pesan mencurigakan di grup? Kirim ke sini. Kami cari sumbernya, bandingkan isinya, lalu tunjukkan buktinya ke kamu.</p>
              <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-3">
                <LinkButton href="/app/verifikasi" className="min-h-14! px-7 text-xl [--fill:#fff]!">
                  Mulai Verifikasi
                </LinkButton>
                <span className="font-semibold">Gratis 5 kali, tanpa kartu</span>
              </div>
            </div>
            <div className="lg:pt-4">
              <HeroMessage />
            </div>
          </div>
        </section>
        <ChainBelt />

        <section id="cara-kerja" className="wrap pt-20 pb-16 sm:pt-28">
          <h2 className="headline mb-8 max-w-[14ch] text-6xl sm:text-7xl lg:mb-0">Begini cara satu pesan diperiksa</h2>
          <CaseBoard />
        </section>

        <section className="bg-blush py-20 sm:py-28">
          <div className="wrap">
            <h2 className="headline text-6xl sm:text-7xl">Lima cap, bukan dua</h2>
            <p className="mt-4 mb-10 max-w-[52ch] text-lg">Dunia tidak cuma berisi hoaks dan bukan hoaks. Coba tekan capnya satu per satu.</p>
            <StampDesk />
          </div>
        </section>

        <section id="fitur" className="wrap py-20 sm:py-28">
          <WhenSeen as="h2" className="headline max-w-[17ch] text-6xl sm:text-7xl">
            Kirim apa saja <span className="hl">yang bikin ragu</span>
          </WhenSeen>
          <dl className="mt-12">
            {INPUTS.map(([t, d]) => (
              <div key={t} className="group grid items-baseline gap-x-10 gap-y-2 border-t-2 border-ink py-6 transition-[padding,background-color] duration-300 last:border-b-2 hover:bg-marker sm:grid-cols-2 sm:hover:px-6">
                <dt className="headline text-4xl sm:text-5xl">{t}</dt>
                <dd className="max-w-[48ch] text-lg">{d}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-16 grid gap-10 lg:grid-cols-2 lg:gap-16">
            <p className="text-2xl leading-snug font-medium">Hasilnya jadi laporan yang bisa dikirim balik ke grup, disalin, atau diunduh sebagai PDF. Layanan yang gagal menjawab juga ditulis di situ, tidak disembunyikan.</p>
            <div>
              <h3 className="mb-3 text-xl font-bold">Yang bekerja di belakangnya</h3>
              <dl className="space-y-2 text-soft">
                {TECH.map(([t, d]) => (
                  <div key={t}>
                    <dt className="inline font-bold text-ink">{t}</dt> <dd className="inline">{d}.</dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>
        </section>

        <section id="harga" className="bg-tint pt-20 pb-24 sm:pt-28">
          <div className="wrap">
            <h2 className="headline mb-14 text-6xl sm:text-7xl">Ini notanya</h2>
            <Pricing />
          </div>
        </section>

        <section id="faq" className="wrap grid gap-10 py-20 sm:py-28 lg:grid-cols-[1fr_1.6fr] lg:gap-16">
          <h2 className="headline text-6xl sm:text-7xl">Yang sering ditanyakan</h2>
          <div>
            {FAQ.map(([q, a]) => (
              <details key={q} name="faq" className="group border-b-2 border-ink first:border-t-2">
                <summary className="flex list-none items-center justify-between gap-4 py-4 text-xl font-bold [&::-webkit-details-marker]:hidden">
                  <span className="bg-[linear-gradient(var(--color-marker),var(--color-marker))] bg-[length:0_100%] bg-no-repeat transition-[background-size] duration-300 group-open:bg-[length:100%_100%] group-hover:bg-[length:100%_100%]">{q}</span>
                  <svg width="22" height="22" viewBox="0 0 22 22" className="shrink-0 transition-transform duration-300 group-open:rotate-45" aria-hidden="true">
                    <path d="M11 2v18M2 11h18" stroke="currentColor" strokeWidth="3" />
                  </svg>
                </summary>
                <p className="max-w-[60ch] pb-5 text-lg text-soft">{a}</p>
              </details>
            ))}
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}

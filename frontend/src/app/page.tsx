import { MarkedMessage } from "@/components/MarkedMessage";
import { Pricing } from "@/components/Pricing";
import { SiteFooter, SiteNav } from "@/components/Site";
import { LinkButton, StatusIcon } from "@/components/ui";
import { STATUS } from "@/lib/format";
import type { Status } from "@/lib/types";

const FLOW = [
  ["Memecah berita menjadi klaim", "Satu berita bisa memuat beberapa klaim. Masing-masing diperiksa sendiri, tanpa mengubah angka, nama, atau tanggalnya."],
  ["Mencari ke banyak tempat", "Mesin pencari, arsip berita, arsip pemeriksa fakta, dan media sosial, dengan beberapa variasi kata kunci."],
  ["Membaca dan menilai sumber", "Penerbit, penulis, tanggal terbit, dan rujukannya dicatat. Berita salinan digabung menjadi satu suara."],
  ["Membandingkan klaim dengan bukti", "AI menandai kutipan yang mendukung atau membantah. Kutipan yang tidak ada di sumber aslinya dibuang."],
  ["Menyimpulkan, atau menahan diri", "Kesimpulan mengikuti aturan bukti yang tetap. Bila buktinya kurang, hasilnya belum terverifikasi."],
];
const FEATURES = [
  ["Teks dan pesan berantai", "Tempel isi pesan WhatsApp, unggahan, atau paragraf berita."],
  ["Gambar dan tangkapan layar", "Teks di dalam gambar dibaca, lalu jejak gambar dicari untuk mengetahui apakah pernah dipakai sebelumnya."],
  ["Tautan artikel", "Isi artikel diambil dari alamatnya, lalu dibandingkan dengan penerbit lain."],
  ["Laporan yang bisa dibagikan", "Kirim tautan laporan ke grup, salin ringkasannya, atau unduh PDF."],
  ["Kelengkapan riset yang jujur", "Setiap laporan menyebut layanan mana yang menjawab, gagal, atau belum aktif."],
  ["Pengaduan hasil", "Bila hasilnya keliru, laporkan. Peninjauan manusia dipakai untuk mengukur akurasi."],
];
const TECH = [
  ["Gemini atau Claude", "Memahami isi berita, membaca gambar, dan membandingkan klaim dengan kutipan sumber"],
  ["Pencarian hybrid", "Mengambil bagian artikel yang paling relevan dari kecocokan kata dan makna"],
  ["Natural language inference", "Pembanding kedua yang berjalan lokal, opsional"],
  ["Sidik gambar dan metadata", "Mengenali gambar yang sama walau sudah dikompresi"],
  ["Mesin keputusan berbasis aturan", "Menentukan status akhir dari bukti tercatat, bukan dari pendapat model"],
];
const MEANING: [Status, string][] = [
  ["TRUE", "Sumber kredibel yang independen mendukung klaim utama."],
  ["FALSE", "Bukti kuat yang bisa ditelusuri membantah klaim utama."],
  ["MISLEADING", "Ada unsur benar, tetapi waktu, tempat, gambar, atau konteksnya keliru."],
  ["MIXED", "Sebagian klaim benar dan sebagian lainnya salah."],
  ["UNVERIFIED", "Buktinya belum cukup untuk memutuskan."],
];
const FAQ = [
  ["Apakah hasilnya selalu benar?", "Tidak. HoaxGuard mempercepat pencarian bukti dan menunjukkan alasannya, tetapi bisa keliru. Karena itu semua sumber ditampilkan supaya kamu bisa memeriksanya sendiri."],
  ["Kenapa tidak ada persentase keyakinan?", "Angka persen baru berarti bila sudah diuji terhadap banyak contoh nyata. Sebelum pengujian itu selesai, kami menampilkan tingkat rendah, sedang, atau tinggi."],
  ["Berita saya berstatus belum terverifikasi. Apakah itu hoaks?", "Bukan. Artinya belum ada cukup bukti untuk mendukung atau membantahnya. Tahan dulu sebelum membagikan, lalu periksa lagi nanti."],
  ["Kalau banyak akun membagikannya, bukankah berarti benar?", "Tidak. Unggahan media sosial hanya dipakai untuk melihat peredaran. Bobotnya sebagai bukti adalah nol."],
  ["Apakah analisis yang gagal mengurangi kuota?", "Tidak. Kuota dikembalikan otomatis bila proses gagal."],
  ["Apakah uji coba akan menagih saya otomatis?", "Tidak. Uji coba berakhir sendiri setelah 7 hari dan tidak meminta data kartu."],
];

export default function Landing() {
  return (
    <>
      <SiteNav />
      <main>
        <section className="bg-navy text-white">
          <div className="wrap grid items-center gap-12 pt-12 pb-20 lg:grid-cols-[1fr_1.05fr] lg:gap-16 lg:pt-16 lg:pb-28">
            <div>
              <h1 className="text-[2.75rem] leading-[1.04] font-bold tracking-tight sm:text-6xl">Jangan Percaya Sebelum Terverifikasi.</h1>
              <p className="mt-6 max-w-[46ch] text-lg text-[#d6e1f1]">
                Kirim teks, gambar, atau tautan berita. HoaxGuard mencari sumbernya, membandingkan isinya, dan menunjukkan bukti di balik setiap kesimpulan.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3">
                <LinkButton href="/app/verifikasi" look="light" className="px-6 text-lg">
                  Mulai Verifikasi
                </LinkButton>
                <span className="text-[#b9c9e2]">5 analisis gratis, tanpa kartu</span>
              </div>
            </div>
            <MarkedMessage />
          </div>
        </section>

        <section className="bg-ice py-16 sm:py-20" aria-labelledby="contoh">
          <div className="wrap grid gap-10 lg:grid-cols-[1fr_1.7fr] lg:gap-16">
            <div>
              <h2 id="contoh" className="text-3xl font-bold tracking-tight">Laporan yang menunjukkan cara kerjanya</h2>
              <p className="mt-4 text-[#2b3d5a]">
                Kamu melihat status tiap klaim, kutipan yang dipakai, dan bagian yang belum terjawab. Contoh ini memperlihatkan bentuk laporan, bukan pemeriksaan berita nyata.
              </p>
            </div>
            <div className="overflow-hidden rounded-md border border-line bg-white" role="img" aria-label="Contoh tampilan laporan verifikasi dengan status menyesatkan">
              <div className="flex items-center gap-3 bg-warn px-6 py-4 text-xl font-bold text-white">
                <StatusIcon status="MISLEADING" size={24} /> Menyesatkan
              </div>
              <div className="grid gap-px bg-line sm:grid-cols-3">
                {[["Kekuatan bukti", "Kuat"], ["Keyakinan sistem", "Sedang"], ["Kelengkapan riset", "7 dari 9 layanan"]].map(([k, v]) => (
                  <div key={k} className="bg-white px-6 py-3">
                    <p className="text-sm text-slate">{k}</p>
                    <p className="font-semibold">{v}</p>
                  </div>
                ))}
              </div>
              <div className="divide-y divide-line px-6">
                <div className="py-4">
                  <p className="font-news text-lg">“Foto ini banjir di Makassar pagi ini.”</p>
                  <p className="mt-1 text-[0.95rem] text-warn">Konteks tidak sesuai. Foto yang sama sudah terbit beberapa tahun sebelumnya.</p>
                </div>
                <div className="py-4">
                  <p className="font-news text-lg">“Semua sekolah diliburkan sampai minggu depan.”</p>
                  <p className="mt-1 text-[0.95rem] text-slate">Bukti belum cukup. Belum ada pengumuman dari dinas pendidikan.</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="cara-kerja" className="wrap py-16 sm:py-24">
          <h2 className="max-w-[20ch] text-3xl font-bold tracking-tight sm:text-4xl">Dari pesan masuk sampai kesimpulan</h2>
          <ol className="mt-10 border-t border-navy">
            {FLOW.map(([t, d], i) => (
              <li key={t} className="grid gap-x-8 gap-y-1 border-b border-line py-5 sm:grid-cols-[2.5rem_1fr_1.5fr]">
                <span className="text-lg font-bold text-blue">{i + 1}</span>
                <h3 className="text-lg font-semibold">{t}</h3>
                <p className="text-[#2b3d5a]">{d}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="bg-navy py-16 text-white sm:py-20">
          <div className="wrap grid gap-10 lg:grid-cols-[1fr_1.7fr] lg:gap-16">
            <div>
              <h2 className="text-3xl font-bold tracking-tight">Lima kemungkinan, bukan dua</h2>
              <p className="mt-4 text-[#d6e1f1]">Tidak semua berita bisa dibagi menjadi hoaks dan bukan hoaks. Mengakui bahwa bukti belum cukup juga merupakan jawaban.</p>
            </div>
            <dl>
              {MEANING.map(([s, d]) => (
                <div key={s} className="grid items-center gap-x-6 gap-y-1 border-b border-[#2c4a7a] py-3.5 first:border-t sm:grid-cols-[16rem_1fr]">
                  <dt className={`inline-flex items-center gap-2 justify-self-start rounded-sm px-2.5 py-1 font-semibold ${STATUS[s].tone}`}>
                    <StatusIcon status={s} /> {STATUS[s].label}
                  </dt>
                  <dd className="text-[#d6e1f1]">{d}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section id="fitur" className="wrap py-16 sm:py-24">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">Yang bisa kamu periksa dan bagikan</h2>
          <dl className="mt-10 grid gap-x-14 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([t, d]) => (
              <div key={t}>
                <dt className="text-lg font-semibold">{t}</dt>
                <dd className="mt-1.5 text-[#2b3d5a]">{d}</dd>
              </div>
            ))}
          </dl>
          <h2 className="mt-20 text-2xl font-bold tracking-tight">Teknologi di baliknya</h2>
          <table className="mt-5 w-full text-left">
            <tbody>
              {TECH.map(([t, d]) => (
                <tr key={t} className="border-t border-line align-top last:border-b max-sm:block max-sm:py-3">
                  <th scope="row" className="py-3 pr-8 font-semibold max-sm:block max-sm:py-0 sm:w-80">{t}</th>
                  <td className="py-3 text-[#2b3d5a] max-sm:block max-sm:py-0">{d}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section id="harga" className="wrap pb-16 sm:pb-24">
          <h2 className="mb-8 text-3xl font-bold tracking-tight sm:text-4xl">Harga</h2>
          <Pricing />
        </section>

        <section id="faq" className="bg-ice py-16 sm:py-20">
          <div className="wrap grid gap-8 lg:grid-cols-[1fr_1.7fr] lg:gap-16">
            <h2 className="text-3xl font-bold tracking-tight">Pertanyaan umum</h2>
            <div className="border-t border-[#b7c9e2]">
              {FAQ.map(([q, a]) => (
                <details key={q} className="border-b border-[#b7c9e2] py-4">
                  <summary className="text-lg font-semibold">{q}</summary>
                  <p className="mt-2 max-w-[65ch] text-[#2b3d5a]">{a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}

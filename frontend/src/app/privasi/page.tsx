import type { Metadata } from "next";
import { DocPage } from "@/components/Site";

export const metadata: Metadata = { title: "Kebijakan privasi" };

export default function Page() {
  return (
    <DocPage title="Kebijakan privasi">
      <p>Draf ini menjelaskan cara kerja aplikasi apa adanya. Tinjau bersama penasihat hukum sebelum layanan dibuka untuk umum.</p>
      <h2>Data yang disimpan</h2>
      <ul>
        <li>Nama, email, dan password yang sudah di-hash. Password asli tidak pernah disimpan.</li>
        <li>Teks, tautan, dan gambar yang kamu kirim, beserta laporan hasilnya.</li>
        <li>Riwayat pembayaran. Data kartu diproses payment gateway dan tidak masuk ke sistem kami.</li>
        <li>Catatan keamanan seperti waktu masuk dan alamat IP.</li>
      </ul>
      <h2>Data yang dikirim ke pihak lain</h2>
      <p>Untuk memeriksa berita, isi yang kamu kirim dapat diteruskan ke layanan yang diaktifkan admin: model AI, mesin pencari, arsip pemeriksa fakta, media sosial, dan pembaca gambar. Jangan kirim data pribadi yang tidak perlu diperiksa.</p>
      <h2>Yang tidak kami simpan</h2>
      <p>Lokasi GPS di dalam metadata gambar tidak dicatat di laporan.</p>
      <h2>Berbagi laporan</h2>
      <p>Laporan hanya terlihat olehmu sampai kamu membuat tautan berbagi. Versi yang dibagikan tidak memuat teks asli yang kamu kirim. Tautan bisa dicabut kapan saja. Admin dapat membuka laporan untuk meninjau kualitas dan menangani pengaduan, dan pembukaannya tercatat.</p>
      <h2>Menghapus data</h2>
      <p>Kamu bisa menghapus satu laporan dari halaman hasil, atau seluruh akun beserta isinya dari Pengaturan Akun.</p>
    </DocPage>
  );
}

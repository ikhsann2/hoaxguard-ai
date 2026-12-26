import type { Metadata } from "next";
import { DocPage } from "@/components/Site";

export const metadata: Metadata = { title: "Syarat layanan" };

export default function Page() {
  return (
    <DocPage title="Syarat layanan">
      <p>Draf ini perlu ditinjau penasihat hukum sebelum layanan dibuka untuk umum.</p>
      <h2>Sifat hasil pemeriksaan</h2>
      <p>Laporan disusun otomatis dari sumber yang ditemukan saat pemeriksaan dan bisa keliru atau tidak lengkap. Laporan bukan nasihat hukum, medis, atau keuangan. Periksa sumbernya sebelum mengambil keputusan.</p>
      <h2>Penggunaan yang dilarang</h2>
      <ul>
        <li>Mengubah laporan lalu menampilkannya seolah hasil asli HoaxGuard.</li>
        <li>Memakai layanan untuk melecehkan orang atau memata-matai seseorang.</li>
        <li>Membuat banyak akun untuk mengakali kuota atau masa uji coba.</li>
      </ul>
      <h2>Paket dan pembayaran</h2>
      <p>Uji coba berlaku satu kali per akun dan berakhir sendiri. Premium dibayar di muka untuk satu periode dan tidak ditagih otomatis. Bila langganan dihentikan, akses tetap berlaku sampai akhir periode.</p>
      <h2>Kuota</h2>
      <p>Satu analisis yang selesai memakai satu kuota. Analisis yang gagal tidak mengurangi kuota.</p>
    </DocPage>
  );
}

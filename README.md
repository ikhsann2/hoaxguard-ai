# HoaxGuard AI

Aplikasi web untuk memeriksa berita dari teks, gambar, dan tautan. HoaxGuard memecah berita menjadi klaim, mencari sumbernya, membandingkan isinya, lalu menyusun laporan yang setiap kesimpulannya bisa ditelusuri ke sumber.

![Halaman depan HoaxGuard](docs/gambar/beranda.png)

## Prinsip

- Model AI membaca dan membandingkan. Status akhir ditentukan aturan bukti yang tertulis di `backend/app/ai/decision.py`.
- Bila bukti kurang, hasilnya **Belum terverifikasi**, bukan tebakan.
- Kutipan dari model AI dibuang bila tidak ada di teks sumber aslinya.
- Berita salinan dihitung satu suara. Unggahan media sosial tidak pernah dihitung sebagai bukti.
- Persentase keyakinan disembunyikan sampai ada kalibrasi dari peninjauan manusia.

## Menjalankan di Windows

Butuh [Python 3.11+](https://www.python.org/downloads/) atau Anaconda, dan [Node.js 20+](https://nodejs.org/).

1. Klik dua kali `start.bat`. Pemasangan pertama berjalan otomatis dan perlu internet.
2. Browser membuka http://localhost:3100.
3. Buat akun. Di komputer lokal, **akun pertama otomatis menjadi admin**.
4. Buka **Halaman admin > Layanan dan API key**, lalu isi key Gemini atau Claude.

Linux dan macOS: `./start.sh`. Docker: lihat [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Apa yang jalan tanpa API key

| Bagian | Tanpa key | Dengan key |
| --- | --- | --- |
| Pemecahan klaim | Aturan bahasa sederhana | Gemini atau Claude |
| Pencarian web | GDELT dan Wikipedia | Ditambah hasil Google (Serper), Brave, atau Tavily |
| Arsip pemeriksa fakta | TurnBackHoax | Ditambah Google Fact Check |
| Membandingkan isi sumber | Hanya kecocokan judul arsip pemeriksa fakta | Penuh |
| Gambar | Metadata, sidik gambar, dan OCR bila Tesseract terpasang | OCR, isi visual, dan jejak gambar di web |
| Pembayaran | Nonaktif | Midtrans atau Xendit |

Tanpa key Gemini atau Claude, kebanyakan berita akan berstatus Belum terverifikasi. Cara mendapatkan setiap key: [docs/API_KEYS.md](docs/API_KEYS.md).

## Fitur

- Lima status: terbukti benar, terbukti salah, menyesatkan, campuran, belum terverifikasi
- Progres analisis yang dicatat langsung oleh proses di server
- Riwayat, tautan berbagi yang bisa dicabut, salin hasil, dan PDF
- Daftar, masuk, verifikasi email, reset password, dan Google OAuth
- Paket gratis (5 analisis), uji coba 7 hari, dan Premium. Kuota dihitung di server dan kembali bila analisis gagal
- Dashboard admin: pengguna, paket dan harga, transaksi, API key terenkripsi, pemakaian API, kualitas hasil, dan pengaduan

## Struktur

```
backend/
  app/ai/          mesin verifikasi: klaim, riset, pembanding, gambar, keputusan
  app/routers/     endpoint API
  app/billing.py   paket, langganan, kuota
  migrations/      skema database dan Row Level Security
  ml/              evaluasi, kalibrasi, pelatihan classifier
  tests/
frontend/src/
  app/             halaman (Next.js App Router)
  components/      komponen tampilan
docs/              arsitektur, API key, deployment
```

Penjelasan rancangan: [docs/ARSITEKTUR.md](docs/ARSITEKTUR.md).

## Pengujian

```
cd backend
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Pengujian memakai jaringan tiruan. Ia memeriksa logika, bukan akurasi terhadap berita nyata.

## Status

- **Belum ada angka akurasi.** Target 99% baru boleh diklaim setelah pengujian independen. Alatnya sudah ada di Admin > Kualitas hasil dan `python -m ml.evaluate`.
- Classifier XGBoost, LightGBM, dan Random Forest baru bisa dilatih setelah ada minimal 300 laporan berlabel.
- TikTok dan Meta belum disambungkan karena aksesnya perlu persetujuan khusus.
- Kebijakan privasi dan syarat layanan masih draf dan perlu tinjauan hukum sebelum dibuka untuk umum.

## Memperbarui

Setelah berkas proyek diganti dengan versi baru, jalankan `start.bat` seperti biasa. Ia membandingkan berkas `VERSI` dengan versi yang terpasang, lalu membangun ulang bila berbeda.

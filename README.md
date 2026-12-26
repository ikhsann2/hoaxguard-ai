<div align="center">

# HoaxGuard AI

**Jangan percaya sebelum terverifikasi.**

Tempel pesan berantai, foto, atau tautan berita. HoaxGuard mencari sumbernya, membandingkan isinya, lalu memberi cap beserta buktinya.

[![CI](https://github.com/ikhsann2/hoaxguard-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/ikhsann2/hoaxguard-ai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-0f3a2d?logo=python&logoColor=ffd23f)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-0f3a2d?logo=fastapi&logoColor=ffd23f)
![Next.js](https://img.shields.io/badge/Next.js-16-0f3a2d?logo=nextdotjs&logoColor=ffd23f)
![TypeScript](https://img.shields.io/badge/TypeScript-5-0f3a2d?logo=typescript&logoColor=ffd23f)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-0f3a2d?logo=postgresql&logoColor=ffd23f)

![Pesan distabilo, diberi catatan, lalu dicap](docs/gambar/demo.gif)

</div>

## Masalahnya

"Info A1, tolong sebarkan sebelum dihapus!!" Kita semua pernah menerimanya. Mengecek kebenarannya makan waktu: cari di Google, buka beberapa situs, cek tanggal, lalu bandingkan satu per satu.

HoaxGuard mengerjakan langkah-langkah itu secara otomatis dan **memperlihatkan prosesnya**. Kamu tidak hanya mendapat jawaban "hoaks" atau "benar", tetapi juga tautan sumber dan alasannya.

## Apa bedanya dengan bertanya ke chatbot?

| Chatbot biasa | HoaxGuard |
| --- | --- |
| Menjawab dari ingatan model | Mencari sumber dulu, baru membandingkan |
| Bisa mengarang kutipan | Kutipan dicek ke teks aslinya dan dibuang bila tidak ada |
| Sering terdengar yakin | Berani menjawab **"belum terbukti"** bila bukti kurang |
| Model yang memutuskan | Aturan bukti yang terbuka di kode ini yang memutuskan |

## Cara kerjanya

```mermaid
flowchart LR
  A[Teks, foto,<br/>atau tautan] --> B[Pecah jadi<br/>klaim]
  B --> C[Cari di web dan<br/>arsip cek fakta]
  C --> D[Baca dan nilai<br/>sumber]
  D --> E[Adu klaim<br/>dengan bukti]
  E --> F[Beri cap]
```

![Papan kasus: klaim, kata kunci, sumber, lalu cap](docs/gambar/papan-kasus.png)

Hasilnya satu dari lima cap: **Benar**, **Hoaks**, **Menyesatkan**, **Campuran**, atau **Belum terbukti**.

## Algoritma yang dipakai

Dijelaskan dengan bahasa sehari-hari. Rumus dan letak kodenya ada di [docs/ALGORITMA.md](docs/ALGORITMA.md).

**Memahami dan mencari teks**

| Algoritma | Gunanya di sini |
| --- | --- |
| Ekstraksi klaim (LLM, dengan cadangan aturan bahasa) | Memecah satu berita menjadi beberapa pernyataan yang bisa dicek sendiri-sendiri |
| Named entity recognition berbasis aturan | Menemukan nama orang, lembaga, tempat, dan tanggal |
| Hybrid search | Mencari bagian artikel yang paling nyambung dari kecocokan kata **dan** kemiripan vektor |
| Feature hashing dan cosine similarity | Mengubah teks menjadi angka supaya kemiripannya bisa dihitung cepat tanpa GPU |
| Koefisien Dice | Mengenali apakah dua judul membahas klaim yang sama |
| Retrieval-augmented generation (RAG) | Memberi model AI potongan sumber asli, supaya ia tidak menjawab dari ingatan |

**Menilai bukti**

| Algoritma | Gunanya di sini |
| --- | --- |
| Deteksi sumber kembar (clustering) | Sepuluh situs yang menyalin satu berita tetap dihitung satu suara |
| Pembobotan sumber | Lembaga resmi lebih berat dari situs tak dikenal. Media sosial bobotnya nol |
| Validasi kutipan | Menolak kutipan karangan AI |
| Mesin keputusan berbasis aturan | Menentukan cap dari jumlah dan kekuatan bukti |

**Memeriksa gambar**

| Algoritma | Gunanya di sini |
| --- | --- |
| Perceptual hash (DCT 64-bit) | Membuat "sidik jari" foto yang tetap mirip walau dikompresi atau diperkecil |
| Error level analysis | Mencari area foto yang kompresinya janggal, tanda awal suntingan |
| OCR dan pencarian gambar serupa | Membaca teks di tangkapan layar dan mencari kapan foto pertama terbit |
| Analisis metadata EXIF | Melihat jejak aplikasi penyunting. Lokasi GPS sengaja tidak disimpan |

**Model tambahan (opsional)**

| Algoritma | Gunanya di sini | Status |
| --- | --- | --- |
| Transformer E5 multibahasa | Embedding yang lebih paham makna | Aktif bila dipasang |
| NLI dengan mDeBERTa | Pendapat kedua: mendukung, membantah, atau netral | Aktif bila dipasang |
| XGBoost, LightGBM, Random Forest | Belajar dari hasil tinjauan manusia | Skrip siap, belum dilatih |

## Teknologi

| Bagian | Dibangun dengan |
| --- | --- |
| Tampilan | Next.js 16, React 19, TypeScript, Tailwind CSS 4. Animasinya CSS murni, tanpa pustaka animasi |
| Server | Python, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Database | SQLite untuk lokal, PostgreSQL + pgvector (indeks HNSW) untuk produksi |
| Antrean kerja | Priority queue bawaan, atau Celery + Redis |
| Model AI | Gemini atau Claude, bisa dipilih dari halaman admin |
| Pencarian | GDELT, Wikipedia, TurnBackHoax, dan opsional Serper, Brave, Tavily, Google Fact Check |
| Gambar | Pillow, NumPy, Google Cloud Vision, Tesseract |
| Pembayaran | Midtrans dan Xendit |
| Pengujian | Pytest dan GitHub Actions, termasuk uji di PostgreSQL sungguhan |

**Keamanan:** password di-hash dengan Argon2, API key dienkripsi (Fernet), webhook pembayaran dicek tanda tangannya (SHA-512), jumlah permintaan dibatasi (rate limiting), dan data antar pengguna dipisah dengan Row Level Security.

## Isi aplikasinya

![Dashboard dengan kotak tempel pesan, ringkasan hasil, dan karcis kuota](docs/gambar/dashboard.png)

- Periksa teks, gambar, dan URL dengan progres yang benar-benar berasal dari server
- Laporan dengan sumber, tautan berbagi, dan PDF
- Paket gratis, uji coba 7 hari, dan Premium
- Dashboard admin untuk pengguna, harga, API key, dan kualitas hasil

## Coba di komputermu

Butuh [Python 3.11+](https://www.python.org/downloads/) atau Anaconda, dan [Node.js 20+](https://nodejs.org/).

```
git clone https://github.com/ikhsann2/hoaxguard-ai
```

- **Windows:** klik dua kali `start.bat`
- **Linux dan macOS:** jalankan `./start.sh`

Buka http://localhost:3100 lalu buat akun. Akun pertama otomatis menjadi admin. Setelah itu isi key Gemini atau Claude di **Halaman admin > Layanan dan API key**. Tanpa key, aplikasi tetap jalan, tetapi kebanyakan berita akan berstatus "Belum terverifikasi".

Setiap kali berkas `VERSI` berubah, `start.bat` membangun ulang aplikasinya sendiri.

Panduan lain: [cara mendapat API key](docs/API_KEYS.md), [arsitektur](docs/ARSITEKTUR.md), [pasang di server](docs/DEPLOYMENT.md).

## Yang perlu kamu tahu

Proyek ini masih dikembangkan, dan kami ingin jujur soal batasnya.

- **Akurasinya belum diukur.** Kami belum mengklaim angka apa pun sampai ada pengujian independen.
- Pengujian otomatis memakai jaringan tiruan. Yang diuji logikanya, bukan ketepatannya pada berita nyata.
- TikTok dan Meta belum tersambung karena aksesnya perlu izin khusus.
- Hasilnya bisa keliru. Selalu buka sumbernya sebelum membagikan.

Menemukan hasil yang salah atau punya ide? Silakan buka [issue](https://github.com/ikhsann2/hoaxguard-ai/issues).

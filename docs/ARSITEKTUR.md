# Arsitektur

```mermaid
flowchart LR
  U[Browser] --> W[Next.js]
  W -->|/api| A[FastAPI]
  A --> DB[(SQLite atau PostgreSQL + pgvector)]
  A --> Q{Antrean}
  Q --> P[Pipeline verifikasi]
  P --> S[Pencarian web]
  P --> F[Arsip pemeriksa fakta]
  P --> M[Media sosial]
  P --> L[Gemini atau Claude]
  P --> G[Google Vision]
  P --> DB
  X[Midtrans atau Xendit] -->|webhook| A
```

## Alur verifikasi

1. **Baca** (`fetcher.py`, `images.py`). Teks dipakai langsung, artikel diambil dari URL, dan teks gambar dibaca dengan OCR.
2. **Klaim** (`claims.py`). Berita dipecah menjadi klaim independen. Klaim dari LLM yang tidak berpijak pada teks asli dibuang.
3. **Riset** (`research.py`). Beberapa variasi kueri dikirim ke semua layanan aktif. Setiap layanan dicatat berhasil, gagal, atau belum aktif.
4. **Sumber** (`credibility.py`). Halaman dibaca dan dinilai. Sumber dari penerbit yang sama atau dengan teks nyaris sama digabung.
5. **Bandingkan** (`stance.py`). Potongan artikel paling relevan dipilih dengan pencarian hybrid, lalu dinilai mendukung, membantah, atau netral. Kutipan diperiksa keberadaannya di sumber. Model NLI lokal (mDeBERTa) menilai terpisah. Bila bertentangan dengan LLM, buktinya tidak dihitung. Lihat [ALGORITMA.md](ALGORITMA.md) bagian 7.
6. **Putuskan** (`decision.py`). Aturan tetap menghasilkan status akhir.

## Aturan keputusan

| Jenis sumber | Bobot |
| --- | --- |
| Lembaga resmi | 1,0 |
| Penelitian dan pemeriksa fakta | 0,9 |
| Media berita | 0,7 |
| Ensiklopedia | 0,35 |
| Belum dikenal | 0,3 |
| Media sosial | 0 |

- **Didukung**: minimal dua sumber independen, dengan jumlah bobot 1,3, atau 1,0 bila ada sumber kuat.
- **Dibantah**: satu sumber kuat (resmi, penelitian, pemeriksa fakta) yang cocok, atau dua sumber independen berbobot 1,2.
- Kedua sisi harus unggul dua kali lipat. Bila tidak, bukti dianggap berselisih.
- Bantahan atas sebuah video atau foto tidak membantah peristiwanya sendiri.

## Keputusan teknologi

| Pilihan | Alasan |
| --- | --- |
| Pencarian Google lewat Serper | Custom Search JSON API ditutup untuk pelanggan baru dan berhenti 1 Januari 2027 |
| Autentikasi sendiri, bukan Supabase | Aplikasi bisa jalan di komputer lokal tanpa akun layanan luar. Password memakai Argon2, sesi memakai cookie httpOnly |
| SQLite untuk lokal | Tanpa pemasangan database. Skema yang sama dipakai di PostgreSQL |
| Antrean di dalam proses, atau Celery bila `REDIS_URL` diisi | Komputer lokal tidak memerlukan Redis |
| Komponen antarmuka sendiri dengan Tailwind | Tampilan khas dan ketergantungan sedikit, sebagai ganti shadcn/ui |

## Keamanan

- **SSRF**: URL hanya boleh menuju IP publik di port 80 dan 443. Setiap pengalihan diperiksa ulang dan koneksi dikunci ke IP yang sudah diperiksa.
- **Prompt injection**: isi luar dibungkus sebagai data, keluaran model divalidasi skema, dan model tidak bisa menentukan status akhir.
- **Isolasi data**: setiap kueri menyaring pemilik. Di PostgreSQL, Row Level Security menjadi lapisan kedua.
- **CSRF**: cookie `SameSite=Lax` dan header khusus pada setiap permintaan yang mengubah data.
- **API key**: dienkripsi dengan kunci turunan `SECRET_KEY` dan tidak pernah dikirim balik ke browser.
- **Pembayaran**: paket aktif hanya lewat webhook bertanda tangan sah dengan jumlah yang cocok. Webhook berulang tidak menambah masa aktif.

## Tabel

`users`, `user_profiles`, `auth_tokens`, `subscription_plans`, `subscriptions`, `usage_limits`, `usage_logs`, `submitted_news`, `analysis_history`, `extracted_claims`, `research_sources`, `verification_evidence`, `image_analysis`, `payments`, `payment_webhooks`, `admin_settings`, `model_evaluations`, `audit_logs`, `api_usage`, `complaints`.

Berita dimiliki pengguna, laporan menunjuk berita, klaim dan sumber menunjuk laporan, dan setiap bukti menghubungkan satu klaim dengan satu sumber.

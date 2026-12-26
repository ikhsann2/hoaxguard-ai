# Mendapatkan API key

Isi lewat **Admin > Layanan dan API key**, atau di berkas `.env`. Nilai dari halaman admin didahulukan. Biaya dan kuota gratis berubah-ubah, jadi periksa halaman harga tiap layanan sebelum mendaftar.

## Prioritas

1. **Gemini atau Claude**, supaya isi sumber bisa dibandingkan
2. **Serper, Brave, atau Tavily**, supaya pencarian mencakup web luas
3. **Google Fact Check**, untuk arsip pemeriksa fakta internasional
4. **Google Vision**, untuk OCR dan jejak gambar

| Layanan | Tempat mendaftar | Isian |
| --- | --- | --- |
| Gemini | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |
| Claude | https://platform.claude.com | `ANTHROPIC_API_KEY` |
| Serper | https://serper.dev | `SERPER_API_KEY` |
| Brave Search | https://brave.com/search/api | `BRAVE_API_KEY` |
| Tavily | https://tavily.com | `TAVILY_API_KEY` |
| Google Fact Check | https://console.cloud.google.com, aktifkan Fact Check Tools API, buat API key | `GOOGLE_FACTCHECK_API_KEY` |
| Google Vision | https://console.cloud.google.com, aktifkan Cloud Vision API dan penagihan, buat API key | `GOOGLE_VISION_API_KEY` |
| YouTube | https://console.cloud.google.com, aktifkan YouTube Data API v3, buat API key | `YOUTUBE_API_KEY` |
| X | https://developer.x.com, berbayar per postingan yang dibaca | `X_BEARER_TOKEN` |
| Reddit | Pendaftaran akses publik ditutup sejak 31 Oktober 2026 | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` |
| Midtrans | https://dashboard.midtrans.com, mulai dari Sandbox | `MIDTRANS_SERVER_KEY` |
| Xendit | https://dashboard.xendit.co | `XENDIT_SECRET_KEY`, `XENDIT_CALLBACK_TOKEN` |

Batasi setiap key Google hanya untuk API yang dipakai.

## Yang bisa dipakai gratis

Dicek pada 26 Desember 2026. Ketentuan bisa berubah.

| Layanan | Jatah gratis | Kartu kredit |
| --- | --- | --- |
| Gemini (model Flash) | Ada, dengan batas permintaan | Tidak perlu |
| Tavily | 1.000 kredit setiap bulan | Tidak perlu |
| Serper | 2.500 pencarian, satu kali | Tidak perlu |
| Brave | Kredit $5 setiap bulan | Perlu |

Cukup isi salah satu dari Tavily, Serper, atau Brave.

## Tanpa key

GDELT, Wikipedia, dan TurnBackHoax langsung aktif. TurnBackHoax dibaca dari halaman pencarian publiknya, bukan API resmi, jadi bisa berhenti bila situsnya berubah. Untuk pemakaian komersial, hubungi MAFINDO lebih dulu. Layanan ini bisa dimatikan dari halaman admin.

## Pembayaran

Atur alamat webhook di dashboard Midtrans atau Xendit ke `https://domain-kamu/api/payment/webhook`. Alamat ini harus bisa diakses dari internet, jadi tidak berfungsi di localhost.

## Email dan login Google

Keduanya hanya bisa diisi di `.env`. Untuk Gmail, pakai App Password dengan `SMTP_HOST=smtp.gmail.com`. Untuk login Google, buat OAuth Client ID jenis Web application dan daftarkan `<FRONTEND_URL>/api/auth/google/callback`.

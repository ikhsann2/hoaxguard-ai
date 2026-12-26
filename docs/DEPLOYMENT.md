# Deployment

## Satu server dengan Docker

1. Salin `.env.example` menjadi `.env`, lalu isi:
   ```
   ENV=production
   SECRET_KEY=<hasil: openssl rand -hex 32>
   FRONTEND_URL=https://domain-kamu
   POSTGRES_PASSWORD=<acak, huruf dan angka saja>
   SMTP_HOST=... SMTP_USER=... SMTP_PASSWORD=... SMTP_FROM=...
   ```
   Di produksi, server menolak menyala bila `SECRET_KEY` lemah, SMTP kosong, atau `FRONTEND_URL` bukan https.
2. `docker compose up -d --build`
3. Arahkan reverse proxy HTTPS (Caddy atau Nginx) ke port 3100. Pastikan proxy menimpa header `X-Forwarded-For`, dan tutup port 3100 dari internet.
4. Daftar lewat website, lalu jadikan akunmu admin:
   ```
   docker compose exec backend python -m scripts.make_admin email@kamu.com
   ```

## Vercel dan server terpisah

- Frontend: impor folder `frontend` di Vercel, isi `BACKEND_URL` dengan alamat backend.
- Backend, worker, dan beat: server yang mendukung Python. Perintahnya ada di `docker-compose.yml`.
- Unggahan gambar melewati Vercel punya batas ukuran sendiri. Bila perlu gambar besar, jalankan frontend di server yang sama dengan backend.

## PostgreSQL

Pakai peran biasa, bukan superuser, karena superuser melewati Row Level Security. Buat ekstensi `vector` lebih dulu sebagai admin database, seperti di `docs/init-db.sh`. Migrasi: `alembic upgrade head`.

## Cadangan

Cadangkan database, folder unggahan, dan `SECRET_KEY`. Tanpa `SECRET_KEY` yang sama, API key tersimpan harus diisi ulang.

## Model deep learning

Jalankan sekali di server, dari folder `backend`: `python scripts/pasang_model.py`. Perintah ini mengunduh sekitar 490 MB ke `data/models`, memeriksa sidik jarinya, lalu menguji modelnya. Model hanya diaktifkan bila lulus. Di Docker: `docker compose exec backend python scripts/pasang_model.py`, lalu mulai ulang. Cukup CPU, tanpa GPU. Untuk mematikan, isi `DEEP_LEARNING=false`.

## Evaluasi

1. Tinjau laporan di Admin > Kualitas hasil dan beri status yang benar.
2. `python -m ml.evaluate` menampilkan precision, recall, F1, akurasi, dan cakupan.
3. `python -m ml.evaluate --calibrate` membuka tampilan persentase setelah minimal 60 laporan yang diputuskan sudah ditinjau.
4. `python -m ml.train` melatih classifier setelah ada 300 laporan berlabel, dengan data uji dari periode terbaru.

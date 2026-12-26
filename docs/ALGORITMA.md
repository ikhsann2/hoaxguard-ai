# Algoritma HoaxGuard

Penjelasan lebih dalam untuk setiap algoritma, lengkap dengan rumus dan letak kodenya. Semua jalur berkas dihitung dari `backend/app/`.

## 1. Ekstraksi klaim (`ai/claims.py`)

Bila ada key Gemini atau Claude, model diminta memecah berita menjadi klaim independen dalam format JSON. Klaim dibuang bila kurang dari separuh kata pentingnya ada di teks asli.

Tanpa key, setiap kalimat diberi nilai. Kalimat di awal berita, yang memuat angka, kata kerja peristiwa, nama tempat, bulan, atau nama diri mendapat nilai lebih tinggi. Kalimat ajakan seperti "sebarkan" dan kalimat tanya dilewati.

## 2. Pengolahan kata (`ai/text.py`)

- **Stemming ringan** memotong imbuhan umum seperti me-, di-, -kan, dan -nya. Ini pendekatan sederhana, bukan stemmer linguistik penuh.
- **Entitas** dikenali dengan pola kata dan daftar nama tempat.

## 3. Vektor teks (`ai/text.py`)

Setiap kata dan potongan 4 hurufnya di-hash dengan BLAKE2b ke salah satu dari 384 posisi, dengan tanda plus atau minus, lalu dinormalkan. Teknik ini disebut *feature hashing*. Hasilnya menangkap kemiripan tulisan, bukan makna.

Bila model deep learning terpasang, pencarian kalimat memakai embedding `multilingual-e5-small` (rata-rata token, 384 dimensi) yang memahami makna. Nilai cosine E5 menumpuk di 0,7 sampai 1, jadi direntangkan dulu ke 0 sampai 1. Deteksi berita salinan tetap memakai feature hashing, karena yang dicari kemiripan tulisan.

Kemiripan dua vektor yang sudah dinormalkan:

```
cosine(a, b) = Σ aᵢ × bᵢ
```

## 4. Hybrid search (`ai/text.py`)

Artikel dipotong menjadi bagian sekitar 600 karakter, lalu diberi nilai:

```
nilai = 0,5 × cakupan kata klaim + 0,5 × cosine
```

Tiga bagian terbaik diberikan kepada model pembanding.

## 5. Kecocokan judul (`ai/text.py`)

Untuk mengetahui apakah arsip pemeriksa fakta membahas klaim yang sama:

```
kecocokan = 0,5 × |A ∩ B| / |B| + 0,5 × Dice(A, B)
Dice(A, B) = 2|A ∩ B| / (|A| + |B|)
```

A adalah kata klaim dan B kata judul. Nilainya menjadi nol bila keduanya menyebut tahun yang berbeda. Ambangnya 0,6 dengan minimal empat kata yang sama. Bantahan atas sebuah video atau foto tidak dianggap membantah peristiwanya.

## 6. Sumber independen (`ai/credibility.py`)

Dua sumber digabung bila domainnya sama, atau bila teksnya panjang dan cosine-nya di atas 0,93. Dalam satu kelompok, hanya bobot tertinggi yang dihitung.

## 7. Menalar bukti (`ai/stance.py`, `ai/reasoning.py`, `ai/deep.py`)

**Suara pertama, LLM (Gemini atau Claude).** Untuk setiap sumber, model diminta menyalin kutipan, menjelaskan cocok atau bedanya, baru menentukan sikap. Kutipan dicari di teks sumber. Bila tidak ketemu, penilaiannya diubah menjadi netral.

**Suara kedua, NLI (mDeBERTa-v3).** *Natural language inference* menjawab satu pertanyaan: bila kalimat A benar, apakah kalimat B ikut benar, justru salah, atau tidak bisa dipastikan? Artikel dipecah menjadi kalimat dan pasangan kalimat, lalu maksimal 9 yang terdekat dengan klaim dibaca bersama klaimnya. Keluarannya tiga peluang lewat softmax. Yang diambil adalah nilai tertinggi untuk "mendukung" dan "membantah".

**Pagar sebelum suara NLI diterima:**

- Angka dan bulan di klaim harus ada di sumber. Bila tidak, dukungan dibatalkan.
- Kalimat berisi "beredar", "unggahan", "narasi", dan sejenisnya tidak dihitung sebagai dukungan.
- Artikel cek fakta yang mengulang isi hoaks tidak dihitung sebagai dukungan.
- Kalimat bantahan harus memuat minimal 40% kata penting klaim.
- Bila satu sumber memuat dua arah sekaligus, NLI tidak bersuara.

**Penggabungan:**

| LLM | NLI | Hasil |
| --- | --- | --- |
| Mendukung atau membantah | Sama | Dihitung |
| Mendukung atau membantah | Netral | Dihitung, karena kutipannya sudah dicek |
| Mendukung atau membantah | Berlawanan (0,70 untuk mendukung, 0,50 untuk membantah) | Tidak dihitung |
| Netral | Apa pun | Tidak dihitung |
| Tidak menjawab | 0,80 untuk mendukung, 0,70 untuk membantah | Dihitung dengan bobot × 0,9, dan tidak pernah cukup sendirian |

**Klaim yang sama dengan kalimat berbeda.** Klaim pengguna dan klaim yang pernah diperiksa dianggap sama bila NLI menyatakan keduanya saling mendukung dari dua arah, masing-masing minimal 0,70, dan tahunnya tidak berbeda. Satu arah saja tidak cukup, karena klaim umum bukan klaim yang sama.

**Dari mana ambangnya?** Model int8 ini jarang memberi peluang di atas 0,9, sehingga ambang tebakan tidak cocok. Ambang dipilih dari 400 contoh validasi IndoNLI, lalu dicek di 400 contoh uji yang tidak dipakai saat memilih:

| | Hasil di data uji |
| --- | --- |
| Akurasi, soal umum (*test lay*, n=200) | 76% |
| Akurasi, soal sulit (*test expert*, n=200) | 60% |
| Ketepatan saat menyatakan "mendukung" di atas 0,80 | 91% (40 dari 44) |
| Ketepatan saat menyatakan "membantah" di atas 0,70 | 100% (42 dari 42) |

Angka ini mengukur kemampuan membandingkan **dua kalimat**, bukan ketepatan HoaxGuard menilai berita. Pada artikel asli hasilnya bisa lebih rendah, karena yang dibaca banyak kalimat sekaligus. Karena itu NLI yang menilai sendirian tetap butuh minimal dua sumber independen.

**Uji diri.** Setelah diunduh, sidik jari SHA-256 berkas dicocokkan, lalu model diuji ulang di komputer pengguna. Model hanya diaktifkan bila lulus, dan hasilnya tampil di Admin > Layanan.

Model dan data: [mDeBERTa-v3 multilingual NLI](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7), [multilingual-E5](https://huggingface.co/intfloat/multilingual-e5-small), [IndoNLI](https://arxiv.org/abs/2110.14566).

## 8. Mesin keputusan (`ai/decision.py`)

| Keadaan | Syarat |
| --- | --- |
| Didukung | Minimal 2 sumber independen, dengan total bobot 1,3, atau 1,0 bila ada sumber kuat |
| Dibantah | 1 sumber kuat yang cocok, atau 2 sumber independen dengan total bobot 1,2 |
| Berselisih | Ada dua kubu dan tidak ada yang unggul dua kali lipat |
| Belum cukup | Selain itu |

Sumber kuat adalah lembaga resmi, penelitian, dan pemeriksa fakta. Daftar bobotnya ada di [ARSITEKTUR.md](ARSITEKTUR.md).

## 9. Gambar (`ai/images.py`)

- **Perceptual hash.** Gambar dikecilkan menjadi 32×32 abu-abu, diubah dengan *discrete cosine transform*, lalu 8×8 frekuensi rendahnya dibandingkan dengan median. Hasilnya 64 bit. Dua gambar mirip bila jarak Hamming-nya kecil. Saat ini hash disimpan bersama laporan dan belum dipakai untuk mencocokkan foto antar laporan.
- **Error level analysis.** Gambar JPEG disimpan ulang dengan kualitas 90, lalu selisihnya dihitung per blok 16×16. Blok yang jauh di atas rata-rata ditandai.
- **Konteks waktu.** Bila foto yang sama ditemukan terbit lebih dari 14 hari sebelum waktu yang diklaim, hasilnya "autentik, tetapi konteksnya salah". Ini memerlukan Google Vision.

Satu tanda lemah tidak cukup untuk menyebut gambar disunting. Butuh minimal dua tanda, atau metadata yang jelas menunjukkan generator gambar AI. Metadata kosong tidak pernah dianggap mencurigakan.

## 10. RAG lintas laporan (`ai/pipeline.py`)

Di PostgreSQL, halaman yang pernah dibaca disimpan sebagai vektor di pgvector dengan indeks HNSW, sehingga bisa ditemukan lagi untuk klaim serupa. Fitur ini tidak aktif di SQLite.

## 11. Evaluasi dan pembelajaran (`evaluation.py`, `../ml/`)

- Confusion matrix, precision, recall, F1, akurasi, dan cakupan dihitung dari tinjauan manusia.
- Kalibrasi membagi skor ke beberapa kelompok dan mengukur akurasi nyatanya. Persentase keyakinan baru muncul setelah minimal 60 laporan ditinjau.
- XGBoost, LightGBM, dan Random Forest dilatih setelah ada 300 laporan berlabel. Data uji selalu dari periode terbaru, teks yang nyaris sama dikeluarkan dari data latih, dan model hanya disimpan bila mengalahkan aturan keputusan.

## 12. Sistem pendukung

- **Kuota atomik**: satu perintah `UPDATE` bersyarat, sehingga dua permintaan bersamaan tidak bisa melewati batas.
- **Rate limiting**: sliding window di memori, atau jendela tetap di Redis.
- **Anti-SSRF**: koneksi dikunci ke alamat IP yang sudah diperiksa.

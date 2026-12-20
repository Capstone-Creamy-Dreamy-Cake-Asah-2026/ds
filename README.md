# Creamy Dreamy Cake — Data Science & Analytics Dashboard

## Daftar Isi

- [Deskripsi Repositori](#deskripsi-repositori)
- [Features](#features)
- [Data Wrangling & Validasi](#data-wrangling--validasi)
- [Dataset](#dataset)
- [Kamus Data](#kamus-data)
- [Tech Stack](#tech-stack)
- [Hasil Pengujian & Audit Data](#hasil-pengujian--audit-data)
- [Temuan & Rekomendasi](#temuan--rekomendasi)
- [Prasyarat](#prasyarat)
- [Project Structure](#project-structure)
- [Getting Started (Installation & Running)](#getting-started-installation--running)

## Deskripsi Repositori

Repositori ini (`Capstone-Creamy-Dreamy-Cake-Asah-2026/ds`) merupakan dashboard analitik dan kalkulator estimasi harga interaktif (**Creamy Dreamy • Laporan Pelanggan & Harga**) yang dibangun untuk pemilik dan admin UMKM Creamy Dreamy Cake. Aplikasi ini terhubung langsung ke Supabase REST API (`orders`, `order_items`, `products`, `product_variants`, `customization_options`) dengan *in-memory caching* selama 5 menit (`TTL = 300`) serta tombol muat ulang manual untuk menyajikan tren pemasukan, segmentasi pelanggan berbasis RFM (*Recency, Frequency, Monetary*), rekomendasi pesan *follow-up* WhatsApp, dan perhitungan perkiraan harga kue secara dinamis. Dashboard ini dirancang agar dapat dijalankan secara lokal maupun di-deploy ke Vercel sebagai aplikasi WSGI melalui `api/index.py` dan `vercel.json`.

> **Live Dashboard:** [https://creamydreamy-analytics.vercel.app/](https://creamydreamy-analytics.vercel.app/)

### Pertanyaan Bisnis

*Catatan: Seluruh pertanyaan di bawah dijawab menggunakan referensi katalog (`price_reference.csv`, `flavor_reference.csv`) serta data simulasi (`orders_dummy.csv`, `customers_dummy.csv`) untuk keperluan perancangan dan validasi pipeline analitik, bukan klaim riwayat penjualan riil UMKM.*

1. **Komposisi & Konsistensi Harga Katalog:** Produk, varian, ukuran, dan rasa mana yang mendominasi referensi pricelist, serta bagian mana yang masih berupa *start price* atau perlu konfirmasi ulang ke pemilik UMKM?
2. **Selisih Estimasi vs Harga Final:** Seberapa besar perbedaan `harga_estimasi_chatbot` (belum termasuk *topper*) dengan `harga_final` (termasuk asumsi *topper* Rp15.000–Rp75.000 untuk produk tertentu)?
3. **Segmentasi Pelanggan (RFM + K-Means):** Bagaimana pengelompokan pelanggan aktif (`K = 4`) dan pemetaan ke segmen bisnis (*Loyal*, *Potensial*, *At-risk*, *Baru/sekali beli*)?
4. **Prioritas Retensi & Scheduler:** Siapa saja pelanggan yang memenuhi syarat `opt_in_reminder = True` untuk dipicu `ulang_tahun`, `momen_tahun_lalu`, `siklus_beli`, `promo_musiman`, atau `winback` tanpa melanggar *edge cases*?

## Features

- **Sinkronisasi Data Live & Caching (`load_bundle`, `_from_supabase`)**
  - Menarik data secara langsung dari tabel Supabase (`orders`, `order_items`, `products`, `product_variants`, dan `customization_options`) dengan paginasi otomatis.
  - Dilengkapi *in-memory cache* berdurasi 300 detik (`TTL = 300`), indikator status koneksi *live*, serta tombol **Refresh Data Live** untuk memaksa pembaruan data.
- **Ringkasan Pelanggan & Pemasukan (`tab-ringkasan`)**
  - **Filter Periode Transaksi**: Mendukung `Semua Riwayat Transaksi`, `6 Bulan Terakhir (180 Hari)`, `90 Hari Terakhir`, `30 Hari Terakhir`, serta filter khusus per tahun.
  - **4 Kartu KPI Utama & Ringkasan Mingguan**: Menampilkan *Total Pemasukan Tercatat*, *Total Pembeli Unik*, *Rata-rata Belanja per Orang*, *Rata-rata Pesan per Orang*, dan banner ringkasan cepat otomatis.
  - **4 Grafik Interaktif**:
    - **Tren Pemasukan**: Otomatis menampilkan tren harian jika data ≤ 1 bulan dan tren bulanan jika ≥ 2 bulan, lengkap dengan fitur *pan/zoom*.
    - **Pembagian Kelompok Pelanggan**: *Donut chart* segmentasi RFM (*Pelanggan Setia / Loyal*, *Mulai Sering Beli / Potensial*, *Pelanggan Lama / At-risk*, dan *Pembeli Baru / Baru/sekali beli*).
    - **Peta Kedekatan Pelanggan**: *Scatter plot* hubungan *recency* terhadap *monetary* dan ukuran titik berdasarkan *frequency*.
    - **Kisaran Harga Favorit Pembeli**: Diagram batang distribusi jumlah pesanan dalam 5 rentang harga (`< Rp100rb`, `Rp100–250rb`, `Rp250–500rb`, `Rp500rb–1jt`, `> Rp1jt`).
  - **Panduan Aksi per Kelompok Pelanggan & Top 5 Pelanggan**: Menyajikan rekomendasi strategi promosi untuk tiap segmen beserta tabel 5 pelanggan dengan total belanja terbesar dan menu favoritnya.
- **Daftar Pelanggan Perlu Disapa (`tab-pengingat`)**
  - Membuat daftar rekomendasi sapaan otomatis berdasarkan segmen RFM: `winback` (*At-risk*), `siklus_beli` (*Potensial*), dan `promo_musiman` (*Baru/sekali beli*).
  - Menyediakan filter berdasarkan kelompok pelanggan, jadwal tanggal saran sapaan, template pesan yang dipersonalisasi (menyebut nama pelanggan dan menu favorit), serta tombol **Salin** (*clipboard*) siap tempel ke WhatsApp.
- **Kalkulator Perkiraan Harga Kue (`tab-harga`)**
  - Menghitung estimasi harga jual secara dinamis berdasarkan katalog terbaru (`products`, `product_variants`, dan `customization_options`), meliputi jenis produk, varian & ukuran, *base sponge*, *flavour*, serta tambahan *topper*/custom (*Tanpa Topper*, *Topper Simpel*, *Topper Standar*, *Topper Premium*).
  - Menampilkan rincian komponen biaya, komposisi rasa, pembanding rentang harga historis dari pesanan sebelumnya, catatan produk/rasa, serta tombol **Salin Info Harga untuk WhatsApp Pembeli**.
- **Antarmuka Responsif & Siap Deploy Serverless**
  - Mengusung palet warna khas Creamy Dreamy dengan layout responsif untuk desktop, tablet (`≤960px`), dan mobile (`≤540px`).
  - Mengekspos WSGI entrypoint (`app = dash_app.server`) untuk deployment serverless di Vercel melalui `vercel.json`.

## Data Wrangling & Validasi

1. **Ekstraksi & Standarisasi Katalog:** Mengonversi referensi pricelist menjadi `price_reference.csv` dan `flavor_reference.csv`, menandai *start price*, anomali ukuran/kemasan, serta item yang perlu konfirmasi ulang ke UMKM.
2. **Pembersihan & Penyaringan Transaksi:** Menstandarisasi tipe tanggal, mengisi nilai kosong `base_sponge`/`cake_flavour`/`dekorasi` dengan `'tidak diketahui'`, serta menyaring transaksi valid (`selesai` & `lunas`, 812 dari 868 pesanan simulasi).
3. **Pemeriksaan Integritas & Duplikasi:** Melakukan validasi `assert` harga positif, pengecekan duplikasi kunci/baris (`0` duplikat), audit *missingness* per kolom, dan anonimisasi pelanggan (`CUST-XXXX`).
4. **Rekayasa Fitur RFM & Retensi:** Menghitung *Recency*, *Frequency*, *Monetary*, jarak antar-pembelian, serta preferensi produk/acara sebelum klasterisasi K-Means (`K = 4`) dan evaluasi *edge cases* pengingat.

## Dataset

Aplikasi membaca data utama secara *live* dari tabel Supabase REST API (`orders`, `order_items`, `products`, `product_variants`, `customization_options`). Untuk kebutuhan eksperimen offline, validasi pipeline, dan *notebook* capstone, artefak CSV berikut tersedia di folder `data/` (seluruh data simulasi tanpa PII):

- `data/price_reference.csv` — 30 baris referensi harga produk/varian/ukuran (`produk`, `varian`, `ukuran`, `harga_dasar`, `catatan`), memuat penanda *start price* dan item/rasa yang perlu konfirmasi UMKM (mis. *Cookies n Cream*, *Vanilla Chocolate*, *Blueberry Cream*, anomali *Cupcake isi 9* vs *isi 6*, dan *2 Tier Mini*).
- `data/flavor_reference.csv` — 11 baris referensi *base sponge* & *flavour* (`jenis`, `rasa`, `komposisi`, `tambahan_harga`, `catatan`).
- `data/orders_dummy.csv` — 868 baris × 25 kolom data transaksi simulasi (`2024-01-01` s.d. `2026-12-05`, `SEED = 42`), lengkap dengan alur status, acara/musiman, estimasi *chatbot*, *topper*, dan harga final.
- `data/customers_dummy.csv` — 297 baris × 4 kolom data pelanggan anonim (`CUST-XXXX`).
- `data/rfm_segments.csv` — hasil segmentasi RFM + K-Means (`K = 4`, 288 pelanggan aktif) yang memetakan pelanggan ke kelompok bisnis (*Loyal*, *Potensial*, *At-risk*, *Baru/sekali beli*).
- `data/retention_triggers.csv` — daftar pemicu retensi (baseline 241 pemicu) untuk kebutuhan *scheduler* atau sinkronisasi database.

## Kamus Data

| File CSV | Kolom Utama | Tipe / Keterangan |
| :--- | :--- | :--- |
| `price_reference.csv` | `produk`, `varian`, `ukuran`, `harga_dasar`, `catatan` | Referensi harga katalog (30 baris); `catatan` menandai *start price* dan item perlu konfirmasi UMKM |
| `flavor_reference.csv` | `jenis`, `rasa`, `komposisi`, `tambahan_harga`, `catatan` | Referensi *base sponge* & *flavour* (11 baris) beserta biaya tambahan |
| `customers_dummy.csv` | `customer_id`, `tanggal_lahir_dummy`, `opt_in_reminder` | Data pelanggan anonim (`CUST-XXXX`, 297 baris); `opt_in_reminder` menentukan izin kirim pengingat |
| `orders_dummy.csv` | `order_id`, `customer_id`, `tanggal_pesan`, `tanggal_acara`, `kategori_acara`, `produk`, `varian`, `ukuran`, `base_sponge`, `cake_flavour`, `dekorasi`, `harga_estimasi_chatbot`, `harga_final`, `status_pembayaran`, `status_pesanan`, `metode_ambil`, `pakai_chatbot` | Riwayat transaksi simulasi (868 baris × 25 kolom, `2024-01-01` s.d. `2026-12-05`, `SEED = 42`) |
| `rfm_segments.csv` | `customer_id`, `recency`, `frequency`, `monetary`, `avg_order`, `last_order`, `median_gap_days`, `fav_produk`, `fav_acara`, `cluster`, `segmen` | Output segmentasi RFM + K-Means (`K = 4`, 288 pelanggan aktif) |
| `retention_triggers.csv` | `customer_id`, `segmen`, `jenis_trigger`, `tanggal_trigger`, `template_pesan` | Daftar pemicu retensi siap pakai untuk *scheduler* / dashboard (241 baris baseline) |

## Tech Stack

- **Bahasa & Framework Dashboard:** Python, Dash / Plotly, WSGI (`dash_app.server`)
- **Data Science & Manipulasi Data:** pandas, NumPy, scikit-learn (K-Means)
- **Konektivitas & Penyimpanan:** Supabase REST API (`orders`, `order_items`, `products`, `product_variants`, `customization_options`), *in-memory cache* (`TTL = 300`), artefak CSV di `data/`
- **Ekstraksi Katalog PDF (Notebook):** `poppler-utils` (`pdftoppm`)
- **Deployment:** Vercel Serverless (`api/index.py`, `vercel.json`)

## Hasil Pengujian & Audit Data

- **Konektivitas & Caching:** Verifikasi paginasi otomatis Supabase REST API, *in-memory cache* 300 detik (`TTL = 300`), serta pemicu muat ulang manual via **Refresh Data Live**.
- **Konsistensi Data & Skema:** Validasi `assert` harga positif, pengecekan duplikasi (`order_id` = 0, baris penuh = 0, `customer_id` = 0), dan penyaringan transaksi valid (`selesai` & `lunas`, 812 transaksi dari 868 pesanan simulasi; 288 pelanggan aktif).
- **Segmentasi & Pemicu Retensi:** Pengelompokan K-Means (`K = 4`, silhouette `0.428`, inertia `201`: `Baru/sekali beli` 128, `At-risk` 80, `Potensial` 40, `Loyal` 40), ekspor `241` trigger (`promo_musiman`: 189, `winback`: 29, `siklus_beli`: 11, `ulang_tahun`: 8, `momen_tahun_lalu`: 4), dan pengujian *edge cases* (riwayat kosong, *opt-out* tidak pernah dipicu, tanggal lahir kabisat `1992-02-29`, dan `frequency == 1` tidak memicu `siklus_beli`).

### Audit Data & Selisih Estimasi vs Harga Final

- **Missingness (`orders_dummy.csv`, 868 baris):** `harga_final` (2), `tanggal_konfirmasi_harga` (2), `tanggal_bayar` (56), `metode_bayar` (56); kolom lainnya 0 null.
- **Missingness (`customers_dummy.csv`, 297 baris):** 0 null.
- **Selisih `harga_final - harga_estimasi_chatbot` (866 baris terisi, 2 null pada `harga_final`):**
  - Sama (`== 0`): **792** pesanan
  - Lebih tinggi (`> 0`): **74** pesanan (asumsi *topper*/custom)
  - Lebih rendah (`< 0`): **0** pesanan
  - Statistik: rata-rata **Rp3.816,4**, std **Rp13.386,7**, median **Rp0**, min **Rp0**, maks **Rp75.000**.

## Temuan & Rekomendasi

### Temuan Utama (Data Simulasi `orders_dummy.csv`, `REF_DATE = 2026-12-06`)
- **Selisih Estimasi Chatbot vs Harga Final:** Dari 866 baris yang terisi, **792** pesanan memiliki harga sama (`== 0`), **74** lebih tinggi (`> 0`, asumsi tambahan *topper*/custom dengan maks **Rp75.000** dan rata-rata **Rp3.816,4**), dan **0** lebih rendah.
- **Kualitas Transaksi:** Dari **868** pesanan simulasi, **812** berstatus valid (`selesai` & `lunas`) dengan **288** pelanggan aktif (`0` duplikat `order_id`, baris penuh, maupun `customer_id`).
- **Distribusi Segmen RFM (`K = 4`, silhouette `0,428`):** Pada data simulasi, model memetakan pelanggan uji ke kelompok **Baru/sekali beli** (128 pelanggan), **At-risk** (80 pelanggan), **Potensial** (40 pelanggan), dan **Loyal** (40 pelanggan).
- **Prioritas Pemicu Retensi:** Pipeline menghasilkan **241** pemicu aktif (`promo_musiman`: 189, `winback`: 29, `siklus_beli`: 11, `ulang_tahun`: 8, `momen_tahun_lalu`: 4) yang lolos seluruh pengujian *edge cases*.

### Rekomendasi Bisnis & Teknis
1. **Konversi Pembeli Baru & Retensi *At-risk*:** Prioritaskan *follow-up* menggunakan template pesan WhatsApp siap salin pada tab *Daftar Pelanggan Perlu Disapa* untuk mengonversi segmen *Baru/sekali beli* dan mengaktifkan kembali segmen *At-risk* (batas `winback` maks 1× per 60 hari).
2. **Transparansi Tambahan *Topper* di Chatbot:** Karena 74 pesanan simulasi tercatat lebih tinggi dari estimasi awal akibat *topper*/custom, kalkulator harga dan chatbot sebaiknya selalu menampilkan rentang biaya *topper* secara eksplisit sebelum konfirmasi admin.
3. **Konfirmasi Ulang Katalog UMKM:** Item bertanda *start price* dan anomali pada `price_reference.csv` (seperti *Cupcake isi 9* vs *isi 6* serta *2 Tier Mini*) perlu diverifikasi ulang dengan pemilik UMKM sebelum dipakai penuh di produksi.

## Prasyarat

- Python 3.10+ dan `pip`
- Dependensi pada `requirements.txt`
- Kredensial & endpoint Supabase (URL dan API key) di environment / `.env`
- `poppler-utils` (`pdftoppm`) opsional, hanya jika merender ulang katalog PDF ke PNG
- Akun / CLI Vercel (opsional, untuk deployment `api/index.py`)

## Project Structure

```text
creamydreamy-dashboard/
├── api/
│   └── index.py                     # Dashboard Dash/Plotly, loader Supabase, RFM, kalkulator harga & WSGI app
├── data/
│   ├── customers_dummy.csv          # Pelanggan simulasi anonim (297 baris)
│   ├── flavor_reference.csv         # Referensi base sponge & flavour (11 baris)
│   ├── orders_dummy.csv           # Transaksi simulasi 2024–2026 (868 baris)
│   ├── price_reference.csv          # Referensi harga katalog (30 baris)
│   ├── retention_triggers.csv       # Pemicu retensi hasil pipeline (baseline 241 pemicu)
│   └── rfm_segments.csv             # Hasil segmentasi RFM + K-Means (K = 4)
├── notebooks/
│   ├── dummy topper range.ipynb     # Generator data dummy + asumsi rentang harga topper
│   ├── extract pricelist to csv.ipynb
│   └── retention topper range.ipynb # Cleaning, RFM/K-Means, audit, edge cases & export triggers
├── .env                             # Kredensial/variabel lokal (diabaikan Git)
├── .gitignore
├── README.md
├── requirements.txt
└── vercel.json
```

## Kamus Data

| File CSV | Kolom Utama | Tipe / Keterangan |
| :--- | :--- | :--- |
| `price_reference.csv` | `produk`, `varian`, `ukuran`, `harga_dasar`, `catatan` | Referensi harga katalog (30 baris); `catatan` menandai *start price* dan item perlu konfirmasi UMKM |
| `flavor_reference.csv` | `jenis`, `rasa`, `komposisi`, `tambahan_harga`, `catatan` | Referensi *base sponge* & *flavour* (11 baris) beserta biaya tambahan |
| `customers_dummy.csv` | `customer_id`, `tanggal_lahir_dummy`, `opt_in_reminder` | Data pelanggan anonim (`CUST-XXXX`, 297 baris); `opt_in_reminder` menentukan izin kirim pengingat |
| `orders_dummy.csv` | `order_id`, `customer_id`, `tanggal_pesan`, `tanggal_acara`, `kategori_acara`, `produk`, `varian`, `ukuran`, `base_sponge`, `cake_flavour`, `dekorasi`, `harga_estimasi_chatbot`, `harga_final`, `status_pembayaran`, `status_pesanan`, `metode_ambil`, `pakai_chatbot` | Riwayat transaksi simulasi (868 baris × 25 kolom, `2024-01-01` s.d. `2026-12-05`, `SEED = 42`) |
| `rfm_segments.csv` | `customer_id`, `recency`, `frequency`, `monetary`, `avg_order`, `last_order`, `median_gap_days`, `fav_produk`, `fav_acara`, `cluster`, `segmen` | Output segmentasi RFM + K-Means (`K = 4`, 288 pelanggan aktif) |
| `retention_triggers.csv` | `customer_id`, `segmen`, `jenis_trigger`, `tanggal_trigger`, `template_pesan` | Daftar pemicu retensi siap pakai untuk *scheduler* / dashboard (241 baris baseline) |

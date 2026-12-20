# Creamy Dreamy Cake — Data Science & Analytics Dashboard

## Daftar Isi

- [Deskripsi Repositori](#deskripsi-repositori)
- [Features](#features)
- [Dataset](#dataset)
- [Tech Stack](#tech-stack)
- [Hasil Pengujian](#hasil-pengujian)
- [Prasyarat](#prasyarat)
- [Project Structure](#project-structure)
- [Getting Started (Installation & Running)](#getting-started-installation--running)

## Deskripsi Repositori

Repositori ini (`Capstone-Creamy-Dreamy-Cake-Asah-2026/ds`) merupakan dashboard analitik dan kalkulator estimasi harga interaktif (**Creamy Dreamy • Laporan Pelanggan & Harga**) yang dibangun untuk pemilik dan admin UMKM Creamy Dreamy Cake. Aplikasi ini terhubung langsung ke Supabase REST API (`orders`, `order_items`, `products`, `product_variants`, `customization_options`) dengan *in-memory caching* selama 5 menit (`TTL = 300`) serta tombol muat ulang manual untuk menyajikan tren pemasukan, segmentasi pelanggan berbasis RFM (*Recency, Frequency, Monetary*), rekomendasi pesan *follow-up* WhatsApp, dan perhitungan perkiraan harga kue secara dinamis. Dashboard ini dirancang agar dapat dijalankan secara lokal maupun di-deploy ke Vercel sebagai aplikasi WSGI melalui `api/index.py` dan `vercel.json`.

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

## Dataset

<!-- TODO: Isi dokumentasi dataset di sini -->

## Tech Stack

<!-- TODO: Isi daftar tech stack di sini -->

## Hasil Pengujian

<!-- TODO: Isi hasil pengujian di sini -->

## Prasyarat

<!-- TODO: Isi daftar prasyarat di sini -->

## Project Structure

```text
ds/
├── api/
│   └── index.py        # Aplikasi utama dashboard (loader Supabase, RFM, visualisasi, kalkulator harga & WSGI entrypoint)
├── .gitignore          # Daftar file yang diabaikan Git (.env, __pycache__, *.pyc)
├── README.md           # Dokumentasi repositori
├── requirements.txt    # Daftar dependensi Python
└── vercel.json         # Konfigurasi build & routing deployment Vercel
```

## Getting Started (Installation & Running)

<!-- TODO: Isi panduan instalasi dan cara menjalankan di sini -->

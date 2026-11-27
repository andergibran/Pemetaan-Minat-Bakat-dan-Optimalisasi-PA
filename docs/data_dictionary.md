# Data Dictionary — Topik 3: Pemetaan Minat Bakat & Optimalisasi PA

**Kelompok 7 · Penanggung jawab dokumen: Orang 1** · Versi: draf 1 (berdasarkan **data dummy sintetis v2**)

> ⚠️ Semua data di sini **sintetis**. Tidak ada identitas atau nilai pribadi asli. Dummy dibuat tanpa melihat data asli, jadi dokumen ini adalah **kontrak minimum**: kolom apa yang *wajib ada* supaya sistem berjalan. Saat data asli (yang diizinkan) tiba, cek dulu dengan `src/validasi.py`, lalu sesuaikan `config/column_map.yaml`.

---

## 1. Gambaran umum

| Tabel | Isi | Baris (dummy) | Asal file |
|---|---|---|---|
| `peminatan` | Referensi KCV / KBJ / RPL | 3 | (seed di `schema.sql`) |
| `rumpun_kompetensi` | 5 rumpun bahan kajian | 5 | (seed di `schema.sql`) |
| `daerah` | Referensi asal daerah | 15 | `mahasiswa.csv` |
| `dosen` | Dosen + kapasitas PA | 21 | `dosen.csv` |
| `mata_kuliah` | MK semester 1–5 dan 7 | 42 | `mata_kuliah.csv` |
| `mahasiswa` | Data umum semua mahasiswa | 520 | `mahasiswa.csv` |
| `mahasiswa_aktif` | Khusus yang masih kuliah | 200 | `mahasiswa.csv` |
| `alumni` | Khusus yang sudah lulus | 320 | `alumni.csv` |
| `nilai` | Nilai per MK, semester 1–4 | 16.120 | `nilai_mahasiswa.csv` |
| `riwayat_ta` | 1 TA per alumni (gabungan 3 sumber) | 320 | 3 file TA |
| `ta_dosen` | Dosen + perannya di tiap TA | 1.072 | 3 file TA |

**View (tabel turunan, tidak menyimpan data sendiri):** `v_nilai`, `v_alumni_lengkap`, `v_profil_rumpun_sem1_4`, `v_beban_pa`.

### Relasi (ERD ringkas)

```mermaid
erDiagram
    peminatan ||--o{ dosen : "kelompok_keahlian"
    peminatan ||--o{ mahasiswa : "peminatan"
    peminatan ||--o{ mata_kuliah : "peminatan_mk"
    rumpun_kompetensi ||--o{ mata_kuliah : "id_rumpun"
    daerah ||--o{ mahasiswa : "id_daerah"
    mahasiswa ||--o| mahasiswa_aktif : "subtipe"
    mahasiswa ||--o| alumni : "subtipe"
    dosen ||--o{ mahasiswa_aktif : "id_dosen_pa"
    mahasiswa ||--o{ nilai : "id_mahasiswa"
    mata_kuliah ||--o{ nilai : "kode_mk"
    mahasiswa ||--o| riwayat_ta : "id_mahasiswa"
    riwayat_ta ||--o{ ta_dosen : "id_ta"
    dosen ||--o{ ta_dosen : "id_dosen"
```

Cara baca: `||--o{` = satu ke banyak. `||--o|` = satu ke nol-atau-satu.

### Konvensi

- **NULL = tidak tersedia / kosong**, bukan angka 0 atau teks "kosong".
- Tanggal disimpan format ISO: `YYYY-MM-DD` (atau `YYYY-MM-DD HH:MM`).
- Mahasiswa aktif berawalan `M`, alumni berawalan `A` (ID sintetis, bukan NIM asli).
- **Belum Memilih** peminatan disimpan sebagai `NULL` di `mahasiswa.peminatan`.

---

## 2. Kamus per tabel

Kolom **Wajib**: ✔ = tidak boleh kosong · ○ = boleh kosong (NULL).

### 2.1 `peminatan` (referensi)

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `kode_peminatan` | TEXT (PK) | ✔ | `KCV`, `KBJ`, `RPL`. Juga dipakai sebagai kelompok keahlian dosen. |
| `nama_peminatan` | TEXT | ○ | **TODO:** isi nama resmi prodi (belum ada di dummy). |

### 2.2 `rumpun_kompetensi` (referensi)

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_rumpun` | INTEGER (PK) | ✔ | Otomatis. |
| `nama_rumpun` | TEXT | ✔ | Pemrograman · Matematika · Jaringan · Rekayasa Perangkat Lunak · Kecerdasan dan Visualisasi |

### 2.3 `daerah` (referensi)

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_daerah` | INTEGER (PK) | ✔ | Otomatis. |
| `nama_daerah` | TEXT | ✔ | 15 kabupaten/kota di dummy, mis. Kota Kendari, Konawe Selatan, Wakatobi. |

### 2.4 `dosen`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_dosen` | TEXT (PK) | ✔ | `D001`–`D021`. |
| `nama_alias` | TEXT | ✔ | `Dosen 001` dst. (bukan nama asli). Dipakai mencocokkan nama di file TA. |
| `kelompok_keahlian` | TEXT (FK) | ✔ | `KCV` (5 dosen), `KBJ` (6), `RPL` (10). |
| `jabatan_fungsional` | TEXT | ○ | Asisten Ahli / Lektor / Lektor Kepala. |
| `jabatan_struktural` | TEXT | ○ | `Tidak Ada` bila tidak menjabat. |
| `kapasitas_pa` | INTEGER | ✔ | Maks mahasiswa PA, 10–12 (**asumsi**). Total 235 untuk 200 mahasiswa aktif. |
| `sumber_data` | TEXT | ○ | `sintetis`. |

### 2.5 `mata_kuliah`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `kode_mk` | TEXT (PK) | ✔ | Mis. `EEA61001`; kode `SIMxxx` = kode sementara (semester 2 dan 4). |
| `nama_mk` | TEXT | ✔ | |
| `sks` | INTEGER | ✔ | 2–4. |
| `semester_kurikulum` | INTEGER | ✔ | 1–5 dan 7. **Semester 4 sepenuhnya asumsi.** |
| `id_rumpun` | INTEGER (FK) | ○ | NULL = tidak masuk rumpun (**9 dari 42 MK**, mis. Agama, Fisika). |
| `jenis_mk` | TEXT | ✔ | `Wajib` atau `Peminatan`. |
| `peminatan_mk` | TEXT (FK) | ○ | Terisi hanya bila `jenis_mk = Peminatan`. |
| `sumber_referensi` | TEXT | ○ | `jadwal_ganjil`, `KHS_kode_sementara`, `asumsi_semester4`. |

### 2.6 `mahasiswa` (induk: aktif + alumni)

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_mahasiswa` | TEXT (PK) | ✔ | `M0001`… (aktif), `A0001`… (alumni). |
| `angkatan` | INTEGER | ✔ | 2015–2021 (alumni), 2023–2024 (aktif). |
| `jenis_kelamin` | TEXT | ○ | `L` / `P`. |
| `id_daerah` | INTEGER (FK) | ○ | Asal daerah. |
| `jalur_masuk` | TEXT | ○ | `SNBT`, `SNBP`, `Mandiri`. **Kosong untuk semua alumni** (tidak tersedia). |
| `peminatan` | TEXT (FK) | ○ | `KCV`/`KBJ`/`RPL`; **NULL = Belum Memilih** (49 mahasiswa aktif). |
| `status_mahasiswa` | TEXT | ✔ | `Aktif` atau `Lulus`. Menentukan masuk ke `mahasiswa_aktif` atau `alumni`. |
| `jumlah_prestasi_akademik` | INTEGER | ○ | 0–4. |
| `jumlah_prestasi_non_akademik` | INTEGER | ○ | 0–4. |
| `aktif_organisasi` | INTEGER | ○ | 1 = aktif, 0 = tidak. |
| `jumlah_sks_diambil_sem1_4` | INTEGER | ○ | Selalu 86 di dummy. |
| `ip_semester_4` | REAL | ○ | 0–4 (min dummy 0,71). |
| `ip_kumulatif_sem1_4` | REAL | ○ | 0–4. **Bukan** IPK akhir; boleh beda dengan `alumni.ipk_akhir`. |
| `sumber_data` | TEXT | ○ | `sintetis`. |

### 2.7 `mahasiswa_aktif`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_mahasiswa` | TEXT (PK, FK) | ✔ | |
| `semester_aktif` | INTEGER | ✔ | 5 (angkatan 2024) atau 7 (angkatan 2023). |
| `id_dosen_pa` | TEXT (FK) | ✔ | PA saat ini = kondisi **"sebelum"** optimasi. Beban awal sengaja tidak merata dan bisa melebihi kapasitas. |
| `status_risiko` | INTEGER | ○ | 1 = berisiko (30 mahasiswa), 0 = tidak (170). **Simulasi**, bukan hasil prediksi Topik 2. |

### 2.8 `alumni`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_mahasiswa` | TEXT (PK, FK) | ✔ | |
| `tahun_lulus` | INTEGER | ✔ | 2021–2025 (dari tracer). |
| `lama_studi_semester` | INTEGER | ✔ | 7–12 (**simulasi**). ≤ 8 = tepat waktu. |
| `ipk_akhir` | REAL | ○ | 2,60–3,98 (dari tracer). |
| `status_tracer` | TEXT | ○ | Bekerja / Wirausaha / Studi lanjut / Belum bekerja. **92 baris kosong.** |
| `kesesuaian_bidang` | TEXT | ○ | Tinggi / Sedang / Rendah. **156 baris kosong.** |

> Kolom `angkatan`, `peminatan`, `kabupaten_asal` di `alumni.csv` **tidak** dimuat ke tabel ini karena sudah ada di `mahasiswa` (dicek: isinya identik 100%). `lulus_tepat_waktu` juga tidak disimpan, ambil dari `v_alumni_lengkap`.

### 2.9 `nilai`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_nilai` | TEXT (PK) | ✔ | `N000001`. |
| `id_mahasiswa` | TEXT (FK) | ✔ | |
| `kode_mk` | TEXT (FK) | ✔ | |
| `semester` | INTEGER | ✔ | 1–4 di dummy. |
| `periode_akademik` | INTEGER | ○ | `20241` = 2024 ganjil, `20242` = genap. |
| `kelas` | TEXT | ○ | A–D. |
| `nilai_angka` | REAL | ✔ | 0–100 (di dummy 35–99). |

Kombinasi `(id_mahasiswa, kode_mk, periode_akademik)` harus unik. Nilai huruf **tidak disimpan**; pakai `v_nilai` (konversi **asumsi**: A ≥ 80, B ≥ 70, C ≥ 60, D ≥ 50, selain itu E).

### 2.10 `riwayat_ta`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_ta` | INTEGER (PK) | ✔ | Otomatis. |
| `id_mahasiswa` | TEXT (FK, unik) | ✔ | Satu TA per mahasiswa. |
| `judul` | TEXT | ✔ | |
| `kata_kunci` | TEXT | ○ | **Belum tersedia** (semua kosong). |
| `abstrak` | TEXT | ○ | **Belum tersedia**; teks "Abstrak belum tersedia" diubah jadi NULL. |
| `tanggal_input` | TEXT | ○ | Waktu input arsip (simulasi). **Bukan** tanggal lulus atau angkatan. |
| `tanggal_ujian` | TEXT | ○ | Hanya ada untuk **144 dari 320** TA. |
| `status_ta` | TEXT | ○ | Mis. `Wisuda`. |
| `status_aktif_administratif` | TEXT | ○ | Aktif / Tidak Aktif. Status historis (hanya 114 baris), **bukan** status master. |
| `sumber_data` | TEXT | ○ | Sumber file yang membentuk baris ini. |

### 2.11 `ta_dosen`

| Kolom | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `id_ta` | INTEGER (FK) | ✔ | |
| `id_dosen` | TEXT (FK) | ✔ | |
| `peran` | TEXT | ✔ | `Pembimbing 1`, `Pembimbing 2`, `Penguji 1`–`Penguji 3`. |

Kunci `(id_ta, peran)`. Satu dosen tidak boleh merangkap dua peran pada TA yang sama. Pembimbing ada untuk 320 TA, penguji hanya untuk 144 TA.

---

## 3. Catatan integrasi tiga sumber TA

| Sumber | Baris | Isi | Catatan |
|---|---|---|---|
| `arsip_ta_2026.csv` | 320 | Judul, pembimbing 1–2, tanggal input | Mencakup **semua** alumni. Tidak ada tanggal ujian dan penguji. |
| `daftar_ta_2020_2022.xlsx` | 114 | Status aktif, status ujian, tanggal ujian | **Nama sheet = angkatan** (2020, 2021; sheet 2022 kosong). 39 baris tanpa tanggal ujian. |
| `data_ta_2024_2026.xlsx` | 144 | Pembimbing, 3 penguji, status, tanggal ujian | Pembimbing dan penguji digabung dalam satu sel (pisah baris baru). |

Hasil cek pada dummy:

- Ke-114 NIM di `daftar_ta_2020_2022` **semuanya ada** di `data_ta_2024_2026` (jadi gabungan = 144 NIM). Tanggal ujian dan status **sama persis** (0 konflik).
- Judul dan pembimbing di `arsip_ta_2026` dan `data_ta_2024_2026` **identik** untuk NIM yang sama.
- **176 NIM hanya ada di arsip** → tidak punya tanggal ujian dan penguji. Ini wajar, bukan error.
- Kolom nama dan HP (`Penulis`, `NAMA`, `NAMA MAHASISWA`, `NO. HANDPHONE`) **tidak dimuat** ke database (data pribadi, tidak dibutuhkan).

---

## 4. Peran kolom untuk analisis Topik 3

Topik 3 sebagian besar **tanpa label** (unsupervised/optimasi), jadi tidak ada "target" tunggal seperti di Topik 2.

| Modul | Jenis | Fitur / input | Label / pembanding |
|---|---|---|---|
| A. Profil kompetensi | Statistik | Rata-rata `nilai_angka` per rumpun, semester 1–4 (`v_profil_rumpun_sem1_4`), lalu z-score | — |
| B. Pemetaan minat bakat | Clustering | 5 angka profil dari Modul A | Tidak dipakai melatih. `peminatan` dipakai **hanya untuk mencocokkan hasil klaster**. |
| C. Rekomendasi peminatan & MK pilihan | Kedekatan profil | Profil mahasiswa vs profil rata-rata alumni per peminatan | `peminatan` alumni dengan `lulus_tepat_waktu = 1` jadi acuan. Evaluasi pada yang sudah memilih. |
| D. Optimalisasi PA | Optimasi | `kelompok_keahlian`, `kapasitas_pa`, `peminatan`, `status_risiko`, jumlah PA saat ini | Ukuran: selisih beban antardosen, % PA satu kelompok keahlian dengan minat mahasiswa. |

**Kolom yang tidak boleh jadi fitur untuk mahasiswa aktif (kebocoran/tidak tersedia):** `lama_studi_semester`, `tahun_lulus`, `ipk_akhir`, `status_tracer`, `kesesuaian_bidang`, semua kolom `riwayat_ta`.

**Peringatan metodologis:**

- 49 mahasiswa aktif **Belum Memilih** adalah sasaran rekomendasi, **jangan** dipakai untuk mengukur akurasi.
- Nilai hanya menggambarkan prestasi, bukan seluruh minat (catatan di dokumen proyek). Kolom prestasi dan organisasi bisa jadi pelengkap.
- `status_risiko` adalah simulasi, bukan keluaran Topik 2.

---

## 5. Batasan data dummy (tulis juga di paper)

- Semua nilai, lama studi, angkatan alumni, tanggal ujian, dan risiko adalah **simulasi**.
- Nilai semester 1–4 dibangkitkan dengan korelasi lemah–menengah terhadap peminatan, jadi hasil klaster di dummy **bukan bukti** pola di data asli.
- IPK akhir alumni dari tracer; tidak harus sama dengan `ip_kumulatif_sem1_4`.
- Semester 2 memakai kode MK sementara; semester 4 sepenuhnya asumsi; pemetaan rumpun dan jenis MK adalah rancangan.
- Riwayat pengajaran dosen dan survei minat **belum termasuk**. Kata kunci dan abstrak TA belum dibuat.
- Gunakan hanya untuk pengembangan; jangan digabung dengan identitas nyata.

## 6. Yang harus dicek saat data asli tiba

1. Semua kolom `required: true` di `column_map.yaml` ada atau bisa dipetakan.
2. Format tanggal, ID, dan huruf nilai sama (ejaan nama dosen, spasi di NIM, nilai kosong, duplikat).
3. Kode MK baru yang belum punya rumpun.
4. Penyesuaian kapasitas PA dan skala konversi nilai ke aturan resmi.
5. Pastikan data asli **tidak pernah masuk** ke GitHub (`data/raw/` dan `db/*.db` ada di `.gitignore`).
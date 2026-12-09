-- =====================================================================
-- Skema database SQLite - Topik 3: Pemetaan Minat Bakat & Optimalisasi PA
-- Kelompok 7 | versi DATA ASLI (rumpun = peminatan: KCV, KBJ, RPL)
-- Jalankan dengan:  sqlite3 db/akademik.db < db/schema.sql  (atau lewat src/load_db.py)
-- Perubahan dari versi sebelumnya:
--   * rumpun_kompetensi = 3 rumpun yang SAMA dengan peminatan (KCV, KBJ, RPL).
--     MK dimasukkan ke rumpun lewat CPL keterampilan khusus di Kurikulum OBE TI UHO 2023
--     (CPL10 -> KBJ, CPL11 -> KCV, CPL09/13/14 -> RPL). MK fondasi (CPL05-08, CPL12) = tanpa rumpun.
--   * Tabel peminatan = label/target rekomendasi; tabel rumpun_kompetensi = sumbu profil nilai.
--   * dosen.kelompok_keahlian boleh NULL (tidak semua dosen punya MK peminatan)
--   * alumni.tahun_lulus / lama_studi_semester boleh NULL (tanggal ujian bisa tidak tercatat)
--   * v_alumni_lengkap.lulus_tepat_waktu = NULL bila lama studi tidak diketahui (bukan 0)
-- =====================================================================
PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS v_beban_pa;
DROP VIEW  IF EXISTS v_profil_rumpun_sem1_4;
DROP VIEW  IF EXISTS v_alumni_lengkap;
DROP VIEW  IF EXISTS v_nilai;
DROP TABLE IF EXISTS ta_dosen;
DROP TABLE IF EXISTS riwayat_ta;
DROP TABLE IF EXISTS nilai;
DROP TABLE IF EXISTS alumni;
DROP TABLE IF EXISTS mahasiswa_aktif;
DROP TABLE IF EXISTS mahasiswa;
DROP TABLE IF EXISTS mata_kuliah;
DROP TABLE IF EXISTS dosen;
DROP TABLE IF EXISTS daerah;
DROP TABLE IF EXISTS rumpun_kompetensi;
DROP TABLE IF EXISTS peminatan;

CREATE TABLE peminatan (
    kode_peminatan  TEXT PRIMARY KEY CHECK (kode_peminatan IN ('KCV','KBJ','RPL')),
    nama_peminatan  TEXT
);

CREATE TABLE rumpun_kompetensi (
    id_rumpun    INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_rumpun  TEXT NOT NULL UNIQUE
);

CREATE TABLE daerah (
    id_daerah    INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_daerah  TEXT NOT NULL UNIQUE
);

-- Nama peminatan mengikuti Kurikulum OBE TI UHO 2023 (Bab I, daftar singkatan).
INSERT INTO peminatan (kode_peminatan, nama_peminatan) VALUES
    ('KCV', 'Komputer Cerdas dan Visualisasi'),
    ('KBJ', 'Komputasi Berbasis Jaringan'),
    ('RPL', 'Rekayasa Perangkat Lunak');

-- Rumpun kompetensi = peminatan. Urutan di sini = urutan kolom profil nilai.
INSERT INTO rumpun_kompetensi (nama_rumpun) VALUES ('KCV'), ('KBJ'), ('RPL');

CREATE TABLE dosen (
    id_dosen            TEXT PRIMARY KEY,
    nama_alias          TEXT NOT NULL UNIQUE,
    kelompok_keahlian   TEXT REFERENCES peminatan(kode_peminatan),     -- boleh NULL
    jabatan_fungsional  TEXT,
    jabatan_struktural  TEXT,
    kapasitas_pa        INTEGER NOT NULL CHECK (kapasitas_pa > 0),
    sumber_data         TEXT
);

CREATE TABLE mata_kuliah (
    kode_mk             TEXT PRIMARY KEY,
    nama_mk             TEXT NOT NULL,
    sks                 INTEGER NOT NULL CHECK (sks BETWEEN 1 AND 6),
    semester_kurikulum  INTEGER NOT NULL CHECK (semester_kurikulum BETWEEN 1 AND 8),
    id_rumpun           INTEGER REFERENCES rumpun_kompetensi(id_rumpun),   -- NULL = fondasi, tidak ikut profil
    jenis_mk            TEXT NOT NULL CHECK (jenis_mk IN ('Wajib','Peminatan')),
    peminatan_mk        TEXT REFERENCES peminatan(kode_peminatan),
    sumber_referensi    TEXT,                                              -- termasuk catatan status verifikasi nilai
    CHECK ( (jenis_mk = 'Peminatan' AND peminatan_mk IS NOT NULL)
         OR (jenis_mk = 'Wajib'     AND peminatan_mk IS NULL) )
);

CREATE TABLE mahasiswa (
    id_mahasiswa                  TEXT PRIMARY KEY,
    angkatan                      INTEGER NOT NULL CHECK (angkatan BETWEEN 2000 AND 2100),
    jenis_kelamin                 TEXT CHECK (jenis_kelamin IN ('L','P')),
    id_daerah                     INTEGER REFERENCES daerah(id_daerah),
    jalur_masuk                   TEXT CHECK (jalur_masuk IN ('SNBT','SNBP','Mandiri')),
    peminatan                     TEXT REFERENCES peminatan(kode_peminatan),
    status_mahasiswa              TEXT NOT NULL CHECK (status_mahasiswa IN ('Aktif','Lulus')),
    jumlah_prestasi_akademik      INTEGER CHECK (jumlah_prestasi_akademik >= 0),
    jumlah_prestasi_non_akademik  INTEGER CHECK (jumlah_prestasi_non_akademik >= 0),
    aktif_organisasi              INTEGER CHECK (aktif_organisasi IN (0,1)),
    jumlah_sks_diambil_sem1_4     INTEGER CHECK (jumlah_sks_diambil_sem1_4 >= 0),
    ip_semester_4                 REAL CHECK (ip_semester_4 BETWEEN 0 AND 4),
    ip_kumulatif_sem1_4           REAL CHECK (ip_kumulatif_sem1_4 BETWEEN 0 AND 4),
    sumber_data                   TEXT
);

CREATE TABLE mahasiswa_aktif (
    id_mahasiswa    TEXT PRIMARY KEY REFERENCES mahasiswa(id_mahasiswa) ON DELETE CASCADE,
    semester_aktif  INTEGER NOT NULL CHECK (semester_aktif BETWEEN 1 AND 14),
    id_dosen_pa     TEXT NOT NULL REFERENCES dosen(id_dosen),
    status_risiko   INTEGER CHECK (status_risiko IN (0,1))
);

CREATE TABLE alumni (
    id_mahasiswa         TEXT PRIMARY KEY REFERENCES mahasiswa(id_mahasiswa) ON DELETE CASCADE,
    tahun_lulus          INTEGER CHECK (tahun_lulus BETWEEN 2000 AND 2100),          -- boleh NULL
    lama_studi_semester  INTEGER CHECK (lama_studi_semester BETWEEN 1 AND 20),       -- boleh NULL
    ipk_akhir            REAL CHECK (ipk_akhir BETWEEN 0 AND 4),
    status_tracer        TEXT,
    kesesuaian_bidang    TEXT CHECK (kesesuaian_bidang IN ('Tinggi','Sedang','Rendah'))
);

CREATE TABLE nilai (
    id_nilai          TEXT PRIMARY KEY,
    id_mahasiswa      TEXT NOT NULL REFERENCES mahasiswa(id_mahasiswa),
    kode_mk           TEXT NOT NULL REFERENCES mata_kuliah(kode_mk),
    semester          INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 14),
    periode_akademik  INTEGER,
    kelas             TEXT,
    nilai_angka       REAL NOT NULL CHECK (nilai_angka BETWEEN 0 AND 100),
    UNIQUE (id_mahasiswa, kode_mk, periode_akademik)
);

CREATE TABLE riwayat_ta (
    id_ta                       INTEGER PRIMARY KEY AUTOINCREMENT,
    id_mahasiswa                TEXT NOT NULL UNIQUE REFERENCES mahasiswa(id_mahasiswa),
    judul                       TEXT NOT NULL,
    kata_kunci                  TEXT,
    abstrak                     TEXT,
    tanggal_input               TEXT,
    tanggal_ujian               TEXT,
    status_ta                   TEXT,
    status_aktif_administratif  TEXT CHECK (status_aktif_administratif IN ('Aktif','Tidak Aktif')),
    sumber_data                 TEXT
);

CREATE TABLE ta_dosen (
    id_ta     INTEGER NOT NULL REFERENCES riwayat_ta(id_ta) ON DELETE CASCADE,
    id_dosen  TEXT    NOT NULL REFERENCES dosen(id_dosen),
    peran     TEXT    NOT NULL CHECK (peran IN ('Pembimbing 1','Pembimbing 2','Penguji 1','Penguji 2','Penguji 3')),
    PRIMARY KEY (id_ta, peran),
    UNIQUE (id_ta, id_dosen)
);

CREATE INDEX idx_nilai_mhs         ON nilai(id_mahasiswa);
CREATE INDEX idx_nilai_mk          ON nilai(kode_mk);
CREATE INDEX idx_mhs_peminatan     ON mahasiswa(peminatan);
CREATE INDEX idx_mhs_status        ON mahasiswa(status_mahasiswa);
CREATE INDEX idx_aktif_pa          ON mahasiswa_aktif(id_dosen_pa);
CREATE INDEX idx_ta_dosen_dosen    ON ta_dosen(id_dosen);

CREATE VIEW v_nilai AS
SELECT n.*,
       CASE WHEN n.nilai_angka >= 80 THEN 'A'
            WHEN n.nilai_angka >= 70 THEN 'B'
            WHEN n.nilai_angka >= 60 THEN 'C'
            WHEN n.nilai_angka >= 50 THEN 'D'
            ELSE 'E' END AS nilai_huruf
FROM nilai n;

CREATE VIEW v_alumni_lengkap AS
SELECT m.id_mahasiswa, m.angkatan, m.jenis_kelamin, d.nama_daerah AS asal_daerah,
       m.jalur_masuk, m.peminatan,
       a.tahun_lulus, a.lama_studi_semester, a.ipk_akhir,
       CASE WHEN a.lama_studi_semester IS NULL THEN NULL
            WHEN a.lama_studi_semester <= 8 THEN 1 ELSE 0 END AS lulus_tepat_waktu,
       a.status_tracer, a.kesesuaian_bidang
FROM alumni a
JOIN mahasiswa m ON m.id_mahasiswa = a.id_mahasiswa
LEFT JOIN daerah d ON d.id_daerah = m.id_daerah;

-- Modul A: rata-rata nilai per mahasiswa per rumpun (KCV, KBJ, RPL), semester 1-4.
-- MK fondasi (id_rumpun NULL) tidak ikut.
CREATE VIEW v_profil_rumpun_sem1_4 AS
SELECT n.id_mahasiswa, r.nama_rumpun,
       ROUND(AVG(n.nilai_angka), 2) AS rata_nilai,
       COUNT(*)                      AS jumlah_mk
FROM nilai n
JOIN mata_kuliah mk       ON mk.kode_mk = n.kode_mk
JOIN rumpun_kompetensi r  ON r.id_rumpun = mk.id_rumpun
WHERE n.semester BETWEEN 1 AND 4
GROUP BY n.id_mahasiswa, r.nama_rumpun;

CREATE VIEW v_beban_pa AS
SELECT d.id_dosen, d.nama_alias, d.kelompok_keahlian, d.kapasitas_pa,
       COUNT(ma.id_mahasiswa)                  AS jumlah_pa,
       COUNT(ma.id_mahasiswa) - d.kapasitas_pa AS selisih_dari_kapasitas
FROM dosen d
LEFT JOIN mahasiswa_aktif ma ON ma.id_dosen_pa = d.id_dosen
GROUP BY d.id_dosen;
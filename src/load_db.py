"""
load_db.py - Membangun database SQLite (db/akademik.db) dari data mentah.

Alur (semuanya otomatis, bisa diulang kapan saja):
  1. Cleaning     : data mentah -> data bersih (di memori)
  2. Validasi     : bila ada ERROR, proses BERHENTI dan database lama tidak disentuh
  3. Integrasi TA : gabung 3 sumber TA -> riwayat_ta + ta_dosen
  4. Buat DB      : jalankan db/schema.sql pada file sementara
  5. Isi tabel    : urut sesuai relasi (referensi -> dosen -> mahasiswa -> nilai -> TA)
  6. Verifikasi   : cek relasi, jumlah baris, dan view
  7. Ganti        : file sementara menggantikan db/akademik.db (hanya bila semuanya berhasil)

Cara pakai:
    python src/load_db.py
    python src/load_db.py --db db/uji.db      # tulis ke file lain
Catatan: jika db/akademik.db sedang dibuka di aplikasi lain (mis. SQLite Viewer di VS Code),
tutup dulu supaya file bisa diganti.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import datetime

import numpy as np
import pandas as pd

try:                                    # python -m src.load_db
    from . import cleaning as C
    from . import validasi as V
    from . import integrasi_ta as T
except ImportError:                     # python src/load_db.py
    import cleaning as C
    import validasi as V
    import integrasi_ta as T


def _rows(df, cols):
    """DataFrame -> list tuple berisi tipe Python biasa (NaN/NA -> None) agar diterima sqlite3."""
    sub = df[cols].astype(object)
    sub = sub.where(sub.notna(), None)
    out = []
    for r in sub.itertuples(index=False, name=None):
        out.append(tuple(v.item() if isinstance(v, np.generic) else v for v in r))
    return out


def _insert(con, tabel, df, cols):
    sql = f"INSERT INTO {tabel} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    con.executemany(sql, _rows(df, cols))


def bangun(cfg, data, riwayat, ta_dosen, tmp_path):
    """Buat DB sementara dan isi. Return dict jumlah baris yang dimuat."""
    schema = C.resolve(cfg, "schema_path").read_text(encoding="utf-8")
    if tmp_path.exists():
        tmp_path.unlink()
    con = sqlite3.connect(tmp_path)
    try:
        con.executescript(schema)
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("BEGIN")
        jumlah = {}

        # --- referensi (peminatan & rumpun sudah di-seed oleh schema.sql) ---
        m, mk = data["mahasiswa"], data["mata_kuliah"]
        daerah = sorted(m["asal_daerah"].dropna().unique())
        con.executemany("INSERT INTO daerah (nama_daerah) VALUES (?)", [(x,) for x in daerah])
        id_daerah = {n: i for i, n in con.execute("SELECT id_daerah, nama_daerah FROM daerah")}
        id_rumpun = {n: i for i, n in con.execute("SELECT id_rumpun, nama_rumpun FROM rumpun_kompetensi")}
        jumlah["daerah"] = len(daerah)

        # --- dosen ---
        cols = ["id_dosen", "nama_alias", "kelompok_keahlian", "jabatan_fungsional", "jabatan_struktural",
                "kapasitas_pa", "sumber_data"]
        _insert(con, "dosen", data["dosen"], cols)
        jumlah["dosen"] = len(data["dosen"])

        # --- mata kuliah ---
        mk2 = mk.assign(id_rumpun=mk["rumpun_kompetensi"].map(id_rumpun))
        tak_cocok = mk2[mk2["rumpun_kompetensi"].notna() & mk2["id_rumpun"].isna()]
        if len(tak_cocok):
            raise RuntimeError("nama rumpun di mata_kuliah tidak ada di tabel rumpun_kompetensi (schema.sql): "
                               f"{sorted(tak_cocok['rumpun_kompetensi'].unique())}; yang ada: {sorted(id_rumpun)}")
        _insert(con, "mata_kuliah", mk2, ["kode_mk", "nama_mk", "sks", "semester_kurikulum", "id_rumpun",
                                          "jenis_mk", "peminatan_mk", "sumber_referensi"])
        jumlah["mata_kuliah"] = len(mk2)

        # --- mahasiswa (induk) lalu subtipe ---
        m2 = m.assign(id_daerah=m["asal_daerah"].map(id_daerah))
        _insert(con, "mahasiswa", m2, ["id_mahasiswa", "angkatan", "jenis_kelamin", "id_daerah", "jalur_masuk",
                                       "peminatan", "status_mahasiswa", "jumlah_prestasi_akademik",
                                       "jumlah_prestasi_non_akademik", "aktif_organisasi",
                                       "jumlah_sks_diambil_sem1_4", "ip_semester_4", "ip_kumulatif_sem1_4",
                                       "sumber_data"])
        jumlah["mahasiswa"] = len(m2)
        aktif = m2[m2["status_mahasiswa"] == "Aktif"]
        _insert(con, "mahasiswa_aktif", aktif, ["id_mahasiswa", "semester_aktif", "id_dosen_pa", "status_risiko"])
        jumlah["mahasiswa_aktif"] = len(aktif)
        _insert(con, "alumni", data["alumni"], ["id_mahasiswa", "tahun_lulus", "lama_studi_semester", "ipk_akhir",
                                                "status_tracer", "kesesuaian_bidang"])
        jumlah["alumni"] = len(data["alumni"])

        # --- nilai ---
        _insert(con, "nilai", data["nilai"], ["id_nilai", "id_mahasiswa", "kode_mk", "semester",
                                              "periode_akademik", "kelas", "nilai_angka"])
        jumlah["nilai"] = len(data["nilai"])

        # --- TA ---
        _insert(con, "riwayat_ta", riwayat, ["id_mahasiswa", "judul", "kata_kunci", "abstrak", "tanggal_input",
                                             "tanggal_ujian", "status_ta", "status_aktif_administratif", "sumber_data"])
        jumlah["riwayat_ta"] = len(riwayat)
        id_ta = dict(con.execute("SELECT id_mahasiswa, id_ta FROM riwayat_ta").fetchall())
        td = ta_dosen.assign(id_ta=ta_dosen["id_mahasiswa"].map(id_ta))
        _insert(con, "ta_dosen", td, ["id_ta", "id_dosen", "peran"])
        jumlah["ta_dosen"] = len(td)

        # --- verifikasi sebelum COMMIT ---
        rusak = con.execute("PRAGMA foreign_key_check").fetchall()
        if rusak:
            raise RuntimeError(f"{len(rusak)} pelanggaran relasi (foreign key), contoh: {rusak[:3]}")
        con.commit()
        hasil = con.execute("PRAGMA integrity_check").fetchone()[0]
        if hasil != "ok":
            raise RuntimeError(f"integrity_check gagal: {hasil}")
        for tabel, n in jumlah.items():
            n_db = con.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
            if n_db != n:
                raise RuntimeError(f"jumlah baris {tabel} tidak cocok: dimuat {n}, di database {n_db}")
        return jumlah, con
    except Exception:
        con.close()
        raise


def cek_view(con):
    """Pastikan semua view bisa dijalankan dan kembalikan ringkasannya."""
    q = {
        "v_nilai": "SELECT COUNT(*) FROM v_nilai",
        "v_alumni_lengkap": "SELECT COUNT(*) FROM v_alumni_lengkap",
        "v_profil_rumpun_sem1_4": "SELECT COUNT(*) FROM v_profil_rumpun_sem1_4",
        "v_beban_pa": "SELECT COUNT(*) FROM v_beban_pa",
    }
    return {k: con.execute(s).fetchone()[0] for k, s in q.items()}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Bangun database SQLite dari data mentah")
    ap.add_argument("--config", default=None)
    ap.add_argument("--db", default=None, help="path database tujuan (default: dari config)")
    args = ap.parse_args()
    cfg = C.load_config(args.config)
    db_path = C.ROOT / args.db if args.db and not os.path.isabs(args.db) else (
        __import__("pathlib").Path(args.db) if args.db else C.resolve(cfg, "db_path"))
    tmp_path = db_path.with_suffix(db_path.suffix + ".tmp")

    print("== LOAD DB ==")
    print("[1/4] Cleaning dan validasi ...")
    data, log = V.jalankan(cfg)
    if log.count("ERROR"):
        print(f"\nDIBATALKAN: ada {log.count('ERROR')} ERROR. Database lama TIDAK diubah.\n")
        C.print_log(log, only=("ERROR",))
        print("\nJalankan  python src/validasi.py  untuk laporan lengkap, perbaiki, lalu ulangi.")
        sys.exit(1)
    print(f"      lulus ({log.count('WARNING')} WARNING, lihat validasi.py untuk detail)")

    print("[2/4] Integrasi 3 sumber TA ...")
    hasil = T.build_ta_tables(data, cfg, log)
    if hasil is None:
        C.print_log(log, only=("ERROR",))
        sys.exit(1)
    riwayat, ta_dosen, konflik, tdk = hasil
    T.simpan(cfg, riwayat, ta_dosen, konflik, tdk)
    print(f"      riwayat_ta {len(riwayat)} baris, ta_dosen {len(ta_dosen)} baris, "
          f"konflik {len(konflik)}, dosen tak dikenal {len(tdk)}")

    print("[3/4] Membangun database sementara ...")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        jumlah, con = bangun(cfg, data, riwayat, ta_dosen, tmp_path)
    except Exception as ex:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        print(f"\nGAGAL membangun database: {ex}\nDatabase lama TIDAK diubah.")
        sys.exit(1)
    views = cek_view(con)
    con.close()

    print("[4/4] Mengganti database ...")
    try:
        os.replace(tmp_path, db_path)
    except PermissionError:
        print(f"\nGAGAL: {db_path} sedang dibuka aplikasi lain. Tutup (mis. SQLite Viewer) lalu ulangi.\n"
              f"Database baru yang sudah jadi ada di: {tmp_path}")
        sys.exit(1)

    print(f"\nSELESAI {datetime.now():%Y-%m-%d %H:%M} -> {db_path}")
    print("Jumlah baris per tabel:")
    for t, n in jumlah.items():
        print(f"  {t:18} {n:>7}")
    print("Cek view (jumlah baris): " + ", ".join(f"{k}={v}" for k, v in views.items()))
    print(f"Ukuran file: {db_path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
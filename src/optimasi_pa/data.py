"""Pengambilan data Modul D (optimasi dosen PA) dari database SQLite bersama.

Semua fungsi hanya MEMBACA database. Tidak ada yang mengubah data.
"""
import sqlite3
from pathlib import Path

import pandas as pd

# Root proyek = dua tingkat di atas file ini (src/optimasi_pa/data.py).
# Dengan cara ini path tetap benar di laptop mana pun, dari folder mana pun.
ROOT = Path(__file__).resolve().parents[2]
DB_DEFAULT = ROOT / "db" / "akademik_dummy.db"


def buka_koneksi(db_path=None):
    """Membuka koneksi ke database. Jika db_path kosong, pakai DB_DEFAULT."""
    path = Path(db_path) if db_path else DB_DEFAULT
    if not path.exists():
        raise FileNotFoundError(f"Database tidak ditemukan: {path}")
    return sqlite3.connect(path)


def ambil_mahasiswa_aktif(conn):
    """Satu baris per mahasiswa aktif, lengkap dengan PA saat ini,
    peminatan (bisa kosong/NULL), angkatan, dan status risiko."""
    sql = """
        SELECT a.id_mahasiswa,
               m.angkatan,
               m.peminatan,
               a.semester_aktif,
               a.id_dosen_pa,
               a.status_risiko
        FROM mahasiswa_aktif a
        LEFT JOIN mahasiswa m ON m.id_mahasiswa = a.id_mahasiswa
        ORDER BY a.id_mahasiswa
    """
    return pd.read_sql_query(sql, conn)


def ambil_dosen(conn):
    """Satu baris per dosen: kelompok keahlian dan kapasitas PA."""
    sql = """
        SELECT id_dosen, nama_alias, kelompok_keahlian, kapasitas_pa
        FROM dosen
        ORDER BY id_dosen
    """
    return pd.read_sql_query(sql, conn)
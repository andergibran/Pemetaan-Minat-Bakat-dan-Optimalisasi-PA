
import sqlite3
from pathlib import Path

# Lokasi database sintetis
ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "akademik_dummy.db"

# Pastikan database tersedia
print("Database ditemukan:", DB_PATH.exists())
print("Ukuran database:", DB_PATH.stat().st_size, "bytes")

# Buka database dalam mode baca saja
conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

# Periksa tabel dan view
query = """
SELECT type, name
FROM sqlite_master
WHERE type IN ('table', 'view')
ORDER BY type, name;
"""

print("\nDAFTAR TABEL DAN VIEW:")

for jenis, nama in conn.execute(query):
    print(f"{jenis}: {nama}")



import sqlite3
from pathlib import Path

# Lokasi database
ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "akademik_dummy.db"

# Membuka database dalam mode read-only
conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

cursor = conn.cursor()

# Mengambil seluruh tabel
cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = cursor.fetchall()

print("=" * 60)
print("PEMERIKSAAN TABEL DAN KOLOM DATABASE")
print("=" * 60)

kata_kunci = ["minat", "peminatan", "konsentrasi", "spesialisasi"]

for (table_name,) in tables:
    print(f"\nTABEL: {table_name}")

    cursor.execute(f'PRAGMA table_info("{table_name}")')
    columns = cursor.fetchall()

    for column in columns:
        column_name = column[1]
        print(f"- {column_name}")

        if any(k in column_name.lower() for k in kata_kunci):
            print("  >>> KEMUNGKINAN KOLOM PEMINATAN")

conn.close()

print("\nPemeriksaan selesai.")


conn.close()


import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "akademik_dummy.db"

conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

print("=" * 60)
print("1. DAFTAR KODE DAN NAMA PEMINATAN")
print("=" * 60)

query_peminatan = """
SELECT kode_peminatan, nama_peminatan
FROM peminatan
"""

hasil_peminatan = conn.execute(query_peminatan).fetchall()

for row in hasil_peminatan:
    print(row)

print("\n" + "=" * 60)
print("2. DISTRIBUSI PEMINATAN MAHASISWA")
print("=" * 60)

query_distribusi = """
SELECT peminatan, COUNT(*) AS jumlah
FROM mahasiswa
GROUP BY peminatan
ORDER BY peminatan
"""

hasil_distribusi = conn.execute(query_distribusi).fetchall()

for row in hasil_distribusi:
    print(row)

print("\n" + "=" * 60)
print("3. JUMLAH DATA PEMINATAN KOSONG")
print("=" * 60)

query_kosong = """
SELECT COUNT(*)
FROM mahasiswa
WHERE peminatan IS NULL
   OR TRIM(peminatan) = ''
"""

jumlah_kosong = conn.execute(query_kosong).fetchone()[0]
print("Jumlah mahasiswa tanpa peminatan:", jumlah_kosong)

print("\n" + "=" * 60)
print("4. CONTOH DATA MAHASISWA DAN PEMINATAN")
print("=" * 60)

query_contoh = """
SELECT id_mahasiswa, peminatan
FROM mahasiswa
LIMIT 10
"""

hasil_contoh = conn.execute(query_contoh).fetchall()

for row in hasil_contoh:
    print(row)

print("\n" + "=" * 60)
print("5. JUMLAH MAHASISWA AKTIF YANG MEMILIKI PEMINATAN")
print("=" * 60)

query_aktif = """
SELECT
    COUNT(*) AS total_aktif,
    SUM(
        CASE
            WHEN m.peminatan IS NOT NULL
                 AND TRIM(m.peminatan) != ''
            THEN 1 ELSE 0
        END
    ) AS memiliki_peminatan
FROM mahasiswa_aktif a
JOIN mahasiswa m
    ON a.id_mahasiswa = m.id_mahasiswa
"""

hasil_aktif = conn.execute(query_aktif).fetchone()

print("Total mahasiswa aktif:", hasil_aktif[0])
print("Memiliki data peminatan:", hasil_aktif[1])

conn.close()

print("\nPemeriksaan selesai.")

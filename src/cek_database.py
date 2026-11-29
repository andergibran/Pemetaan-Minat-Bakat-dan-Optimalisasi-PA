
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

conn.close()

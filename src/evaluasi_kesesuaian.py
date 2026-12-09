
import sqlite3
import pandas as pd
from pathlib import Path
from sklearn.metrics import (
    adjusted_rand_score,
    normalized_mutual_info_score
)

# ==========================================
# LOKASI FILE
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "db" / "akademik_dummy.db"
CSV_PATH = ROOT / "data" / "hasil_clustering_mahasiswa_aktif.csv"

# ==========================================
# MEMBACA HASIL CLUSTERING
# ==========================================

df_cluster = pd.read_csv(CSV_PATH)

print("=" * 60)
print("DATA HASIL CLUSTERING")
print("=" * 60)

print("Kolom CSV:", df_cluster.columns.tolist())

if "id_mahasiswa" not in df_cluster.columns:
    raise ValueError(
        "Kolom id_mahasiswa tidak ditemukan pada CSV."
    )

if "cluster" not in df_cluster.columns:
    raise ValueError(
        "Kolom cluster tidak ditemukan pada CSV."
    )

# ==========================================
# MEMBACA PEMINATAN AKTUAL
# ==========================================

conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

query = """
SELECT
    m.id_mahasiswa,
    m.peminatan
FROM mahasiswa m
JOIN mahasiswa_aktif a
    ON m.id_mahasiswa = a.id_mahasiswa
"""

df_peminatan = pd.read_sql_query(query, conn)

conn.close()

# ==========================================
# MENGGABUNGKAN DATA
# ==========================================

df_gabungan = pd.merge(
    df_cluster[["id_mahasiswa", "cluster"]],
    df_peminatan,
    on="id_mahasiswa",
    how="inner"
)

print("\n" + "=" * 60)
print("PEMERIKSAAN DATA")
print("=" * 60)

print("Jumlah hasil clustering:", len(df_cluster))
print("Jumlah mahasiswa aktif:", len(df_peminatan))
print("Jumlah data yang berhasil digabung:", len(df_gabungan))

# Mengambil mahasiswa yang memiliki peminatan aktual
df_evaluasi = df_gabungan.dropna(
    subset=["peminatan"]
).copy()

df_evaluasi["peminatan"] = (
    df_evaluasi["peminatan"].astype(str).str.strip()
)

df_evaluasi = df_evaluasi[
    df_evaluasi["peminatan"].isin(["KCV", "KBJ", "RPL"])
]

if len(df_evaluasi) == 0:
    raise ValueError(
        "Tidak ditemukan data peminatan yang valid."
    )

print("Jumlah data untuk evaluasi:", len(df_evaluasi))

# ==========================================
# DISTRIBUSI PEMINATAN AKTUAL
# ==========================================

print("\n" + "=" * 60)
print("DISTRIBUSI PEMINATAN AKTUAL")
print("=" * 60)

print(
    df_evaluasi["peminatan"].value_counts().sort_index()
)

# ==========================================
# TABEL SILANG CLUSTER DAN PEMINATAN
# ==========================================

print("\n" + "=" * 60)
print("TABEL KESESUAIAN CLUSTER DAN PEMINATAN")
print("=" * 60)

tabel_silang = pd.crosstab(
    df_evaluasi["cluster"],
    df_evaluasi["peminatan"]
)

print(tabel_silang)

# ==========================================
# EVALUASI ARI DAN NMI
# ==========================================

ari = adjusted_rand_score(
    df_evaluasi["peminatan"],
    df_evaluasi["cluster"]
)

nmi = normalized_mutual_info_score(
    df_evaluasi["peminatan"],
    df_evaluasi["cluster"]
)

print("\n" + "=" * 60)
print("HASIL EVALUASI KESESUAIAN PEMINATAN")
print("=" * 60)

print(f"Adjusted Rand Index (ARI): {ari:.4f}")
print(f"Normalized Mutual Information (NMI): {nmi:.4f}")

# ==========================================
# MENYIMPAN HASIL EVALUASI
# ==========================================

OUTPUT_PATH = ROOT / "data" / "evaluasi_kesesuaian_peminatan.csv"

df_evaluasi.to_csv(
    OUTPUT_PATH,
    index=False
)

print("\nFile evaluasi disimpan di:")
print(OUTPUT_PATH)

print("\nEvaluasi selesai.")

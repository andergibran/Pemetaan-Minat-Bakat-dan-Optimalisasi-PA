
import sqlite3
import pandas as pd
from pathlib import Path

# Lokasi database
ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "akademik_dummy.db"

# Membaca database (read-only)
conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

# Mengambil data profil kompetensi
query = """
SELECT
    id_mahasiswa,
    nama_rumpun,
    rata_nilai,
    jumlah_mk
FROM v_profil_rumpun_sem1_4
ORDER BY id_mahasiswa, nama_rumpun;
"""

df = pd.read_sql_query(query, conn)

conn.close()

# Menampilkan hasil
print("UKURAN DATA:", df.shape)

print("\n5 DATA PERTAMA:")
print(df.head())

print("\nJUMLAH MAHASISWA:")
print(df["id_mahasiswa"].nunique())

print("\nDAFTAR RUMPUN KOMPETENSI:")
print(df["nama_rumpun"].unique())

print("\nJUMLAH DATA KOSONG:")
print(df.isnull().sum())

# Mengubah data menjadi satu baris per mahasiswa
df_profil = df.pivot(
    index="id_mahasiswa",
    columns="nama_rumpun",
    values="rata_nilai"
).reset_index()

print("\nBENTUK PROFIL MAHASISWA:")
print("Ukuran data:", df_profil.shape)

print("\n5 PROFIL MAHASISWA PERTAMA:")
print(df_profil.head())

print("\nJUMLAH DATA KOSONG:")
print(df_profil.isnull().sum())

from sklearn.preprocessing import StandardScaler

# Memisahkan ID mahasiswa dan nilai kompetensi
X = df_profil.drop(columns=["id_mahasiswa"])

# Standardisasi data
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

print("\nUKURAN DATA SETELAH STANDARDISASI:")
print(X_scaled.shape)

print("\n5 DATA HASIL STANDARDISASI:")
print(pd.DataFrame(
    X_scaled,
    columns=X.columns
).head())

from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
import matplotlib.pyplot as plt

# Menguji jumlah cluster dari 2 sampai 10
inertia_values = []
silhouette_values = []
k_values = range(2, 11)

for k in k_values:
    kmeans = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=10
    )

    labels = kmeans.fit_predict(X_scaled)

    inertia_values.append(kmeans.inertia_)
    silhouette_values.append(
        silhouette_score(X_scaled, labels)
    )

# Menampilkan hasil evaluasi
print("\nHASIL PENENTUAN JUMLAH CLUSTER")

for k, inertia, silhouette in zip(
    k_values, inertia_values, silhouette_values
):
    print(
        f"K={k} | "
        f"Inertia={inertia:.2f} | "
        f"Silhouette Score={silhouette:.4f}"
    )

# Grafik Elbow
plt.figure(figsize=(8, 5))
plt.plot(k_values, inertia_values, marker="o")
plt.title("Elbow Method")
plt.xlabel("Jumlah Cluster (K)")
plt.ylabel("Inertia")
plt.xticks(list(k_values))
plt.grid()
plt.show()

# Grafik Silhouette
plt.figure(figsize=(8, 5))
plt.plot(k_values, silhouette_values, marker="o")
plt.title("Silhouette Score")
plt.xlabel("Jumlah Cluster (K)")
plt.ylabel("Silhouette Score")
plt.xticks(list(k_values))
plt.grid()
plt.show()

# Memeriksa struktur tabel mahasiswa_aktif
conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

print("\nSTRUKTUR TABEL MAHASISWA AKTIF:")
print(pd.read_sql_query(
    "PRAGMA table_info(mahasiswa_aktif)",
    conn
))

print("\n5 DATA MAHASISWA AKTIF:")
print(pd.read_sql_query(
    "SELECT * FROM mahasiswa_aktif LIMIT 5",
    conn
))

print("\nJUMLAH DATA MAHASISWA AKTIF:")
print(pd.read_sql_query(
    "SELECT COUNT(*) AS jumlah FROM mahasiswa_aktif",
    conn
))

conn.close()

conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

query_cek = """
SELECT
    (SELECT COUNT(*) FROM mahasiswa) AS total_mahasiswa,
    (SELECT COUNT(*) FROM mahasiswa_aktif) AS total_aktif,
    (
        SELECT COUNT(*)
        FROM mahasiswa m
        JOIN mahasiswa_aktif ma
        ON m.id_mahasiswa = ma.id_mahasiswa
    ) AS id_cocok
"""

print("\nPEMERIKSAAN KECOCOKAN ID:")
print(pd.read_sql_query(query_cek, conn))

print("\nCONTOH ID PADA TABEL MAHASISWA:")
print(pd.read_sql_query(
    "SELECT id_mahasiswa FROM mahasiswa LIMIT 5",
    conn
))

conn.close()
# Mengambil profil kompetensi mahasiswa aktif
conn = sqlite3.connect(
    f"file:{DB_PATH.as_posix()}?mode=ro",
    uri=True
)

query_aktif = """
SELECT
    p.id_mahasiswa,
    p.nama_rumpun,
    p.rata_nilai
FROM v_profil_rumpun_sem1_4 p
INNER JOIN mahasiswa_aktif ma
    ON p.id_mahasiswa = ma.id_mahasiswa
ORDER BY p.id_mahasiswa, p.nama_rumpun
"""

df_aktif = pd.read_sql_query(query_aktif, conn)
conn.close()

# Mengubah data menjadi satu baris per mahasiswa
df_profil_aktif = df_aktif.pivot(
    index="id_mahasiswa",
    columns="nama_rumpun",
    values="rata_nilai"
).reset_index()

print("\nPROFIL MAHASISWA AKTIF:")
print("Ukuran data:", df_profil_aktif.shape)
print(df_profil_aktif.head())

print("\nDATA KOSONG:")
print(df_profil_aktif.isnull().sum())

# Standardisasi data mahasiswa aktif
X_aktif = df_profil_aktif.drop(columns=["id_mahasiswa"])

scaler_aktif = StandardScaler()
X_aktif_scaled = scaler_aktif.fit_transform(X_aktif)

print("\nUKURAN DATA SETELAH STANDARDISASI:")
print(X_aktif_scaled.shape)

# Evaluasi jumlah cluster
print("\nEVALUASI JUMLAH CLUSTER MAHASISWA AKTIF")

for k in range(2, 11):
    model = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=10
    )

    labels = model.fit_predict(X_aktif_scaled)

    score = silhouette_score(X_aktif_scaled, labels)

    print(
        f"K={k} | "
        f"Inertia={model.inertia_:.2f} | "
        f"Silhouette Score={score:.4f}"
    )

    # K-Means final dengan 2 cluster
kmeans_final = KMeans(
    n_clusters=2,
    random_state=42,
    n_init=10
)

df_profil_aktif["cluster"] = kmeans_final.fit_predict(
    X_aktif_scaled
)

# Menghitung jumlah mahasiswa setiap cluster
print("\nJUMLAH MAHASISWA SETIAP CLUSTER:")
print(df_profil_aktif["cluster"].value_counts().sort_index())

# Menghitung rata-rata nilai setiap cluster
print("\nKARAKTERISTIK SETIAP CLUSTER:")
print(
    df_profil_aktif.groupby("cluster")[X_aktif.columns]
    .mean()
    .round(2)
)

# Menampilkan 10 hasil clustering pertama
print("\nHASIL CLUSTERING MAHASISWA:")
print(df_profil_aktif.head(10))


import matplotlib.pyplot as plt

# Menghitung rata-rata nilai setiap rumpun berdasarkan cluster
rata_cluster = (
    df_profil_aktif.groupby("cluster")[X_aktif.columns]
    .mean()
    .round(2)
)

# Membuat visualisasi
rata_cluster.T.plot(
    kind="bar",
    figsize=(12, 6),
    width=0.8
)

plt.title("Perbandingan Rata-rata Nilai Kompetensi Berdasarkan Cluster")
plt.xlabel("Rumpun Kompetensi")
plt.ylabel("Rata-rata Nilai")
plt.xticks(rotation=20, ha="right")
plt.legend(title="Cluster")
plt.ylim(0, 100)
plt.grid(axis="y", linestyle="--", alpha=0.4)
plt.tight_layout()

plt.show()


from pathlib import Path

# Membuat folder data jika belum tersedia
folder_data = Path("data")
folder_data.mkdir(exist_ok=True)

# Menyimpan hasil clustering mahasiswa
file_output = folder_data / "hasil_clustering_mahasiswa_aktif.csv"

df_profil_aktif.to_csv(file_output, index=False)

print("\nHASIL CLUSTERING BERHASIL DISIMPAN")
print(f"Lokasi file: {file_output.resolve()}")


# ================================================================
# PEMETAAN PROFIL KOMPETENSI DAN MINAT BAKAT MAHASISWA
# MODUL A: PROFIL KOMPETENSI
# MODUL B: PEMETAAN MINAT DAN BAKAT
# ================================================================

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    adjusted_rand_score,
    normalized_mutual_info_score,
)

# ================================================================
# 1. PENGATURAN
# ================================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "db" / "akademik_dummy.db"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

RUMPUN = [
    "Pemrograman",
    "Matematika",
    "Jaringan",
    "Rekayasa Perangkat Lunak",
    "Kecerdasan dan Visualisasi",
]

K_FINAL = 3
K_DIBANDINGKAN = [3, 5, 8]
RANDOM_STATE = 42
N_INIT = 20
JUMLAH_UJI_STABILITAS = 30


# ================================================================
# 2. MEMBACA DATABASE
# ================================================================

def baca_database():

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database tidak ditemukan: {DB_PATH}\n"
            "Periksa nama dan lokasi database."
        )

    uri_db = f"file:{DB_PATH.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri_db, uri=True)

    try:

        df_profil = pd.read_sql_query(
            """
            SELECT
                id_mahasiswa,
                nama_rumpun,
                rata_nilai,
                jumlah_mk
            FROM v_profil_rumpun_sem1_4
            """,
            conn
        )

        df_aktif = pd.read_sql_query(
            """
            SELECT DISTINCT id_mahasiswa
            FROM mahasiswa_aktif
            """,
            conn
        )

        df_peminatan = pd.read_sql_query(
            """
            SELECT id_mahasiswa, peminatan
            FROM mahasiswa
            WHERE peminatan IS NOT NULL
            """,
            conn
        )

    finally:
        conn.close()

    return df_profil, df_aktif, df_peminatan


# ================================================================
# 3. PERSIAPAN DATA PROFIL KOMPETENSI
# ================================================================

def persiapan_data(df_profil, df_aktif):

    print("\n" + "=" * 70)
    print("PERSIAPAN DATA PROFIL KOMPETENSI")
    print("=" * 70)

    if df_profil.empty:
        raise ValueError("View profil kompetensi tidak memiliki data.")

    df_pivot = df_profil.pivot_table(
        index="id_mahasiswa",
        columns="nama_rumpun",
        values="rata_nilai",
        aggfunc="mean"
    ).reindex(columns=RUMPUN)

    daftar_aktif = df_aktif["id_mahasiswa"].dropna().unique()

    df_aktif_profil = df_pivot.loc[
        df_pivot.index.isin(daftar_aktif)
    ].copy()

    jumlah_sebelum = len(df_aktif_profil)

    df_aktif_profil = df_aktif_profil.dropna(
        subset=RUMPUN
    )

    jumlah_dihapus = jumlah_sebelum - len(df_aktif_profil)

    if jumlah_dihapus > 0:
        print(
            f"{jumlah_dihapus} mahasiswa dikeluarkan "
            "karena data rumpunnya tidak lengkap."
        )

    if df_aktif_profil.empty:
        raise ValueError(
            "Tidak ada mahasiswa aktif dengan lima rumpun lengkap."
        )

    print("Ukuran data profil:", df_profil.shape)
    print("Ukuran profil mahasiswa aktif:", df_aktif_profil.shape)

    print("\nContoh profil kompetensi:")
    print(df_aktif_profil.head().round(2))

    df_aktif_profil.to_csv(
        DATA_DIR / "profil_nilai_asli_mahasiswa_aktif.csv",
        index_label="id_mahasiswa"
    )

    return df_aktif_profil


# ================================================================
# 4. MODUL A - NORMALISASI Z-SCORE
# ================================================================

def modul_a(df_aktif_profil):

    print("\n" + "=" * 70)
    print("MODUL A - PROFIL KOMPETENSI MAHASISWA")
    print("=" * 70)

    scaler = StandardScaler()

    nilai_z = scaler.fit_transform(
        df_aktif_profil[RUMPUN]
    )

    df_zscore = pd.DataFrame(
        nilai_z,
        index=df_aktif_profil.index,
        columns=RUMPUN
    )

    print("\nHASIL NORMALISASI Z-SCORE:")
    print(df_zscore.head().round(3))

    df_zscore.to_csv(
        DATA_DIR / "hasil_zscore_profil_kompetensi.csv",
        index_label="id_mahasiswa"
    )

    return df_zscore


# ================================================================
# 5. GRAFIK RADAR PROFIL MAHASISWA
# ================================================================

def tampilkan_radar(df_aktif_profil):

    print("\n" + "=" * 70)
    print("RADAR CHART PROFIL KOMPETENSI MAHASISWA")
    print("=" * 70)

    id_mahasiswa = input(
        "Masukkan ID mahasiswa untuk radar chart "
        "(Enter untuk melewati): "
    ).strip()

    if not id_mahasiswa:
        print("Radar chart dilewati.")
        return

    if id_mahasiswa not in df_aktif_profil.index:
        print("ID mahasiswa tidak ditemukan.")
        return

    nilai = df_aktif_profil.loc[
        id_mahasiswa, RUMPUN
    ].to_numpy(dtype=float)

    sudut = np.linspace(
        0, 2 * np.pi, len(RUMPUN), endpoint=False
    )

    sudut_plot = np.concatenate([sudut, sudut[:1]])
    nilai_plot = np.concatenate([nilai, nilai[:1]])

    fig, ax = plt.subplots(
        figsize=(8, 7),
        subplot_kw={"polar": True}
    )

    ax.plot(
        sudut_plot,
        nilai_plot,
        marker="o",
        linewidth=2
    )

    ax.fill(
        sudut_plot,
        nilai_plot,
        alpha=0.20
    )

    ax.set_xticks(sudut)
    ax.set_xticklabels(RUMPUN)
    ax.set_ylim(0, 100)

    ax.set_title(
        f"Profil Kompetensi Mahasiswa {id_mahasiswa}",
        pad=25
    )

    ax.grid(True)

    plt.tight_layout()

    plt.savefig(
        DATA_DIR / f"radar_{id_mahasiswa}.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)


# ================================================================
# 6. MODUL B - PROFIL KOMPETENSI RELATIF
# ================================================================

def bentuk_profil_relatif(df_zscore):

    print("\n" + "=" * 70)
    print("MODUL B - PEMETAAN MINAT DAN BAKAT")
    print("=" * 70)

    df_rel = df_zscore.sub(
        df_zscore.mean(axis=1),
        axis=0
    )

    print("\nCONTOH PROFIL KOMPETENSI RELATIF:")
    print(df_rel.head().round(3))

    df_rel.to_csv(
        DATA_DIR / "hasil_profil_relatif.csv",
        index_label="id_mahasiswa"
    )

    return df_rel


# ================================================================
# 7. EVALUASI JUMLAH CLUSTER - ELBOW DAN SILHOUETTE
# ================================================================

def evaluasi_jumlah_cluster(df_rel):

    print("\n" + "=" * 70)
    print("EVALUASI JUMLAH CLUSTER")
    print("=" * 70)

    hasil = []

    for k in range(2, 11):

        model = KMeans(
            n_clusters=k,
            random_state=RANDOM_STATE,
            n_init=N_INIT
        )

        labels = model.fit_predict(df_rel)

        inertia = model.inertia_

        silhouette = silhouette_score(
            df_rel,
            labels
        )

        hasil.append({
            "K": k,
            "Inertia": inertia,
            "Silhouette": silhouette
        })

        print(
            f"K={k} | "
            f"Inertia={inertia:.4f} | "
            f"Silhouette={silhouette:.4f}"
        )

    df_eval = pd.DataFrame(hasil)

    df_eval.to_csv(
        DATA_DIR / "evaluasi_semua_cluster.csv",
        index=False
    )

    fig, axes = plt.subplots(
        1, 2, figsize=(13, 5)
    )

    axes[0].plot(
        df_eval["K"],
        df_eval["Inertia"],
        marker="o"
    )

    axes[0].set_title("Metode Elbow")
    axes[0].set_xlabel("Jumlah Cluster (K)")
    axes[0].set_ylabel("Inertia")
    axes[0].set_xticks(range(2, 11))
    axes[0].grid(True)

    axes[1].plot(
        df_eval["K"],
        df_eval["Silhouette"],
        marker="o"
    )

    axes[1].set_title("Silhouette Score")
    axes[1].set_xlabel("Jumlah Cluster (K)")
    axes[1].set_ylabel("Silhouette")
    axes[1].set_xticks(range(2, 11))
    axes[1].grid(True)

    plt.tight_layout()

    plt.savefig(
        DATA_DIR / "grafik_elbow_silhouette.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)

    return df_eval


# ================================================================
# 8. PENGUJIAN KESTABILAN CLUSTER
# ================================================================

def uji_stabilitas(
    df_rel,
    k,
    jumlah_uji=JUMLAH_UJI_STABILITAS
):

    model_referensi = KMeans(
        n_clusters=k,
        random_state=RANDOM_STATE,
        n_init=N_INIT
    )

    label_referensi = model_referensi.fit_predict(df_rel)

    nilai_ari = []

    ukuran_sampel = max(
        k + 1,
        int(np.ceil(0.8 * len(df_rel)))
    )

    for seed in range(jumlah_uji):

        sampel = df_rel.sample(
            n=ukuran_sampel,
            replace=False,
            random_state=seed
        )

        model_uji = KMeans(
            n_clusters=k,
            random_state=RANDOM_STATE,
            n_init=N_INIT
        )

        model_uji.fit(sampel)

        label_ref_sampel = pd.Series(
            label_referensi,
            index=df_rel.index
        ).loc[sampel.index]

        label_uji_sampel = model_uji.predict(sampel)

        ari = adjusted_rand_score(
            label_ref_sampel,
            label_uji_sampel
        )

        nilai_ari.append(ari)

    return (
        float(np.mean(nilai_ari)),
        float(np.min(nilai_ari)),
        float(np.max(nilai_ari))
    )


# ================================================================
# 9. PERBANDINGAN K=3, K=5, DAN K=8
# ================================================================

def perbandingan_k(
    df_rel,
    df_peminatan,
    daftar_k=K_DIBANDINGKAN
):

    print("\n" + "=" * 70)
    print("PERBANDINGAN K=3, K=5, DAN K=8")
    print("=" * 70)

    label_aktual = (
        df_peminatan
        .dropna(subset=["peminatan"])
        .drop_duplicates(subset=["id_mahasiswa"])
        .set_index("id_mahasiswa")["peminatan"]
        .reindex(df_rel.index)
    )

    hasil = []

    for k in daftar_k:

        model = KMeans(
            n_clusters=k,
            random_state=RANDOM_STATE,
            n_init=N_INIT
        )

        labels = model.fit_predict(df_rel)

        silhouette = silhouette_score(
            df_rel,
            labels
        )

        ari_stabil, ari_min, ari_max = uji_stabilitas(
            df_rel,
            k
        )

        valid = label_aktual.notna()

        if valid.sum() > 0:

            ari_peminatan = adjusted_rand_score(
                labels[valid.to_numpy()],
                label_aktual.loc[valid].astype(str)
            )

            nmi_peminatan = normalized_mutual_info_score(
                labels[valid.to_numpy()],
                label_aktual.loc[valid].astype(str)
            )

        else:
            ari_peminatan = np.nan
            nmi_peminatan = np.nan

        ukuran = (
            pd.Series(labels)
            .value_counts()
            .sort_index()
            .to_dict()
        )

        hasil.append({
            "K": k,
            "Silhouette": silhouette,
            "Stabilitas_ARI_Rata_rata": ari_stabil,
            "Stabilitas_ARI_Min": ari_min,
            "Stabilitas_ARI_Max": ari_max,
            "ARI_Peminatan": ari_peminatan,
            "NMI_Peminatan": nmi_peminatan,
            "Ukuran_cluster": str(ukuran)
        })

        print(f"\nHASIL CLUSTERING K={k}")

        print("\nJumlah mahasiswa:")
        print(pd.Series(labels).value_counts().sort_index())

        print("\nSilhouette:", round(silhouette, 4))
        print("Stabilitas ARI:", round(ari_stabil, 4))

        print(
            "ARI peminatan:",
            round(ari_peminatan, 4)
            if pd.notna(ari_peminatan)
            else "Tidak tersedia"
        )

        print(
            "NMI peminatan:",
            round(nmi_peminatan, 4)
            if pd.notna(nmi_peminatan)
            else "Tidak tersedia"
        )

    df_perbandingan = pd.DataFrame(hasil)

    df_perbandingan.to_csv(
        DATA_DIR / "perbandingan_k3_k5_k8.csv",
        index=False
    )

    print("\nRINGKASAN PERBANDINGAN:")
    print(df_perbandingan.to_string(index=False))

    return df_perbandingan


# ================================================================
# 10. CLUSTERING FINAL
# ================================================================

def clustering_final(
    df_rel,
    df_aktif_profil,
    df_peminatan
):

    print("\n" + "=" * 70)
    print(f"CLUSTERING FINAL - K={K_FINAL}")
    print("=" * 70)

    model = KMeans(
        n_clusters=K_FINAL,
        random_state=RANDOM_STATE,
        n_init=N_INIT
    )

    labels = model.fit_predict(df_rel)

    df_hasil = df_aktif_profil[RUMPUN].copy()
    df_hasil = df_hasil.add_prefix("nilai_")

    df_hasil = df_hasil.join(
        df_rel.add_prefix("relatif_")
    )

    df_hasil["cluster"] = labels

    profil_rel = df_rel.copy()
    profil_rel["cluster"] = labels

    profil_rel = profil_rel.groupby("cluster")[RUMPUN].mean()

    profil_asli = df_aktif_profil.copy()
    profil_asli["cluster"] = labels

    profil_asli = profil_asli.groupby("cluster")[RUMPUN].mean()

    print("\nJUMLAH MAHASISWA SETIAP CLUSTER:")
    print(pd.Series(labels).value_counts().sort_index())

    print("\nRATA-RATA PROFIL RELATIF:")
    print(profil_rel.round(3))

    print("\nRATA-RATA NILAI ASLI:")
    print(profil_asli.round(2))

    # ------------------------------------------------------------
    # INTERPRETASI CLUSTER
    # ------------------------------------------------------------

    interpretasi = []

    for cluster in profil_rel.index:

        dominan = profil_rel.loc[cluster].idxmax()
        terendah = profil_rel.loc[cluster].idxmin()

        if dominan == "Kecerdasan dan Visualisasi":
            indikasi = "KCV (indikasi kompetensi)"

        elif dominan == "Jaringan":
            indikasi = "KBJ (indikasi kompetensi)"

        elif dominan == "Rekayasa Perangkat Lunak":
            indikasi = "RPL (indikasi kompetensi)"

        else:
            indikasi = "Belum ada pemetaan langsung"

        interpretasi.append({
            "cluster": cluster,
            "nama_cluster": f"Kecenderungan {dominan}",
            "rumpun_dominan": dominan,
            "rumpun_terendah": terendah,
            "indikasi_peminatan": indikasi
        })

    df_interpretasi = pd.DataFrame(interpretasi)

    df_hasil = df_hasil.join(
        df_interpretasi.set_index("cluster"),
        on="cluster"
    )

    print("\nINTERPRETASI KARAKTERISTIK CLUSTER:")

    for _, row in df_interpretasi.iterrows():

        print(
            f"Cluster {row['cluster']}: "
            f"{row['nama_cluster']} | "
            f"Indikasi: {row['indikasi_peminatan']}"
        )

    # ------------------------------------------------------------
    # EVALUASI PEMINATAN AKTUAL
    # ------------------------------------------------------------

    print("\n" + "=" * 70)
    print("EVALUASI KESESUAIAN DENGAN PEMINATAN AKTUAL")
    print("=" * 70)

    label_aktual = (
        df_peminatan
        .dropna(subset=["peminatan"])
        .drop_duplicates(subset=["id_mahasiswa"])
        .set_index("id_mahasiswa")["peminatan"]
        .reindex(df_rel.index)
    )

    df_eval = pd.DataFrame({
        "cluster": labels,
        "peminatan_aktual": label_aktual
    }, index=df_rel.index)

    df_eval = df_eval.dropna(
        subset=["peminatan_aktual"]
    )

    if df_eval.empty:

        print("Tidak ada peminatan aktual untuk dievaluasi.")

        tabel_silang = pd.DataFrame()
        ari = np.nan
        nmi = np.nan

    else:

        df_eval["peminatan_aktual"] = (
            df_eval["peminatan_aktual"].astype(str)
        )

        tabel_silang = pd.crosstab(
            df_eval["cluster"],
            df_eval["peminatan_aktual"]
        ).reindex(
            columns=["KCV", "KBJ", "RPL"],
            fill_value=0
        )

        ari = adjusted_rand_score(
            df_eval["cluster"],
            df_eval["peminatan_aktual"]
        )

        nmi = normalized_mutual_info_score(
            df_eval["cluster"],
            df_eval["peminatan_aktual"]
        )

        print(
            "Jumlah mahasiswa yang dievaluasi:",
            len(df_eval)
        )

        print("\nTABEL SILANG CLUSTER DAN PEMINATAN:")
        print(tabel_silang)

        print("\nAdjusted Rand Index:", round(ari, 4))
        print(
            "Normalized Mutual Information:",
            round(nmi, 4)
        )

        dominan_peminatan = tabel_silang.idxmax(axis=1)
        jumlah_dominan = tabel_silang.max(axis=1)

        ringkasan_silang = pd.DataFrame({
            "peminatan_aktual_terbanyak": dominan_peminatan,
            "jumlah": jumlah_dominan
        })

        print("\nPEMINATAN TERBANYAK SETIAP CLUSTER:")
        print(ringkasan_silang)

        ringkasan_silang.to_csv(
            DATA_DIR / "peminatan_terbanyak_per_cluster.csv",
            index_label="cluster"
        )

    # ------------------------------------------------------------
    # MENYIMPAN HASIL
    # ------------------------------------------------------------

    df_hasil.to_csv(
        DATA_DIR / "hasil_clustering_mahasiswa_aktif.csv",
        index_label="id_mahasiswa"
    )

    profil_rel.to_csv(
        DATA_DIR / "profil_rata_rata_cluster.csv"
    )

    profil_asli.to_csv(
        DATA_DIR / "profil_nilai_asli_cluster.csv"
    )

    df_interpretasi.to_csv(
        DATA_DIR / "interpretasi_cluster.csv",
        index=False
    )

    tabel_silang.to_csv(
        DATA_DIR / "tabel_cluster_dan_peminatan.csv"
    )

    pd.DataFrame([{
        "K": K_FINAL,
        "jumlah_mahasiswa_dengan_peminatan": len(df_eval),
        "ARI": ari,
        "NMI": nmi
    }]).to_csv(
        DATA_DIR / "evaluasi_kesesuaian_peminatan.csv",
        index=False
    )

    # ------------------------------------------------------------
    # GRAFIK PROFIL RATA-RATA CLUSTER
    # ------------------------------------------------------------

    ax = profil_rel.T.plot(
        kind="bar",
        figsize=(13, 6)
    )

    ax.set_title(
        f"Profil Kompetensi Relatif per Cluster (K={K_FINAL})"
    )

    ax.set_xlabel("Rumpun Kompetensi")
    ax.set_ylabel("Rata-rata Skor Relatif")

    ax.tick_params(axis="x", rotation=25)
    ax.legend(title="Cluster")
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()

    plt.savefig(
        DATA_DIR / "grafik_profil_cluster.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.show()
    plt.close()

    return df_hasil


# ================================================================
# 11. PROGRAM UTAMA
# ================================================================

def main():

    print("=" * 70)
    print("PEMETAAN PROFIL KOMPETENSI DAN MINAT BAKAT MAHASISWA")
    print("=" * 70)

    # Membaca database
    df_profil, df_aktif, df_peminatan = baca_database()

    # Persiapan data
    df_aktif_profil = persiapan_data(
        df_profil,
        df_aktif
    )

    # Modul A
    df_zscore = modul_a(df_aktif_profil)

    tampilkan_radar(df_aktif_profil)

    # Modul B
    df_rel = bentuk_profil_relatif(df_zscore)

    evaluasi_jumlah_cluster(df_rel)

    perbandingan_k(
        df_rel,
        df_peminatan
    )

    df_hasil = clustering_final(
        df_rel,
        df_aktif_profil,
        df_peminatan
    )

    # Ringkasan hasil
    print("\n" + "=" * 70)
    print("LIMA DATA HASIL CLUSTERING")
    print("=" * 70)

    kolom_tampil = [
        "cluster",
        "nama_cluster",
        "rumpun_dominan",
        "indikasi_peminatan"
    ]

    print(
        df_hasil[kolom_tampil]
        .head()
        .to_string()
    )

    print("\n" + "=" * 70)
    print("SELURUH PROSES SELESAI")
    print("=" * 70)

    print("Folder hasil:", DATA_DIR)

    print(
        "\nCATATAN: Hasil ini masih berdasarkan database dummy. "
        "Validasi kembali menggunakan database asli."
    )

    print(
        f"\nJumlah cluster final yang digunakan: {K_FINAL}"
    )

    print(
        "Cluster merupakan kelompok berdasarkan kemiripan "
        "kompetensi, bukan label peminatan resmi."
    )


# ================================================================
# 12. EKSEKUSI PROGRAM
# ================================================================

if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print("\nTERJADI KESALAHAN:")
        print(error)

        raise

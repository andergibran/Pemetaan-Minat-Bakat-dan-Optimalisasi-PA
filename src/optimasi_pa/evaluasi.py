"""Metrik evaluasi dan validasi constraints Modul D.

Fungsi yang sama dipakai untuk penugasan SEBELUM dan SESUDAH optimasi,
dengan populasi mahasiswa dan dosen yang sama.
"""
import numpy as np
import pandas as pd


def penugasan_awal(C):
    """Indeks dosen PA saat ini per mahasiswa (dari matriks C)."""
    if not (C.sum(axis=1) == 1).all():
        raise ValueError("Ada mahasiswa tanpa PA yang valid pada data awal.")
    return C.argmax(axis=1)


def validasi_constraints(penugasan, kapasitas, n_mahasiswa):
    """Memeriksa hard constraints. Mengembalikan dict nama -> True/False."""
    p = np.asarray(penugasan)
    n_d = len(kapasitas)
    rentang_ok = len(p) == n_mahasiswa and bool(((p >= 0) & (p < n_d)).all())
    if not rentang_ok:
        return {"setiap_mahasiswa_tepat_satu_dosen": False,
                "tidak_ada_dosen_melebihi_kapasitas": False}
    beban = np.bincount(p, minlength=n_d)
    return {"setiap_mahasiswa_tepat_satu_dosen": True,
            "tidak_ada_dosen_melebihi_kapasitas": not bool((beban > kapasitas).any())}


def hitung_metrik(penugasan, mhs, M, C, kapasitas):
    """Menghitung semua metrik untuk satu penugasan (array indeks dosen)."""
    p = np.asarray(penugasan)
    n_s, n_d = M.shape
    baris = np.arange(n_s)
    beban = np.bincount(p, minlength=n_d)
    risiko = mhs["status_risiko"].to_numpy().astype(int)
    terisi = int(mhs["peminatan"].notna().sum())
    cocok = int((M[baris, p] > 0).sum())

    # Beban rata-rata dosen yang membimbing mahasiswa berisiko,
    # dibobot jumlah mahasiswa berisiko yang dibimbingnya.
    risk_load = np.bincount(p, weights=risiko, minlength=n_d)
    beban_risiko = (float((risk_load * beban).sum() / risk_load.sum())
                    if risk_load.sum() > 0 else None)

    return {
        "mahasiswa_memperoleh_pa": int(len(p)),
        "mahasiswa_cocok": cocok,
        "persen_kecocokan_dari_berpeminatan": round(100 * cocok / terisi, 2),
        "beban_maksimum": int(beban.max()),
        "beban_minimum": int(beban.min()),
        "selisih_beban": int(beban.max() - beban.min()),
        "rata_rata_beban": round(float(beban.mean()), 2),
        "std_beban": round(float(beban.std()), 2),  # std populasi (ddof=0)
        "dosen_melebihi_kapasitas": int((beban > kapasitas).sum()),
        "penggunaan_kapasitas_maks_persen": round(100 * (beban / kapasitas).max(), 2),
        "penggunaan_kapasitas_min_persen": round(100 * (beban / kapasitas).min(), 2),
        "penggunaan_kapasitas_rata2_persen": round(100 * (beban / kapasitas).mean(), 2),
        "beban_rata2_dosen_pembimbing_berisiko": (
            round(beban_risiko, 2) if beban_risiko is not None else None),
        "mahasiswa_berganti_pa": int((C[baris, p] == 0).sum()),
    }


def tabel_perbandingan(sebelum, sesudah):
    """DataFrame metrik: satu baris per metrik, kolom sebelum dan sesudah."""
    return pd.DataFrame({"sebelum": pd.Series(sebelum),
                         "sesudah": pd.Series(sesudah)})

def tabel_rekomendasi(mhs, dsn, penugasan_awal, penugasan_opt, M, info=None):
    """Satu baris per mahasiswa: PA awal, PA rekomendasi, dan kecocokannya.
    `info` = dict kolom konstan (mis. bobot, status solver, sumber data)."""
    p0 = np.asarray(penugasan_awal)
    p1 = np.asarray(penugasan_opt)
    baris = np.arange(len(mhs))
    punya = mhs["peminatan"].notna().to_numpy()
    id_d = dsn["id_dosen"].to_numpy()
    kel_d = dsn["kelompok_keahlian"].to_numpy()

    def cocok(p):
        # 1/0 jika punya peminatan; kosong jika belum memilih
        return pd.Series((M[baris, p] > 0).astype(int), dtype="Int64").where(punya)

    df = pd.DataFrame({
        "id_mahasiswa": mhs["id_mahasiswa"].to_numpy(),
        "angkatan": mhs["angkatan"].to_numpy(),
        "peminatan": mhs["peminatan"].to_numpy(),
        "status_risiko": mhs["status_risiko"].to_numpy(),
        "id_dosen_pa_awal": id_d[p0],
        "kelompok_dosen_awal": kel_d[p0],
        "id_dosen_pa_rekomendasi": id_d[p1],
        "kelompok_dosen_rekomendasi": kel_d[p1],
        "cocok_awal": cocok(p0),
        "cocok_rekomendasi": cocok(p1),
        "berganti_pa": (p0 != p1).astype(int),
    })
    for k, v in (info or {}).items():
        df[k] = v
    return df

"""
validasi.py - Mengecek kualitas data (struktur, isi, relasi, aturan bisnis).

Alurnya:
  1. Memanggil cleaning.run_cleaning() di memori (tidak perlu menjalankan cleaning dulu).
  2. Menjalankan pengecekan di bawah.
  3. Mencetak ringkasan dan menyimpan laporan ke data/processed/laporan_validasi.txt

Tingkat temuan:
  ERROR   = data pasti salah / akan ditolak database -> HARUS diperbaiki sebelum load_db.py
  WARNING = janggal, perlu dilihat manusia (belum tentu salah)
  INFO    = informasi (mis. jumlah, catatan dummy)

Cara pakai:
    python src/validasi.py             # laporan ringkas
    python src/validasi.py -v          # + semua catatan INFO dari cleaning
Kode keluar 1 bila ada ERROR (berguna untuk otomatisasi).

Saat data asli tiba: jalankan ini PERTAMA KALI, lalu perbaiki column_map.yaml / data
berdasarkan laporannya.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime

import numpy as np
import pandas as pd

try:                                    # python -m src.validasi
    from . import cleaning as C
except ImportError:                     # python src/validasi.py
    import cleaning as C

# --- Domain nilai yang diizinkan. HARUS sama dengan CHECK di db/schema.sql ---
DOMAIN = {
    ("mahasiswa", "jenis_kelamin"): {"L", "P"},
    ("mahasiswa", "jalur_masuk"): {"SNBT", "SNBP", "Mandiri"},
    ("mahasiswa", "peminatan"): {"KCV", "KBJ", "RPL"},
    ("mahasiswa", "status_mahasiswa"): {"Aktif", "Lulus"},
    ("mahasiswa", "aktif_organisasi"): {0, 1},
    ("mahasiswa", "status_risiko"): {0, 1},
    ("dosen", "kelompok_keahlian"): {"KCV", "KBJ", "RPL"},
    ("mata_kuliah", "jenis_mk"): {"Wajib", "Peminatan"},
    ("mata_kuliah", "peminatan_mk"): {"KCV", "KBJ", "RPL"},
    ("alumni", "kesesuaian_bidang"): {"Tinggi", "Sedang", "Rendah"},
    ("daftar_ta_2020_2022", "status_aktif_administratif"): {"Aktif", "Tidak Aktif"},
}

# --- Kolom yang tidak boleh kosong (NOT NULL di schema.sql) ---
NOT_NULL = {
    "mahasiswa": ["id_mahasiswa", "angkatan", "status_mahasiswa"],
    "alumni": ["id_mahasiswa", "tahun_lulus", "lama_studi_semester"],
    "dosen": ["id_dosen", "nama_alias", "kelompok_keahlian", "kapasitas_pa"],
    "mata_kuliah": ["kode_mk", "nama_mk", "sks", "semester_kurikulum", "jenis_mk"],
    "nilai": ["id_nilai", "id_mahasiswa", "kode_mk", "semester", "nilai_angka"],
    "arsip_ta_2026": ["id_mahasiswa", "judul"],
}

# --- Rentang nilai: (tabel, kolom) -> (min, max). Sebagian dari config, sebagian tetap ---
RANGES_TETAP = {
    ("mahasiswa", "angkatan"): (2000, 2100), ("alumni", "tahun_lulus"): (2000, 2100),
    ("nilai", "semester"): (1, 14), ("mata_kuliah", "sks"): (1, 6),
    ("mata_kuliah", "semester_kurikulum"): (1, 8), ("dosen", "kapasitas_pa"): (1, 1000),
    ("mahasiswa", "semester_aktif"): (1, 14),
    ("mahasiswa", "jumlah_prestasi_akademik"): (0, 1000),
    ("mahasiswa", "jumlah_prestasi_non_akademik"): (0, 1000),
}


def _ranges(cfg):
    r = cfg["cleaning"].get("ranges", {})
    out = dict(RANGES_TETAP)
    if "nilai_angka" in r:
        out[("nilai", "nilai_angka")] = tuple(r["nilai_angka"])
    if "ip" in r:
        out[("mahasiswa", "ip_semester_4")] = tuple(r["ip"])
        out[("mahasiswa", "ip_kumulatif_sem1_4")] = tuple(r["ip"])
    if "ipk" in r:
        out[("alumni", "ipk_akhir")] = tuple(r["ipk"])
    if "lama_studi_semester" in r:
        out[("alumni", "lama_studi_semester")] = tuple(r["lama_studi_semester"])
    return out


def _has(d, *names):
    return all(n in d for n in names)


def _norm_name(x):
    return re.sub(r"\s+", " ", str(x)).strip().lower()


def _huruf(x, th):
    if pd.isna(x):
        return np.nan
    for g in ("A", "B", "C", "D"):
        if x >= th[g]:
            return g
    return "E"


# ===========================================================================
# KELOMPOK PENGECEKAN
# ===========================================================================
def cek_kolom_kosong(d, log):
    """Kolom NOT NULL yang ternyata kosong."""
    for tabel, cols in NOT_NULL.items():
        if tabel not in d:
            continue
        for c in cols:
            n = int(d[tabel][c].isna().sum())
            if n:
                log.add("ERROR", "Kolom wajib", "kolom wajib berisi kosong", f"{tabel}.{c}", n,
                        d[tabel].loc[d[tabel][c].isna(), d[tabel].columns[0]].tolist())


def cek_keunikan(d, log):
    aturan = [("mahasiswa", ["id_mahasiswa"]), ("alumni", ["id_mahasiswa"]), ("dosen", ["id_dosen"]),
              ("dosen", ["nama_alias"]), ("mata_kuliah", ["kode_mk"]), ("nilai", ["id_nilai"]),
              ("nilai", ["id_mahasiswa", "kode_mk", "periode_akademik"]),
              ("arsip_ta_2026", ["id_mahasiswa"]), ("daftar_ta_2020_2022", ["id_mahasiswa"]),
              ("data_ta_2024_2026", ["id_mahasiswa"])]
    for tabel, cols in aturan:
        if tabel not in d:
            continue
        dup = d[tabel].duplicated(cols, keep=False)
        if dup.any():
            log.add("ERROR", "Keunikan", "nilai kunci ganda", f"{tabel}.({','.join(cols)})",
                    int(dup.sum()), d[tabel].loc[dup, cols[0]].unique().tolist())


def cek_domain_dan_rentang(d, cfg, log):
    for (tabel, col), allowed in DOMAIN.items():
        if tabel not in d or col not in d[tabel].columns:
            continue
        vals = d[tabel][col].dropna()
        bad = vals[~vals.isin(allowed)]
        if len(bad):
            log.add("ERROR", "Domain nilai", f"nilai di luar yang diizinkan {sorted(allowed, key=str)}",
                    f"{tabel}.{col}", len(bad), bad.astype(str).unique().tolist())
    for (tabel, col), (lo, hi) in _ranges(cfg).items():
        if tabel not in d or col not in d[tabel].columns:
            continue
        s = pd.to_numeric(d[tabel][col], errors="coerce").dropna()
        bad = s[(s < lo) | (s > hi)]
        if len(bad):
            log.add("ERROR", "Rentang nilai", f"di luar rentang [{lo}, {hi}]", f"{tabel}.{col}", len(bad),
                    bad.unique().tolist())


def cek_relasi(d, log):
    """Foreign key antar tabel."""
    def fk(anak, kol_anak, induk, kol_induk, pesan, df_anak=None):
        if anak not in d or induk not in d:
            return
        df = d[anak] if df_anak is None else df_anak
        vals = df[kol_anak].dropna()
        hilang = vals[~vals.isin(d[induk][kol_induk])]
        if len(hilang):
            log.add("ERROR", "Relasi", pesan, f"{anak}.{kol_anak} -> {induk}.{kol_induk}", len(hilang),
                    hilang.unique().tolist())

    fk("nilai", "id_mahasiswa", "mahasiswa", "id_mahasiswa", "nilai merujuk mahasiswa yang tidak ada")
    fk("nilai", "kode_mk", "mata_kuliah", "kode_mk", "nilai merujuk MK yang tidak ada")
    fk("alumni", "id_mahasiswa", "mahasiswa", "id_mahasiswa", "alumni tidak ada di tabel mahasiswa")
    for t in ("arsip_ta_2026", "daftar_ta_2020_2022", "data_ta_2024_2026"):
        fk(t, "id_mahasiswa", "mahasiswa", "id_mahasiswa", "NIM di data TA tidak ada di mahasiswa")
    if _has(d, "mahasiswa", "dosen"):
        aktif = d["mahasiswa"][d["mahasiswa"]["status_mahasiswa"] == "Aktif"]
        fk("mahasiswa", "id_dosen_pa", "dosen", "id_dosen", "dosen PA tidak ada di tabel dosen", aktif)

    if _has(d, "mahasiswa", "alumni"):               # Lulus <-> ada di tabel alumni
        m = d["mahasiswa"]
        lulus = set(m.loc[m["status_mahasiswa"] == "Lulus", "id_mahasiswa"])
        ada = set(d["alumni"]["id_mahasiswa"])
        a, b = sorted(lulus - ada), sorted(ada - lulus)
        if a:
            log.add("ERROR", "Relasi", "status 'Lulus' tetapi tidak ada di tabel alumni", "mahasiswa", len(a), a)
        if b:
            log.add("ERROR", "Relasi", "ada di tabel alumni tetapi statusnya bukan 'Lulus'", "alumni", len(b), b)


def cek_aturan_mahasiswa(d, log):
    if "mahasiswa" not in d:
        return
    m = d["mahasiswa"]
    aktif, lulus = m[m["status_mahasiswa"] == "Aktif"], m[m["status_mahasiswa"] == "Lulus"]
    x = aktif[aktif["id_dosen_pa"].isna()]
    if len(x):
        log.add("ERROR", "Aturan bisnis", "mahasiswa Aktif tanpa dosen PA", "mahasiswa.id_dosen_pa", len(x), x["id_mahasiswa"])
    x = aktif[aktif["semester_aktif"].isna()]
    if len(x):
        log.add("ERROR", "Aturan bisnis", "mahasiswa Aktif tanpa semester_aktif", "mahasiswa.semester_aktif", len(x), x["id_mahasiswa"])
    x = lulus[lulus["id_dosen_pa"].notna()]
    if len(x):
        log.add("WARNING", "Aturan bisnis", "alumni masih punya dosen PA (kolom ini hanya dimuat untuk Aktif)",
                "mahasiswa.id_dosen_pa", len(x), x["id_mahasiswa"])
    n = int(aktif["peminatan"].isna().sum())
    if n:
        log.add("INFO", "Catatan data", f"{n} mahasiswa aktif belum memilih peminatan (NULL) -> sasaran rekomendasi Modul C, jangan dipakai mengukur akurasi")
    if "status_risiko" in m:
        log.add("INFO", "Catatan data", f"status_risiko pada dummy adalah simulasi: {int(aktif['status_risiko'].fillna(0).sum())} berisiko dari {len(aktif)} aktif")


def cek_nilai(d, cfg, log, extras):
    if "nilai" not in d:
        return
    n = d["nilai"]
    if "mahasiswa" in d:
        punya = n.groupby("id_mahasiswa")["semester"].agg(lambda s: set(s.dropna().astype(int)))
        tanpa = sorted(set(d["mahasiswa"]["id_mahasiswa"]) - set(punya.index))
        if tanpa:
            log.add("WARNING", "Nilai", "mahasiswa tanpa satu pun nilai (tidak bisa dibuat profil kompetensi)",
                    "nilai", len(tanpa), tanpa)
        kurang = punya[punya.map(lambda s: not {1, 2, 3, 4} <= s)]
        if len(kurang):
            log.add("WARNING", "Nilai", "nilai semester 1-4 tidak lengkap (ada semester yang kosong)",
                    "nilai.semester", len(kurang), kurang.index.tolist())
    if "mata_kuliah" in d:
        tanpa = d["mata_kuliah"][d["mata_kuliah"]["rumpun_kompetensi"].isna()]
        if len(tanpa):
            log.add("WARNING", "Nilai", "MK tanpa rumpun_kompetensi (tidak ikut profil Modul A)",
                    "mata_kuliah.rumpun_kompetensi", len(tanpa), tanpa["nama_mk"])
        rumpun_ok = set(d["mata_kuliah"]["rumpun_kompetensi"].dropna().unique())
        baku = {"Pemrograman", "Matematika", "Jaringan", "Rekayasa Perangkat Lunak", "Kecerdasan dan Visualisasi"}
        asing = sorted(rumpun_ok - baku)
        if asing:
            log.add("ERROR", "Domain nilai", "nama rumpun tidak dikenal (harus salah satu dari 5 rumpun di schema.sql)",
                    "mata_kuliah.rumpun_kompetensi", len(asing), asing)
    # nilai huruf di file sumber vs nilai angka
    ex = extras.get("nilai")
    if ex is not None and "nilai_huruf" in ex.columns:
        th = cfg["cleaning"]["grade_thresholds"]
        j = n[["id_nilai", "nilai_angka"]].merge(ex, on="id_nilai")
        calc = j["nilai_angka"].map(lambda x: _huruf(x, th))
        beda = j[(calc != j["nilai_huruf"].astype(str).str.upper()) & j["nilai_huruf"].notna()]
        if len(beda):
            log.add("WARNING", "Konsistensi", "nilai_huruf di sumber tidak sama dengan konversi dari nilai_angka (cek skala konversi)",
                    "nilai", len(beda), beda["id_nilai"])
        else:
            log.add("INFO", "Konsistensi", "nilai_huruf di sumber konsisten dengan nilai_angka (skala konversi asumsi cocok)")


def cek_konsistensi_antar_tabel(d, cfg, log, extras):
    """Kolom yang diduplikasi di dua file sumber harus isinya sama (alasan kita membuangnya)."""
    if not _has(d, "mahasiswa", "alumni"):
        return
    m, a = d["mahasiswa"].set_index("id_mahasiswa"), d["alumni"].set_index("id_mahasiswa")
    ea = extras.get("alumni")
    if ea is not None:
        ea = ea.set_index("id_mahasiswa")
        sama_idx = ea.index.intersection(m.index)

        def bandingkan(kolom_a, serie_m, label):
            if kolom_a not in ea.columns:
                return
            x, y = ea.loc[sama_idx, kolom_a], serie_m.loc[sama_idx]
            beda = ~((x == y) | (x.isna() & y.isna()))
            if beda.any():
                log.add("WARNING", "Konsistensi", f"kolom duplikat beda isi: {label}", "alumni vs mahasiswa",
                        int(beda.sum()), beda[beda].index.tolist())
        bandingkan("angkatan", m["angkatan"], "alumni.angkatan vs mahasiswa.angkatan")
        bandingkan("peminatan", m["peminatan"], "alumni.peminatan vs mahasiswa.peminatan")
        bandingkan("kabupaten_asal", m["asal_daerah"], "alumni.kabupaten_asal vs mahasiswa.asal_daerah")
        if "lulus_tepat_waktu" in ea.columns:
            batas = cfg["cleaning"].get("lulus_tepat_waktu_maks_semester", 8)
            calc = (a.loc[ea.index.intersection(a.index), "lama_studi_semester"] <= batas).astype("Int64")
            x = ea.loc[calc.index, "lulus_tepat_waktu"].astype("Int64")
            beda = (calc != x) & x.notna() & calc.notna()
            if beda.any():
                log.add("WARNING", "Konsistensi", f"lulus_tepat_waktu tidak sesuai aturan lama_studi <= {batas} semester",
                        "alumni", int(beda.sum()), beda[beda].index.tolist())
    em = extras.get("mahasiswa")
    if em is not None and "ipk_akhir" in em.columns:
        em = em.set_index("id_mahasiswa")
        lulus_idx = em.index.intersection(a.index)
        beda = (em.loc[lulus_idx, "ipk_akhir"] - a.loc[lulus_idx, "ipk_akhir"]).abs() > 0.005
        if beda.any():
            log.add("WARNING", "Konsistensi", "mahasiswa.ipk_akhir beda dengan alumni.ipk_akhir", "mahasiswa vs alumni",
                    int(beda.sum()), beda[beda].index.tolist())
        aktif_isi = em.loc[em.index.difference(a.index), "ipk_akhir"].notna()
        if aktif_isi.any():
            log.add("WARNING", "Konsistensi", "mahasiswa yang belum lulus punya ipk_akhir", "mahasiswa",
                    int(aktif_isi.sum()), aktif_isi[aktif_isi].index.tolist())
    # kewajaran tahun lulus
    j = a.join(m[["angkatan"]], how="inner")
    selisih = j["tahun_lulus"] - j["angkatan"]
    janggal = j[(selisih < 3) | (selisih > 10)]
    if len(janggal):
        log.add("WARNING", "Konsistensi", "tahun_lulus - angkatan di luar 3-10 tahun", "alumni", len(janggal), janggal.index.tolist())


def cek_dosen_dan_beban_pa(d, log):
    if not _has(d, "dosen", "mahasiswa"):
        return
    dos, m = d["dosen"], d["mahasiswa"]
    aktif = m[m["status_mahasiswa"] == "Aktif"]
    total_kap, n_aktif = int(dos["kapasitas_pa"].sum()), len(aktif)
    if total_kap < n_aktif:
        log.add("ERROR", "Beban PA", f"total kapasitas PA ({total_kap}) lebih kecil dari mahasiswa aktif ({n_aktif}): optimasi mustahil memenuhi kapasitas")
    else:
        log.add("INFO", "Beban PA", f"total kapasitas PA {total_kap} >= mahasiswa aktif {n_aktif} (optimasi feasible)")
    beban = aktif.groupby("id_dosen_pa").size().reindex(dos["id_dosen"], fill_value=0)
    lebih = beban[beban.values > dos.set_index("id_dosen")["kapasitas_pa"].values]
    if len(lebih):
        log.add("INFO", "Beban PA", "dosen yang beban PA awalnya melebihi kapasitas (di dummy sengaja, jadi bahan Modul D)",
                jumlah=len(lebih), contoh=lebih.index.tolist())
    nol = beban[beban == 0]
    if len(nol):
        log.add("INFO", "Beban PA", "dosen tanpa mahasiswa PA saat ini", jumlah=len(nol), contoh=nol.index.tolist())


def cek_riwayat_ta(d, cfg, log):
    """Gabungan aturan TA: nama dosen, peran, konflik antar-sumber, kelengkapan."""
    ta = {k: d[k] for k in ("arsip_ta_2026", "daftar_ta_2020_2022", "data_ta_2024_2026") if k in d}
    if not ta:
        return
    sep = (cfg.get("ta_sources", {}).get("data_ta_2024_2026", {}).get("multi_value_split", {})
           .get("pembimbing", {}).get("separator", "\n"))

    # ---- peran dosen per NIM ----
    pemb, penguji = {}, {}
    if "arsip_ta_2026" in ta:
        for _, r in ta["arsip_ta_2026"].iterrows():
            pemb.setdefault(r["id_mahasiswa"], {})["arsip"] = [x for x in (r["pembimbing_1"], r["pembimbing_2"]) if pd.notna(x)]
    if "data_ta_2024_2026" in ta:
        for _, r in ta["data_ta_2024_2026"].iterrows():
            pemb.setdefault(r["id_mahasiswa"], {})["data_ta"] = C.split_multi(r["pembimbing"], sep)
            penguji[r["id_mahasiswa"]] = C.split_multi(r["penguji"], sep)

    # ---- nama dosen dikenal? (cocokkan ke dosen.nama_alias / id_dosen) ----
    if "dosen" in d:
        kenal = {_norm_name(x) for x in d["dosen"]["nama_alias"].dropna()} | {_norm_name(x) for x in d["dosen"]["id_dosen"]}
        semua = {n for v in pemb.values() for lst in v.values() for n in lst} | {n for v in penguji.values() for n in v}
        asing = sorted(n for n in semua if _norm_name(n) not in kenal)
        if asing:
            log.add("WARNING", "Riwayat TA", "nama dosen di data TA tidak cocok dengan tabel dosen (akan dilewati/dicatat saat integrasi)",
                    "pembimbing/penguji", len(asing), asing)

    # ---- aturan peran ----
    p_ganda, p_dobel, jml_p, jml_u = [], [], [], []
    for nim, v in pemb.items():
        gabung = [_norm_name(x) for lst in v.values() for x in lst]
        for lst in v.values():
            if len({_norm_name(x) for x in lst}) < len(lst):
                p_dobel.append(nim)
            if len(lst) != 2:
                jml_p.append(nim)
        u = {_norm_name(x) for x in penguji.get(nim, [])}
        if u & set(gabung):
            p_ganda.append(nim)
    for nim, lst in penguji.items():
        if len(lst) != 3 or len({_norm_name(x) for x in lst}) != len(lst):
            jml_u.append(nim)
    if p_ganda:
        log.add("ERROR", "Riwayat TA", "dosen merangkap pembimbing dan penguji pada TA yang sama", "ta_dosen", len(p_ganda), p_ganda)
    if p_dobel:
        log.add("ERROR", "Riwayat TA", "pembimbing 1 dan 2 adalah dosen yang sama", "ta_dosen", len(p_dobel), p_dobel)
    if jml_p:
        log.add("WARNING", "Riwayat TA", "jumlah pembimbing bukan 2", "pembimbing", len(jml_p), jml_p)
    if jml_u:
        log.add("WARNING", "Riwayat TA", "jumlah penguji bukan 3 (atau ada nama ganda)", "penguji", len(jml_u), jml_u)

    # ---- konflik antar-sumber ----
    if _has(ta, "arsip_ta_2026", "data_ta_2024_2026"):
        a, b = ta["arsip_ta_2026"].set_index("id_mahasiswa"), ta["data_ta_2024_2026"].set_index("id_mahasiswa")
        irisan = a.index.intersection(b.index)
        j_beda = [i for i in irisan if _norm_name(a.at[i, "judul"]) != _norm_name(b.at[i, "judul"])
                  and pd.notna(a.at[i, "judul"]) and pd.notna(b.at[i, "judul"])]
        if j_beda:
            log.add("WARNING", "Konflik sumber TA", "judul beda antara arsip_ta_2026 dan data_ta_2024_2026", "judul", len(j_beda), j_beda)
        p_beda = [i for i in irisan if pemb[i].get("arsip") and pemb[i].get("data_ta")
                  and [_norm_name(x) for x in pemb[i]["arsip"]] != [_norm_name(x) for x in pemb[i]["data_ta"]]]
        if p_beda:
            log.add("WARNING", "Konflik sumber TA", "pembimbing beda antara arsip_ta_2026 dan data_ta_2024_2026", "pembimbing", len(p_beda), p_beda)
        log.add("INFO", "Riwayat TA", f"irisan NIM arsip & data_ta_2024_2026: {len(irisan)}; hanya di arsip: {len(a.index.difference(b.index))} (tanpa penguji & tanggal ujian)")
    if _has(ta, "daftar_ta_2020_2022", "data_ta_2024_2026"):
        a, b = ta["daftar_ta_2020_2022"].set_index("id_mahasiswa"), ta["data_ta_2024_2026"].set_index("id_mahasiswa")
        irisan = a.index.intersection(b.index)
        for kol in ("tanggal_ujian", "status_ta"):
            beda = [i for i in irisan if pd.notna(a.at[i, kol]) and pd.notna(b.at[i, kol]) and a.at[i, kol] != b.at[i, kol]]
            if beda:
                log.add("WARNING", "Konflik sumber TA", f"{kol} beda antara daftar_ta_2020_2022 dan data_ta_2024_2026", kol, len(beda), beda)
        hanya = a.index.difference(b.index)
        log.add("INFO", "Riwayat TA", f"irisan NIM daftar_ta_2020_2022 & data_ta_2024_2026: {len(irisan)}; hanya di daftar: {len(hanya)}")

    # ---- kecocokan dengan mahasiswa/alumni ----
    if "mahasiswa" in d:
        m = d["mahasiswa"].set_index("id_mahasiswa")
        if "arsip_ta_2026" in ta:
            j = ta["arsip_ta_2026"].set_index("id_mahasiswa")
            sama = j.index.intersection(m.index)
            beda = j.loc[sama, "angkatan"].astype("Int64") != m.loc[sama, "angkatan"].astype("Int64")
            if beda.any():
                log.add("WARNING", "Riwayat TA", "angkatan di arsip_ta_2026 beda dengan tabel mahasiswa", "angkatan", int(beda.sum()), beda[beda].index.tolist())
        if "daftar_ta_2020_2022" in ta:
            j = ta["daftar_ta_2020_2022"].set_index("id_mahasiswa")
            sama = j.index.intersection(m.index)
            beda = j.loc[sama, "angkatan_sheet"].astype("Int64") != m.loc[sama, "angkatan"].astype("Int64")
            if beda.any():
                log.add("WARNING", "Riwayat TA", "nama sheet (angkatan) di daftar_ta_2020_2022 beda dengan angkatan mahasiswa",
                        "angkatan_sheet", int(beda.sum()), beda[beda].index.tolist())
        if "alumni" in d:
            idx = set().union(*[set(v["id_mahasiswa"]) for v in ta.values()])
            tanpa = sorted(set(d["alumni"]["id_mahasiswa"]) - idx)
            if tanpa:
                log.add("WARNING", "Riwayat TA", "alumni tanpa catatan TA di ketiga sumber", "riwayat_ta", len(tanpa), tanpa)
            if "data_ta_2024_2026" in ta:        # tahun ujian vs tahun lulus
                j = ta["data_ta_2024_2026"].set_index("id_mahasiswa")["tanggal_ujian"].dropna()
                al = d["alumni"].set_index("id_mahasiswa")["tahun_lulus"]
                idx2 = j.index.intersection(al.index)
                th = j.loc[idx2].str[:4].astype(int)
                beda = th != al.loc[idx2].astype(int)
                if beda.any():
                    log.add("WARNING", "Riwayat TA", "tahun tanggal_ujian beda dengan alumni.tahun_lulus", "tanggal_ujian", int(beda.sum()), beda[beda].index.tolist())
    for nama, df in ta.items():
        if "kata_kunci" in df.columns and df["kata_kunci"].isna().all():
            log.add("INFO", "Catatan data", f"{nama}: kata_kunci kosong semua (belum tersedia di dummy)")
        if "abstrak" in df.columns:
            log.add("INFO", "Catatan data", f"{nama}: abstrak kosong {int(df['abstrak'].isna().sum())} dari {len(df)} baris")


def profil_kualitas(d):
    """Ringkasan baris dan persen kosong per kolom."""
    lines = []
    for nama, df in d.items():
        kosong = (df.isna().mean() * 100).round(1)
        kosong = kosong[kosong > 0].sort_values(ascending=False)
        ket = ", ".join(f"{c} {p}%" for c, p in kosong.items()) or "tidak ada kolom kosong"
        lines.append(f"  {nama:22} {len(df):>6} baris | kosong: {ket}")
    return lines


# ===========================================================================
def jalankan(cfg, verbose=False):
    data, extras, log = C.run_cleaning(cfg, save=False)
    # Peringatan dari cleaning yang bukan INFO tetap ikut dilaporkan
    cek_kolom_kosong(data, log)
    cek_keunikan(data, log)
    cek_domain_dan_rentang(data, cfg, log)
    cek_relasi(data, log)
    cek_aturan_mahasiswa(data, log)
    cek_nilai(data, cfg, log, extras)
    cek_konsistensi_antar_tabel(data, cfg, log, extras)
    cek_dosen_dan_beban_pa(data, log)
    cek_riwayat_ta(data, cfg, log)
    return data, log


def susun_laporan(data, log, verbose):
    out = ["=" * 78, "LAPORAN VALIDASI DATA - Topik 3 (Kelompok 7)", f"Dibuat: {datetime.now():%Y-%m-%d %H:%M}", "=" * 78]
    e, w, i = log.count("ERROR"), log.count("WARNING"), log.count("INFO")
    ket = "" if verbose else " (catatan rutin cleaning disembunyikan, tampil dengan -v)"
    out.append(f"RINGKASAN: {e} ERROR | {w} WARNING | {i} INFO{ket}")
    out.append("STATUS   : " + ("LULUS - tidak ada ERROR, aman dilanjutkan ke load_db.py" if e == 0
                               else "GAGAL - perbaiki semua ERROR sebelum load_db.py"))
    for level in ("ERROR", "WARNING", "INFO"):
        if level == "INFO" and not verbose:
            sel = [x for x in log.entries if x.level == "INFO" and x.area not in
                   ("daftar_ta_2020_2022", "arsip_ta_2026", "data_ta_2024_2026", "mahasiswa", "alumni", "dosen",
                    "mata_kuliah", "nilai")]
        else:
            sel = [x for x in log.entries if x.level == level]
        if not sel:
            continue
        out += ["", f"--- {level} ({len(sel)}) " + "-" * 50]
        for x in sel:
            k = f" [{x.kolom}]" if x.kolom else ""
            j = f" ({x.jumlah}x)" if x.jumlah is not None else ""
            c = f"\n        contoh: {x.contoh}" if x.contoh else ""
            out.append(f"  * {x.area}{k}: {x.pesan}{j}{c}")
    out += ["", "--- PROFIL DATA " + "-" * 56] + profil_kualitas(data)
    return "\n".join(out)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Validasi kualitas data Topik 3")
    ap.add_argument("--config", default=None)
    ap.add_argument("-v", "--verbose", action="store_true", help="sertakan semua catatan INFO dari cleaning")
    ap.add_argument("--no-save", action="store_true", help="jangan simpan laporan ke file")
    args = ap.parse_args()
    cfg = C.load_config(args.config)
    data, log = jalankan(cfg, args.verbose)
    laporan = susun_laporan(data, log, args.verbose)
    print(laporan)
    if not args.no_save:
        out = C.resolve(cfg, "processed_dir")
        out.mkdir(parents=True, exist_ok=True)
        path = C.ROOT / cfg["validation"]["report_path"] if "report_path" in cfg.get("validation", {}) else out / "laporan_validasi.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(laporan, encoding="utf-8")
        print(f"\nLaporan disimpan: {path}")
    sys.exit(1 if log.count("ERROR") else 0)


if __name__ == "__main__":
    main()
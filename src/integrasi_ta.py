"""
integrasi_ta.py - Menggabungkan 3 sumber riwayat TA menjadi 2 tabel siap muat:
    riwayat_ta  : 1 baris per mahasiswa (judul, tanggal ujian, status, dst.)
    ta_dosen    : 1 baris per dosen per peran (Pembimbing 1/2, Penguji 1-3)

Aturan penggabungan dibaca dari config/column_map.yaml (ta_sources, ta_merge_rules):
  * Kunci gabung   : id_mahasiswa (NIM)
  * Semua NIM dipertahankan (outer join), nilai terisi dipilih bila sumber lain kosong
  * Bila dua sumber beda isi -> dipakai sumber ber-priority TERTINGGI, dan konfliknya
    DICATAT ke data/processed/log_konflik_ta.csv (tidak ada penimpaan diam-diam)
  * Nama dosen dicocokkan ke dosen.nama_alias; yang tidak dikenal dicatat ke
    data/processed/log_dosen_tidak_dikenal.csv lalu dilewati

Cara pakai:
    python src/integrasi_ta.py
Dipakai juga oleh src/load_db.py.
"""
from __future__ import annotations

import re
import sys

import numpy as np
import pandas as pd

try:                                    # python -m src.integrasi_ta
    from . import cleaning as C
except ImportError:                     # python src/integrasi_ta.py
    import cleaning as C

RIWAYAT_FIELDS = ["judul", "kata_kunci", "abstrak", "tanggal_input", "tanggal_ujian",
                  "status_ta", "status_aktif_administratif"]
KOLOM_TEKS = {"judul", "kata_kunci", "abstrak", "status_ta", "status_aktif_administratif"}  # dibandingkan tanpa beda huruf/spasi
KOLOM_PERAN = {"pembimbing_1": "Pembimbing 1", "pembimbing_2": "Pembimbing 2",
               "penguji_1": "Penguji 1", "penguji_2": "Penguji 2", "penguji_3": "Penguji 3"}
URUTAN_PERAN = ["Pembimbing 1", "Pembimbing 2", "Penguji 1", "Penguji 2", "Penguji 3"]


def _norm(x, case=True, spaces=True):
    s = str(x)
    if spaces:
        s = re.sub(r"\s+", " ", s)
    s = s.strip()
    return s.lower() if case else s


def _sama(field, a, b):
    if field in KOLOM_TEKS:
        return _norm(a) == _norm(b)
    return a == b


def _pilih(kandidat, prefer_non_null, field):
    """kandidat: [(priority, sumber, nilai)] urut dari priority TERTINGGI.
    Return (terpilih, daftar_ditolak) ; terpilih = (priority, sumber, nilai) atau None."""
    ada = [k for k in kandidat if pd.notna(k[2])]
    if prefer_non_null:
        if not ada:
            return None, []
        pilih = ada[0]
        return pilih, [k for k in ada[1:] if not _sama(field, pilih[2], k[2])]
    pilih = kandidat[0]
    if pd.isna(pilih[2]):
        return None, ada
    return pilih, [k for k in ada if k is not pilih and not _sama(field, pilih[2], k[2])]


def build_ta_tables(data, cfg, log):
    """Return (riwayat_ta, ta_dosen, konflik, tidak_dikenal) atau None bila tidak bisa diproses."""
    rules = cfg.get("ta_merge_rules", {})
    prefer_non_null = rules.get("prefer_non_null", True)
    if rules.get("on_conflict", "highest_priority") != "highest_priority":
        log.add("WARNING", "Integrasi TA", f"on_conflict='{rules.get('on_conflict')}' belum didukung, dipakai 'highest_priority'")
    if rules.get("how", "outer") != "outer":
        log.add("WARNING", "Integrasi TA", "hanya how='outer' yang didukung, dipakai 'outer'")

    if "dosen" not in data:
        log.add("ERROR", "Integrasi TA", "tabel dosen tidak tersedia, nama pembimbing/penguji tidak bisa dicocokkan")
        return None
    sumber = {n: (cfg["ta_sources"][n].get("priority", 0), cfg["ta_sources"][n])
              for n in cfg.get("ta_sources", {}) if n in data}
    if not sumber:
        log.add("ERROR", "Integrasi TA", "tidak ada satu pun sumber TA yang berhasil dibersihkan")
        return None
    urut = sorted(sumber, key=lambda n: -sumber[n][0])            # priority tertinggi dulu
    for n in cfg.get("ta_sources", {}):
        if n not in data:
            log.add("WARNING", "Integrasi TA", f"sumber '{n}' tidak tersedia, dilewati")

    # ---- pencarian dosen: nama_alias / id_dosen -> id_dosen ----
    dl = cfg.get("dosen_lookup", {})
    case, spaces = dl.get("case_insensitive", True), dl.get("collapse_spaces", True)
    dosen = data["dosen"]
    cari = {_norm(r.nama_alias, case, spaces): r.id_dosen for r in dosen.itertuples() if pd.notna(r.nama_alias)}
    cari.update({_norm(r.id_dosen, case, spaces): r.id_dosen for r in dosen.itertuples()})

    # ---- kumpulkan kandidat nilai per (NIM, bidang) dan per (NIM, peran) ----
    kand_f, kand_p, hadir = {}, {}, {}
    for nama in urut:
        prio, scfg = sumber[nama]
        df = data[nama]
        multi = scfg.get("multi_value_split") or {}
        for _, r in df.iterrows():
            nim = r["id_mahasiswa"]
            hadir.setdefault(nim, set()).add(nama)
            for f in RIWAYAT_FIELDS:
                if f in df.columns:
                    kand_f.setdefault((nim, f), []).append((prio, nama, r[f]))
            for kol, peran in KOLOM_PERAN.items():
                if kol in df.columns:
                    kand_p.setdefault((nim, peran), []).append((prio, nama, r[kol]))
            for kol, spec in multi.items():
                if kol not in df.columns:
                    continue
                nama_list = C.split_multi(r[kol], spec.get("separator", "\n"))
                roles = spec.get("roles", [])
                for i, nm in enumerate(nama_list):
                    if i < len(roles):
                        kand_p.setdefault((nim, roles[i]), []).append((prio, nama, nm))
                    else:
                        log.add("WARNING", nama, f"kolom '{kol}' berisi lebih banyak nama ({len(nama_list)}) daripada peran ({len(roles)}); kelebihan diabaikan",
                                kol, contoh=[nim])

    konflik, tdk = [], []

    # ---- riwayat_ta ----
    urut_naik = sorted(sumber, key=lambda n: sumber[n][0])
    baris = []
    for nim in sorted(hadir):
        row = {"id_mahasiswa": nim}
        for f in RIWAYAT_FIELDS:
            kand = kand_f.get((nim, f), [])
            pilih, tolak = _pilih(kand, prefer_non_null, f) if kand else (None, [])
            row[f] = pilih[2] if pilih else np.nan
            for k in tolak:
                konflik.append({"id_mahasiswa": nim, "bidang": f, "jenis": "nilai_beda",
                                "nilai_dipakai": pilih[2] if pilih else "", "sumber_dipakai": pilih[1] if pilih else "",
                                "nilai_ditolak": k[2], "sumber_ditolak": k[1]})
        row["sumber_data"] = "+".join(n for n in urut_naik if n in hadir[nim])
        baris.append(row)
    riwayat = pd.DataFrame(baris, columns=["id_mahasiswa"] + RIWAYAT_FIELDS + ["sumber_data"])

    # ---- ta_dosen ----
    hasil = []
    for nim in sorted(hadir):
        dipakai = {}                                     # id_dosen -> peran pertama
        for peran in URUTAN_PERAN:
            kand = kand_p.get((nim, peran))
            if not kand:
                continue
            ada = [k for k in kand if pd.notna(k[2])]
            if not ada:
                continue
            # ambil kandidat ber-priority tertinggi yang NAMANYA DIKENAL; nama tak dikenal dicatat
            pilih, id_d = None, None
            for k in ada:
                kode = cari.get(_norm(k[2], case, spaces))
                if kode is None:
                    tdk.append({"id_mahasiswa": nim, "peran": peran, "nama_di_sumber": k[2], "sumber": k[1]})
                    continue
                pilih, id_d = k, kode
                break
            if pilih is None:
                continue
            for k in ada:
                if k is not pilih and _norm(k[2], case, spaces) != _norm(pilih[2], case, spaces):
                    konflik.append({"id_mahasiswa": nim, "bidang": peran, "jenis": "nilai_beda",
                                    "nilai_dipakai": pilih[2], "sumber_dipakai": pilih[1],
                                    "nilai_ditolak": k[2], "sumber_ditolak": k[1]})
            if id_d in dipakai:
                konflik.append({"id_mahasiswa": nim, "bidang": peran, "jenis": "dosen_ganda",
                                "nilai_dipakai": f"{id_d} sebagai {dipakai[id_d]}", "sumber_dipakai": pilih[1],
                                "nilai_ditolak": f"{id_d} sebagai {peran}", "sumber_ditolak": pilih[1]})
                continue
            dipakai[id_d] = peran
            hasil.append({"id_mahasiswa": nim, "id_dosen": id_d, "peran": peran})
    ta_dosen = pd.DataFrame(hasil, columns=["id_mahasiswa", "id_dosen", "peran"])
    konflik = pd.DataFrame(konflik, columns=["id_mahasiswa", "bidang", "jenis", "nilai_dipakai", "sumber_dipakai",
                                             "nilai_ditolak", "sumber_ditolak"])
    tdk = pd.DataFrame(tdk, columns=["id_mahasiswa", "peran", "nama_di_sumber", "sumber"])

    # ---- catatan ----
    n_nilai = int((konflik["jenis"] == "nilai_beda").sum())
    n_ganda = int((konflik["jenis"] == "dosen_ganda").sum())
    if n_nilai:
        log.add("WARNING", "Integrasi TA", "konflik isi antar sumber (dipakai sumber priority tertinggi; lihat log_konflik_ta.csv)",
                jumlah=n_nilai, contoh=konflik.loc[konflik["jenis"] == "nilai_beda", "id_mahasiswa"].unique().tolist())
    if n_ganda:
        log.add("WARNING", "Integrasi TA", "dosen merangkap dua peran di satu TA (peran kedua dibuang)",
                jumlah=n_ganda, contoh=konflik.loc[konflik["jenis"] == "dosen_ganda", "id_mahasiswa"].unique().tolist())
    if len(tdk):
        log.add("WARNING", "Integrasi TA", "nama dosen tidak dikenal (dipakai sumber lain bila ada nama valid; lihat log_dosen_tidak_dikenal.csv)",
                jumlah=len(tdk), contoh=tdk["nama_di_sumber"].unique().tolist())
    log.add("INFO", "Integrasi TA", f"riwayat_ta: {len(riwayat)} baris; ta_dosen: {len(ta_dosen)} baris "
            f"({int((ta_dosen['peran'].str.startswith('Penguji')).sum())} peran penguji)")
    return riwayat, ta_dosen, konflik, tdk


def simpan(cfg, riwayat, ta_dosen, konflik, tdk):
    out = C.resolve(cfg, "processed_dir")
    out.mkdir(parents=True, exist_ok=True)
    riwayat.to_csv(out / "riwayat_ta.csv", index=False, encoding="utf-8-sig")
    ta_dosen.to_csv(out / "ta_dosen.csv", index=False, encoding="utf-8-sig")
    for kunci, df in (("log_conflicts_to", konflik),):
        p = C.ROOT / cfg.get("ta_merge_rules", {}).get(kunci, "data/processed/log_konflik_ta.csv")
        p.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(p, index=False, encoding="utf-8-sig")
    p = C.ROOT / cfg.get("dosen_lookup", {}).get("log_to", "data/processed/log_dosen_tidak_dikenal.csv")
    p.parent.mkdir(parents=True, exist_ok=True)
    tdk.to_csv(p, index=False, encoding="utf-8-sig")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import argparse
    ap = argparse.ArgumentParser(description="Gabungkan 3 sumber riwayat TA")
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg = C.load_config(args.config)
    print("== INTEGRASI TA ==")
    data, _, log = C.run_cleaning(cfg, save=False)
    hasil = build_ta_tables(data, cfg, log)
    if hasil is None:
        C.print_log(log, only=("ERROR",))
        sys.exit(1)
    riwayat, ta_dosen, konflik, tdk = hasil
    simpan(cfg, riwayat, ta_dosen, konflik, tdk)
    print(f"riwayat_ta : {len(riwayat)} baris")
    print(f"  punya tanggal ujian : {int(riwayat['tanggal_ujian'].notna().sum())}")
    print(f"  punya abstrak       : {int(riwayat['abstrak'].notna().sum())}")
    print(f"  asal sumber         : {riwayat['sumber_data'].value_counts().to_dict()}")
    print(f"ta_dosen   : {len(ta_dosen)} baris -> {ta_dosen['peran'].value_counts().to_dict()}")
    print(f"konflik    : {len(konflik)} | nama dosen tak dikenal: {len(tdk)}")
    print()
    C.print_log(log, verbose=False)
    print(f"\nTersimpan di: {C.resolve(cfg, 'processed_dir')}  (riwayat_ta.csv, ta_dosen.csv, log_*.csv)")
    sys.exit(1 if log.count("ERROR") else 0)


if __name__ == "__main__":
    main()
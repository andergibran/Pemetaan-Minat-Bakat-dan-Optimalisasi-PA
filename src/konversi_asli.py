"""
konversi_asli.py - data ASLI prodi -> file standar pipeline (data/raw)

Jalankan dari folder utama proyek:   python src/konversi_asli.py
Input : 7 file asli di data/asli/  (dikenali dari kata kunci nama file)
Output: data/raw/  mahasiswa.csv, alumni.csv, dosen.csv, mata_kuliah.csv,
                   nilai_mahasiswa.csv, data_ta_2024_2026.xlsx (sheet 'Data TA')
        data/processed/  laporan_konversi.txt, label_peminatan_proxy.csv

PRINSIP: tidak ada angka karangan. Yang tidak ada di data dibiarkan KOSONG (NULL).
Nama mahasiswa dan no. HP TIDAK dibaca ke output. Kunci mahasiswa = NIM.

Opsi penting:
  --mk semua            (default) pakai 19 MK semester 1-4
  --mk terverifikasi    hanya 8 MK yang polanya konsisten (lihat catatan di bawah)
  --file-nilai PATH     pakai file nilai tertentu (bila di data/asli ada lebih dari satu)
"""
import argparse, glob, math, os, re, sys
from collections import Counter
from difflib import SequenceMatcher
import numpy as np
import pandas as pd

# =====================================================================================
# MATA KULIAH SEMESTER 1-4 (kode, SKS, semester, CPL: Kurikulum OBE TI UHO 2023, Tabel 7.1)
#
# RUMPUN = PEMINATAN (KCV, KBJ, RPL). Aturan pemetaan (keputusan penulis, dari kurikulum):
#   Kurikulum membagi peminatan lewat CPL keterampilan khusus:
#       CPL10 (jaringan)            -> KBJ
#       CPL11 (sistem cerdas)       -> KCV
#       CPL09, CPL13, CPL14 (aplikasi, UI, analisis kebutuhan, multiplatform) -> RPL
#   Sebuah MK masuk rumpun dari CPL khusus yang TERTULIS PERTAMA di Tabel 7.1.
#   MK yang hanya punya CPL fondasi (CPL05-08) atau CPL12 (data) = fondasi bersama,
#   tidak masuk rumpun mana pun ('' = tidak ikut profil).
#   Statistika (semester 5) sengaja tidak dimasukkan.
#
# 'lolos' = lolos uji konsistensi pola nilai (lihat laporan di bawah). 8 kolom pertama
# yang ada di file nilai awal lolos; 11 kolom tambahan TIDAK lolos, jadi ditandai.
# =====================================================================================
# (kolom di file nilai, kode MK, nama MK, SKS, semester, CPL, rumpun, lolos)
MK_KURIKULUM = [
    ("nilai_teknologi_informasi",                 "EEA61011", "Teknologi Informasi",                      3, 1, "CPL07, CPL12",       "",    True),
    ("nilai_algoritma_pemrograman",               "EEA61001", "Algoritma dan Pemrograman",                4, 1, "CPL05, CPL06",       "",    True),
    ("nilai_organisasi_dan_arsitektur_komputer",  "EEA63023", "Organisasi dan Arsitektur Komputer",       3, 2, "CPL07",              "",    False),
    ("nilai_pemrograman_dasar",                   "EEA62021", "Pemrograman Dasar",                        3, 2, "CPL05, CPL06",       "",    True),
    ("nilai_basis_data",                          "EEA62017", "Sistem Basis Data",                        3, 2, "CPL12",              "",    True),
    ("nilai_jaringan_komputer",                   "EEA63031", "Jaringan Komputer",                        3, 3, "CPL10",              "KBJ", False),
    ("nilai_pemrograman_web",                     "EEA63033", "Pemrograman Web",                          3, 3, "CPL09, CPL13",       "RPL", False),
    ("nilai_analisis_dan_desain_perangkat_lunak", "EEA63030", "Analisis dan Desain Perangkat Lunak",      3, 3, "CPL08, CPL09, CPL14", "RPL", False),
    ("nilai_interaksi_manusia_dan_komputer",      "EEA63021", "Interaksi Manusia dan Komputer",           3, 3, "CPL09, CPL14",       "RPL", False),
    ("nilai_pemrograman_berorientasi_objek",      "EEA63035", "Pemrograman Berorientasi Objek",           3, 3, "CPL13",              "RPL", True),
    ("nilai_kecerdasan_buatan",                   "EEA63032", "Kecerdasan Buatan",                        3, 3, "CPL11",              "KCV", True),
    ("nilai_struktur_data",                       "EEA64038", "Struktur Data",                            3, 4, "CPL05",              "",    True),
    ("nilai_rekayasa_perangkat_lunak",            "EEA64037", "Rekayasa Perangkat Lunak",                 3, 4, "CPL08, CPL09, CPL14", "RPL", False),
    ("nilai_pembelajaran_mesin",                  "EEA64042", "Pembelajaran Mesin",                       3, 4, "CPL08, CPL11",       "KCV", True),
    ("nilai_metode_numerik",                      "EEA64033", "Metode Numerik",                           2, 4, "CPL05",              "",    False),
    ("nilai_cloud_computing",                     "EEA64040", "Cloud Computing",                          3, 4, "CPL10, CPL13",       "KBJ", False),
    ("nilai_keamanan_data_dan_informasi",         "EEA64041", "Keamanan Data dan Informasi (Cyber Security)", 3, 4, "CPL10, CPL12",   "KBJ", False),
    ("nilai_analisis_jejaring_sosial",            "EEA64045", "Analisis Jejaring Sosial",                 2, 4, "CPL11, CPL12",       "KCV", False),
    ("nilai_sistem_paralel_dan_terdistribusi",    "EEA64043", "Sistem Paralel dan Terdistribusi",         3, 4, "CPL07, CPL10",       "KBJ", False),
]
# Kelompok keahlian dosen: Kurikulum OBE TI UHO 2023, Lampiran B Tabel B.1 (sumber utama)
DOSEN_KURIKULUM = [
    ("Isnawaty", "KBJ"), ("L.M. Fid Aksara", "KBJ"), ("Statiswaty", "RPL"), ("Asa Hari Wibowo", "KBJ"),
    ("Sutardi", "KCV"), ("Prof. Dr. Ir. La Ode Muhammad Golok Jaya", "KCV"), ("Dr. Ir. Muhammad Ihsan Sarita", "KCV"),
    ("Bambang Pramono", "RPL"), ("Rizal Adi Saputra", "KCV"), ("Jumadil Nangi", "RPL"),
    ("Ika Purwanti Ningrum Purnama", "KCV"), ("La Ode Muhammad Bahtiar Aksara", "KBJ"), ("Muh. Yamin", "KBJ"),
    ("Adha Mashur Sajiah", "KCV"), ("L.M. Tajidun", "RPL"), ("Subardin", "KBJ"), ("Natalis Ransi", "RPL"),
]
MULAI_KULIAH = (8, 15)      # angkatan dianggap mulai kuliah 15 Agustus tahun angkatan
BATAS_TEPAT_WAKTU = 8       # semester (sama dengan column_map.yaml)
# =====================================================================================

STATUS_RANK = {"WISUDA": 0, "SKRIPSI": 1, "TUGAS AKHIR": 2, "PROPOSAL": 3}
GELAR_AWAL = {"prof", "dr", "drs", "ir", "lr", "h", "hj"}
GELAR_AKHIR = {"s", "t", "st", "m", "mt", "kom", "eng", "cs", "si", "mm", "mmsi", "kes",
               "mit", "phd", "ph", "d", "pd", "sp", "psi", "pi", "mp", "msc", "sc", "ssi"}

def spasi(x):
    return re.sub(r"\s+", " ", str(x)).strip()

def kosong(x):
    return x is None or (isinstance(x, float) and math.isnan(x)) or spasi(x) in ("", "nan", "NaN", "-")

def norm_nim(x):
    x = spasi(x).upper()
    return re.sub(r"^EIE", "E1E", x)          # file PA menulis 'EIE' (huruf I) untuk 'E1E'

def token_nama(raw):
    s = spasi(raw)
    s = s.split(",")[0]
    s = re.sub(r"[^A-Za-z\s]", " ", s).lower().split()
    while s and s[0] in GELAR_AWAL:
        s = s[1:]
    while len(s) > 1 and s[-1] in GELAR_AKHIR:
        s = s[:-1]
    return s

def rasio(a, b):
    return SequenceMatcher(None, a, b).ratio()

class PencocokDosen:
    """Mencocokkan nama dosen bebas-ketik (gelar/typo beda-beda) ke daftar dosen PA."""
    def __init__(self, daftar_nama):
        self.nama = list(daftar_nama)
        self.tok = [token_nama(n) for n in self.nama]
        akhir = Counter(t[-1] for t in self.tok if t)
        self.kunci = []
        for t in self.tok:
            k = [t[-1]]
            if akhir[t[-1]] > 1 and len(t) > 1:
                k.insert(0, t[-2])
            self.kunci.append(k)

    def cari(self, raw):
        r = token_nama(raw)
        if not r:
            return None
        hasil = []
        for i, (t, k) in enumerate(zip(self.tok, self.kunci)):
            if not all(any(rasio(x, y) >= 0.85 for y in r) for x in k):
                continue
            lain = [x for x in t if x not in k]
            if len(t) >= 2 and len(k) == 1 and lain:
                if not any(len(x) >= 3 and len(y) >= 3 and x[:3] == y[:3] for x in lain for y in r):
                    continue
            hasil.append(i)
        return hasil[0] if len(hasil) == 1 else None

def cari_file(folder, *kata):
    for f in sorted(glob.glob(os.path.join(folder, "**", "*.csv"), recursive=True)):
        n = re.sub(r"[^a-z0-9]+", "_", os.path.basename(f).lower())
        if all(k in n for k in kata):
            return f
    return None

def baca_ta(path, angkatan):
    raw = pd.read_csv(path, header=None, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    h = next(i for i, r in raw.iterrows() if "NIM" in [spasi(c).upper() for c in r])
    df = raw.iloc[h + 1:].copy()
    df.columns = [spasi(c).upper() for c in raw.iloc[h]]
    df["ANGKATAN_SHEET"] = angkatan
    return df.reset_index(drop=True)

# ---------------- label peminatan (PROXY dari judul TA) ----------------
KW = {
    "KCV": r"\b(citra|image|deteksi|detection|yolo\w*|cnn|convolution\w*|klasifikasi|classification|deep learning|lstm|"
           r"neural|jaringan syaraf|computer vision|ocr|pengenalan|machine learning|prediksi|peramalan|forecast\w*|"
           r"clustering|pengelompokan|random forest|naive bayes|svm|k-?means|knn|k-?nearest|sentimen|chatbot|bert|nlp|"
           r"segmentasi|regresi|regression|decision tree|fuzzy|genetika|genetic|dbscan|topsis)\b",
    "KBJ": r"\b(jaringan|network|iot|internet of things|sensor|wireless|mikrokontroler|microcontroller|arduino|esp32|"
           r"keamanan|security|enkripsi|kriptografi|aes|rsa|sha-?256|firewall|vpn|lora|mqtt|monitoring|otomasi)\b",
    "RPL": r"\b(aplikasi|sistem informasi|website|web|android|mobile|rancang bangun|pengembangan|laravel|framework|"
           r"ui/ux|usability|e-?commerce|dashboard|scrum|waterfall|black ?box|pengujian|rekayasa perangkat lunak|"
           r"sistem pendukung keputusan)\b",
}
def label_proxy(judul):
    j = str(judul).lower()
    j = re.sub(r"jaringan syaraf( tiruan)?|neural network", "neural", j)
    skor = {k: len(re.findall(v, j)) for k, v in KW.items()}
    urut = sorted(skor.items(), key=lambda kv: -kv[1])
    if urut[0][1] == 0 or urut[0][1] == urut[1][1]:
        return None, skor
    return urut[0][0], skor

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asli", default="data/asli")
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--proc", default="data/processed")
    ap.add_argument("--alumni-dari", choices=["ta", "status_akhir"], default="ta",
                    help="ta = Wisuda di file TA (disarankan); status_akhir = kolom LULUS/TIDAK di file nilai")
    ap.add_argument("--kapasitas", type=int, default=None, help="kapasitas PA per dosen (default: ceil(aktif/dosen))")
    ap.add_argument("--mk", choices=["semua", "terverifikasi"], default="semua",
                    help="semua = 19 MK; terverifikasi = hanya 8 MK yang polanya konsisten")
    ap.add_argument("--file-nilai", default=None, help="path file nilai (bila ada lebih dari satu di data/asli)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); os.makedirs(a.proc, exist_ok=True)
    lap = []
    def P(*x):
        s = " ".join(str(i) for i in x); print(s); lap.append(s)

    f_ds = a.file_nilai or cari_file(a.asli, "data_ds_terisi")
    f_pa = cari_file(a.asli, "data_mahasiswa_pa")
    f_jd = cari_file(a.asli, "jadwal_mengajar")
    f_ta = {y: cari_file(a.asli, "tugas_akhir", f"{y}_csv") for y in (2020, 2021, 2022)}
    for nama, f in [("data_ds_terisi", f_ds), ("data_mahasiswa_pa", f_pa), ("jadwal_mengajar", f_jd)] + \
                   [(f"TA {y}", f) for y, f in f_ta.items()]:
        if not f:
            sys.exit(f"File '{nama}' tidak ditemukan di {a.asli}/")
    semua_ds = sorted(glob.glob(os.path.join(a.asli, "**", "*ds_terisi*.csv"), recursive=True))
    if not a.file_nilai and len(semua_ds) > 1:
        print("PERINGATAN: ada lebih dari satu file nilai di data/asli, dipakai:", os.path.basename(f_ds),
              "(pakai --file-nilai untuk memilih)")

    # ------------------ file sumber ------------------
    ds = pd.read_csv(f_ds, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    ds["NIM"] = ds["NIM"].map(norm_nim)
    if ds["NIM"].duplicated().any():
        sys.exit(f"NIM ganda di file nilai: {int(ds['NIM'].duplicated().sum())} baris. Perbaiki dulu.")
    pa = pd.read_csv(f_pa, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    pa["nim"] = pa["nim"].map(norm_nim)
    pa["nama dosen"] = pa["nama dosen"].map(spasi)
    jd = pd.read_csv(f_jd, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    P("== KONVERSI DATA ASLI ==")
    P(f"file nilai: {len(ds)} baris | PA: {len(pa)} baris | jadwal: {len(jd)} baris")

    # ------------------ MATA KULIAH ------------------
    pilih = [m for m in MK_KURIKULUM if a.mk == "semua" or m[7]]
    kolom_nilai_file = [c for c in ds.columns if c.startswith("nilai_")]
    mk_rows, kol2kode = [], {}
    for kolom, kode, nama, sks, sem, cpl, rumpun, lolos in pilih:
        if kolom not in ds.columns:
            sys.exit(f"Kolom {kolom} tidak ada di file nilai")
        ket = "nilai: lolos uji konsistensi" if lolos else "nilai: BELUM TERVERIFIKASI (pola tidak konsisten, asal kolom belum jelas)"
        mk_rows.append({"kode_mk": kode, "nama_mk": nama, "sks": sks, "semester_kurikulum": sem,
                        "rumpun_kompetensi": rumpun, "jenis_mk": "Wajib", "peminatan_mk": "",
                        "sumber_referensi": f"Kurikulum OBE TI UHO 2023 Tabel 7.1; {cpl}; {ket}"})
        kol2kode[kolom] = (kode, sem)
    df_mk = pd.DataFrame(mk_rows)
    diabaikan = [c for c in kolom_nilai_file if c not in {m[0] for m in pilih}]
    P(f"mata kuliah dimuat: {len(df_mk)} (mode --mk {a.mk}); kolom nilai di file yang DIABAIKAN: {diabaikan or '-'}")
    P("  jumlah MK per rumpun: " + str(df_mk["rumpun_kompetensi"].replace("", "(fondasi, tanpa rumpun)").value_counts().to_dict()))
    belum = [m[2] for m in pilih if not m[7]]
    if belum:
        P(f"  PERINGATAN: {len(belum)} MK nilainya BELUM TERVERIFIKASI (pola tidak seperti nilai SIAKAD asli).")
        P("  Jangan klaim sebagai data asli di paper sebelum asal kolom dikonfirmasi. Alternatif: --mk terverifikasi")

    # ------------------ DOSEN (hanya dosen PA di file PA) ------------------
    nama_pa = sorted(pa["nama dosen"].unique())
    pc = PencocokDosen(nama_pa)
    id_dosen = {n: f"D{i+1:03d}" for i, n in enumerate(nama_pa)}
    P(f"dosen PA: {len(nama_pa)}")

    # keahlian dosen dari MK peminatan di jadwal
    ahli = {n: Counter() for n in nama_pa}
    for _, r in jd.iterrows():
        m = re.search(r"\(Peminatan ([A-Z]{3})\)", r["Matakuliah"])
        if not m:
            continue
        for bagian in re.split(r"\d+\)\s*", r["Dosen"]):
            if bagian.strip():
                i = pc.cari(bagian)
                if i is not None:
                    ahli[nama_pa[i]][m.group(1)] += 1

    kur = {}
    for nama_k, kel in DOSEN_KURIKULUM:
        i = pc.cari(nama_k)
        if i is not None:
            kur[nama_pa[i]] = kel

    # ------------------ TA (dedup per NIM, tanggal ISO) ------------------
    ta = pd.concat([baca_ta(f_ta[y], y) for y in (2020, 2021, 2022)], ignore_index=True).fillna("")
    ta["NIM"] = ta["NIM"].map(norm_nim)
    ta = ta[ta["NIM"].str.match(r"^E1E\d{6}$")].copy()
    ta["JUDUL"] = ta["JUDUL"].map(lambda t: spasi(re.sub(r"^\s*\[#\d+\]\s*", "", t)))
    tg = ta["TANGGAL UJIAN"] if "TANGGAL UJIAN" in ta.columns else pd.Series("", index=ta.index)
    ket = ta["KETERANGAN"] if "KETERANGAN" in ta.columns else pd.Series("", index=ta.index)
    ta["TGL"] = pd.to_datetime(tg.where(tg.str.strip() != "", ket), format="%m/%d/%Y", errors="coerce")
    ta["STATUS_N"] = ta["STATUS"].str.strip().str.upper()
    ta["RANK"] = ta["STATUS_N"].map(STATUS_RANK).fillna(9)
    n_baris_ta = len(ta)
    ta["TGL_MIN"] = ta.groupby("NIM")["TGL"].transform("min")
    ta = ta.sort_values(["NIM", "RANK"]).drop_duplicates("NIM", keep="first").copy()
    ta["TGL"] = ta["TGL_MIN"]
    P(f"TA: {n_baris_ta} baris -> {len(ta)} NIM unik (duplikat digabung, tanggal dipakai yang paling awal)")
    ta_by = ta.set_index("NIM")

    # ------------------ KLASIFIKASI MAHASISWA ------------------
    pa_by = pa.set_index("nim")
    wisuda = set(ta.loc[ta["STATUS_N"] == "WISUDA", "NIM"])
    ds_by = ds.set_index("NIM")
    if a.alumni_dari == "ta":
        lulus = {n for n in wisuda}
    else:
        lulus = set(ds.loc[ds["status_akhir"].str.upper() == "LULUS", "NIM"]) | wisuda
    aktif = {n for n in pa_by.index if n not in lulus}
    termuat = lulus | aktif
    ds_tak_termuat = ds[~ds["NIM"].isin(termuat)]
    P(f"alumni (sumber: {a.alumni_dari}): {len(lulus)} | aktif (ada di daftar PA, belum lulus): {len(aktif)}")
    P(f"TIDAK dimuat (status tidak bisa dipastikan): {len(ds_tak_termuat)} mahasiswa di file nilai")
    P("  rincian per angkatan x status_akhir:")
    for k, v in ds_tak_termuat.groupby(["angkatan", "status_akhir"]).size().items():
        P(f"    {k[0]} {k[1]}: {v}")
    ta_aktif_tanpa_pa = [n for n in ta[ta["STATUS_N"] != "WISUDA"]["NIM"] if n not in pa_by.index]
    P(f"TA belum wisuda tapi tidak ada di daftar PA: {len(ta_aktif_tanpa_pa)} (tidak dimuat; tidak ada dosen PA)")

    # peminatan proxy (hanya alumni), dengan koreksi manual bila ada
    koreksi = {}
    fk = os.path.join(a.asli, "peminatan_koreksi.csv")
    if os.path.exists(fk):
        kk = pd.read_csv(fk, dtype=str); koreksi = dict(zip(kk["NIM"].map(norm_nim), kk["peminatan"].str.upper()))
        P(f"koreksi peminatan manual dipakai: {len(koreksi)}")
    lab = {}
    prox = []
    for _, r in ta.iterrows():
        l, s = label_proxy(r["JUDUL"])
        l = koreksi.get(r["NIM"], l)
        lab[r["NIM"]] = l
        prox.append({"NIM": r["NIM"], "judul": r["JUDUL"], "label_proxy": l or "", **{f"skor_{k}": v for k, v in s.items()}})
    pd.DataFrame(prox).to_csv(os.path.join(a.proc, "label_peminatan_proxy.csv"), index=False, encoding="utf-8-sig")

    # ------------------ mahasiswa / alumni / mahasiswa_aktif ------------------
    periode = pa["semester"].iloc[0]                    # mis. 20261 = 2026 ganjil
    thn_p, par_p = int(periode[:4]), int(periode[-1])
    JALUR = {"SNBT": "SNBT", "SNBP": "SNBP", "SMM": "Mandiri"}
    def angka(x):
        return "" if kosong(x) else x
    mhs, alm = [], []
    for nim in sorted(termuat):
        in_ds = nim in ds_by.index
        r = ds_by.loc[nim] if in_ds else None
        if in_ds:
            angk = int(r["angkatan"])
        else:
            angk = int(pa_by.loc[nim, "angkatan"][:4])
        status = "Lulus" if nim in lulus else "Aktif"
        baris = {
            "id_mahasiswa": nim, "angkatan": angk,
            "jenis_kelamin": r["jenis_kelamin"] if in_ds else "",
            "asal_daerah": r["asal_daerah"] if in_ds else "",
            "jalur_masuk": JALUR.get(r["jalur_masuk"], "") if in_ds else "",
            "semester_aktif": "", "peminatan": (lab.get(nim) or "") if status == "Lulus" else "",
            "id_dosen_pa": "", "status_mahasiswa": status,
            "jumlah_prestasi_akademik": "", "jumlah_prestasi_non_akademik": "", "aktif_organisasi": "",
            "jumlah_sks_diambil_sem1_4": angka(r["sks_kumulatif_sem4"]) if in_ds else "",
            "ip_semester_4": angka(r["ips_sem4"]) if in_ds else "",
            "ip_kumulatif_sem1_4": angka(r["ipk_sem4"]) if in_ds else "",
            "status_risiko": "",
            "sumber_data": "file nilai+PA" if in_ds and nim in pa_by.index else ("file nilai" if in_ds else "file PA"),
        }
        if status == "Aktif":
            baris["semester_aktif"] = min(max((thn_p - angk) * 2 + par_p, 1), 14)
            baris["id_dosen_pa"] = id_dosen[pa_by.loc[nim, "nama dosen"]]
        else:
            tgl = ta_by.loc[nim, "TGL"] if nim in ta_by.index else pd.NaT
            if pd.notna(tgl):
                mulai = pd.Timestamp(year=angk, month=MULAI_KULIAH[0], day=MULAI_KULIAH[1])
                thn = (tgl - mulai).days / 365.25
                alm.append({"id_mahasiswa": nim, "tahun_lulus": tgl.year,
                            "lama_studi_semester": max(1, math.ceil(thn * 2)),
                            "ipk": "", "status": "", "kesesuaian_bidang": ""})
            else:
                alm.append({"id_mahasiswa": nim, "tahun_lulus": "", "lama_studi_semester": "",
                            "ipk": "", "status": "", "kesesuaian_bidang": ""})
        mhs.append(baris)
    df_m, df_a = pd.DataFrame(mhs), pd.DataFrame(alm)

    # kapasitas PA: TIDAK ADA di data -> asumsi
    n_aktif_pa = (df_m["status_mahasiswa"] == "Aktif").sum()
    kap = a.kapasitas or math.ceil(n_aktif_pa / len(nama_pa))
    # keahlian: kurikulum -> jadwal -> fallback topik bimbingan TA
    bimb = {n: Counter() for n in nama_pa}
    for _, r in ta.iterrows():
        l = lab.get(r["NIM"])
        if not l:
            continue
        for p in re.split(r"\n", r["PEMBIMBING"])[:2]:
            i = pc.cari(p)
            if i is not None:
                bimb[nama_pa[i]][l] += 1
    drows, n_kur, n_jadwal, n_ta, n_kosong = [], 0, 0, 0, 0
    for n in nama_pa:
        if n in kur:
            k, sumber = kur[n], "keahlian: Kurikulum 2023 Lampiran B"; n_kur += 1
        elif ahli[n]:
            k, sumber = ahli[n].most_common(1)[0][0], "keahlian: MK peminatan di jadwal"; n_jadwal += 1
        elif sum(bimb[n].values()) >= 3 and bimb[n].most_common(1)[0][1] / sum(bimb[n].values()) >= 0.5:
            k, sumber = bimb[n].most_common(1)[0][0], "keahlian: mayoritas topik TA yang dibimbing (proxy)"; n_ta += 1
        else:
            k, sumber = "", "keahlian: tidak dapat ditentukan"; n_kosong += 1
        drows.append({"id_dosen": id_dosen[n], "nama_alias": n, "kelompok_keahlian": k,
                      "jabatan_fungsional": "", "jabatan_struktural": "", "kapasitas_pa": kap,
                      "sumber_data": f"{sumber}; kapasitas = ASUMSI"})
    df_d = pd.DataFrame(drows)
    P(f"dosen: keahlian dari Kurikulum {n_kur}, dari jadwal {n_jadwal}, dari topik TA {n_ta}, tidak diketahui {n_kosong}; kapasitas_pa = {kap} (ASUMSI)")

    # ------------------ nilai (melt) ------------------
    nr, c = [], 0
    for nim in df_m["id_mahasiswa"]:
        if nim not in ds_by.index:
            continue
        r = ds_by.loc[nim]
        for kol, (kode, sem) in kol2kode.items():
            v = pd.to_numeric(str(r[kol]).replace(",", "."), errors="coerce")
            if pd.notna(v):
                c += 1
                nr.append({"id_nilai": f"N{c:06d}", "id_mahasiswa": nim, "kode_mk": kode, "semester": sem,
                           "periode_akademik": "", "kelas": "", "nilai_angka": round(float(v), 2)})
    df_n = pd.DataFrame(nr)

    # ------------------ TA -> data_ta_2024_2026.xlsx ------------------
    def kanon(teks):
        out = []
        for p in str(teks).split("\n"):
            p = spasi(p)
            if not p:
                continue
            i = pc.cari(p)
            out.append(nama_pa[i] if i is not None else p)
        return "\n".join(out)
    tr = []
    ta_ok = ta[ta["NIM"].isin(termuat)]
    for k, (_, r) in enumerate(ta_ok.iterrows(), 1):
        if kosong(r["JUDUL"]):
            continue
        tr.append({"NO": k, "NIM": r["NIM"], "NAMA": "", "JUDUL": r["JUDUL"],
                   "PEMBIMBING": kanon(r["PEMBIMBING"]), "PENGUJI": kanon(r["PENGUJI"]),
                   "STATUS": r["STATUS"].strip(),
                   "TANGGAL UJIAN": r["TGL"].strftime("%Y-%m-%d") if pd.notna(r["TGL"]) else ""})
    df_t = pd.DataFrame(tr)

    # ------------------ simpan ------------------
    enc = dict(index=False, encoding="utf-8-sig")
    df_m.to_csv(os.path.join(a.out, "mahasiswa.csv"), **enc)
    df_a.to_csv(os.path.join(a.out, "alumni.csv"), **enc)
    df_d.to_csv(os.path.join(a.out, "dosen.csv"), **enc)
    df_mk.to_csv(os.path.join(a.out, "mata_kuliah.csv"), **enc)
    df_n.to_csv(os.path.join(a.out, "nilai_mahasiswa.csv"), **enc)
    with pd.ExcelWriter(os.path.join(a.out, "data_ta_2024_2026.xlsx"), engine="openpyxl") as w:
        df_t.to_excel(w, sheet_name="Data TA", index=False)

    # ------------------ laporan ------------------
    P("")
    P(f"mahasiswa.csv {len(df_m)} (Aktif {n_aktif_pa}, Lulus {len(df_a)}) | nilai {len(df_n)} baris | TA {len(df_t)} baris")
    mk_per_mhs = df_n.groupby("id_mahasiswa").size() if len(df_n) else pd.Series(dtype=int)
    P(f"mahasiswa dengan nilai: {len(mk_per_mhs)} (dari {len(df_m)}); rata-rata {mk_per_mhs.mean():.1f} MK per mahasiswa")
    lam = df_a["lama_studi_semester"].replace("", np.nan).astype(float)
    P(f"alumni dengan lama studi dari tanggal ujian: {lam.notna().sum()} / {len(df_a)}")
    tw = df_m[df_m.status_mahasiswa == "Lulus"].merge(df_a, on="id_mahasiswa")
    tw["tw"] = pd.to_numeric(tw["lama_studi_semester"], errors="coerce") <= BATAS_TEPAT_WAKTU
    P("alumni tepat waktu (<= 8 smt) per peminatan proxy: " +
      str(tw[tw.tw].peminatan.replace("", "TANPA LABEL").value_counts().to_dict()))
    P("alumni TIDAK tepat waktu per peminatan proxy: " +
      str(tw[~tw.tw].peminatan.replace("", "TANPA LABEL").value_counts().to_dict()))
    P("beban PA awal per dosen: " + str(df_m[df_m.status_mahasiswa == "Aktif"].id_dosen_pa.value_counts().sort_index().to_dict()))
    P("catatan: kode/SKS/semester MK dari Kurikulum 2023; angkatan 2018-2022 memakai kurikulum LAMA (2018-2023), kesetaraan MK diasumsikan")
    P("catatan: rumpun = peminatan (KCV/KBJ/RPL) dari CPL kurikulum; MK fondasi tidak masuk rumpun; Statistika (sem 5) tidak dimuat")
    P("catatan: ipk_akhir alumni KOSONG (tidak ada di data); status_risiko, prestasi, organisasi KOSONG")
    P("catatan: kolom golongan_ukt, status_semX, jml_mk_mengulang belum dipakai (tidak ada di skema)")
    P("catatan: dosen non-PA (penguji luar) dibiarkan apa adanya di sheet TA; pipeline akan mencatat 'dosen tidak dikenal'")
    with open(os.path.join(a.proc, "laporan_konversi.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lap))

if __name__ == "__main__":
    main()
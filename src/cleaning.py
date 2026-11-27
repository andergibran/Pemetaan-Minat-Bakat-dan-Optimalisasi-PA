"""
cleaning.py - Membaca file mentah, menyamakan nama kolom, dan membersihkan isinya.

Tugas file ini (semua aturan dibaca dari config/column_map.yaml):
  1. Mencari file di data/raw (termasuk subfolder).
  2. Mengganti nama kolom sumber -> nama kolom standar.
  3. Membersihkan: spasi, teks kosong -> NULL, ID huruf besar, pemetaan nilai,
     angka (termasuk koma desimal), tanggal -> format ISO.
  4. Membuang baris tanpa kunci dan duplikat yang persis sama.
  5. Mencatat SEMUA tindakan ke log (tidak ada perubahan diam-diam).
  6. Menyimpan hasil ke data/processed/<nama>_clean.csv

Kolom data pribadi (nama, HP) TIDAK PERNAH dibaca ke hasil: hanya kolom yang
terdaftar di column_map.yaml yang diambil.

Cara pakai:
    python src/cleaning.py            # bersihkan + simpan
    python src/cleaning.py -v         # tampilkan juga catatan INFO
Dipakai juga oleh src/validasi.py dan src/integrasi_ta.py.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]          # folder proyek (induk dari src/)
DEFAULT_CONFIG = ROOT / "config" / "column_map.yaml"

# ---------------------------------------------------------------------------
# Pengetahuan tentang kolom (jenis data). Ubah di sini bila ada kolom baru.
# ---------------------------------------------------------------------------
ID_COLS = {"id_mahasiswa", "id_dosen", "id_dosen_pa", "kode_mk", "id_nilai"}
INT_COLS = {
    "angkatan", "semester_aktif", "aktif_organisasi", "jumlah_prestasi_akademik",
    "jumlah_prestasi_non_akademik", "jumlah_sks_diambil_sem1_4", "status_risiko",
    "tahun_lulus", "lama_studi_semester", "lulus_tepat_waktu", "sks",
    "semester_kurikulum", "semester", "periode_akademik", "kapasitas_pa",
    "angkatan_sheet",
}
FLOAT_COLS = {"ip_semester_4", "ip_kumulatif_sem1_4", "ipk_akhir", "nilai_angka"}
LONGTEXT_COLS = {"abstrak", "keterangan"}            # hanya di-strip, spasi dalam dibiarkan

# Kunci utama tiap sumber (baris tanpa kunci dibuang)
PRIMARY_KEYS = {
    "mahasiswa": ["id_mahasiswa"], "alumni": ["id_mahasiswa"], "dosen": ["id_dosen"],
    "mata_kuliah": ["kode_mk"], "nilai": ["id_nilai"],
    "arsip_ta_2026": ["id_mahasiswa"], "daftar_ta_2020_2022": ["id_mahasiswa"],
    "data_ta_2024_2026": ["id_mahasiswa"],
}

# Kolom yang TIDAK dimuat ke database, tetapi dibaca sebentar untuk cek silang
# (dipakai validasi.py). Hanya kolom non-pribadi.
CROSSCHECK_COLUMNS = {
    "mahasiswa": ["ipk_akhir"],
    "alumni": ["angkatan", "peminatan", "kabupaten_asal", "lulus_tepat_waktu"],
    "nilai": ["nilai_huruf"],
}

SOURCE_GROUPS = ("sources", "ta_sources")           # bagian di column_map.yaml yang berisi sumber


# ---------------------------------------------------------------------------
# Log: semua tindakan & temuan dicatat di sini
# ---------------------------------------------------------------------------
@dataclass
class Entry:
    level: str          # INFO / WARNING / ERROR
    area: str           # nama tabel/sumber atau kategori cek
    pesan: str
    kolom: str = ""
    jumlah: int | None = None
    contoh: str = ""


@dataclass
class Log:
    entries: list = field(default_factory=list)

    def add(self, level, area, pesan, kolom="", jumlah=None, contoh=None):
        if contoh is not None and not isinstance(contoh, str):
            contoh = ", ".join(str(x) for x in list(contoh)[:5])
        self.entries.append(Entry(level, area, pesan, kolom, jumlah, contoh or ""))

    def count(self, level):
        return sum(1 for e in self.entries if e.level == level)

    def to_df(self):
        return pd.DataFrame([e.__dict__ for e in self.entries],
                            columns=["level", "area", "kolom", "pesan", "jumlah", "contoh"])


# ---------------------------------------------------------------------------
# Config & file
# ---------------------------------------------------------------------------
def load_config(path=None):
    path = Path(path) if path else DEFAULT_CONFIG
    if not path.exists():
        sys.exit(f"[ERROR] File konfigurasi tidak ditemukan: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve(cfg, key):
    """Ubah path relatif di config menjadi path absolut dari folder proyek."""
    p = Path(cfg["paths"][key])
    return p if p.is_absolute() else ROOT / p


def find_file(cfg, filename):
    """Cari file di raw_dir (dan subfolder bila search_subfolders = true)."""
    raw_dir = resolve(cfg, "raw_dir")
    direct = raw_dir / filename
    if direct.exists():
        return direct, None
    if cfg["paths"].get("search_subfolders", True) and raw_dir.exists():
        hits = [p for p in raw_dir.rglob("*")
                if p.is_file() and p.name.lower() == filename.lower()]
        if hits:
            hits.sort(key=lambda p: len(p.parts))
            warn = f"ada {len(hits)} file bernama sama, dipakai: {hits[0]}" if len(hits) > 1 else None
            return hits[0], warn
    return None, None


def _norm_header(h):
    return re.sub(r"\s+", " ", str(h)).strip()


def split_multi(value, sep="\n"):
    """Pecah sel berisi beberapa nama (mis. pembimbing) menjadi list. NULL -> []."""
    if value is None or (isinstance(value, float) and np.isnan(value)) or pd.isna(value):
        return []
    return [p.strip() for p in str(value).split(sep) if p.strip()]


# ---------------------------------------------------------------------------
# Membaca file mentah (semua sebagai teks/objek apa adanya)
# ---------------------------------------------------------------------------
def read_raw(path, scfg, cfg, log, name):
    if scfg["type"] == "csv":
        opts = cfg.get("csv_options", {})
        enc, sep = opts.get("encoding", "utf-8-sig"), opts.get("delimiter", ",")
        for e in dict.fromkeys([enc, "utf-8-sig", "utf-8", "latin-1"]):
            try:
                df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=e, sep=sep)
                if e != enc:
                    log.add("WARNING", name, f"encoding {enc} gagal, file dibaca dengan {e}")
                break
            except UnicodeDecodeError:
                continue
        else:
            log.add("ERROR", name, "file tidak bisa dibaca (masalah encoding)")
            return None
        df.columns = [_norm_header(c) for c in df.columns]
        return df

    # Excel
    wanted = scfg.get("sheets", "all")
    try:
        sheets = pd.read_excel(path, sheet_name=None, dtype=object)
    except Exception as ex:                                   # file rusak / terkunci
        log.add("ERROR", name, f"file Excel tidak bisa dibaca: {ex}")
        return None
    if wanted != "all":
        for s in wanted:
            if s not in sheets:
                log.add("ERROR", name, f"sheet '{s}' tidak ditemukan (ada: {list(sheets)})")
        sheets = {k: v for k, v in sheets.items() if k in wanted}
    frames = []
    sheet_col = scfg.get("sheet_name_as")
    for sname, sdf in sheets.items():
        sdf.columns = [_norm_header(c) for c in sdf.columns]
        sdf = sdf.dropna(how="all")
        if sdf.empty:
            if scfg.get("skip_empty_sheets", True):
                log.add("INFO", name, f"sheet '{sname}' kosong, dilewati")
                continue
        if sheet_col:
            sdf = sdf.assign(**{"__sheet__": str(sname)})
        frames.append(sdf)
    if not frames:
        log.add("ERROR", name, "tidak ada sheet berisi data")
        return None
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# Pembersihan nilai per sel
# ---------------------------------------------------------------------------
def _clean_cell(v, col, null_set, collapse, multi):
    """Return (nilai_baru, jenis) ; jenis: 'sama' | 'rapikan' | 'kosong'."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan, "sama"
    if isinstance(v, (datetime, pd.Timestamp)):
        return v, "sama"
    if isinstance(v, (int, np.integer)):
        return str(v), "sama"
    if isinstance(v, (float, np.floating)):
        return (str(int(v)) if float(v).is_integer() else str(v)), "sama"
    s = str(v)
    if multi:                                     # sel berisi beberapa baris/nama
        parts = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"[\r\n]+", s)]
        parts = [p for p in parts if p and p.lower() not in null_set]
        new = "\n".join(parts)
    else:
        new = s.strip()
        if collapse and col not in LONGTEXT_COLS:
            new = re.sub(r"\s+", " ", new)
    if new == "" or new.lower() in null_set:
        return np.nan, ("kosong" if s != "" else "sama")
    return new, ("rapikan" if new != s else "sama")


def _clean_text_columns(df, tabel, cfg, log, multi_cols):
    cl = cfg["cleaning"]
    null_set = {t.lower() for t in cl.get("null_tokens", [])}
    collapse = cl.get("collapse_inner_spaces", True)
    strip = cl.get("strip_whitespace", True)
    for col in df.columns:
        multi = col in multi_cols
        res = [_clean_cell(v, col, null_set, collapse, multi) if strip else (v, "sama")
               for v in df[col].tolist()]
        new = [r[0] for r in res]
        n_trim = sum(1 for r in res if r[1] == "rapikan")
        n_null = sum(1 for r in res if r[1] == "kosong")
        df[col] = pd.Series(new, index=df.index, dtype=object)
        if n_trim:
            log.add("INFO", tabel, "spasi berlebih dirapikan", col, n_trim)
        if n_null:
            log.add("INFO", tabel, "teks penanda kosong ('-', 'NULL', dll) diubah jadi NULL", col, n_null)

        if col in ID_COLS and cl.get("id_uppercase", True):
            before = df[col].copy()
            df[col] = df[col].map(lambda x: re.sub(r"\s+", "", x).upper() if isinstance(x, str) else x)
            changed = int(((before != df[col]) & before.notna()).sum())
            if changed:
                log.add("INFO", tabel, "ID dinormalkan (huruf besar, tanpa spasi)", col, changed)
    return df


def _apply_value_maps(df, tabel, cfg, log):
    for col, mapping in (cfg["cleaning"].get("value_maps") or {}).items():
        if col not in df.columns:
            continue
        lower_map = {str(k).lower(): v for k, v in mapping.items()}

        def conv(x, lm=lower_map):
            if isinstance(x, str) and x.lower() in lm:
                new = lm[x.lower()]
                return np.nan if new is None else new
            return x
        before = df[col].copy()
        df[col] = df[col].map(conv)
        changed = int((~((before == df[col]) | (before.isna() & df[col].isna()))).sum())
        if changed:
            log.add("INFO", tabel, "nilai diseragamkan lewat value_maps", col, changed)
    return df


def _to_numbers(df, tabel, log):
    for col in df.columns:
        if col not in INT_COLS and col not in FLOAT_COLS:
            continue
        s = df[col]
        n_comma = int(s.map(lambda v: isinstance(v, str) and "," in v and "." not in v).sum())
        s2 = s.map(lambda v: v.replace(",", ".") if isinstance(v, str) and "," in v and "." not in v else v)
        num = pd.to_numeric(s2, errors="coerce")
        bad = num.isna() & s.notna()
        if col in INT_COLS:
            frac = num.notna() & ((num % 1) != 0)
            bad = bad | frac
            num = num.where(~frac)
            num = num.astype("Int64")
        if n_comma:
            log.add("INFO", tabel, "koma desimal diubah jadi titik", col, n_comma)
        if bad.any():
            log.add("WARNING", tabel, "nilai bukan angka valid, diubah jadi NULL", col,
                    int(bad.sum()), s[bad].astype(str).unique()[:5])
        df[col] = num
    return df


_ALT_DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H.%M",
                     "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"]


def _parse_dates(df, tabel, scfg, log):
    for col, fmt in (scfg.get("date_formats") or {}).items():
        if col not in df.columns:
            continue
        out_fmt = "%Y-%m-%d %H:%M" if "%H" in fmt else "%Y-%m-%d"
        n_alt, bad = 0, []

        def conv(v):
            nonlocal n_alt
            if v is None or (isinstance(v, float) and np.isnan(v)):
                return np.nan
            if isinstance(v, (datetime, pd.Timestamp)):
                return v.strftime(out_fmt)
            for i, f in enumerate([fmt] + _ALT_DATE_FORMATS):
                try:
                    d = datetime.strptime(str(v), f)
                    if i > 0:
                        n_alt += 1
                    return d.strftime(out_fmt)
                except ValueError:
                    continue
            bad.append(str(v))
            return np.nan
        df[col] = df[col].map(conv)
        if n_alt:
            log.add("WARNING", tabel, f"format tanggal tidak sama dengan config ('{fmt}'), dibaca dengan format lain",
                    col, n_alt)
        if bad:
            log.add("WARNING", tabel, "tanggal tidak terbaca, diubah jadi NULL", col, len(bad), bad[:5])
    return df


# ---------------------------------------------------------------------------
# Satu sumber: baca -> standarkan nama kolom -> bersihkan
# ---------------------------------------------------------------------------
def clean_source(name, scfg, cfg, log):
    """Return (df_bersih, extras) atau (None, None) bila sumber tidak bisa dipakai."""
    path, warn = find_file(cfg, scfg["file"])
    if path is None:
        log.add("ERROR", name, f"file '{scfg['file']}' tidak ditemukan di {resolve(cfg, 'raw_dir')}")
        return None, None
    if warn:
        log.add("WARNING", name, warn)
    raw = read_raw(path, scfg, cfg, log, name)
    if raw is None:
        return None, None
    n_raw = len(raw)

    # --- cocokkan nama kolom (tidak peka huruf besar/kecil) ---
    lookup = {c.lower(): c for c in raw.columns}
    data, missing_req, missing_opt, used = {}, [], [], set()
    for std, spec in scfg["columns"].items():
        src = spec["source"]
        real = lookup.get(_norm_header(src).lower())
        if real is None:
            (missing_req if spec.get("required") else missing_opt).append(f"{std} (sumber: '{src}')")
            continue
        data[std] = raw[real]
        used.add(real.lower())
    if missing_req:
        log.add("ERROR", name, "kolom WAJIB tidak ditemukan di file sumber", jumlah=len(missing_req),
                contoh="; ".join(missing_req))
        log.add("ERROR", name, f"kolom yang ada di file: {list(raw.columns)}")
        return None, None
    if missing_opt:
        log.add("WARNING", name, "kolom opsional tidak ada di file sumber (diisi NULL)",
                jumlah=len(missing_opt), contoh="; ".join(missing_opt))
    df = pd.DataFrame(data, index=raw.index)
    for std in scfg["columns"]:
        if std not in df.columns:
            df[std] = np.nan
    if scfg.get("sheet_name_as") and "__sheet__" in raw.columns:
        df[scfg["sheet_name_as"]] = raw["__sheet__"]

    # --- kolom untuk cek silang (hanya yang non-pribadi) ---
    ex = pd.DataFrame(index=raw.index)
    for c in CROSSCHECK_COLUMNS.get(name, []):
        real = lookup.get(c.lower())
        if real is not None:
            ex[c] = raw[real]
            used.add(real.lower())

    # --- kolom sumber yang tidak dikenal config ---
    known_drop = {_norm_header(c).lower() for c in scfg.get("drop_columns", [])}
    unmapped = [c for c in raw.columns if c.lower() not in used and c.lower() not in known_drop
                and c != "__sheet__"]
    if unmapped:
        log.add("INFO", name, "kolom di file sumber tidak terdaftar di column_map.yaml (diabaikan)",
                jumlah=len(unmapped), contoh=unmapped)

    # --- pembersihan ---
    multi_cols = set((scfg.get("multi_value_split") or {}).keys())
    both = pd.concat([df, ex], axis=1)
    both = _clean_text_columns(both, name, cfg, log, multi_cols)
    both = _apply_value_maps(both, name, cfg, log)
    both = _to_numbers(both, name, log)
    both = _parse_dates(both, name, scfg, log)
    df, ex = both[list(df.columns)], both[list(ex.columns)]

    # --- kunci & duplikat ---
    pk = PRIMARY_KEYS.get(name, [])
    if pk:
        no_key = df[pk].isna().any(axis=1)
        if no_key.any():
            log.add("WARNING", name, "baris tanpa kunci dibuang", ",".join(pk), int(no_key.sum()))
            df, ex = df[~no_key], ex.loc[df.index[~no_key]]
    dup_exact = df.duplicated(keep="first")
    if dup_exact.any():
        log.add("WARNING", name, "baris duplikat persis dibuang (dipertahankan 1)", jumlah=int(dup_exact.sum()),
                contoh=df.loc[dup_exact, pk[0]].tolist() if pk else None)
        df, ex = df[~dup_exact], ex.loc[df.index[~dup_exact]]
    if pk:
        dup_key = df.duplicated(pk, keep=False)
        if dup_key.any():
            log.add("WARNING", name, "kunci sama tetapi isi beda (TIDAK dibuang, harus diputuskan manusia)",
                    ",".join(pk), int(dup_key.sum()), df.loc[dup_key, pk[0]].unique().tolist())

    df = df.reset_index(drop=True)
    ex = pd.concat([df[pk].reset_index(drop=True), ex.reset_index(drop=True)], axis=1) if len(ex.columns) else None
    log.add("INFO", name, f"selesai: {n_raw} baris mentah -> {len(df)} baris bersih, {len(df.columns)} kolom")
    return df, ex


# ---------------------------------------------------------------------------
# Jalankan semua sumber
# ---------------------------------------------------------------------------
def run_cleaning(cfg, save=True):
    """Return (data, extras, log). data[nama] = DataFrame bersih."""
    log = Log()
    data, extras = {}, {}
    for group in SOURCE_GROUPS:
        for name, scfg in (cfg.get(group) or {}).items():
            if not isinstance(scfg, dict) or "file" not in scfg:
                continue
            df, ex = clean_source(name, scfg, cfg, log)
            if df is not None:
                data[name] = df
                if ex is not None:
                    extras[name] = ex
    if save:
        out = resolve(cfg, "processed_dir")
        out.mkdir(parents=True, exist_ok=True)
        for name, df in data.items():
            df.to_csv(out / f"{name}_clean.csv", index=False, encoding="utf-8-sig")
        log.to_df().to_csv(out / "log_cleaning.csv", index=False, encoding="utf-8-sig")
    return data, extras, log


def print_log(log, verbose=False, only=None):
    shown = ("INFO", "WARNING", "ERROR") if verbose else ("WARNING", "ERROR")
    for e in log.entries:
        if e.level not in shown or (only and e.level not in only):
            continue
        k = f" [{e.kolom}]" if e.kolom else ""
        j = f" ({e.jumlah}x)" if e.jumlah is not None else ""
        c = f" -> contoh: {e.contoh}" if e.contoh else ""
        print(f"  [{e.level:7}] {e.area}{k}: {e.pesan}{j}{c}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Bersihkan data mentah -> data/processed/")
    ap.add_argument("--config", default=None, help="path column_map.yaml (default: config/column_map.yaml)")
    ap.add_argument("-v", "--verbose", action="store_true", help="tampilkan juga catatan INFO")
    args = ap.parse_args()

    cfg = load_config(args.config)
    print("== CLEANING ==")
    data, _, log = run_cleaning(cfg, save=True)
    print(f"\nSumber berhasil dibersihkan: {len(data)}")
    for name, df in data.items():
        print(f"  {name:22} {len(df):>6} baris x {len(df.columns):>2} kolom")
    print(f"\nCatatan: {log.count('ERROR')} ERROR, {log.count('WARNING')} WARNING, {log.count('INFO')} INFO")
    print_log(log, args.verbose)
    print(f"\nHasil disimpan di: {resolve(cfg, 'processed_dir')}")
    sys.exit(1 if log.count("ERROR") else 0)


if __name__ == "__main__":
    main()
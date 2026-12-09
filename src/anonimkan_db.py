"""
anonimkan_db.py - Buat SALINAN database yang NIM dan nama dosennya diganti kode acak.
db/akademik.db yang asli TIDAK diubah.

Pakai (dari folder proyek):
    python src/anonimkan_db.py
"""
from __future__ import annotations

import argparse
import hashlib
import secrets
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABEL_MHS = ["mahasiswa", "mahasiswa_aktif", "alumni", "nilai", "riwayat_ta"]


def _path(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def _ada(con, tabel):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tabel,)).fetchone() is not None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="db/akademik.db")
    ap.add_argument("--out", default="db/akademik_anon.db")
    ap.add_argument("--peta", default="data/processed/peta_id_anonim.csv")
    a = ap.parse_args()
    src, out, peta_path = _path(a.db), _path(a.out), _path(a.peta)
    if not src.exists():
        sys.exit(f"[ERROR] database tidak ditemukan: {src}")
    if src.resolve() == out.resolve():
        sys.exit("[ERROR] --out tidak boleh sama dengan --db")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()

    s = sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)
    d = sqlite3.connect(out)
    s.backup(d)
    s.close()

    ids = [r[0] for r in d.execute("SELECT id_mahasiswa FROM mahasiswa")]
    salt = secrets.token_hex(16)
    peta = {i: "S" + hashlib.sha256((salt + i).encode()).hexdigest()[:8].upper() for i in ids}
    if len(set(peta.values())) != len(peta):
        d.close(); out.unlink()
        sys.exit("[ERROR] tabrakan kode acak, jalankan ulang")
    dosen_lama = d.execute("SELECT id_dosen, nama_alias FROM dosen").fetchall() if _ada(d, "dosen") else []

    d.execute("PRAGMA foreign_keys = OFF")
    d.execute("BEGIN")
    d.execute("CREATE TEMP TABLE peta (lama TEXT PRIMARY KEY, baru TEXT)")
    d.executemany("INSERT INTO peta VALUES (?, ?)", peta.items())
    for t in TABEL_MHS:
        if _ada(d, t):
            d.execute(f"UPDATE {t} SET id_mahasiswa = (SELECT baru FROM peta WHERE lama = {t}.id_mahasiswa)")
    if dosen_lama:
        d.execute("UPDATE dosen SET nama_alias = 'Dosen ' || substr(id_dosen, 2)")
    if _ada(d, "riwayat_ta"):
        d.execute("UPDATE riwayat_ta SET judul = 'Judul disembunyikan', kata_kunci = NULL, abstrak = NULL")
    d.commit()

    rusak = d.execute("PRAGMA foreign_key_check").fetchall()
    d.execute("DROP TABLE IF EXISTS temp.peta")
    d.execute("VACUUM")
    d.close()

    isi = out.read_bytes()
    sisa_nim = sum(1 for i in ids if i.encode() in isi)
    sisa_dosen = sum(1 for _, n in dosen_lama if n and n.encode() in isi)

    peta_path.parent.mkdir(parents=True, exist_ok=True)
    with open(peta_path, "w", encoding="utf-8-sig") as f:
        f.write("kode_lama,kode_baru\n")
        for k, v in peta.items():
            f.write(f"{k},{v}\n")

    print("== ANONIMISASI SELESAI ==")
    print(f"salinan: {out}  ({out.stat().st_size / 1024:.0f} KB)")
    print(f"mahasiswa dikodekan: {len(peta)} | dosen diganti alias: {len(dosen_lama)}")
    print(f"pelanggaran relasi setelah penggantian: {len(rusak)}")
    print(f"NIM asli yang masih ada di file: {sisa_nim} | nama dosen asli yang masih ada: {sisa_dosen}")
    if rusak or sisa_nim or sisa_dosen:
        print("PERINGATAN: ada yang tersisa. JANGAN bagikan file ini.")
        sys.exit(1)
    print(f"peta kode (berisi NIM asli, jangan dibagikan): {peta_path}")


if __name__ == "__main__":
    main()
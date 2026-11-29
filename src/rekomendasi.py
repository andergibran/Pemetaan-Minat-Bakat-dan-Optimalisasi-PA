"""
rekomendasi.py - Rekomendasi peminatan dan MK pilihan (Topik 3, bagian C).

Cara pakai (terminal, dari folder proyek):
    python src/rekomendasi.py                 # evaluasi, contoh hasil, dan simpan CSV ke data/
    python src/rekomendasi.py --id M0005      # detail satu mahasiswa
Cara pakai (dari kode / backend):
    from src.rekomendasi import Rekomendasi
    r = Rekomendasi()                         # muat sekali saat aplikasi start
    r.rekomendasikan("M0005")                 # -> dict
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "db" / "akademik_dummy.db"
DEFAULT_CSV_OUT = ROOT / "data" / "hasil_rekomendasi_mahasiswa_aktif.csv"

PEMINATAN = ["KCV", "KBJ", "RPL"]
AMBANG_SELISIH = 0.10  # selisih skor peringkat 1 dan 2 di bawah ini = "hampir sama"


class MahasiswaTidakDitemukan(KeyError):
    """ID mahasiswa tidak ada di database (backend: ubah jadi HTTP 404)."""


def _cari_db(db_path: str | Path | None = None) -> Path:
    p = Path(db_path) if db_path else DEFAULT_DB
    if not p.exists():
        raise FileNotFoundError(f"Database tidak ditemukan: {p}")
    return p


def _buka_db(db_path: str | Path | None = None) -> sqlite3.Connection:
    p = _cari_db(db_path)
    return sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)


def _hitung_profil(con: sqlite3.Connection) -> pd.DataFrame:
    """Profil 5 rumpun per mahasiswa dalam z-score (sinkron dengan StandardScaler Modul A-B)."""
    df = pd.read_sql_query(
        """
        SELECT id_mahasiswa, nama_rumpun, rata_nilai
        FROM v_profil_rumpun_sem1_4
        ORDER BY id_mahasiswa, nama_rumpun
        """,
        con,
    )
    df_profil = df.pivot(
        index="id_mahasiswa",
        columns="nama_rumpun",
        values="rata_nilai",
    )
    scaler = StandardScaler()
    z_values = scaler.fit_transform(df_profil.values)
    return pd.DataFrame(z_values, index=df_profil.index, columns=df_profil.columns)


def _cosine(v: np.ndarray, matriks: np.ndarray) -> np.ndarray:
    """Cosine similarity vektor v terhadap tiap baris matriks. Vektor nol -> skor 0."""
    nv = np.linalg.norm(v)
    nm = np.linalg.norm(matriks, axis=1)
    pembagi = nv * nm
    hasil = np.zeros(len(matriks))
    ok = pembagi > 0
    hasil[ok] = matriks[ok] @ v / pembagi[ok]
    return hasil


class Rekomendasi:
    def __init__(self, db_path: str | Path | None = None, ipk_min: float | None = None):
        """
        db_path : path database (default: db/akademik_dummy.db)
        ipk_min : opsional, hanya alumni ber-IPK >= nilai ini yang jadi acuan ("berprestasi")
        """
        con = _buka_db(db_path)
        try:
            self.z = _hitung_profil(con)
            self.rumpun = list(self.z.columns)
            self.mhs = pd.read_sql_query(
                "SELECT m.id_mahasiswa, m.status_mahasiswa, m.angkatan, m.peminatan, a.semester_aktif "
                "FROM mahasiswa m LEFT JOIN mahasiswa_aktif a ON a.id_mahasiswa = m.id_mahasiswa",
                con,
            ).set_index("id_mahasiswa")
            self.alumni = pd.read_sql_query("SELECT * FROM v_alumni_lengkap", con).set_index("id_mahasiswa")
            self.katalog = pd.read_sql_query(
                "SELECT kode_mk, nama_mk, sks, semester_kurikulum, peminatan_mk AS peminatan "
                "FROM mata_kuliah WHERE jenis_mk = 'Peminatan' ORDER BY semester_kurikulum, kode_mk",
                con,
            )
            nama = pd.read_sql_query("SELECT kode_peminatan, nama_peminatan FROM peminatan", con)
        finally:
            con.close()

        self.nama_peminatan = {
            r.kode_peminatan: (r.nama_peminatan or r.kode_peminatan) for r in nama.itertuples()
        }

        # --- himpunan acuan: alumni tepat waktu yang punya peminatan ---
        a = self.alumni
        ok = (a["lulus_tepat_waktu"] == 1) & a["peminatan"].notna() & a.index.isin(self.z.index)
        if ipk_min is not None:
            ok &= a["ipk_akhir"] >= ipk_min
        self.acuan_ids = list(a.index[ok])
        ref = self.z.loc[self.acuan_ids]
        pem = a.loc[self.acuan_ids, "peminatan"]
        self._S = np.vstack([ref[pem == p].sum().values for p in PEMINATAN])
        self._N = np.array([(pem == p).sum() for p in PEMINATAN], dtype=float)
        if (self._N == 0).any():
            raise ValueError(f"Himpunan acuan kosong untuk: {[p for p, n in zip(PEMINATAN, self._N) if n == 0]}")

    # ------------------------------------------------------------------ inti
    def profil_acuan(self) -> pd.DataFrame:
        """Rata-rata profil z-score alumni berprestasi per peminatan (3 baris x 5 rumpun)."""
        return pd.DataFrame(self._S / self._N[:, None], index=PEMINATAN, columns=self.rumpun)

    def _skor(self, id_mhs: str) -> np.ndarray:
        """Skor cosine ke KCV, KBJ, RPL. Bila mahasiswa sendiri anggota acuan, ia dikeluarkan (leave-one-out)."""
        zv = self.z.loc[id_mhs].values
        S, N = self._S.copy(), self._N.copy()
        if id_mhs in self.alumni.index and id_mhs in set(self.acuan_ids):
            i = PEMINATAN.index(self.alumni.at[id_mhs, "peminatan"])
            S[i] -= zv
            N[i] -= 1
        N = np.where(N == 0, np.nan, N)
        return _cosine(zv, S / N[:, None])

    def _mk_pilihan(self, peminatan: str, semester: int | None) -> list[dict]:
        k = self.katalog[self.katalog["peminatan"] == peminatan]
        if semester is not None and not pd.isna(semester):
            k = k[k["semester_kurikulum"] >= semester]
        return k[["kode_mk", "nama_mk", "sks", "semester_kurikulum"]].to_dict("records")

    def _buat_alasan(self, zrow: pd.Series, utama: str) -> tuple[str, bool]:
        acuan = self.profil_acuan().loc[utama]
        kontribusi = (zrow * acuan)[(zrow > 0) & (acuan > 0)].sort_values(ascending=False)
        kuat = list(kontribusi.index[:2])
        di_bawah_rata = bool((zrow <= 0).all())
        if kuat:
            bagian = " dan ".join(f"{r} (z={zrow[r]:+.2f})" for r in kuat)
            alasan = (
                f"Profil nilai paling dekat dengan alumni {utama} yang lulus tepat waktu. "
                f"Kekuatan yang sesuai: {bagian}."
            )
        else:
            alasan = (
                f"Pola profil nilai paling mirip dengan alumni {utama} yang lulus tepat waktu, "
                f"tetapi tidak ada rumpun yang menonjol di atas rata-rata angkatan."
            )
        return alasan, di_bawah_rata

    def rekomendasikan(self, id_mahasiswa: str) -> dict:
        """Rekomendasi lengkap untuk SATU mahasiswa (dict siap dikirim backend sebagai JSON)."""
        id_mahasiswa = str(id_mahasiswa).strip().upper()
        if id_mahasiswa not in self.z.index or id_mahasiswa not in self.mhs.index:
            raise MahasiswaTidakDitemukan(
                f"Mahasiswa '{id_mahasiswa}' tidak ditemukan atau belum punya nilai semester 1-4."
            )
        skor = self._skor(id_mahasiswa)
        urut = np.argsort(-skor)
        utama, cadangan = PEMINATAN[urut[0]], PEMINATAN[urut[1]]
        selisih = float(skor[urut[0]] - skor[urut[1]])

        m = self.mhs.loc[id_mahasiswa]
        semester = None if pd.isna(m["semester_aktif"]) else int(m["semester_aktif"])
        saat_ini = None if pd.isna(m["peminatan"]) else m["peminatan"]
        zrow = self.z.loc[id_mahasiswa]
        alasan, di_bawah_rata = self._buat_alasan(zrow, utama)

        catatan = []
        if selisih < AMBANG_SELISIH:
            catatan.append(f"Skor {utama} dan {cadangan} hampir sama (selisih {selisih:.2f}); pertimbangkan keduanya.")
        if di_bawah_rata:
            catatan.append(
                "Nilai berada di bawah rata-rata angkatan pada semua rumpun; rekomendasi menunjukkan pola yang relatif "
                "paling cocok dari tiga pilihan, bukan kekuatan tertentu."
            )
        if saat_ini is None and m["status_mahasiswa"] == "Aktif":
            catatan.append("Mahasiswa belum memilih peminatan.")
        mk = self._mk_pilihan(utama, semester)
        if not mk:
            catatan.append(f"Belum ada MK pilihan {utama} untuk semester ini di katalog.")

        return {
            "id_mahasiswa": id_mahasiswa,
            "status": m["status_mahasiswa"],
            "semester_aktif": semester,
            "peminatan_saat_ini": saat_ini,
            "rekomendasi": utama,
            "rekomendasi_nama": self.nama_peminatan.get(utama, utama),
            "cadangan": cadangan,
            "skor": {PEMINATAN[i]: round(float(skor[i]), 4) for i in urut},
            "selisih_skor": round(selisih, 4),
            "sesuai_pilihan": None if saat_ini is None else bool(saat_ini == utama),
            "alasan": alasan,
            "profil_z": {r: round(float(zrow[r]), 3) for r in self.rumpun},
            "mk_pilihan": mk,
            "catatan": catatan,
            "pesan": "Rekomendasi ini bahan pertimbangan dosen PA, bukan keputusan.",
        }

    # ------------------------------------------------------------ banyak sekaligus
    def semua(self, status: str | None = "Aktif") -> pd.DataFrame:
        """Ringkasan rekomendasi untuk banyak mahasiswa."""
        ids = [
            i
            for i in self.mhs.index
            if i in self.z.index and (status is None or self.mhs.at[i, "status_mahasiswa"] == status)
        ]
        baris = []
        for i in ids:
            skor = self._skor(i)
            urut = np.argsort(-skor)
            utama, cadangan = PEMINATAN[urut[0]], PEMINATAN[urut[1]]
            m = self.mhs.loc[i]
            semester = None if pd.isna(m["semester_aktif"]) else int(m["semester_aktif"])
            saat_ini = None if pd.isna(m["peminatan"]) else m["peminatan"]
            zrow = self.z.loc[i]
            alasan, _ = self._buat_alasan(zrow, utama)

            baris.append(
                {
                    "id_mahasiswa": i,
                    "status": m["status_mahasiswa"],
                    "semester_aktif": semester,
                    "peminatan_saat_ini": saat_ini,
                    "rekomendasi": utama,
                    "cadangan": cadangan,
                    **{f"skor_{p}": round(float(skor[k]), 4) for k, p in enumerate(PEMINATAN)},
                    "selisih_skor": round(float(skor[urut[0]] - skor[urut[1]]), 4),
                    "sesuai_pilihan": None if saat_ini is None else (saat_ini == utama),
                    "alasan": alasan,
                }
            )
        return pd.DataFrame(baris)

    # ------------------------------------------------------------------ evaluasi
    def evaluasi(self) -> dict:
        """Ukuran keberhasilan Modul C: kesesuaian rekomendasi dengan pilihan alumni berprestasi (leave-one-out)."""

        def hitung(ids):
            nyata, top1, top2 = [], [], []
            for i in ids:
                skor = self._skor(i)
                urut = np.argsort(-skor)
                nyata.append(self.alumni.at[i, "peminatan"])
                top1.append(PEMINATAN[urut[0]])
                top2.append([PEMINATAN[urut[0]], PEMINATAN[urut[1]]])
            nyata, top1 = pd.Series(nyata), pd.Series(top1)
            return {
                "n": len(ids),
                "akurasi_top1": float((nyata == top1).mean()),
                "akurasi_top2": float(np.mean([n in t for n, t in zip(nyata, top2)])),
                "baseline_acak": 1 / len(PEMINATAN),
                "baseline_mayoritas": float(nyata.value_counts(normalize=True).max()),
                "konfusi": pd.crosstab(nyata.rename("pilihan_alumni"), top1.rename("rekomendasi")).reindex(
                    index=PEMINATAN, columns=PEMINATAN, fill_value=0
                ),
            }

        semua_alumni = [
            i for i in self.alumni.index if i in self.z.index and pd.notna(self.alumni.at[i, "peminatan"])
        ]
        hasil = {"berprestasi": hitung(self.acuan_ids), "semua_alumni": hitung(semua_alumni)}
        df = self.semua("Aktif")
        sudah = df[df["peminatan_saat_ini"].notna()]
        hasil["aktif_sudah_memilih"] = {
            "n": len(sudah),
            "kesesuaian": float((sudah["rekomendasi"] == sudah["peminatan_saat_ini"]).mean()),
        }
        hasil["aktif_belum_memilih"] = int(df["peminatan_saat_ini"].isna().sum())
        return hasil


# =============================================================================
def _cetak_evaluasi(r: Rekomendasi):
    e = r.evaluasi()
    print("=== EVALUASI (leave-one-out) ===")
    for kunci, judul in (
        ("berprestasi", "Alumni berprestasi (lulus tepat waktu) -> ukuran utama dokumen"),
        ("semua_alumni", "Semua alumni"),
    ):
        x = e[kunci]
        print(f"\n{judul}: n={x['n']}")
        print(
            f"  Akurasi top-1 : {x['akurasi_top1']:.1%}   "
            f"(acak = {x['baseline_acak']:.1%}, tebak peminatan terbanyak = {x['baseline_mayoritas']:.1%})"
        )
        print(f"  Akurasi top-2 : {x['akurasi_top2']:.1%}")
        if kunci == "berprestasi":
            print("  Matriks (baris = pilihan alumni, kolom = rekomendasi):")
            print("   " + x["konfusi"].to_string().replace("\n", "\n   "))
    a = e["aktif_sudah_memilih"]
    print(f"\nMahasiswa aktif yang sudah memilih: n={a['n']}, rekomendasi sama dengan pilihannya {a['kesesuaian']:.1%}")
    print(f"Mahasiswa aktif BELUM memilih (sasaran rekomendasi): {e['aktif_belum_memilih']}")
    print("\nCATATAN: pada data dummy, hubungan nilai-peminatan dibuat lemah-menengah. Angka ini hanya menguji")
    print("bahwa kode berjalan, BUKAN bukti kualitas sistem pada data asli.")


def _cetak_satu(h: dict):
    print(
        f"\nMahasiswa {h['id_mahasiswa']} ({h['status']}, semester {h['semester_aktif']}, "
        f"peminatan saat ini: {h['peminatan_saat_ini']})"
    )
    print(f"  Rekomendasi : {h['rekomendasi']} - {h['rekomendasi_nama']}   | cadangan: {h['cadangan']}")
    print(f"  Skor        : {h['skor']}   (selisih {h['selisih_skor']})")
    print(f"  Alasan      : {h['alasan']}")
    print(f"  Profil z    : {h['profil_z']}")
    mk = ", ".join(f"{m['nama_mk']} (sem {m['semester_kurikulum']})" for m in h["mk_pilihan"]) or "-"
    print(f"  MK pilihan  : {mk}")
    for c in h["catatan"]:
        print(f"  Catatan     : {c}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Rekomendasi peminatan dan MK pilihan")
    ap.add_argument("--db", default=None, help="path database (default: db/akademik_dummy.db)")
    ap.add_argument("--id", default=None, help="tampilkan rekomendasi satu mahasiswa")
    ap.add_argument("--ipk-min", type=float, default=None, help="hanya alumni IPK >= nilai ini jadi acuan")
    ap.add_argument("--out", default=str(DEFAULT_CSV_OUT), help="path output CSV hasil rekomendasi")
    args = ap.parse_args()

    r = Rekomendasi(args.db, ipk_min=args.ipk_min)
    print(f"Database: {_cari_db(args.db)}")
    print(
        f"Himpunan acuan: {len(r.acuan_ids)} alumni tepat waktu "
        f"({', '.join(f'{p}={int(n)}' for p, n in zip(PEMINATAN, r._N))})"
    )
    if args.id:
        try:
            _cetak_satu(r.rekomendasikan(args.id))
        except MahasiswaTidakDitemukan as ex:
            sys.exit(f"[ERROR] {ex}")
        return

    print("\nProfil acuan (rata-rata z-score alumni tepat waktu per peminatan):")
    print(r.profil_acuan().round(2).to_string())
    print()
    _cetak_evaluasi(r)

    df_aktif = r.semua("Aktif")
    belum = df_aktif[df_aktif["peminatan_saat_ini"].isna()]["id_mahasiswa"].head(2).tolist()
    sudah = df_aktif[df_aktif["peminatan_saat_ini"].notna()]["id_mahasiswa"].head(1).tolist()
    print("\n=== CONTOH HASIL ===")
    for i in belum + sudah:
        _cetak_satu(r.rekomendasikan(i))

    # Otomatis simpan hasil rekomendasi mahasiswa aktif ke folder data/
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df_aktif.to_csv(out_path, index=False, encoding="utf-8-sig")
    print("\nHASIL REKOMENDASI BERHASIL DISIMPAN")
    print(f"Lokasi file: {out_path.resolve()}")


if __name__ == "__main__":
    main()
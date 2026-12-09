"""Matriks input untuk model CP-SAT Modul D.

Semua nilai berupa integer karena CP-SAT hanya menerima koefisien integer.
Skor kecocokan didefinisikan sebagai SKALA (100) jika peminatan mahasiswa
sama dengan kelompok keahlian dosen, dan 0 jika tidak.
Mahasiswa tanpa peminatan mendapat skor 0 untuk SEMUA dosen (netral):
karena setiap mahasiswa hanya mendapat satu dosen, nilai yang sama untuk
semua dosen tidak mempengaruhi pilihan solver.
"""
import numpy as np

SKALA = 100


def bangun_matriks_kecocokan(mhs, dsn, skala=SKALA):
    """Matriks skor kecocokan M[s, d] berukuran (jumlah mahasiswa, jumlah dosen).
    Urutan baris = urutan baris `mhs`, urutan kolom = urutan baris `dsn`."""
    peminatan = mhs["peminatan"].to_numpy(dtype=object)[:, None]
    kelompok = dsn["kelompok_keahlian"].to_numpy(dtype=object)[None, :]
    punya_peminatan = mhs["peminatan"].notna().to_numpy()[:, None]
    cocok = (peminatan == kelompok) & punya_peminatan
    return cocok.astype(int) * skala


def bangun_matriks_pa_saat_ini(mhs, dsn):
    """Matriks C[s, d] = 1 jika dosen d adalah PA mahasiswa s saat ini.
    Dipakai untuk menghitung jumlah perubahan PA."""
    indeks_dosen = {id_d: j for j, id_d in enumerate(dsn["id_dosen"])}
    C = np.zeros((len(mhs), len(dsn)), dtype=int)
    for i, id_d in enumerate(mhs["id_dosen_pa"]):
        if id_d in indeks_dosen:
            C[i, indeks_dosen[id_d]] = 1
    return C
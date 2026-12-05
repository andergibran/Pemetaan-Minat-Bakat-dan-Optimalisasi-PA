import dataMentah from '../data/hasil_optimasi_pa.json'

// Semua kolom dari CSV berupa teks, jadi angka diubah di sini.
function rapikan(baris) {
  return {
    idMahasiswa: baris.id_mahasiswa,
    angkatan: Number(baris.angkatan),
    peminatan: baris.peminatan,
    statusRisiko: Number(baris.status_risiko),
    idDosenAwal: baris.id_dosen_pa_awal,
    kelompokDosenAwal: baris.kelompok_dosen_awal,
    idDosenRekomendasi: baris.id_dosen_pa_rekomendasi,
    kelompokDosenRekomendasi: baris.kelompok_dosen_rekomendasi,
    cocokAwal: Number(baris.cocok_awal) === 1,
    cocokRekomendasi: Number(baris.cocok_rekomendasi) === 1,
    bergantiPA: Number(baris.berganti_pa) === 1,
    bobotPerubahan: Number(baris.bobot_perubahan),
    statusSolver: baris.status_solver,
  }
}

// MOCK: nanti isi fungsi ini diganti fetch ke FastAPI
export async function getHasilOptimasi() {
  return dataMentah.map(rapikan)
}
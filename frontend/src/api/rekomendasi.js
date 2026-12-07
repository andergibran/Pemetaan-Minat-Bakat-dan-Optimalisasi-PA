import dataMentah from '../data/hasil_rekomendasi.json'

export const DAFTAR_PEMINATAN = ['KCV', 'KBJ', 'RPL']

function rapikan(baris) {
  const skor = {
    KCV: Number(baris.skor_KCV),
    KBJ: Number(baris.skor_KBJ),
    RPL: Number(baris.skor_RPL),
  }
  const urut = Object.values(skor).sort((a, b) => b - a)

  return {
    idMahasiswa: baris.id_mahasiswa,
    status: baris.status,
    semester: Number(baris.semester_aktif),
    peminatanSaatIni: baris.peminatan_saat_ini || 'Belum memilih',
    rekomendasi: baris.rekomendasi,
    cadangan: baris.cadangan,
    skor,
    selisihSkor: urut[0] - urut[1],
    sesuai: String(baris.sesuai_pilihan).toUpperCase() === 'TRUE',
    alasan: baris.alasan,
  }
}

// MOCK: nanti isi fungsi ini diganti fetch ke FastAPI
export async function getHasilRekomendasi() {
  return dataMentah.map(rapikan)
}
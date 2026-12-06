import dataMentah from '../data/hasil_clustering.json'

export const DAFTAR_RUMPUN = [
  'Pemrograman',
  'Matematika',
  'Jaringan',
  'Rekayasa Perangkat Lunak',
  'Kecerdasan dan Visualisasi',
]

function rapikan(baris) {
  const nilai = {}
  DAFTAR_RUMPUN.forEach((rumpun) => {
    nilai[rumpun] = Number(baris[rumpun])
  })
  return {
    idMahasiswa: baris.id_mahasiswa,
    klaster: Number(baris.cluster),
    nilai,
  }
}

// MOCK: nanti isi fungsi ini diganti fetch ke FastAPI
export async function getHasilKlaster() {
  return dataMentah.map(rapikan)
}
import { getHasilKlaster } from './klaster.js'
import { getHasilRekomendasi } from './rekomendasi.js'

// Menggabungkan hasil klaster (Modul B) dan rekomendasi (Modul C) per mahasiswa
// MOCK: nanti diganti fetch ke FastAPI
export async function getProfilMahasiswa() {
  const [klaster, rekomendasi] = await Promise.all([
    getHasilKlaster(),
    getHasilRekomendasi(),
  ])

  const petaRekomendasi = {}
  rekomendasi.forEach((r) => {
    petaRekomendasi[r.idMahasiswa] = r
  })

  return klaster.map((k) => ({
    ...k,
    hasilRekomendasi: petaRekomendasi[k.idMahasiswa] ?? null,
  }))
}
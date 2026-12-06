const AMBANG_TINGKAT = 2 // selisih rata-rata klaster vs seluruh mahasiswa (poin nilai)
const AMBANG_MENONJOL = 1 // selisih rumpun setelah tingkat umum klaster dibuang

function rataRata(angka) {
  return angka.reduce((jumlah, a) => jumlah + a, 0) / angka.length
}

function gabung(daftar) {
  return daftar.join(' dan ')
}

// Nama klaster dibuat dari dua hal:
// 1. tingkat nilai: rata-rata klaster dibanding seluruh mahasiswa
// 2. bentuk profil: rumpun yang menonjol atau tertinggal SETELAH
//    tingkat nilai umum klaster dibuang
export function buatLabelKlaster(data, daftarRumpun, namaManual = {}) {
  const daftarKlaster = [...new Set(data.map((d) => d.klaster))].sort(
    (a, b) => a - b,
  )

  const rataSemua = {}
  daftarRumpun.forEach((r) => {
    rataSemua[r] = rataRata(data.map((d) => d.nilai[r]))
  })
  const rataTotal = rataRata(daftarRumpun.map((r) => rataSemua[r]))

  return daftarKlaster.map((k) => {
    const anggota = data.filter((d) => d.klaster === k)

    // Selisih tiap rumpun terhadap rata-rata seluruh mahasiswa
    const selisih = daftarRumpun.map((r) => ({
      rumpun: r,
      selisih: rataRata(anggota.map((d) => d.nilai[r])) - rataSemua[r],
    }))

    // Tingkat umum klaster = rata-rata semua selisih
    const tingkat = rataRata(selisih.map((s) => s.selisih))

    // Sisa selisih setelah tingkat umum dibuang = bentuk profil
    const sisa = selisih
      .map((s) => ({ rumpun: s.rumpun, sisa: s.selisih - tingkat }))
      .sort((a, b) => b.sisa - a.sisa)

    const menonjol = sisa
      .filter((s) => s.sisa >= AMBANG_MENONJOL)
      .slice(0, 2)
      .map((s) => s.rumpun)
    const tertinggal = sisa
      .filter((s) => s.sisa <= -AMBANG_MENONJOL)
      .slice(-2)
      .reverse()
      .map((s) => s.rumpun)

    let tingkatTeks = 'Nilai sedang'
    if (tingkat >= AMBANG_TINGKAT) tingkatTeks = 'Nilai tinggi'
    else if (tingkat <= -AMBANG_TINGKAT) tingkatTeks = 'Nilai rendah'

    let nama = tingkatTeks
    if (menonjol.length > 0) {
      nama += `, relatif menonjol di ${gabung(menonjol)}`
    } else if (tertinggal.length > 0) {
      nama += `, relatif tertinggal di ${gabung(tertinggal)}`
    } else {
      nama += ' merata di semua rumpun'
    }

    const rataKlaster = rataTotal + tingkat
    let keterangan = `${anggota.length} mahasiswa. Rata-rata nilai ${rataKlaster.toFixed(1)} (seluruh mahasiswa: ${rataTotal.toFixed(1)}).`
    if (menonjol.length > 0) {
      keterangan += ` Relatif paling menonjol di ${gabung(menonjol)}.`
    }
    if (tertinggal.length > 0) {
      keterangan += ` Relatif paling tertinggal di ${gabung(tertinggal)}.`
    }

    const manual = namaManual[k]
    return {
      klaster: k,
      nama: manual?.nama ?? nama,
      keterangan: manual?.keterangan ?? keterangan,
      jumlah: anggota.length,
    }
  })
}
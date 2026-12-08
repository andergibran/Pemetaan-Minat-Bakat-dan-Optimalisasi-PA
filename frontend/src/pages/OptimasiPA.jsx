import { useEffect, useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import Kartu from '../components/Kartu.jsx'
import KartuStatistik from '../components/KartuStatistik.jsx'
import Dropdown from '../components/Dropdown.jsx'
import { getHasilOptimasi } from '../api/optimasiPA.js'

const SEMUA = 'Semua'
const PER_HALAMAN = 20

function persen(bagian, total) {
  if (total === 0) return '0%'
  return `${((bagian / total) * 100).toFixed(1)}%`
}

// Min, maks, dan simpangan baku (populasi) dari daftar angka
function statistik(angka) {
  const rata = angka.reduce((j, a) => j + a, 0) / angka.length
  const sd = Math.sqrt(
    angka.reduce((j, a) => j + (a - rata) ** 2, 0) / angka.length,
  )
  return { min: Math.min(...angka), max: Math.max(...angka), sd }
}

// Hitung jumlah mahasiswa per dosen, sebelum dan sesudah optimasi
function hitungBeban(data) {
  const peta = {}

  function tambah(idDosen, kolom) {
    if (!peta[idDosen]) {
      peta[idDosen] = { dosen: idDosen, awal: 0, rekomendasi: 0 }
    }
    peta[idDosen][kolom] += 1
  }

  data.forEach((d) => {
    tambah(d.idDosenAwal, 'awal')
    tambah(d.idDosenRekomendasi, 'rekomendasi')
  })

  return Object.values(peta).sort((a, b) => a.dosen.localeCompare(b.dosen))
}

function OptimasiPA() {
  const [data, setData] = useState([])
  const [memuat, setMemuat] = useState(true)
  const [cari, setCari] = useState('')
  const [filterAngkatan, setFilterAngkatan] = useState(SEMUA)
  const [filterPeminatan, setFilterPeminatan] = useState(SEMUA)
  const [hanyaPindah, setHanyaPindah] = useState(false)
  const [hanyaBerisiko, setHanyaBerisiko] = useState(false)
  const [jumlahTampil, setJumlahTampil] = useState(PER_HALAMAN)

  useEffect(() => {
    getHasilOptimasi().then((hasil) => {
      setData(hasil)
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>

  // Setiap filter berubah, daftar kembali ke 20 baris pertama
  function ubah(setter) {
    return (nilai) => {
      setter(nilai)
      setJumlahTampil(PER_HALAMAN)
    }
  }

  const total = data.length
  const beban = hitungBeban(data)
  const statAwal = statistik(beban.map((b) => b.awal))
  const statSesudah = statistik(beban.map((b) => b.rekomendasi))
  const cocokAwal = data.filter((d) => d.cocokAwal).length
  const cocokSesudah = data.filter((d) => d.cocokRekomendasi).length
  const jumlahPindah = data.filter((d) => d.bergantiPA).length
  const jumlahBerisiko = data.filter((d) => d.statusRisiko === 1).length

  const pilihanAngkatan = [
    SEMUA,
    ...[...new Set(data.map((d) => d.angkatan))]
      .sort((a, b) => a - b)
      .map(String),
  ]
  const pilihanPeminatan = [
    SEMUA,
    ...[...new Set(data.map((d) => d.peminatan))].sort(),
  ]

  const terfilter = data.filter((d) => {
    if (
      cari &&
      !d.idMahasiswa.toLowerCase().includes(cari.trim().toLowerCase())
    ) {
      return false
    }
    if (filterAngkatan !== SEMUA && String(d.angkatan) !== filterAngkatan) {
      return false
    }
    if (filterPeminatan !== SEMUA && d.peminatan !== filterPeminatan) {
      return false
    }
    if (hanyaPindah && !d.bergantiPA) return false
    if (hanyaBerisiko && d.statusRisiko !== 1) return false
    return true
  })
  const tampil = terfilter.slice(0, jumlahTampil)

  return (
    <div>
      <h1 className="judul-halaman">Optimasi Dosen PA</h1>
      <p className="subjudul-halaman">
        Perbandingan beban bimbingan dosen sebelum dan sesudah optimasi.
      </p>

      <div className="grid-statistik">
        <KartuStatistik
          judul="Beban per dosen (min - maks)"
          nilai={`${statSesudah.min} - ${statSesudah.max}`}
          keterangan={`Sebelum: ${statAwal.min} - ${statAwal.max}`}
        />
        <KartuStatistik
          judul="Simpangan baku beban"
          nilai={statSesudah.sd.toFixed(2)}
          keterangan={`Sebelum: ${statAwal.sd.toFixed(2)}`}
        />
        <KartuStatistik
          judul="Kecocokan keahlian"
          nilai={persen(cocokSesudah, total)}
          keterangan={`Sebelum: ${persen(cocokAwal, total)}`}
        />
        <KartuStatistik
          judul="Mahasiswa pindah PA"
          nilai={jumlahPindah}
          keterangan={`${persen(jumlahPindah, total)} dari ${total} mahasiswa`}
        />
      </div>

      <Kartu judul="Beban mahasiswa per dosen PA">
        <ResponsiveContainer width="100%" height={360}>
          <BarChart data={beban}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="dosen" />
            <YAxis allowDecimals={false} />
            <Tooltip />
            <Legend />
            <Bar dataKey="awal" name="Sebelum" fill="#9ca3af" />
            <Bar dataKey="rekomendasi" name="Sesudah" fill="#3b6cf6" />
          </BarChart>
        </ResponsiveContainer>
        <p className="catatan">
          Simpangan baku dihitung dari jumlah mahasiswa per dosen. Semakin
          kecil, semakin merata bebannya.
        </p>
      </Kartu>

      <Kartu judul="Hasil penugasan per mahasiswa">
        <div className="filter-baris">
          <label className="dropdown">
            <span className="dropdown-label">Cari ID mahasiswa</span>
            <input
              className="input-teks"
              type="text"
              placeholder="Contoh: M0001"
              value={cari}
              onChange={(e) => ubah(setCari)(e.target.value)}
            />
          </label>
          <Dropdown
            label="Angkatan"
            nilai={filterAngkatan}
            onChange={ubah(setFilterAngkatan)}
            pilihan={pilihanAngkatan}
          />
          <Dropdown
            label="Peminatan"
            nilai={filterPeminatan}
            onChange={ubah(setFilterPeminatan)}
            pilihan={pilihanPeminatan}
          />
          <label className="centang">
            <input
              type="checkbox"
              checked={hanyaPindah}
              onChange={(e) => ubah(setHanyaPindah)(e.target.checked)}
            />
            Hanya yang pindah PA
          </label>
          <label className="centang">
            <input
              type="checkbox"
              checked={hanyaBerisiko}
              onChange={(e) => ubah(setHanyaBerisiko)(e.target.checked)}
            />
            Hanya yang berisiko ({jumlahBerisiko})
          </label>
        </div>

        <div className="tabel-bungkus">
          <table className="tabel">
            <thead>
              <tr>
                <th>ID</th>
                <th>Angkatan</th>
                <th>Peminatan</th>
                <th>Risiko</th>
                <th>PA awal</th>
                <th>PA sesudah</th>
                <th>Cocok awal</th>
                <th>Cocok sesudah</th>
                <th>Pindah</th>
              </tr>
            </thead>
            <tbody>
              {tampil.map((d) => (
                <tr key={d.idMahasiswa}>
                  <td>{d.idMahasiswa}</td>
                  <td>{d.angkatan}</td>
                  <td>{d.peminatan}</td>
                  <td>{d.statusRisiko === 1 ? 'Ya' : 'Tidak'}</td>
                  <td>
                    {d.idDosenAwal} ({d.kelompokDosenAwal})
                  </td>
                  <td>
                    {d.idDosenRekomendasi} ({d.kelompokDosenRekomendasi})
                  </td>
                  <td>
                    <span className={d.cocokAwal ? 'lencana-ya' : 'lencana-tidak'}>
                      {d.cocokAwal ? 'Cocok' : 'Tidak'}
                    </span>
                  </td>
                  <td>
                    <span
                      className={d.cocokRekomendasi ? 'lencana-ya' : 'lencana-tidak'}
                    >
                      {d.cocokRekomendasi ? 'Cocok' : 'Tidak'}
                    </span>
                  </td>
                  <td>{d.bergantiPA ? 'Ya' : 'Tidak'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="catatan">
          Menampilkan {tampil.length} dari {terfilter.length} mahasiswa.
        </p>
        {tampil.length < terfilter.length && (
          <button
            className="tombol-sekunder"
            onClick={() => setJumlahTampil(jumlahTampil + PER_HALAMAN)}
          >
            Tampilkan {PER_HALAMAN} lagi
          </button>
        )}
      </Kartu>
    </div>
  )
}

export default OptimasiPA
import { useEffect, useState } from 'react'
import KartuStatistik from '../components/KartuStatistik.jsx'
import Kartu from '../components/Kartu.jsx'
import { getHasilOptimasi } from '../api/optimasiPA.js'

function persen(bagian, total) {
  if (total === 0) return '0%'
  return `${((bagian / total) * 100).toFixed(1)}%`
}

function Overview() {
  const [data, setData] = useState([])
  const [memuat, setMemuat] = useState(true)

  useEffect(() => {
    getHasilOptimasi().then((hasil) => {
      setData(hasil)
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>

  const total = data.length
  const cocokAwal = data.filter((d) => d.cocokAwal).length
  const cocokRekomendasi = data.filter((d) => d.cocokRekomendasi).length
  const berganti = data.filter((d) => d.bergantiPA).length
  const jumlahDosen = new Set([
    ...data.map((d) => d.idDosenAwal),
    ...data.map((d) => d.idDosenRekomendasi),
  ]).size
  const statusSolver = [...new Set(data.map((d) => d.statusSolver))].join(', ')

  return (
    <div>
      <h1 className="judul-halaman">Overview</h1>
      <p className="subjudul-halaman">
        Ringkasan hasil optimasi penugasan dosen PA.
      </p>

      <div className="grid-statistik">
        <KartuStatistik
          judul="Mahasiswa aktif"
          nilai={total}
          keterangan="Data sintetis"
        />
        <KartuStatistik judul="Dosen PA" nilai={jumlahDosen} />
        <KartuStatistik
          judul="Kecocokan keahlian"
          nilai={persen(cocokRekomendasi, total)}
          keterangan={`Sebelum optimasi: ${persen(cocokAwal, total)}`}
        />
        <KartuStatistik
          judul="Mahasiswa pindah PA"
          nilai={berganti}
          keterangan={`${persen(berganti, total)} dari total`}
        />
      </div>

      <Kartu judul="Status solver">
        <p>{statusSolver}</p>
      </Kartu>
    </div>
  )
}

export default Overview
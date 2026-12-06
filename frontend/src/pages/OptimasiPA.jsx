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
import { getHasilOptimasi } from '../api/optimasiPA.js'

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
  const [beban, setBeban] = useState([])
  const [memuat, setMemuat] = useState(true)

  useEffect(() => {
    getHasilOptimasi().then((hasil) => {
      setBeban(hitungBeban(hasil))
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>

  return (
    <div>
      <h1 className="judul-halaman">Optimasi Dosen PA</h1>
      <p className="subjudul-halaman">
        Perbandingan beban bimbingan dosen sebelum dan sesudah optimasi.
      </p>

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
      </Kartu>
    </div>
  )
}

export default OptimasiPA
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
import {
  getHasilRekomendasi,
  DAFTAR_PEMINATAN,
} from '../api/rekomendasi.js'

const SEMUA = 'Semua'
const PER_HALAMAN = 20

function persen(bagian, total) {
  if (total === 0) return '0%'
  return `${((bagian / total) * 100).toFixed(1)}%`
}

function Rekomendasi() {
  const [data, setData] = useState([])
  const [memuat, setMemuat] = useState(true)
  const [cari, setCari] = useState('')
  const [filterRekomendasi, setFilterRekomendasi] = useState(SEMUA)
  const [hanyaBeda, setHanyaBeda] = useState(false)
  const [jumlahTampil, setJumlahTampil] = useState(PER_HALAMAN)

  useEffect(() => {
    getHasilRekomendasi().then((hasil) => {
      setData(hasil)
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>

  // Setiap filter berubah, daftar kembali ke 20 baris pertama
  function ubahCari(nilai) {
    setCari(nilai)
    setJumlahTampil(PER_HALAMAN)
  }
  function ubahFilterRekomendasi(nilai) {
    setFilterRekomendasi(nilai)
    setJumlahTampil(PER_HALAMAN)
  }
  function ubahHanyaBeda(nilai) {
    setHanyaBeda(nilai)
    setJumlahTampil(PER_HALAMAN)
  }

  const sudahMemilih = data.filter((d) => d.peminatanSaatIni !== 'Belum memilih')
  const adaBelumMemilih = sudahMemilih.length < data.length
  const jumlahSesuai = sudahMemilih.filter((d) => d.sesuai).length
  const jumlahBeda = sudahMemilih.length - jumlahSesuai

  // Distribusi peminatan saat ini vs rekomendasi
  const distribusi = DAFTAR_PEMINATAN.map((p) => ({
    peminatan: p,
    saatIni: data.filter((d) => d.peminatanSaatIni === p).length,
    rekomendasi: data.filter((d) => d.rekomendasi === p).length,
  }))

  // Tabel silang: baris = peminatan saat ini, kolom = rekomendasi
  const barisSilang = adaBelumMemilih
    ? [...DAFTAR_PEMINATAN, 'Belum memilih']
    : DAFTAR_PEMINATAN

  // Daftar mahasiswa setelah dicari dan difilter
  const terfilter = data.filter((d) => {
    if (
      cari &&
      !d.idMahasiswa.toLowerCase().includes(cari.trim().toLowerCase())
    ) {
      return false
    }
    if (filterRekomendasi !== SEMUA && d.rekomendasi !== filterRekomendasi) {
      return false
    }
    if (hanyaBeda && d.sesuai) return false
    return true
  })
  const tampil = terfilter.slice(0, jumlahTampil)

  return (
    <div>
      <h1 className="judul-halaman">Rekomendasi Peminatan</h1>
      <p className="subjudul-halaman">
        Rekomendasi peminatan berdasarkan kemiripan profil nilai dengan
        alumni yang lulus tepat waktu.
      </p>

      <div className="grid-statistik">
        <KartuStatistik judul="Mahasiswa dianalisis" nilai={data.length} />
        <KartuStatistik
          judul="Sesuai peminatan saat ini"
          nilai={persen(jumlahSesuai, sudahMemilih.length)}
          keterangan={`${jumlahSesuai} dari ${sudahMemilih.length} mahasiswa yang sudah memilih`}
        />
        <KartuStatistik
          judul="Rekomendasi berbeda"
          nilai={jumlahBeda}
          keterangan={`${persen(jumlahBeda, sudahMemilih.length)} dari yang sudah memilih`}
        />
      </div>

      <Kartu judul="Peminatan saat ini vs rekomendasi">
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={distribusi}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="peminatan" />
            <YAxis allowDecimals={false} />
            <Tooltip />
            <Legend />
            <Bar dataKey="saatIni" name="Peminatan saat ini" fill="#9ca3af" />
            <Bar dataKey="rekomendasi" name="Rekomendasi" fill="#3b6cf6" />
          </BarChart>
        </ResponsiveContainer>
                <p className="catatan">
          Peminatan saat ini hanya ada untuk {sudahMemilih.length} mahasiswa
          yang sudah memilih, sedangkan rekomendasi dihitung untuk seluruh{' '}
          {data.length} mahasiswa. Jadi total batang abu-abu dan biru tidak
          sama.
        </p>
      </Kartu>

      <Kartu judul="Perpindahan peminatan">
        <p className="catatan-atas">
          Baris adalah peminatan saat ini, kolom adalah rekomendasi. Sel
          berwarna (diagonal) menunjukkan mahasiswa yang rekomendasinya sama
          dengan pilihannya.
        </p>
        <div className="tabel-bungkus">
          <table className="tabel">
            <thead>
              <tr>
                <th>Saat ini \ Rekomendasi</th>
                {DAFTAR_PEMINATAN.map((p) => (
                  <th key={p}>{p}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {barisSilang.map((baris) => (
                <tr key={baris}>
                  <td>{baris}</td>
                  {DAFTAR_PEMINATAN.map((kolom) => {
                    const jumlah = data.filter(
                      (d) =>
                        d.peminatanSaatIni === baris && d.rekomendasi === kolom,
                    ).length
                    return (
                      <td
                        key={kolom}
                        className={baris === kolom ? 'sel-diagonal' : ''}
                      >
                        {jumlah}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Kartu>

      <Kartu judul="Daftar rekomendasi per mahasiswa">
        <div className="filter-baris">
          <label className="dropdown">
            <span className="dropdown-label">Cari ID mahasiswa</span>
            <input
              className="input-teks"
              type="text"
              placeholder="Contoh: M0001"
              value={cari}
              onChange={(e) => ubahCari(e.target.value)}
            />
          </label>
          <Dropdown
            label="Rekomendasi"
            nilai={filterRekomendasi}
            onChange={ubahFilterRekomendasi}
            pilihan={[SEMUA, ...DAFTAR_PEMINATAN]}
          />
          <label className="centang">
            <input
              type="checkbox"
              checked={hanyaBeda}
              onChange={(e) => ubahHanyaBeda(e.target.checked)}
            />
            Hanya yang berbeda dari pilihan
          </label>
        </div>

        <div className="tabel-bungkus">
          <table className="tabel">
            <thead>
              <tr>
                <th>ID</th>
                <th>Semester</th>
                <th>Saat ini</th>
                <th>Rekomendasi</th>
                <th>Cadangan</th>
                <th>Status</th>
                <th>Selisih skor</th>
                <th>Alasan</th>
              </tr>
            </thead>
            <tbody>
              {tampil.map((d) => (
                <tr key={d.idMahasiswa}>
                  <td>{d.idMahasiswa}</td>
                  <td>{d.semester}</td>
                  <td>{d.peminatanSaatIni}</td>
                  <td>{d.rekomendasi}</td>
                  <td>{d.cadangan}</td>
                  <td>
                    <span className={d.sesuai ? 'lencana-ya' : 'lencana-tidak'}>
                      {d.sesuai ? 'Sesuai' : 'Berbeda'}
                    </span>
                  </td>
                  <td>{d.selisihSkor.toFixed(2)}</td>
                  <td className="sel-alasan">{d.alasan}</td>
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
        <p className="catatan">
          Rekomendasi adalah bahan diskusi perwalian, bukan keputusan akhir.
          Hasilnya didasarkan pada profil nilai, belum mencerminkan minat
          mahasiswa secara langsung.
        </p>
      </Kartu>
    </div>
  )
}

export default Rekomendasi
import { useEffect, useState } from 'react'
import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  Legend,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import Kartu from '../components/Kartu.jsx'
import KartuStatistik from '../components/KartuStatistik.jsx'
import Dropdown from '../components/Dropdown.jsx'
import { getProfilMahasiswa } from '../api/profil.js'
import { DAFTAR_RUMPUN } from '../api/klaster.js'
import { DAFTAR_PEMINATAN } from '../api/rekomendasi.js'
import { buatLabelKlaster } from '../utils/labelKlaster.js'
import { NAMA_MANUAL } from '../config/namaKlaster.js'

function rataRata(angka) {
  return angka.reduce((jumlah, a) => jumlah + a, 0) / angka.length
}

function ProfilKompetensi() {
  const [data, setData] = useState([])
  const [memuat, setMemuat] = useState(true)
  const [idTerpilih, setIdTerpilih] = useState('')
  const [cari, setCari] = useState('')

  useEffect(() => {
    getProfilMahasiswa().then((hasil) => {
      setData(hasil)
      setIdTerpilih(hasil.length > 0 ? hasil[0].idMahasiswa : '')
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>
  if (data.length === 0) return <p>Data profil kosong.</p>

  const daftarId = data.map((d) => d.idMahasiswa)
  const idTersaring = daftarId.filter((id) =>
    id.toLowerCase().includes(cari.trim().toLowerCase()),
  )
  const pilihanId = idTersaring.length > 0 ? idTersaring : daftarId

  // Saat mengetik di kolom cari, langsung pilih hasil pertama
  function ubahCari(nilai) {
    setCari(nilai)
    const hasil = daftarId.filter((id) =>
      id.toLowerCase().includes(nilai.trim().toLowerCase()),
    )
    if (hasil.length > 0) setIdTerpilih(hasil[0])
  }

  const mhs = data.find((d) => d.idMahasiswa === idTerpilih) ?? data[0]
  const rek = mhs.hasilRekomendasi

  // Nama klaster mahasiswa ini
  const label = buatLabelKlaster(data, DAFTAR_RUMPUN, NAMA_MANUAL)
  const labelMhs = label.find((l) => l.klaster === mhs.klaster)

  // Rata-rata seluruh mahasiswa per rumpun
  const rataSemua = {}
  DAFTAR_RUMPUN.forEach((r) => {
    rataSemua[r] = rataRata(data.map((d) => d.nilai[r]))
  })
  const rataMhs = rataRata(DAFTAR_RUMPUN.map((r) => mhs.nilai[r]))
  const rataTotal = rataRata(DAFTAR_RUMPUN.map((r) => rataSemua[r]))

  // Data radar
  const dataRadar = DAFTAR_RUMPUN.map((r) => ({
    rumpun: r,
    mahasiswa: mhs.nilai[r],
    rataRata: Number(rataSemua[r].toFixed(2)),
  }))

  // Rentang sumbu radar dibuat tetap supaya bisa membandingkan antar mahasiswa
  const semuaNilai = data.flatMap((d) => DAFTAR_RUMPUN.map((r) => d.nilai[r]))
  const batasBawah = Math.floor(Math.min(...semuaNilai) / 5) * 5
  const batasAtas = Math.ceil(Math.max(...semuaNilai) / 5) * 5

  // Rumpun tertinggi dan terendah mahasiswa ini
  const urut = [...DAFTAR_RUMPUN].sort((a, b) => mhs.nilai[b] - mhs.nilai[a])
  const tertinggi = urut[0]
  const terendah = urut[urut.length - 1]

  return (
    <div>
      <h1 className="judul-halaman">Profil Kompetensi</h1>
      <p className="subjudul-halaman">
        Profil nilai per rumpun untuk tiap mahasiswa, dibandingkan dengan
        rata-rata seluruh mahasiswa.
      </p>

      <Kartu judul="Pilih mahasiswa">
        <div className="filter-baris">
          <label className="dropdown">
            <span className="dropdown-label">Cari ID mahasiswa</span>
            <input
              className="input-teks"
              type="text"
              placeholder="Contoh: M0003"
              value={cari}
              onChange={(e) => ubahCari(e.target.value)}
            />
          </label>
          <Dropdown
            label="Mahasiswa"
            nilai={mhs.idMahasiswa}
            onChange={setIdTerpilih}
            pilihan={pilihanId}
          />
        </div>
        {cari && idTersaring.length === 0 && (
          <p className="catatan-atas">ID tidak ditemukan.</p>
        )}
        {rek && (
          <p className="catatan-atas">
            Semester {rek.semester}, status {rek.status}.
          </p>
        )}
      </Kartu>

      <div className="grid-statistik">
        <KartuStatistik
          judul="Klaster"
          nilai={`Klaster ${mhs.klaster}`}
          keterangan={labelMhs ? labelMhs.nama : ''}
        />
        <KartuStatistik
          judul="Rata-rata nilai"
          nilai={rataMhs.toFixed(1)}
          keterangan={`Seluruh mahasiswa: ${rataTotal.toFixed(1)}`}
        />
        <KartuStatistik
          judul="Peminatan saat ini"
          nilai={rek ? rek.peminatanSaatIni : '-'}
        />
        <KartuStatistik
          judul="Rekomendasi"
          nilai={rek ? rek.rekomendasi : '-'}
          keterangan={rek ? `Cadangan: ${rek.cadangan}` : ''}
        />
      </div>

      <Kartu judul={`Profil kompetensi ${mhs.idMahasiswa}`}>
        <ResponsiveContainer width="100%" height={420}>
          <RadarChart data={dataRadar}>
            <PolarGrid />
            <PolarAngleAxis dataKey="rumpun" />
            <PolarRadiusAxis domain={[batasBawah, batasAtas]} />
            <Radar
              name="Rata-rata seluruh mahasiswa"
              dataKey="rataRata"
              stroke="#9ca3af"
              fill="#9ca3af"
              fillOpacity={0.15}
            />
            <Radar
              name={`Mahasiswa ${mhs.idMahasiswa}`}
              dataKey="mahasiswa"
              stroke="#3b6cf6"
              fill="#3b6cf6"
              fillOpacity={0.3}
            />
            <Legend />
            <Tooltip />
          </RadarChart>
        </ResponsiveContainer>
        <p className="catatan">
          Rumpun tertinggi: {tertinggi} ({mhs.nilai[tertinggi].toFixed(1)}).
          Rumpun terendah: {terendah} ({mhs.nilai[terendah].toFixed(1)}).
        </p>
      </Kartu>

      <Kartu judul="Nilai per rumpun">
        <div className="tabel-bungkus">
          <table className="tabel">
            <thead>
              <tr>
                <th>Rumpun</th>
                <th>Nilai</th>
                <th>Rata-rata seluruh mahasiswa</th>
                <th>Selisih</th>
                <th>Lebih tinggi dari</th>
              </tr>
            </thead>
            <tbody>
              {DAFTAR_RUMPUN.map((r) => {
                const selisih = mhs.nilai[r] - rataSemua[r]
                const persentil =
                  (data.filter((d) => d.nilai[r] < mhs.nilai[r]).length /
                    data.length) *
                  100
                return (
                  <tr key={r}>
                    <td>{r}</td>
                    <td>{mhs.nilai[r].toFixed(1)}</td>
                    <td>{rataSemua[r].toFixed(1)}</td>
                    <td>
                      <span
                        className={selisih >= 0 ? 'selisih-naik' : 'selisih-turun'}
                      >
                        {selisih >= 0 ? '+' : ''}
                        {selisih.toFixed(1)}
                      </span>
                    </td>
                    <td>{persentil.toFixed(0)}% mahasiswa</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Kartu>

      <Kartu judul="Rekomendasi peminatan">
        {rek ? (
          <div>
            <p className="catatan-atas">
              Status:{' '}
              <span className={rek.sesuai ? 'lencana-ya' : 'lencana-tidak'}>
                {rek.sesuai ? 'Sesuai pilihan saat ini' : 'Berbeda dari pilihan saat ini'}
              </span>
            </p>
            <div className="tabel-bungkus">
              <table className="tabel">
                <thead>
                  <tr>
                    <th>Peminatan</th>
                    <th>Skor kemiripan</th>
                  </tr>
                </thead>
                <tbody>
                  {DAFTAR_PEMINATAN.map((p) => (
                    <tr
                      key={p}
                      className={p === rek.rekomendasi ? 'baris-sorot' : ''}
                    >
                      <td>
                        {p}
                        {p === rek.rekomendasi ? ' (rekomendasi)' : ''}
                        {p === rek.cadangan ? ' (cadangan)' : ''}
                      </td>
                      <td>{rek.skor[p].toFixed(3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="catatan">{rek.alasan}</p>
          </div>
        ) : (
          <p>Belum ada data rekomendasi untuk mahasiswa ini.</p>
        )}
        <p className="catatan">
          Profil dan rekomendasi ini didasarkan pada nilai, bukan penentu
          minat. Gunakan sebagai bahan diskusi perwalian.
        </p>
      </Kartu>
    </div>
  )
}

export default ProfilKompetensi
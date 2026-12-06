import { useEffect, useState } from 'react'
import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ScatterChart,
  Scatter,
} from 'recharts'
import Kartu from '../components/Kartu.jsx'
import KartuStatistik from '../components/KartuStatistik.jsx'
import Dropdown from '../components/Dropdown.jsx'
import { getHasilKlaster, DAFTAR_RUMPUN } from '../api/klaster.js'
import { buatLabelKlaster } from '../utils/labelKlaster.js'
import { NAMA_MANUAL } from '../config/namaKlaster.js'

const WARNA = ['#3b6cf6', '#f59e0b', '#10b981', '#ef4444', '#8b5cf6', '#06b6d4']

function rataRata(angka) {
  return angka.reduce((jumlah, a) => jumlah + a, 0) / angka.length
}

function KlasterMinat() {
  const [data, setData] = useState([])
  const [memuat, setMemuat] = useState(true)
  const [sumbuX, setSumbuX] = useState(DAFTAR_RUMPUN[0])
  const [sumbuY, setSumbuY] = useState(DAFTAR_RUMPUN[1])

  useEffect(() => {
    getHasilKlaster().then((hasil) => {
      setData(hasil)
      setMemuat(false)
    })
  }, [])

  if (memuat) return <p>Memuat data...</p>

  const daftarKlaster = [...new Set(data.map((d) => d.klaster))].sort(
    (a, b) => a - b,
  )

  // Nama dan keterangan tiap klaster
  const label = buatLabelKlaster(data, DAFTAR_RUMPUN, NAMA_MANUAL)
  const namaDari = (k) => label.find((l) => l.klaster === k).nama

  // Jumlah mahasiswa per klaster
  const ukuran = daftarKlaster.map((k) => ({
    klaster: `Klaster ${k}`,
    jumlah: data.filter((d) => d.klaster === k).length,
  }))
  const terbesar = ukuran.reduce((a, b) => (b.jumlah > a.jumlah ? b : a))

  // Profil rata-rata tiap klaster per rumpun
  const profil = DAFTAR_RUMPUN.map((rumpun) => {
    const baris = { rumpun }
    daftarKlaster.forEach((k) => {
      const anggota = data.filter((d) => d.klaster === k)
      baris[`Klaster ${k}`] = Number(
        rataRata(anggota.map((d) => d.nilai[rumpun])).toFixed(2),
      )
    })
    return baris
  })
  const semuaNilai = profil.flatMap((b) =>
    daftarKlaster.map((k) => b[`Klaster ${k}`]),
  )
  const batasBawah = Math.floor(Math.min(...semuaNilai)) - 2
  const batasAtas = Math.ceil(Math.max(...semuaNilai)) + 2

  // Titik sebaran mahasiswa per klaster
  const sebaran = daftarKlaster.map((k) => ({
    klaster: k,
    titik: data
      .filter((d) => d.klaster === k)
      .map((d) => ({
        id: d.idMahasiswa,
        x: d.nilai[sumbuX],
        y: d.nilai[sumbuY],
      })),
  }))

  return (
    <div>
      <h1 className="judul-halaman">Klaster Minat</h1>
      <p className="subjudul-halaman">
        Pengelompokan mahasiswa berdasarkan profil nilai per rumpun.
      </p>

      <div className="grid-statistik">
        <KartuStatistik judul="Mahasiswa dikelompokkan" nilai={data.length} />
        <KartuStatistik judul="Jumlah klaster" nilai={daftarKlaster.length} />
        <KartuStatistik
          judul="Klaster terbesar"
          nilai={terbesar.klaster}
          keterangan={`${terbesar.jumlah} mahasiswa`}
        />
      </div>

            <Kartu judul="Keterangan tiap klaster">
        <div className="daftar-klaster">
          {label.map((l, i) => (
            <div key={l.klaster} className="baris-klaster">
              <span
                className="titik-warna"
                style={{ background: WARNA[i % WARNA.length] }}
              />
              <div>
                <p className="baris-klaster-nama">
                  Klaster {l.klaster}: {l.nama}
                </p>
                <p className="baris-klaster-ket">{l.keterangan}</p>
              </div>
            </div>
          ))}
        </div>

        <h4 className="sub-judul">Rata-rata nilai per rumpun</h4>
        <div className="tabel-bungkus">
          <table className="tabel">
            <thead>
              <tr>
                <th>Rumpun</th>
                <th>Seluruh mahasiswa</th>
                {daftarKlaster.map((k) => (
                  <th key={k}>Klaster {k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {profil.map((baris) => {
                const rataSemuaRumpun = rataRata(
                  data.map((d) => d.nilai[baris.rumpun]),
                )
                return (
                  <tr key={baris.rumpun}>
                    <td>{baris.rumpun}</td>
                    <td>{rataSemuaRumpun.toFixed(1)}</td>
                    {daftarKlaster.map((k) => {
                      const nilai = baris[`Klaster ${k}`]
                      const selisih = nilai - rataSemuaRumpun
                      return (
                        <td key={k}>
                          {nilai.toFixed(1)}{' '}
                          <span
                            className={
                              selisih >= 0 ? 'selisih-naik' : 'selisih-turun'
                            }
                          >
                            ({selisih >= 0 ? '+' : ''}
                            {selisih.toFixed(1)})
                          </span>
                        </td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        <p className="catatan">
          Nama dibuat otomatis dengan membandingkan nilai tiap rumpun terhadap
          rata-rata seluruh mahasiswa. Angka dalam kurung adalah selisih
          terhadap rata-rata seluruh mahasiswa. Ini gambaran profil nilai,
          bukan penentu minat.
        </p>
      </Kartu>

      <Kartu judul="Jumlah mahasiswa per klaster">
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={ukuran}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="klaster" />
            <YAxis allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="jumlah" name="Jumlah mahasiswa">
              {ukuran.map((u, i) => (
                <Cell key={u.klaster} fill={WARNA[i % WARNA.length]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </Kartu>

      <Kartu judul="Profil rata-rata tiap klaster">
        <ResponsiveContainer width="100%" height={420}>
          <RadarChart data={profil}>
            <PolarGrid />
            <PolarAngleAxis dataKey="rumpun" />
            <PolarRadiusAxis domain={[batasBawah, batasAtas]} />
            {daftarKlaster.map((k, i) => (
              <Radar
                key={k}
                name={`Klaster ${k}: ${namaDari(k)}`}
                dataKey={`Klaster ${k}`}
                stroke={WARNA[i % WARNA.length]}
                fill={WARNA[i % WARNA.length]}
                fillOpacity={0.2}
              />
            ))}
            <Legend />
            <Tooltip />
          </RadarChart>
        </ResponsiveContainer>
      </Kartu>

      <Kartu judul="Sebaran mahasiswa">
        <Dropdown
          label="Sumbu X"
          nilai={sumbuX}
          onChange={setSumbuX}
          pilihan={DAFTAR_RUMPUN}
        />
        <Dropdown
          label="Sumbu Y"
          nilai={sumbuY}
          onChange={setSumbuY}
          pilihan={DAFTAR_RUMPUN}
        />
        <ResponsiveContainer width="100%" height={420}>
          <ScatterChart>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" dataKey="x" name={sumbuX} domain={['auto', 'auto']} />
            <YAxis type="number" dataKey="y" name={sumbuY} domain={['auto', 'auto']} />
            <Tooltip
              cursor={{ strokeDasharray: '3 3' }}
              content={({ active, payload }) => {
                if (!active || !payload || payload.length === 0) return null
                const p = payload[0].payload
                return (
                  <div className="tooltip-kustom">
                    <strong>{p.id}</strong>
                    <div>
                      {sumbuX}: {p.x}
                    </div>
                    <div>
                      {sumbuY}: {p.y}
                    </div>
                  </div>
                )
              }}
            />
            <Legend />
            {sebaran.map((s, i) => (
              <Scatter
                key={s.klaster}
                name={`Klaster ${s.klaster}: ${namaDari(s.klaster)}`}
                data={s.titik}
                fill={WARNA[i % WARNA.length]}
              />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </Kartu>
    </div>
  )
}

export default KlasterMinat
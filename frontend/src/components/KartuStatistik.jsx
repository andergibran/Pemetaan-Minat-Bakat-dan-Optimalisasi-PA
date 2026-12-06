function KartuStatistik({ judul, nilai, keterangan }) {
  return (
    <div className="kartu-statistik">
      <p className="kartu-statistik-judul">{judul}</p>
      <p className="kartu-statistik-nilai">{nilai}</p>
      {keterangan && <p className="kartu-statistik-ket">{keterangan}</p>}
    </div>
  )
}

export default KartuStatistik
function Kartu({ judul, children }) {
  return (
    <section className="kartu">
      {judul && <h3 className="kartu-judul">{judul}</h3>}
      {children}
    </section>
  )
}

export default Kartu
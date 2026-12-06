function Dropdown({ label, nilai, onChange, pilihan }) {
  return (
    <label className="dropdown">
      <span className="dropdown-label">{label}</span>
      <select value={nilai} onChange={(e) => onChange(e.target.value)}>
        {pilihan.map((p) => (
          <option key={p} value={p}>
            {p}
          </option>
        ))}
      </select>
    </label>
  )
}

export default Dropdown
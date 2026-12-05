import { NavLink, Outlet } from 'react-router-dom'

const menu = [
  { path: '/', label: 'Overview', end: true },
  { path: '/profil-kompetensi', label: 'Profil Kompetensi (A)' },
  { path: '/klaster-minat', label: 'Klaster Minat (B)' },
  { path: '/rekomendasi', label: 'Rekomendasi Peminatan (C)' },
  { path: '/optimasi-pa', label: 'Optimasi Dosen PA (D)' },
]

function MainLayout() {
  return (
    <div className="app-wrapper">
      <aside className="sidebar">
        <div className="sidebar-judul">
          <h2>Pemetaan Minat</h2>
          <p>& Optimasi PA</p>
        </div>
        <nav className="sidebar-menu">
          {menu.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.end}
              className={({ isActive }) =>
                isActive ? 'menu-item aktif' : 'menu-item'
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="konten">
        <Outlet />
      </main>
    </div>
  )
}

export default MainLayout
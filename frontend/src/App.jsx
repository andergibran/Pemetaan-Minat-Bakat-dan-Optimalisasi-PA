import { Routes, Route } from 'react-router-dom'
import './App.css'
import MainLayout from './layouts/MainLayout.jsx'
import Overview from './pages/Overview.jsx'
import ProfilKompetensi from './pages/ProfilKompetensi.jsx'
import KlasterMinat from './pages/KlasterMinat.jsx'
import Rekomendasi from './pages/Rekomendasi.jsx'
import OptimasiPA from './pages/OptimasiPA.jsx'

function App() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route path="/" element={<Overview />} />
        <Route path="/profil-kompetensi" element={<ProfilKompetensi />} />
        <Route path="/klaster-minat" element={<KlasterMinat />} />
        <Route path="/rekomendasi" element={<Rekomendasi />} />
        <Route path="/optimasi-pa" element={<OptimasiPA />} />
      </Route>
    </Routes>
  )
}

export default App
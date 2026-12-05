import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AppShell from './components/AppShell'

const LandingPage = lazy(() => import('./pages/landing/LandingPage'))
const GrafoPage = lazy(() => import('./pages/grafo/GrafoPage'))
const CarteiraPage = lazy(() => import('./pages/carteira/CarteiraPage'))
const TesesPage = lazy(() => import('./pages/teses/TesesPage'))
const NovaPage = lazy(() => import('./pages/nova/NovaPage'))

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="moldura" style={{ height: '100%' }} />}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/app" element={<AppShell />}>
            <Route index element={<NovaPage />} />
            <Route path="mapa" element={<GrafoPage />} />
            <Route path="carteira" element={<CarteiraPage />} />
            <Route path="teses" element={<TesesPage />} />
            <Route path="teses/:tese" element={<TesesPage />} />
            <Route path="nova" element={<Navigate to="/app" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}

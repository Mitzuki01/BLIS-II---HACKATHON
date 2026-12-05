import { lazy, Suspense, useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { api, type CarteiraResumo } from '../lib/api'
import { Ctx } from '../lib/contexto'
import { suave } from '../lib/motion'

const ProcessoPainel = lazy(() => import('../pages/processo/ProcessoPainel'))

const NAV = [
  { to: '/app', rotulo: 'Grafo', fim: true },
  { to: '/app/carteira', rotulo: 'Carteira' },
  { to: '/app/teses', rotulo: 'Teses' },
  { to: '/app/nova', rotulo: 'Nova análise' },
]

export function Marca({ cor = 'var(--porc)' }: { cor?: string }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10, color: cor }}>
      <svg width="18" height="22" viewBox="0 0 18 22" aria-hidden><path d="M9 1v20M2 21h14" stroke="var(--champ)" strokeWidth="1.5" /><circle cx="9" cy="6" r="2.6" fill="var(--champ)" /></svg>
      <span className="serif" style={{ fontSize: 24, letterSpacing: '.01em' }}>Baliza</span>
    </span>
  )
}

export default function AppShell() {
  const [carteiras, setCarteiras] = useState<CarteiraResumo[]>([])
  const [carteira, setCarteira] = useState<string | undefined>()
  const [params, setParams] = useSearchParams()
  const nav = useNavigate()
  const aberto = params.get('p')

  useEffect(() => { api.carteiras().then(e => setCarteiras(e.dados)).catch(() => {}) }, [carteira]) // recarrega ao trocar (inclui carteiras novas do upload)
  const abrirProcesso = (cnj: string) => { const p = new URLSearchParams(params); p.set('p', cnj); setParams(p) }
  const fechar = () => { const p = new URLSearchParams(params); p.delete('p'); setParams(p) }

  return (
    <Ctx.Provider value={{ carteira, setCarteira, abrirProcesso, oab: 'SP100001' }}>
      <div style={{ display: 'grid', gridTemplateRows: '64px 1fr', height: '100%' }}>
        <header className="moldura" style={{ display: 'flex', alignItems: 'center', gap: 28, padding: '0 28px', borderBottom: '1px solid var(--linhaE)', zIndex: 5 }}>
          <button onClick={() => nav('/')} style={{ background: 'none', border: 0, padding: 0 }}><Marca /></button>
          <nav style={{ display: 'flex', gap: 4 }}>
            {NAV.map(n => (
              <NavLink key={n.to} to={n.to} end={n.fim} style={({ isActive }) => ({
                padding: '8px 14px', textDecoration: 'none', fontSize: 14, position: 'relative',
                color: isActive ? 'var(--porc)' : 'var(--gelo-2)', transition: 'color var(--t-rapido) var(--ease)',
              })}>
                {({ isActive }) => (<>{n.rotulo}{isActive && <motion.span layoutId="nav-ativo" transition={suave('base')}
                  style={{ position: 'absolute', left: 14, right: 14, bottom: 2, height: 1.5, background: 'var(--champ)' }} />}</>)}
              </NavLink>
            ))}
          </nav>
          <div style={{ flex: 1 }} />
          <select value={carteira ?? ''} onChange={e => setCarteira(e.target.value || undefined)}
            style={{ background: 'transparent', color: 'var(--gelo)', border: '1px solid var(--linhaE)', padding: '7px 10px', fontSize: 13 }}>
            <option value="" style={{ color: '#000' }}>Todas as carteiras</option>
            {carteiras.map(c => <option key={c.id} value={c.id} style={{ color: '#000' }}>{c.nome}</option>)}
          </select>
          <span className="eyebrow" style={{ color: 'var(--champ)', border: '1px solid rgba(210,190,140,.4)', padding: '5px 9px' }}>Confidencial · uso do comprador</span>
        </header>
        <main className="escuro" style={{ position: 'relative', overflow: 'auto', background: 'var(--veludo)' }}>
          <Outlet />
        </main>
      </div>
      <AnimatePresence>
        {aberto && (
          <Suspense fallback={null}>
            <ProcessoPainel key="painel" cnj={aberto} onFechar={fechar} />
          </Suspense>
        )}
      </AnimatePresence>
    </Ctx.Provider>
  )
}

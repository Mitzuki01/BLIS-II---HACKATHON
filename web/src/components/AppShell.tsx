import { lazy, Suspense, useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { api, type CarteiraResumo } from '../lib/api'
import { Ctx } from '../lib/contexto'
import { suave } from '../lib/motion'

const ProcessoPainel = lazy(() => import('../pages/processo/ProcessoPainel'))

const NAV = [
  { to: '/app', rotulo: 'Início', fim: true },
  { to: '/app/mapa', rotulo: 'Mapa' },
  { to: '/app/carteira', rotulo: 'Carteira' },
  { to: '/app/teses', rotulo: 'Teses' },
]

/** Símbolo da Baliza (logo A) sobre quadrado aubergine da identidade; o símbolo sai em porcelana. */
export function LogoBaliza({ tamanho = 28, fundo = '#3B1F3D', simbolo = '#F4F1F3' }: { tamanho?: number; fundo?: string; simbolo?: string }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 100 100" aria-hidden style={{ display: 'block', flex: 'none' }}>
      <defs>
        <mask id="baliza-logo-m" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100">
          <rect width="100" height="100" fill="#000" />
          <circle cx="50" cy="80" r="50" fill="#fff" />
          <circle cx="53" cy="90" r="41" fill="#000" />
          <circle cx="60" cy="105" r="35" fill="#fff" />
          <rect width="24" height="100" fill="#fff" />
        </mask>
        <clipPath id="baliza-logo-c"><rect width="100" height="100" /></clipPath>
      </defs>
      <rect width="100" height="100" fill={fundo} />
      <g transform="translate(18 18) scale(.64)">
        <rect width="100" height="100" fill={simbolo} mask="url(#baliza-logo-m)" clipPath="url(#baliza-logo-c)" />
      </g>
    </svg>
  )
}

export function Marca({ cor = 'var(--porc)' }: { cor?: string }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10, color: cor }}>
      <LogoBaliza tamanho={30} />
      <span className="serif marca-nome" style={{ fontSize: 24, letterSpacing: '.01em' }}>Baliza</span>
    </span>
  )
}

export default function AppShell() {
  const [carteiras, setCarteiras] = useState<CarteiraResumo[]>([])
  const [carregou, setCarregou] = useState(false)
  const local = useLocation()
  const [carteira, setCarteira] = useState<string | undefined>()
  const [params, setParams] = useSearchParams()
  const nav = useNavigate()
  const aberto = params.get('p')

  useEffect(() => { api.carteiras().then(e => { setCarteiras(e.dados); setCarregou(true) }).catch(() => setCarregou(true)) }, [carteira]) // recarrega ao trocar (inclui carteiras novas do upload)
  const abrirProcesso = (cnj: string) => { const p = new URLSearchParams(params); p.set('p', cnj); setParams(p) }
  const fechar = () => { const p = new URLSearchParams(params); p.delete('p'); setParams(p) }

  return (
    <Ctx.Provider value={{ carteira, setCarteira, abrirProcesso, oab: 'SP100001' }}>
      <div className="ap" style={{ display: 'grid', gridTemplateRows: '64px 1fr', height: '100%' }}>
        <header className="moldura ap-cab" style={{ display: 'flex', alignItems: 'center', gap: 28, padding: '0 28px', borderBottom: '1px solid var(--linhaE)', zIndex: 5 }}>
          <button className="ap-logo" onClick={() => nav('/')} aria-label="Baliza, página inicial" style={{ background: 'none', border: 0, padding: 0 }}><Marca /></button>
          <nav className="ap-nav" style={{ display: 'flex', gap: 4 }}>
            {NAV.map(n => (
              <NavLink key={n.to} to={n.to} end={n.fim} className="ap-aba" style={({ isActive }) => ({
                padding: '8px 14px', textDecoration: 'none', fontSize: 14, position: 'relative',
                color: isActive ? 'var(--porc)' : 'var(--gelo-2)', transition: 'color var(--t-rapido) var(--ease)',
              })}>
                {({ isActive }) => (<>{n.rotulo}{isActive && <motion.span layoutId="nav-ativo" transition={suave('base')}
                  style={{ position: 'absolute', left: 14, right: 14, bottom: 2, height: 1.5, background: 'var(--champ)' }} />}</>)}
              </NavLink>
            ))}
          </nav>
          <div className="ap-esp" style={{ flex: 1 }} />
          <select className="ap-cart" aria-label="Carteira" value={carteira ?? ''} onChange={e => setCarteira(e.target.value || undefined)}
            style={{ background: 'transparent', color: 'var(--gelo)', border: '1px solid var(--linhaE)', padding: '7px 10px', fontSize: 13 }}>
            <option value="" style={{ color: '#000' }}>Todas as carteiras</option>
            {carteiras.map(c => <option key={c.id} value={c.id} style={{ color: '#000' }}>{c.nome}</option>)}
          </select>
          <span className="eyebrow ap-selo" style={{ color: 'var(--champ)', border: '1px solid rgba(210,190,140,.4)', padding: '5px 9px' }}>Confidencial · uso do comprador</span>
        </header>
        <main className="escuro ap-main" style={{ position: 'relative', overflow: 'auto', background: 'var(--veludo)' }}>
          {carregou && carteiras.length === 0 && !/^\/app\/?$/.test(local.pathname) ? (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={suave()}
              style={{ maxWidth: 560, margin: '18vh auto 0', padding: '0 24px', textAlign: 'center' }}>
              <span className="eyebrow" style={{ color: 'var(--gelo-3)' }}>Nenhuma carteira lida</span>
              <h1 className="serif" style={{ fontSize: 'clamp(32px, 4vw, 44px)', fontWeight: 400, margin: '14px 0 12px', color: 'var(--porc)' }}>
                Comece pela leitura da carteira.
              </h1>
              <p style={{ color: 'var(--gelo-2)', lineHeight: 1.6, margin: '0 0 28px' }}>
                Envie a planilha, o zip ou os PDFs em Início. Mapa, carteira e teses aparecem aqui ao fim da leitura.
              </p>
              <button className="btn" onClick={() => nav('/app')}
                style={{ padding: '12px 22px', minHeight: 44, background: 'rgba(210,190,140,.12)', border: '1px solid rgba(210,190,140,.5)', color: 'var(--champ)', cursor: 'pointer' }}>
                Ir para Início
              </button>
            </motion.div>
          ) : <Outlet />}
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

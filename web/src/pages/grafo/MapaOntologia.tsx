// Mapa da ontologia (2D): quem vende → do que se trata → quem está do outro lado. Agregado, legível de primeira.
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import type { ArestaGrafo, NoGrafo } from '../../lib/api'
import { fmtBRL, fmtBRLCurto, fmtInt } from '../../lib/format'
import { EASE, T, suave } from '../../lib/motion'
import Contador from './Contador'
import { COR_RISCO, RISCOS, RISCO_CURTO, agregar, chaveFita, deProcessos, type Contagem, type Destaque, type Mapa, type RiscoK, type TeseM } from './mapaDados'

export type CenaMapa = 'geral' | 'rastreio' | 'litigancia' | 'alto'

// superfícies veludo: aubergine um pouco mais claro, borda 1px de baixa opacidade, texto porcelana suave
const SUP: CSSProperties = { background: 'linear-gradient(180deg, rgba(122,75,107,.20) 0%, rgba(90,40,78,.13) 100%)', border: '1px solid rgba(216,200,214,.11)' }
const TXT = 'rgba(244,241,243,.9)'
const TXT2 = 'rgba(216,200,214,.72)'
const TXT3 = 'rgba(216,200,214,.48)'
const ALERTA = '#E07A6A'
const CHAMP = '#D2BE8C'
const COR_CART = ['#C9B3C6', '#9C7FA8', '#B8A27A']
const ESMAECIDO = 0.28

type Hover = { k: 'cart' | 'tese' | 'adv' | 'alerta' | 'fita' | 'grupo'; id: string; c?: string } | null
interface Dica { x: number; y: number; titulo: string; linhas: [string, ReactNode][]; nota?: string }

function useTamanho<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [t, setT] = useState({ w: 1440, h: 800 })
  useLayoutEffect(() => {
    const el = ref.current; if (!el) return
    const ro = new ResizeObserver(([e]) => setT({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el); return () => ro.disconnect()
  }, [])
  return [ref, t] as const
}
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v))
const fita = (x0: number, y0: number, x1: number, y1: number) => { const m = (x0 + x1) / 2; return `M${x0},${y0} C${m},${y0} ${m},${y1} ${x1},${y1}` }
const riscoTexto = (r: Contagem) => RISCOS.filter(k => r[k]).map(k => `${r[k]} ${RISCO_CURTO[k]}`).join(' · ') || '—'

function BarraRisco({ r, largura, altura = 6, atraso = 0 }: { r: Contagem; largura: number; altura?: number; atraso?: number }) {
  const n = RISCOS.reduce((s, k) => s + r[k], 0) || 1
  return (
    <div style={{ display: 'flex', width: largura, height: altura, gap: 1, transition: `width ${T.marco}s cubic-bezier(.2,.7,.2,1)` }}>
      {RISCOS.map(k => (
        <motion.div key={k} initial={{ width: 0 }} animate={{ width: Math.max(0, (r[k] / n) * largura - (r[k] ? 1 : 0)) }} transition={suave('lento', atraso)}
          style={{ height: '100%', background: COR_RISCO[k], opacity: k === 'nao_estimavel' ? 1 : 0.85 }} />
      ))}
    </div>
  )
}

interface Props {
  nos: NoGrafo[]; arestas: ArestaGrafo[]; alertas: any[]; cena: CenaMapa; topo: number; reduz: boolean
  abrirProcesso: (cnj: string) => void
}

export default function MapaOntologia({ nos, arestas, alertas, cena, topo, reduz, abrirProcesso }: Props) {
  const [ref, { w: W, h: H }] = useTamanho<HTMLDivElement>()
  const [filtro, setFiltro] = useState<string | undefined>()
  const [hover, setHover] = useState<Hover>(null)
  const [dica, setDica] = useState<Dica | null>(null)
  const [teseAberta, setTeseAberta] = useState<string | null>(null)

  const cheio = useMemo(() => agregar(nos, arestas, alertas), [nos, arestas, alertas])
  const m: Mapa = useMemo(() => (filtro ? agregar(nos, arestas, alertas, filtro) : cheio), [cheio, filtro, nos, arestas, alertas])
  useEffect(() => { if (filtro && !cheio.carts.some(c => c.id === filtro)) setFiltro(undefined) }, [cheio, filtro])
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setTeseAberta(null) }
    window.addEventListener('keydown', esc); return () => window.removeEventListener('keydown', esc)
  }, [])

  // ---------- layout em listas (nunca força): colunas proporcionais, alturas calculadas ----------
  const L = useMemo(() => {
    const PE = 64, PD = 40, base = H - 58
    const IW = Math.max(1100, W) - PE - PD
    const c1x = PE, c1w = clamp(IW * 0.2, 250, 360)
    const c2x = c1x + c1w + IW * 0.13, c2w = IW * 0.37
    const c3x = c2x + c2w + IW * 0.055, c3w = Math.max(250, W - PD - c3x)
    const y0 = topo + 6

    // coluna 2: departamentos → teses
    const depts = cheio.depts
    const nT = depts.reduce((s, d) => s + d.teses.length, 0)
    const CAB = 34, DH = 26, DG = 10
    const rowH = clamp((base - y0 - CAB - depts.length * (DH + DG)) / Math.max(1, nT), 26, 46)
    const tesePos = new Map<string, { y: number; h: number }>()
    const deptPos: { nome: string; y: number }[] = []
    let y = y0 + CAB
    depts.forEach(d => { deptPos.push({ nome: d.nome, y }); y += DH; d.teses.forEach(t => { tesePos.set(t.id, { y, h: rowH }); y += rowH }); y += DG })

    // escala da fita: px por processo (estável entre filtros)
    const k = Math.min((rowH - 6) / cheio.maxTese, 1.2)

    // coluna 1: rastreio (grupo) + carteiras
    const gY = y0 + 26, gH = 104
    const cartY0 = gY + gH + 52
    const cartPos = new Map<string, { y: number; h: number }>()
    let cy = cartY0
    cheio.carts.forEach(c => { const h = Math.max(146, c.n * k + 36); cartPos.set(c.id, { y: cy, h }); cy += h + 26 })

    // coluna 3: advogados adversos (top) + alertas
    const advN = Math.min(5, cheio.advs.length)
    const advRow = 30
    const advY = y0 + CAB
    const alY = advY + advN * advRow + 26 + CAB
    const nA = Math.max(1, cheio.alertas.length)
    const alH = clamp((base - alY - (nA - 1) * 6) / nA, 46, 78)
    return { cartFim: cy - 26, c1x, c1w, c2x, c2w, c3x, c3w, y0, CAB, DH, rowH, k, tesePos, deptPos, gY, gH, cartY0, cartPos, advN, advRow, advY, alY, alH }
  }, [W, H, topo, cheio])

  // fitas carteira → tese, empilhadas sem cruzar à toa
  const fitas = useMemo(() => {
    const out: { key: string; c: string; t: string; n: number; d: string; w: number; cor: string }[] = []
    const ordemTese = [...m.teses.values()].filter(t => L.tesePos.has(t.id)).sort((a, b) => L.tesePos.get(a.id)!.y - L.tesePos.get(b.id)!.y)
    const offTese = new Map<string, number>()
    ordemTese.forEach(t => { const p = L.tesePos.get(t.id)!; offTese.set(t.id, p.y + p.h / 2 - (t.n * L.k) / 2) })
    m.carts.forEach((c, ci) => {
      const p = L.cartPos.get(c.id); if (!p) return
      const tot = ordemTese.reduce((s, t) => s + (t.porCart[c.id] ?? 0), 0)
      let oy = p.y + p.h / 2 - (tot * L.k) / 2
      ordemTese.forEach(t => {
        const n = t.porCart[c.id] ?? 0; if (!n) return
        const w = n * L.k
        const ty = offTese.get(t.id)!; offTese.set(t.id, ty + w)
        out.push({ key: chaveFita(c.id, t.id), c: c.id, t: t.id, n, w, cor: COR_CART[ci % COR_CART.length], d: fita(L.c1x + L.c1w, oy + w / 2, L.c2x, ty + w / 2) })
        oy += w
      })
    })
    return out
  }, [m, L])
  const corCart = (id: string) => COR_CART[Math.max(0, cheio.carts.findIndex(c => c.id === id)) % COR_CART.length]

  // ---------- destaque: hover > cena ----------
  const grupoX = cheio.grupos.find(g => g.carts.length > 1)
  const advsTop = cheio.advs.slice(0, L.advN)
  const destaque: Destaque | null = useMemo(() => {
    const procsDe = (f: (p: Mapa['procs'][number]) => boolean) => m.procs.filter(f).map(p => p.id)
    if (hover) {
      switch (hover.k) {
        case 'cart': return deProcessos(m, procsDe(p => p.cart === hover.id), { carts: [hover.id] } as any)
        case 'tese': return deProcessos(m, procsDe(p => p.tese === hover.id), { teses: [hover.id] } as any)
        case 'adv': return deProcessos(m, procsDe(p => p.advs.includes(hover.id)), { advs: [hover.id] } as any)
        case 'fita': return deProcessos(m, procsDe(p => p.cart === hover.c && p.tese === hover.id))
        case 'alerta': { const a = m.alertas.find(x => x.id === hover.id); return a ? deProcessos(m, a.procs, { alertas: [a.id], advs: a.advs, teses: a.teses } as any) : null }
        case 'grupo': { const g = m.grupos.find(x => x.id === hover.id); return g ? deProcessos(m, procsDe(p => !!p.empresa && g.empresas.some(e => e.id === p.empresa)), { grupos: [g.id], carts: g.carts } as any) : null }
      }
    }
    if (cena === 'rastreio' && grupoX) {
      const minor = grupoX.empresas[grupoX.empresas.length - 1]
      return deProcessos(m, procsDe(p => p.empresa === minor.id), { grupos: [grupoX.id], carts: grupoX.carts, empresas: grupoX.empresas.map(e => e.id) } as any)
    }
    if (cena === 'litigancia') {
      const a = m.alertas.find(x => x.regra === 'A13') ?? m.alertas.find(x => x.advs.length)
      if (a) return deProcessos(m, a.procs, { alertas: [a.id], advs: a.advs, teses: a.teses } as any)
    }
    if (cena === 'alto') return deProcessos(m, procsDe(p => p.risco === 'alto'))
    return null
  }, [hover, cena, m, grupoX])
  const on = (k: keyof Destaque, id: string) => !destaque || destaque[k].has(id)
  const opa = (k: keyof Destaque, id: string) => (on(k, id) ? 1 : ESMAECIDO)

  // ---------- dica (tooltip) ----------
  const caixa = () => ref.current?.getBoundingClientRect()
  const mostrar = (e: React.PointerEvent, d: Omit<Dica, 'x' | 'y'>) => { const r = caixa(); if (r) setDica({ ...d, x: e.clientX - r.left, y: e.clientY - r.top }) }
  const mover = (e: React.PointerEvent) => { const r = caixa(); if (r) setDica(d => (d ? { ...d, x: e.clientX - r.left, y: e.clientY - r.top } : d)) }
  const sair = () => { setHover(null); setDica(null) }
  const hoverProps = (h: NonNullable<Hover>, d: () => Omit<Dica, 'x' | 'y'>) => ({
    onPointerEnter: (e: React.PointerEvent) => { setHover(h); mostrar(e, d()) }, onPointerMove: mover, onPointerLeave: sair,
  })

  const tese = (id: string) => m.teses.get(id)
  const dicaTese = (t: TeseM) => ({
    titulo: t.nome,
    linhas: [['Departamento', t.dept], ['Processos', fmtInt(t.n)], ['Valor da causa · ref.', fmtBRL(t.valor)], ['Risco', riscoTexto(t.risco)],
      ...m.carts.filter(c => t.porCart[c.id]).map(c => [c.curto, `${fmtInt(t.porCart[c.id])} processos`] as [string, string])] as [string, ReactNode][],
    nota: 'Clique para ver os processos',
  })

  // ---------- entrada coreografada ----------
  const [pronto, setPronto] = useState(false)
  useEffect(() => { const t = setTimeout(() => setPronto(true), 1400); return () => clearTimeout(t) }, [])
  // entrada em cascata; depois dela, o mesmo animate conduz o esmaecimento do destaque (sem atraso)
  const ent = (i: number, o = 1) => (reduz
    ? { initial: false as const, animate: { opacity: o }, transition: { duration: 0 } }
    : { initial: { opacity: 0, y: 12 }, animate: { opacity: o, y: 0 }, transition: pronto ? suave('marco') : suave('marco', 0.08 + i * 0.05) })
  const tr = reduz ? { duration: 0 } : { duration: T.marco, ease: EASE }

  const mg = cheio.advs.find(a => a.alerta)
  const mgIdx = mg ? advsTop.findIndex(a => a.id === mg.id) : -1
  const teseMg = mg ? [...mg.teses].sort((a, b) => (m.teses.get(b)?.n ?? 0) - (m.teses.get(a)?.n ?? 0)).find(t => cheio.alertas.some(al => al.advs.includes(mg.id) && al.teses.includes(t))) : undefined

  const barMax = clamp(L.c2w * 0.24, 80, 170)
  const legenda = useMemo(() => {
    if (hover || cena === 'geral') return null
    if (cena === 'rastreio' && grupoX) {
      const [maior, menor] = [grupoX.empresas[0], grupoX.empresas[grupoX.empresas.length - 1]]
      const nome = (e: typeof maior) => (cheio.carts.find(c => c.id === Object.keys(e.porCart)[0])?.curto ?? '').split(' ')[0]
      const nn = (e: typeof maior) => Object.values(e.porCart).reduce((a, b) => a + b, 0)
      return { titulo: 'Rastreio entre carteiras', cor: CHAMP, texto: `Mesma raiz ${grupoX.raiz} por ${grupoX.carts.length} escritórios: matriz em ${nome(maior)} (${nn(maior)}), ${menor.nome.replace(/^.*?(Filial)/, '$1')} em ${nome(menor)} (${nn(menor)}).` }
    }
    if (cena === 'litigancia') {
      const a = cheio.alertas.find(x => x.regra === 'A13')
      return a ? { titulo: 'Litigância abusiva · Rec. CNJ 159', cor: ALERTA, texto: `${a.titulo.replace(/ na tese .*/, '')} em ${m.teses.get(a.teses[0])?.nome.toLowerCase() ?? 'uma tese'}. Indício para revisão, não prova.` } : null
    }
    if (cena === 'alto') {
      const n = m.procs.filter(p => p.risco === 'alto').length
      const top = [...m.teses.values()].sort((a, b) => b.risco.alto - a.risco.alto)[0]
      return { titulo: 'Risco alto', cor: ALERTA, texto: `${n} processos em risco alto; ${top ? `${top.risco.alto} deles em ${top.nome.toLowerCase()}.` : ''}` }
    }
    return null
  }, [hover, cena, grupoX, cheio, m])
  const TeseAberta = teseAberta ? m.teses.get(teseAberta) : undefined

  return (
    <div ref={ref} style={{ position: 'absolute', inset: 0, overflow: 'hidden' }} onPointerLeave={sair}>
      {/* ---------------- camada SVG: fitas e arcos ---------------- */}
      <svg width={W} height={H} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }} aria-hidden>
        <g>
          {fitas.map((f, i) => {
            const ativo = on('fitas', f.key)
            const quente = hover?.k === 'fita' && hover.id === f.t && hover.c === f.c
            return (
              <motion.path key={f.key} d={f.d} fill="none" stroke={f.cor} strokeWidth={f.w} strokeLinecap="butt"
                initial={reduz ? false : { pathLength: 0, opacity: 0 }}
                animate={{ pathLength: 1, opacity: quente ? 0.62 : !destaque ? 0.24 : ativo ? 0.5 : 0.08, d: f.d, strokeWidth: f.w }}
                transition={reduz ? { duration: 0 } : { pathLength: { duration: T.camera, ease: EASE, delay: 0.35 + i * 0.025 }, opacity: { duration: T.marco, ease: EASE }, d: { duration: T.lento, ease: EASE }, strokeWidth: { duration: T.lento, ease: EASE } }}
                style={{ pointerEvents: 'stroke', cursor: 'pointer', mixBlendMode: 'screen' }}
                onPointerEnter={e => { setHover({ k: 'fita', id: f.t, c: f.c }); mostrar(e as any, { titulo: `${m.carts.find(c => c.id === f.c)?.curto} → ${tese(f.t)?.nome}`, linhas: [['Processos', fmtInt(f.n)]], nota: 'Clique para ver os processos da tese' }) }}
                onPointerMove={e => mover(e as any)} onPointerLeave={sair} onClick={() => setTeseAberta(f.t)} />
            )
          })}
        </g>

        {/* advogado com alerta → tese: fita de alerta */}
        {mg && mgIdx >= 0 && teseMg && L.tesePos.has(teseMg) && (() => {
          const tp = L.tesePos.get(teseMg)!
          const n = [...m.procs].filter(p => p.tese === teseMg && p.advs.includes(mg.id)).length
          const y0 = L.advY + mgIdx * L.advRow + L.advRow / 2
          const d = fita(L.c3x - 4, y0, L.c2x + L.c2w + 2, tp.y + tp.h / 2)
          const ativo = on('advs', mg.id) && on('teses', teseMg)
          return n > 0 && (
            <motion.path d={d} fill="none" stroke={ALERTA} strokeWidth={Math.max(2, n * L.k)} initial={reduz ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: !destaque ? 0.42 : ativo ? 0.7 : 0.08, d }}
              transition={reduz ? { duration: 0 } : { pathLength: { duration: T.camera, ease: EASE, delay: 0.9 }, opacity: { duration: T.marco, ease: EASE } }} />
          )
        })()}

        {/* rastreio: o grupo econômico se abre em arcos até as duas carteiras */}
        {grupoX && grupoX.empresas.map((e, ei) => {
          const alvo = Object.keys(e.porCart).sort((a, b) => e.porCart[b] - e.porCart[a])[0]
          const cp = alvo && L.cartPos.get(alvo); if (!cp) return null
          const yA = L.gY + 40 + ei * 22, yB = cp.y + 34
          const xo = L.c1x - 18 - ei * 16
          const d = `M${L.c1x},${yA} C${xo},${yA} ${xo},${yA} ${xo},${yA + 14} L${xo},${yB - 14} C${xo},${yB} ${xo},${yB} ${L.c1x},${yB}`
          const minor = ei === grupoX.empresas.length - 1 && ei > 0
          const ativo = on('grupos', grupoX.id) && (!destaque || destaque.empresas.has(e.id))
          return (
            <g key={e.id}>
              <motion.path d={d} fill="none" stroke={minor ? CHAMP : 'rgba(216,200,214,.6)'} strokeWidth={minor ? 2 : 1.25} strokeDasharray={minor ? undefined : '3 4'}
                initial={reduz ? false : { pathLength: 0 }} animate={{ pathLength: 1, opacity: ativo ? 1 : 0.25, d }}
                transition={reduz ? { duration: 0 } : { pathLength: { duration: T.camera, ease: EASE, delay: 0.5 + ei * 0.25 }, opacity: tr }} />
              <motion.circle cx={L.c1x} cy={yB} r={3} fill={minor ? CHAMP : 'rgba(216,200,214,.8)'} animate={{ opacity: ativo ? 1 : 0.25, cy: yB }} transition={tr} />
            </g>
          )
        })}
      </svg>

      {/* ---------------- coluna 1: rastreio + quem vende ---------------- */}
      <motion.div {...ent(0)} className="eyebrow" style={{ position: 'absolute', left: L.c1x, top: L.y0, color: CHAMP, fontSize: 10 }}>Rastreio · grupo econômico</motion.div>
      {grupoX && (
        <motion.div {...ent(1, opa('grupos', grupoX.id))} {...hoverProps({ k: 'grupo', id: grupoX.id }, () => ({
          titulo: `Grupo econômico · raiz ${grupoX.raiz}`,
          linhas: grupoX.empresas.map(e => [e.nome, Object.entries(e.porCart).map(([c, n]) => `${fmtInt(n)} em ${cheio.carts.find(x => x.id === c)?.curto ?? c}`).join(' · ')] as [string, string]),
          nota: 'Mesma raiz de CNPJ chegando por dois escritórios diferentes',
        }))}
          style={{ position: 'absolute', left: L.c1x, top: L.gY, width: L.c1w, height: L.gH, ...SUP, borderColor: on('grupos', grupoX.id) && destaque ? 'rgba(210,190,140,.55)' : 'rgba(210,190,140,.28)', padding: '12px 14px', transition: 'border-color .37s var(--ease)' }}>
          <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
            <span className="serif" style={{ fontSize: 19, color: TXT, whiteSpace: 'nowrap' }}>Grupo <span className="mono" style={{ fontSize: 14 }}>{grupoX.raiz}</span></span>
            <span className="eyebrow" style={{ fontSize: 9, color: CHAMP, whiteSpace: 'nowrap' }}>{grupoX.carts.length} carteiras</span>
          </div>
          <div style={{ fontSize: 11.5, color: TXT2, marginTop: 2 }}>mesma raiz de CNPJ em {grupoX.carts.length} escritórios</div>
          <div style={{ marginTop: 8, display: 'grid', gap: 3 }}>
            {grupoX.empresas.map((e, ei) => {
              const minor = ei === grupoX.empresas.length - 1 && ei > 0
              const [c, n] = Object.entries(e.porCart).sort((a, b) => b[1] - a[1])[0] ?? ['', 0]
              return (
                <div key={e.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11.5, color: minor ? CHAMP : TXT2 }}>
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{e.nome}</span>
                  <span className="mono" style={{ whiteSpace: 'nowrap', fontSize: 10.5 }}>{fmtInt(n)} · {cheio.carts.find(x => x.id === c)?.curto.split(' ')[0]}</span>
                </div>
              )
            })}
          </div>
        </motion.div>
      )}
      {/* demais grupos: separados, sem sobreposição */}
      {cheio.grupos.filter(g => g !== grupoX).map((g, gi) => (
        <motion.div key={g.id} {...ent(2, opa('grupos', g.id))} {...hoverProps({ k: 'grupo', id: g.id }, () => ({ titulo: `Grupo econômico · raiz ${g.raiz}`, linhas: g.empresas.map(e => [e.nome, `${fmtInt(Object.values(e.porCart).reduce((s, v) => s + v, 0))} processos`] as [string, string]), nota: 'Uma só carteira: sem rastro cruzado' }))}
          style={{ position: 'absolute', left: L.c1x + L.c1w + 22, top: L.gY + gi * 54, width: clamp(L.c2x - (L.c1x + L.c1w) - 44, 120, 200), ...SUP, padding: '8px 10px' }}>
          <div className="mono" style={{ fontSize: 11.5, color: TXT2 }}>Grupo {g.raiz}</div>
          <div style={{ fontSize: 10.5, color: TXT3, marginTop: 2 }}>{g.carts.length} carteira · sem rastro cruzado</div>
        </motion.div>
      ))}

      <motion.div {...ent(2)} className="eyebrow" style={{ position: 'absolute', left: L.c1x, top: L.cartY0 - 26, color: TXT3, fontSize: 10 }}>
        Quem vende · escritório → carteira
      </motion.div>
      {cheio.carts.map((c, i) => {
        const p = L.cartPos.get(c.id)!
        const filtrada = filtro === c.id, outra = !!filtro && !filtrada
        const pctAlto = c.n ? Math.round((c.risco.alto / c.n) * 100) : 0
        return (
          <motion.button key={c.id} {...ent(3 + i, outra ? 0.45 : opa('carts', c.id))} {...hoverProps({ k: 'cart', id: c.id }, () => ({
            titulo: c.nome, linhas: [['Escritório de origem', c.escritorio], ['Empresa-alvo', c.alvo], ['Risco', riscoTexto(c.risco)]],
            nota: filtrada ? 'Clique para limpar o filtro' : 'Clique para filtrar teses e fitas',
          }))}
            onClick={() => { setFiltro(f => (f === c.id ? undefined : c.id)); setTeseAberta(null) }}
            whileHover={reduz ? undefined : { x: 2 }}
            style={{ position: 'absolute', left: L.c1x, top: p.y, width: L.c1w, height: p.h, ...SUP, textAlign: 'left', padding: '14px 16px 14px 18px', color: TXT,
              borderColor: filtrada ? 'rgba(210,190,140,.6)' : 'rgba(216,200,214,.11)', transition: 'border-color .37s var(--ease)', display: 'flex', flexDirection: 'column' }}>
            <span aria-hidden style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: 3, background: corCart(c.id), opacity: 0.8 }} />
            <span className="eyebrow" style={{ fontSize: 9, color: TXT3, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{c.escritorio} →</span>
            <span className="serif" style={{ fontSize: 23, lineHeight: 1.1, marginTop: 5, color: TXT }}>{c.curto}</span>
            <span style={{ fontSize: 11.5, color: TXT3, marginTop: 3, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>alvo · {c.alvo}</span>
            <span style={{ flex: 1 }} />
            <span style={{ display: 'flex', gap: 14, alignItems: 'flex-end' }}>
              {[['processos', <Contador key="n" valor={c.n} atraso={0.3} />], ['valor · ref.', <Contador key="v" valor={c.valor} fmt={fmtBRLCurto} atraso={0.3} />], ['risco alto', <><Contador key="p" valor={pctAlto} atraso={0.3} />%</>]].map(([r, v], j) => (
                <span key={j} style={{ display: 'grid', gap: 1 }}>
                  <span className="serif" style={{ fontSize: 19, color: j === 2 && pctAlto ? '#EAA597' : TXT, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{v}</span>
                  <span className="eyebrow" style={{ fontSize: 8.5, color: TXT3, whiteSpace: 'nowrap', letterSpacing: '.12em' }}>{r}</span>
                </span>
              ))}
            </span>
            <span style={{ marginTop: 10 }}><BarraRisco r={c.risco} largura={L.c1w - 34} altura={4} atraso={0.5} /></span>
            {filtrada && <span className="eyebrow" style={{ position: 'absolute', right: 12, top: 12, fontSize: 8.5, color: CHAMP }}>Filtrando</span>}
          </motion.button>
        )
      })}

      {/* legenda da cena: o que o destaque está dizendo */}
      <AnimatePresence mode="wait">
        {legenda && (
          <motion.div key={cena} initial={reduz ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={suave('marco')}
            style={{ position: 'absolute', left: L.c1x, top: L.cartFim + 16, width: L.c1w, borderTop: `1px solid ${legenda.cor}`, paddingTop: 8, fontSize: 12, lineHeight: 1.5, color: TXT2 }}>
            <div className="eyebrow" style={{ fontSize: 9, color: legenda.cor, marginBottom: 4 }}>{legenda.titulo}</div>
            {legenda.texto}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ---------------- coluna 2: do que se trata ---------------- */}
      <motion.div {...ent(1)} style={{ position: 'absolute', left: L.c2x, top: L.y0, width: L.c2w, display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
        <span className="eyebrow" style={{ color: TXT3, fontSize: 10, whiteSpace: 'nowrap' }}>Do que se trata · teses</span>
        <span style={{ display: 'flex', gap: 10, whiteSpace: 'nowrap' }}>
          {RISCOS.map(k => (
            <span key={k} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 10.5, color: TXT3 }}>
              <span style={{ width: 8, height: 8, background: COR_RISCO[k], border: k === 'nao_estimavel' ? '1px solid rgba(216,200,214,.4)' : 0 }} />{RISCO_CURTO[k]}
            </span>
          ))}
        </span>
      </motion.div>
      {L.deptPos.map((d, di) => {
        const dm = m.depts.find(x => x.nome === d.nome)
        return (
          <motion.div key={d.nome} {...ent(2 + di)} style={{ position: 'absolute', left: L.c2x, top: d.y, width: L.c2w, height: L.DH, display: 'flex', alignItems: 'center', gap: 10, borderBottom: '1px solid rgba(216,200,214,.1)' }}>
            <span className="eyebrow" style={{ fontSize: 9.5, color: TXT2 }}>{d.nome}</span>
            <span className="mono" style={{ fontSize: 10, color: TXT3 }}>{fmtInt(dm?.n ?? 0)} proc.</span>
          </motion.div>
        )
      })}
      {cheio.depts.flatMap(d => d.teses).map((t0, i) => {
        const t = m.teses.get(t0.id) ?? t0
        const p = L.tesePos.get(t.id)!
        const ativo = on('teses', t.id)
        const aberta = teseAberta === t.id
        const alertaT = cheio.alertas.some(a => a.teses.includes(t.id) && a.gravidade === 'alta')
        return (
          <motion.button key={t.id} {...ent(3 + i * 0.5, ativo ? 1 : ESMAECIDO)} {...hoverProps({ k: 'tese', id: t.id }, () => dicaTese(t))}
            onClick={() => setTeseAberta(x => (x === t.id ? null : t.id))} whileHover={reduz ? undefined : { x: 3 }}
            style={{ position: 'absolute', left: L.c2x, top: p.y, width: L.c2w, height: p.h, display: 'flex', alignItems: 'center', gap: 12, padding: '0 10px 0 14px',
              background: aberta ? 'rgba(122,75,107,.32)' : hover?.k === 'tese' && hover.id === t.id ? 'rgba(122,75,107,.2)' : 'transparent',
              border: 0, borderBottom: '1px solid rgba(216,200,214,.06)', color: TXT, textAlign: 'left', transition: 'background .25s var(--ease)' }}>
            <span style={{ flex: 1, minWidth: 0, fontSize: 13.5, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: alertaT ? '#F0C2B8' : TXT }}>{t.nome}</span>
            <span style={{ width: barMax, display: 'flex', justifyContent: 'flex-start' }}>
              <BarraRisco r={t.risco} largura={Math.max(t.n ? 4 : 0, (t.n / cheio.maxTese) * barMax)} altura={7} atraso={0.4 + i * 0.03} />
            </span>
            <span className="serif" style={{ width: 30, textAlign: 'right', fontSize: 18, fontVariantNumeric: 'tabular-nums', color: TXT }}><Contador valor={t.n} atraso={0.3 + i * 0.03} /></span>
            <span className="mono" style={{ width: 54, fontSize: 10.5, color: t.risco.alto ? '#EAA597' : TXT3, whiteSpace: 'nowrap' }}>{t.risco.alto ? `${t.risco.alto} alto` : '0 alto'}</span>
          </motion.button>
        )
      })}

      {/* ---------------- coluna 3: do outro lado / sinais ---------------- */}
      <motion.div {...ent(2)} className="eyebrow" style={{ position: 'absolute', left: L.c3x, top: L.y0, color: TXT3, fontSize: 10 }}>Do outro lado · advogados adversos</motion.div>
      {advsTop.map((a, i) => {
        const max = Math.max(1, advsTop[0]?.n ?? 1, ...advsTop.map(x => x.n))
        return (
          <motion.div key={a.id} {...ent(3 + i, opa('advs', a.id))} {...hoverProps({ k: 'adv', id: a.id }, () => ({
            titulo: a.nome, linhas: [['OAB', a.oab], ['Processos', fmtInt(a.n)], ['Teses', [...a.teses].map(t => m.teses.get(t)?.nome ?? t).join(', ')]],
            nota: a.alerta ? 'Sinal Rec. CNJ 159: concentração de ações. Indício para revisão, não prova.' : undefined,
          }))}
            style={{ position: 'absolute', left: L.c3x, top: L.advY + i * L.advRow, width: L.c3w, height: L.advRow - 4, display: 'flex', alignItems: 'center', gap: 10, padding: '0 10px',
              ...(a.alerta ? { background: 'rgba(224,122,106,.08)', border: '1px solid rgba(224,122,106,.28)' } : { borderBottom: '1px solid rgba(216,200,214,.06)' }),
              cursor: 'default' }}>
            <span style={{ flex: 1, minWidth: 0, fontSize: 12.5, color: a.alerta ? '#F0C2B8' : TXT, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{a.nome}</span>
            <span className="mono" style={{ fontSize: 10, color: a.alerta ? ALERTA : TXT3 }}>{a.oab}</span>
            <span style={{ width: 46, height: 4, background: 'rgba(216,200,214,.08)', position: 'relative' }}>
              <motion.span initial={{ width: 0 }} animate={{ width: (a.n / max) * 46 }} transition={suave('lento', 0.5)} style={{ position: 'absolute', left: 0, top: 0, bottom: 0, background: a.alerta ? ALERTA : 'rgba(216,200,214,.5)' }} />
            </span>
            <span className="mono" style={{ width: 22, textAlign: 'right', fontSize: 11, color: TXT2 }}>{fmtInt(a.n)}</span>
          </motion.div>
        )
      })}
      <motion.div {...ent(5)} className="eyebrow" style={{ position: 'absolute', left: L.c3x, top: L.alY - L.CAB + 4, color: ALERTA, fontSize: 10, opacity: 0.85 }}>
        Alertas Rec. CNJ 159 · {fmtInt(cheio.alertas.length)}
      </motion.div>
      {cheio.alertas.map((a, i) => (
        <motion.div key={a.id} {...ent(6 + i * 0.6, opa('alertas', a.id))} {...hoverProps({ k: 'alerta', id: a.id }, () => ({
          titulo: a.titulo, linhas: [['Regra', `Rec. CNJ 159 · ${a.regra}`], ['Gravidade', a.gravidade], ['Processos', fmtInt(a.procs.size)]],
          nota: 'Indício para revisão, não prova de litigância abusiva.',
        }))}
          onClick={() => { const t = a.teses[0]; if (t) setTeseAberta(t) }}
          style={{ position: 'absolute', left: L.c3x, top: L.alY + i * (L.alH + 6), width: L.c3w, height: L.alH, ...SUP, padding: '8px 12px 8px 14px', cursor: a.teses.length ? 'pointer' : 'default',
            borderLeft: `2px solid ${a.gravidade === 'alta' ? ALERTA : a.gravidade === 'media' ? CHAMP : 'rgba(216,200,214,.3)'}`, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 3, overflow: 'hidden' }}>
          <div style={{ display: 'flex', gap: 8, alignItems: 'baseline' }}>
            <span className="mono" style={{ fontSize: 10, color: a.gravidade === 'alta' ? ALERTA : TXT2 }}>{a.regra}</span>
            <span className="eyebrow" style={{ fontSize: 8.5, color: TXT3 }}>{a.gravidade === 'media' ? 'média' : a.gravidade} · {fmtInt(a.procs.size)} proc.</span>
          </div>
          <div style={{ fontSize: 12, lineHeight: 1.3, color: TXT, overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box', WebkitLineClamp: L.alH > 62 ? 2 : 1, WebkitBoxOrient: 'vertical' }}>{a.titulo}</div>
        </motion.div>
      ))}

      {/* ---------------- painel lateral: processos da tese ---------------- */}
      <AnimatePresence>
        {TeseAberta && (
          <motion.aside key="painel" initial={reduz ? false : { x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={reduz ? { opacity: 0 } : { x: 40, opacity: 0 }} transition={suave('marco')}
            style={{ position: 'absolute', top: L.y0 - 6, right: 0, bottom: 0, width: Math.max(470, L.c3w + 90), background: 'rgba(36,19,35,.95)', backdropFilter: 'blur(10px)', borderLeft: '1px solid rgba(216,200,214,.12)', zIndex: 4, display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: '20px 24px 14px', borderBottom: '1px solid rgba(216,200,214,.1)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <span className="eyebrow" style={{ fontSize: 9.5, color: TXT3 }}>{TeseAberta.dept}{TeseAberta.tribunal ? ` · ${TeseAberta.tribunal}` : ''}{filtro ? ` · ${m.carts.find(c => c.id === filtro)?.curto}` : ''}</span>
                <button onClick={() => setTeseAberta(null)} aria-label="Fechar" style={{ background: 'transparent', border: 0, color: TXT2, fontSize: 18, lineHeight: 1 }}>×</button>
              </div>
              <div className="serif" style={{ fontSize: 26, color: TXT, marginTop: 6, lineHeight: 1.1 }}>{TeseAberta.nome}</div>
              <div style={{ display: 'flex', gap: 18, marginTop: 10, fontSize: 12, color: TXT2 }}>
                <span><b style={{ fontWeight: 500, color: TXT }}>{fmtInt(TeseAberta.n)}</b> processos</span>
                <span><b style={{ fontWeight: 500, color: TXT }}>{fmtBRLCurto(TeseAberta.valor)}</b> valor da causa · ref.</span>
              </div>
              <div style={{ marginTop: 10 }}><BarraRisco r={TeseAberta.risco} largura={Math.max(470, L.c3w + 90) - 48} altura={5} /></div>
              <div className="mono" style={{ fontSize: 10.5, color: TXT3, marginTop: 6 }}>{riscoTexto(TeseAberta.risco)}</div>
            </div>
            <div style={{ overflowY: 'auto', overflowX: 'hidden', flex: 1, padding: '6px 12px 24px', scrollbarColor: 'rgba(216,200,214,.18) transparent', scrollbarWidth: 'thin' }}>
              {m.procs.filter(p => p.tese === TeseAberta.id).sort((a, b) => RISCOS.indexOf(a.risco) - RISCOS.indexOf(b.risco) || b.valor - a.valor).map((p, i) => (
                <motion.button key={p.id} initial={reduz ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={suave('base', Math.min(i, 14) * 0.03)}
                  onClick={() => abrirProcesso(p.cnj)} whileHover={reduz ? undefined : { x: 2, backgroundColor: 'rgba(122,75,107,.22)' }}
                  style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr auto auto', gap: 14, alignItems: 'center', padding: '9px 12px', background: 'transparent', border: 0, borderBottom: '1px solid rgba(216,200,214,.06)', textAlign: 'left', color: TXT }}>
                  <span className="mono" style={{ fontSize: 11, color: TXT, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{p.cnj}{p.diverge && <span style={{ color: CHAMP, marginLeft: 8, fontSize: 9.5 }}>· revisão</span>}</span>
                  <span style={{ fontSize: 12, color: TXT2, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{fmtBRL(p.valor)}</span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 11.5, color: TXT2, whiteSpace: 'nowrap' }}>
                    <span style={{ width: 7, height: 7, borderRadius: '50%', background: p.risco === 'nao_estimavel' ? 'transparent' : COR_RISCO[p.risco as RiscoK], border: `1.5px solid ${p.risco === 'nao_estimavel' ? 'rgba(216,200,214,.5)' : COR_RISCO[p.risco]}` }} />
                    {p.risco === 'nao_estimavel' ? 'Não estimável' : `Risco ${RISCO_CURTO[p.risco]}`}
                  </span>
                </motion.button>
              ))}
            </div>
          </motion.aside>
        )}
      </AnimatePresence>

      {/* ---------------- dica ---------------- */}
      <AnimatePresence>
        {dica && (
          <motion.div key="dica" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}
            style={{ position: 'absolute', left: Math.min(dica.x + 16, W - 330), top: Math.min(dica.y + 16, H - 190), width: 310, pointerEvents: 'none', zIndex: 6,
              background: 'rgba(44,24,43,.97)', border: '1px solid rgba(216,200,214,.14)', boxShadow: '0 12px 34px rgba(12,5,12,.45)', padding: '12px 14px' }}>
            <div className="serif" style={{ fontSize: 16, color: TXT, lineHeight: 1.2 }}>{dica.titulo}</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '4px 12px', marginTop: 8, fontSize: 11.5 }}>
              {dica.linhas.map(([r, v], i) => (<Fragment key={i}><span style={{ color: TXT3, whiteSpace: 'nowrap' }}>{r}</span><span style={{ color: TXT2 }}>{v}</span></Fragment>))}
            </div>
            {dica.nota && <div className="eyebrow" style={{ fontSize: 8.5, color: CHAMP, marginTop: 9, letterSpacing: '.12em', lineHeight: 1.5 }}>{dica.nota}</div>}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

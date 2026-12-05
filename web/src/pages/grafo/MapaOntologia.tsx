// Mapa da ontologia (2D), uma carteira por vez: quem vende → do que se trata → quem está do outro lado.
// O que a liga a outras carteiras vira um cartão ("também aparece em"), nunca um segundo desenho.
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import type { ArestaGrafo, NoGrafo } from '../../lib/api'
import { fmtBRL, fmtBRLCurto, fmtInt } from '../../lib/format'
import { EASE, T, suave } from '../../lib/motion'
import Contador from './Contador'
import { COR_RISCO, RISCOS, RISCO_CURTO, agregar, chaveFita, deProcessos, nomeCurto, tambemEm, type Contagem, type Destaque, type Mapa, type RiscoK, type TeseM } from './mapaDados'

export type CenaMapa = 'geral' | 'rastreio' | 'litigancia' | 'alto'

const SUP: CSSProperties = { background: 'var(--sup-1)', border: '1px solid rgba(216,200,214,.10)' }
const TXT = 'var(--tx-1)'
const TXT2 = 'var(--tx-2)'
const TXT3 = 'var(--tx-3)'
const ALERTA = '#E07A6A'
const CHAMP = '#D2BE8C'
const FITA = '#C9B3C6'
const ESMAECIDO = 0.26

type Hover = { k: 'cart' | 'tese' | 'adv' | 'alerta' | 'fita' | 'tambem'; id: string } | null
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
const tituloAlerta = (t: string, m: Mapa) => t.replace(/ (?:na|da) tese (\S+)/, (_, k: string) => ` em ${(m.teses.get(`t:${k}`)?.nome ?? k).toLowerCase()}`).replace(/valor\(es\) da causa atípico\(s\)/, 'valores da causa atípicos').replace(/^1 valores da causa atípicos/, '1 valor da causa atípico')
const semMatriz = (nome: string) => nome.replace(/^.*?(Filial)/, '$1')

function BarraRisco({ r, largura, altura = 6, atraso = 0 }: { r: Contagem; largura: number; altura?: number; atraso?: number }) {
  const n = RISCOS.reduce((s, k) => s + r[k], 0) || 1
  return (
    <div style={{ display: 'flex', width: largura, height: altura, gap: 1 }}>
      {RISCOS.map(k => (
        <motion.div key={k} initial={{ width: 0 }} animate={{ width: Math.max(0, (r[k] / n) * largura - (r[k] ? 1 : 0)) }} transition={suave('lento', atraso)}
          style={{ height: '100%', background: COR_RISCO[k], opacity: k === 'alto' ? 0.9 : 0.55 }} />
      ))}
    </div>
  )
}

interface Props {
  nos: NoGrafo[]; arestas: ArestaGrafo[]; alertas: any[]; cart: string; cena: CenaMapa; topo: number; reduz: boolean
  /** celular: colunas empilhadas em lista vertical, sem fitas */
  movel?: boolean
  abrirProcesso: (cnj: string) => void
  trocar: (cartId: string) => void
}

export default function MapaOntologia({ nos, arestas, alertas, cart, cena, topo, reduz, abrirProcesso, trocar, movel }: Props) {
  const [ref, { w: W, h: H }] = useTamanho<HTMLDivElement>()
  const [hover, setHover] = useState<Hover>(null)
  const [dica, setDica] = useState<Dica | null>(null)
  const [teseAberta, setTeseAberta] = useState<string | null>(null)

  const m: Mapa = useMemo(() => agregar(nos, arestas, alertas, cart), [nos, arestas, alertas, cart])
  const c = m.carts.find(x => x.id === cart)
  const tb = useMemo(() => tambemEm(m, cart), [m, cart])
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setTeseAberta(null) }
    window.addEventListener('keydown', esc); return () => window.removeEventListener('keydown', esc)
  }, [])

  // ---------- layout em colunas, alturas calculadas ----------
  const L = useMemo(() => {
    const PE = 72, PD = 56, base = H - 72
    const IW = Math.max(1100, W) - PE - PD
    const c1x = PE, c1w = clamp(IW * 0.21, 280, 330)
    const c2x = c1x + c1w + IW * 0.13, c2w = clamp(IW * 0.36, 380, 600)
    const c3x = c2x + c2w + IW * 0.07, c3w = clamp(W - PD - c3x, 240, 380)
    const y0 = topo + 18, CAB = 40

    const nT = m.depts.reduce((s, d) => s + d.teses.length, 0)
    const DH = 30, DG = 18
    const rowH = clamp((base - y0 - CAB - m.depts.length * (DH + DG)) / Math.max(1, nT), 30, 44)
    const tesePos = new Map<string, { y: number; h: number }>()
    const deptPos: { nome: string; y: number }[] = []
    let y = y0 + CAB
    m.depts.forEach(d => { deptPos.push({ nome: d.nome, y }); y += DH; d.teses.forEach(t => { tesePos.set(t.id, { y, h: rowH }); y += rowH }); y += DG })

    const cardY = y0 + CAB, cardH = 214
    const tbY = cardY + cardH + 28, tbH = 118

    const advN = Math.min(5, m.advs.length), advRow = 34
    const advY = y0 + CAB
    const alY = advY + advN * advRow + 36 + CAB
    const alH = 58, alG = 10
    const alN = Math.max(0, Math.min(m.alertas.length, Math.floor((base - alY + alG) / (alH + alG))))
    return { c1x, c1w, c2x, c2w, c3x, c3w, y0, CAB, DH, rowH, tesePos, deptPos, cardY, cardH, tbY, tbH, advN, advRow, advY, alY, alH, alG, alN }
  }, [W, H, topo, m])

  // fitas carteira → tese: finas, uma cor, espessura discreta proporcional
  const fitas = useMemo(() => {
    const ordem = [...m.teses.values()].filter(t => t.n && L.tesePos.has(t.id)).sort((a, b) => L.tesePos.get(a.id)!.y - L.tesePos.get(b.id)!.y)
    const a = L.cardY + 40, b = L.cardY + L.cardH - 40
    return ordem.map((t, i) => {
      const p = L.tesePos.get(t.id)!
      const oy = ordem.length > 1 ? a + ((b - a) * i) / (ordem.length - 1) : (a + b) / 2
      return { key: chaveFita(cart, t.id), t: t.id, n: t.n, w: 1 + (t.n / m.maxTese) * 5, d: fita(L.c1x + L.c1w, oy, L.c2x - 6, p.y + p.h / 2) }
    })
  }, [m, L, cart])

  // ---------- destaque: hover > cena ----------
  const advsTop = m.advs.slice(0, L.advN)
  const procsTb = useMemo(() => (tb ? m.procs.filter(p => !!p.empresa && tb.grupo.empresas.some(e => e.id === p.empresa)).map(p => p.id) : []), [m, tb])
  const destaque: Destaque | null = useMemo(() => {
    const procsDe = (f: (p: Mapa['procs'][number]) => boolean) => m.procs.filter(f).map(p => p.id)
    if (hover) {
      switch (hover.k) {
        case 'cart': return null
        case 'tese': case 'fita': return deProcessos(m, procsDe(p => p.tese === hover.id), { teses: [hover.id] } as any)
        case 'adv': return deProcessos(m, procsDe(p => p.advs.includes(hover.id)), { advs: [hover.id] } as any)
        case 'alerta': { const a = m.alertas.find(x => x.id === hover.id); return a ? deProcessos(m, a.procs, { alertas: [a.id], advs: a.advs, teses: a.teses } as any) : null }
        case 'tambem': return deProcessos(m, procsTb)
      }
    }
    if (cena === 'rastreio' && tb) return deProcessos(m, procsTb)
    if (cena === 'litigancia') {
      const a = m.alertas.find(x => x.regra === 'A13') ?? m.alertas.find(x => x.advs.length)
      if (a) return deProcessos(m, a.procs, { alertas: [a.id], advs: a.advs, teses: a.teses } as any)
    }
    if (cena === 'alto') return deProcessos(m, procsDe(p => p.risco === 'alto'))
    return null
  }, [hover, cena, m, tb, procsTb])
  const on = (k: keyof Destaque, id: string) => !destaque || destaque[k].has(id)
  const opa = (k: keyof Destaque, id: string) => (on(k, id) ? 1 : ESMAECIDO)
  const tbAceso = (cena === 'rastreio' && !hover) || hover?.k === 'tambem'

  // ---------- dica ----------
  const caixa = () => ref.current?.getBoundingClientRect()
  const mostrar = (e: React.PointerEvent, d: Omit<Dica, 'x' | 'y'>) => { const r = caixa(); if (r) setDica({ ...d, x: e.clientX - r.left, y: e.clientY - r.top }) }
  const mover = (e: React.PointerEvent) => { const r = caixa(); if (r) setDica(d => (d ? { ...d, x: e.clientX - r.left, y: e.clientY - r.top } : d)) }
  const sair = () => { setHover(null); setDica(null) }
  const hoverProps = (h: NonNullable<Hover>, d: () => Omit<Dica, 'x' | 'y'>) => ({
    onPointerEnter: (e: React.PointerEvent) => { setHover(h); mostrar(e, d()) }, onPointerMove: mover, onPointerLeave: sair,
  })
  const dicaTese = (t: TeseM) => ({
    titulo: t.nome,
    linhas: [['Departamento', t.dept], ['Processos', fmtInt(t.n)], ['Valor da causa (ref.)', fmtBRL(t.valor)], ['Risco para o comprador', riscoTexto(t.risco)]] as [string, ReactNode][],
    nota: 'Clique para ver os processos',
  })

  // ---------- entrada coreografada ----------
  const [pronto, setPronto] = useState(false)
  useEffect(() => { const t = setTimeout(() => setPronto(true), 1200); return () => clearTimeout(t) }, [])
  const ent = (i: number, o = 1) => (reduz
    ? { initial: false as const, animate: { opacity: o }, transition: { duration: 0 } }
    : { initial: { opacity: 0, y: 10 }, animate: { opacity: o, y: 0 }, transition: pronto ? suave('marco') : suave('marco', 0.06 + i * 0.045) })

  const mg = m.advs.find(a => a.alerta)
  const mgIdx = mg ? advsTop.findIndex(a => a.id === mg.id) : -1
  const teseMg = mg ? [...mg.teses].sort((a, b) => (m.teses.get(b)?.n ?? 0) - (m.teses.get(a)?.n ?? 0)).find(t => m.alertas.some(al => al.advs.includes(mg.id) && al.teses.includes(t))) : undefined

  const barMax = clamp(L.c2w * 0.26, 90, 150)
  const legenda = useMemo(() => {
    if (hover || cena === 'geral') return null
    if (cena === 'rastreio' && tb) return { titulo: 'Rastreio', cor: CHAMP, texto: `O grupo ${tb.grupo.raiz} também está na Carteira ${nomeCurto(tb.cart.nome)}. Confira se a exposição já foi contada lá.` }
    if (cena === 'litigancia') {
      const a = m.alertas.find(x => x.regra === 'A13')
      return a ? { titulo: 'Litigância abusiva', cor: ALERTA, texto: `${a.titulo.replace(/ na tese .*/, '')}. Indício para revisão, não prova.` } : null
    }
    if (cena === 'alto') {
      const n = m.procs.filter(p => p.risco === 'alto').length
      const top = [...m.teses.values()].sort((a, b) => b.risco.alto - a.risco.alto)[0]
      return { titulo: 'Risco alto', cor: ALERTA, texto: `${n} processos${top?.risco.alto ? `, ${top.risco.alto} em ${top.nome.toLowerCase()}` : ''}.` }
    }
    return null
  }, [hover, cena, tb, m])
  const TeseAberta = teseAberta ? m.teses.get(teseAberta) : undefined
  const larguraPainel = Math.max(460, L.c3w + 80)
  if (!c) return null

  // ---------------- celular: carteira → teses → outro lado, em lista vertical ----------------
  if (movel) {
    const larg = Math.max(160, W - 28)
    const secao = (rot: ReactNode) => <div className="eyebrow" style={{ color: TXT3, fontSize: 10.5, margin: '6px 0 10px' }}>{rot}</div>
    const fade = (i: number, o = 1) => (reduz ? { initial: false as const, animate: { opacity: o } } : { initial: { opacity: 0 }, animate: { opacity: o }, transition: suave('base', Math.min(i, 8) * 0.03) })
    const procsTese = TeseAberta ? m.procs.filter(p => p.tese === TeseAberta.id).sort((a, b) => RISCOS.indexOf(a.risco) - RISCOS.indexOf(b.risco) || b.valor - a.valor) : []
    return (
      <div ref={ref} className="mp-movel" style={{ padding: '6px 14px 40px', display: 'flex', flexDirection: 'column', gap: 22, color: TXT }}>
        <section>
          {secao('Carteira')}
          <motion.div {...fade(0)} style={{ ...SUP, padding: '18px 16px', display: 'flex', flexDirection: 'column' }}>
            <span className="eyebrow" style={{ fontSize: 10, color: TXT3 }}>{c.escritorio}</span>
            <span className="serif" style={{ fontSize: 30, lineHeight: 1.05, marginTop: 8 }}>{c.curto}</span>
            <span style={{ fontSize: 14, color: TXT3, marginTop: 4 }}>{c.alvo}</span>
            <span style={{ display: 'flex', gap: 18, alignItems: 'flex-end', marginTop: 16, flexWrap: 'wrap' }}>
              {([['processos', fmtInt(c.n)], ['valor da causa', fmtBRLCurto(c.valor)], ['risco alto', fmtInt(c.risco.alto)]] as [string, string][]).map(([r, v], j) => (
                <span key={j} style={{ display: 'grid', gap: 2 }}>
                  <span className="serif" style={{ fontSize: 24, color: j === 2 && c.risco.alto ? '#EAA597' : TXT, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{v}</span>
                  <span className="eyebrow" style={{ fontSize: 9.5, color: TXT3, whiteSpace: 'nowrap', letterSpacing: '.12em' }}>{r}</span>
                </span>
              ))}
            </span>
            <span style={{ marginTop: 14 }}><BarraRisco r={c.risco} largura={larg - 34} altura={3} /></span>
          </motion.div>
          {tb && (
            <button onClick={() => trocar(tb.cart.id)}
              style={{ display: 'block', width: '100%', marginTop: 10, textAlign: 'left', padding: '14px 16px', color: TXT, minHeight: 48,
                background: tbAceso ? 'var(--champ-fill)' : 'transparent', border: `1px solid ${tbAceso ? 'var(--champ-borda)' : 'rgba(210,190,140,.22)'}` }}>
              <span className="eyebrow" style={{ fontSize: 9.5, color: CHAMP }}>Também aparece em</span>
              <span style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 6 }}>
                <span className="serif" style={{ fontSize: 22 }}>Carteira {nomeCurto(tb.cart.nome)}</span>
                <span aria-hidden style={{ color: CHAMP, fontSize: 15 }}>→</span>
              </span>
              <span style={{ display: 'block', fontSize: 14, color: TXT2, marginTop: 4 }}>{semMatriz(tb.empresa)}, {fmtInt(tb.n)} processos</span>
              <span className="mono" style={{ display: 'block', fontSize: 11, color: TXT3, marginTop: 6 }}>grupo {tb.grupo.raiz}</span>
            </button>
          )}
          {legenda && (
            <div style={{ marginTop: 14, borderTop: `1px solid ${legenda.cor}`, paddingTop: 10, fontSize: 14.5, lineHeight: 1.55, color: TXT2 }}>
              <div className="eyebrow" style={{ fontSize: 9.5, color: legenda.cor, marginBottom: 6 }}>{legenda.titulo}</div>
              {legenda.texto}
            </div>
          )}
        </section>

        <section>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
            {secao('Teses')}
            <span style={{ display: 'flex', gap: 10 }}>
              {(['alto', 'medio', 'baixo'] as RiscoK[]).map(k => (
                <span key={k} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11.5, color: TXT3 }}>
                  <span style={{ width: 6, height: 6, background: COR_RISCO[k], opacity: k === 'alto' ? 0.9 : 0.55 }} />{RISCO_CURTO[k]}
                </span>
              ))}
            </span>
          </div>
          {m.depts.map(d => (
            <div key={d.nome} style={{ marginBottom: 10 }}>
              <div className="eyebrow" style={{ fontSize: 9.5, color: TXT3, padding: '8px 0 6px', borderBottom: '1px solid rgba(216,200,214,.08)' }}>{d.nome}</div>
              {d.teses.map((t, i) => (
                <motion.button key={t.id} {...fade(i, on('teses', t.id) ? 1 : ESMAECIDO)} onClick={() => setTeseAberta(t.id)}
                  style={{ width: '100%', minHeight: 52, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto', columnGap: 12, rowGap: 6, alignItems: 'center',
                    padding: '10px 4px 10px 10px', background: 'transparent', border: 0, borderBottom: '1px solid rgba(216,200,214,.06)', color: TXT, textAlign: 'left' }}>
                  <span style={{ fontSize: 15, lineHeight: 1.3 }}>{t.nome}</span>
                  <span className="serif" style={{ gridRow: '1 / 3', gridColumn: 2, fontSize: 20, fontVariantNumeric: 'tabular-nums' }}>{fmtInt(t.n)}</span>
                  <BarraRisco r={t.risco} largura={Math.max(4, (t.n / m.maxTese) * Math.min(220, larg - 80))} altura={4} />
                </motion.button>
              ))}
            </div>
          ))}
        </section>

        {advsTop.length > 0 && (
          <section>
            {secao('Advogados da parte contrária')}
            {advsTop.map(a => (
              <div key={a.id} style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 44, borderBottom: '1px solid rgba(216,200,214,.06)', opacity: opa('advs', a.id) }}>
                {a.alerta && <span aria-hidden style={{ width: 6, height: 6, borderRadius: '50%', background: ALERTA, flex: 'none' }} />}
                <span style={{ flex: 1, minWidth: 0, fontSize: 15, color: a.alerta ? '#F0C2B8' : TXT2 }}>{a.nome}</span>
                <span className="mono" style={{ width: 26, textAlign: 'right', fontSize: 13, color: TXT2 }}>{fmtInt(a.n)}</span>
              </div>
            ))}
          </section>
        )}

        {m.alertas.length > 0 && (
          <section>
            {secao(<>Indícios Rec. CNJ 159 <span style={{ color: ALERTA }}>· {fmtInt(m.alertas.length)}</span></>)}
            <div style={{ display: 'grid', gap: 8 }}>
              {m.alertas.map(a => {
                const cor = a.gravidade === 'alta' ? ALERTA : a.gravidade === 'media' ? CHAMP : 'rgba(216,200,214,.3)'
                const t = a.teses[0]
                const abre = !!(t && m.teses.get(t)?.n)
                return (
                  <button key={a.id} disabled={!abre} onClick={() => abre && setTeseAberta(t)}
                    style={{ ...SUP, borderLeft: `2px solid ${cor}`, padding: '10px 14px', minHeight: 48, textAlign: 'left', color: TXT, opacity: opa('alertas', a.id), cursor: abre ? 'pointer' : 'default' }}>
                    <span className="mono" style={{ display: 'block', fontSize: 11, color: a.gravidade === 'alta' ? ALERTA : TXT3 }}>{a.regra} · {fmtInt(a.procs.size)} proc.</span>
                    <span style={{ display: 'block', fontSize: 14.5, lineHeight: 1.4, color: TXT2, marginTop: 4 }}>{tituloAlerta(a.titulo, m)}</span>
                  </button>
                )
              })}
            </div>
          </section>
        )}

        {/* processos da tese: tela cheia */}
        <AnimatePresence>
          {TeseAberta && (
            <motion.div key="painel" role="dialog" aria-modal aria-label={TeseAberta.nome} className="escuro"
              initial={reduz ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={reduz ? { opacity: 0 } : { opacity: 0, y: 24 }} transition={suave('base')}
              style={{ position: 'fixed', inset: 0, zIndex: 40, background: 'var(--sup-2)', display: 'flex', flexDirection: 'column' }}>
              <div style={{ padding: '10px 14px 14px', borderBottom: '1px solid rgba(216,200,214,.1)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
                  <span className="eyebrow" style={{ fontSize: 10, color: TXT3 }}>{TeseAberta.dept}{TeseAberta.tribunal ? ` · ${TeseAberta.tribunal}` : ''} · {c.curto}</span>
                  <button onClick={() => setTeseAberta(null)} aria-label="Fechar"
                    style={{ width: 44, height: 44, flex: 'none', background: 'transparent', border: '1px solid var(--linhaE)', color: TXT, fontSize: 20, lineHeight: 1 }}>×</button>
                </div>
                <div className="serif" style={{ fontSize: 26, color: TXT, marginTop: 4, lineHeight: 1.1 }}>{TeseAberta.nome}</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 16px', marginTop: 8, fontSize: 14, color: TXT2 }}>
                  <span><b style={{ fontWeight: 500, color: TXT }}>{fmtInt(TeseAberta.n)}</b> processos</span>
                  <span><b style={{ fontWeight: 500, color: TXT }}>{fmtBRLCurto(TeseAberta.valor)}</b> valor da causa (ref.)</span>
                </div>
                <div style={{ marginTop: 10 }}><BarraRisco r={TeseAberta.risco} largura={larg} altura={4} /></div>
                <div className="mono" style={{ fontSize: 11, color: TXT3, marginTop: 6 }}>{riscoTexto(TeseAberta.risco)}</div>
              </div>
              <div style={{ overflowY: 'auto', flex: 1, padding: '4px 14px 24px' }}>
                {procsTese.map(p => (
                  <button key={p.id} onClick={() => abrirProcesso(p.cnj)}
                    style={{ width: '100%', display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto', gap: '4px 12px', alignItems: 'center', padding: '12px 2px', minHeight: 52, background: 'transparent', border: 0, borderBottom: '1px solid rgba(216,200,214,.06)', textAlign: 'left', color: TXT }}>
                    <span className="mono" style={{ fontSize: 13, color: TXT }}>{p.cnj}</span>
                    <span style={{ fontSize: 14, color: TXT2, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{fmtBRL(p.valor)}</span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13, color: TXT2 }}>
                      <span style={{ width: 7, height: 7, borderRadius: '50%', background: p.risco === 'nao_estimavel' ? 'transparent' : COR_RISCO[p.risco as RiscoK], border: `1.5px solid ${p.risco === 'nao_estimavel' ? 'rgba(216,200,214,.5)' : COR_RISCO[p.risco]}` }} />
                      {p.risco === 'nao_estimavel' ? 'Não estimável' : `Risco ${RISCO_CURTO[p.risco]}`}
                    </span>
                    {p.diverge ? <span style={{ color: CHAMP, fontSize: 12, textAlign: 'right' }}>diverge da avaliação</span> : <span />}
                  </button>
                ))}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    )
  }

  return (
    <div ref={ref} style={{ position: 'absolute', inset: 0, overflow: 'hidden' }} onPointerLeave={sair}>
      {/* ---------------- fitas ---------------- */}
      <svg width={W} height={H} style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }} aria-hidden>
        {fitas.map((f, i) => {
          const ativo = on('teses', f.t)
          return (
            <motion.path key={f.key} d={f.d} fill="none" stroke={FITA} strokeWidth={f.w} strokeLinecap="round"
              initial={reduz ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: !destaque ? 0.2 : ativo ? 0.55 : 0.05 }}
              transition={reduz ? { duration: 0 } : { pathLength: { duration: T.camera, ease: EASE, delay: 0.3 + i * 0.03 }, opacity: { duration: T.marco, ease: EASE } }}
              style={{ pointerEvents: 'stroke', cursor: 'pointer' }}
              onPointerEnter={e => { setHover({ k: 'fita', id: f.t }); mostrar(e as any, { titulo: m.teses.get(f.t)?.nome ?? '', linhas: [['Processos', fmtInt(f.n)]], nota: 'Clique para ver os processos' }) }}
              onPointerMove={e => mover(e as any)} onPointerLeave={sair} onClick={() => setTeseAberta(f.t)} />
          )
        })}
        {/* advogado com indício → tese: o único traço vermelho do mapa */}
        {mg && mgIdx >= 0 && teseMg && L.tesePos.has(teseMg) && (() => {
          const tp = L.tesePos.get(teseMg)!
          const y0 = L.advY + mgIdx * L.advRow + L.advRow / 2
          const d = fita(L.c3x - 8, y0, L.c2x + L.c2w + 8, tp.y + tp.h / 2)
          const ativo = on('advs', mg.id) && on('teses', teseMg)
          return (
            <motion.path d={d} fill="none" stroke={ALERTA} strokeWidth={1.5} strokeLinecap="round" initial={reduz ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: !destaque ? 0.45 : ativo ? 0.85 : 0.06 }}
              transition={reduz ? { duration: 0 } : { pathLength: { duration: T.camera, ease: EASE, delay: 0.8 }, opacity: { duration: T.marco, ease: EASE } }} />
          )
        })()}
      </svg>

      {/* ---------------- coluna 1: a carteira ---------------- */}
      <motion.div {...ent(0)} className="eyebrow" style={{ position: 'absolute', left: L.c1x, top: L.y0, color: TXT3, fontSize: 10 }}>Carteira</motion.div>
      <motion.div {...ent(1)} {...hoverProps({ k: 'cart', id: c.id }, () => ({
        titulo: c.nome, linhas: [['Escritório de origem', c.escritorio], ['Empresa-alvo', c.alvo], ['Risco para o comprador', riscoTexto(c.risco)]],
      }))}
        style={{ position: 'absolute', left: L.c1x, top: L.cardY, width: L.c1w, height: L.cardH, ...SUP, padding: '20px 22px', color: TXT, display: 'flex', flexDirection: 'column' }}>
        <span className="eyebrow" style={{ fontSize: 9, color: TXT3, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{c.escritorio}</span>
        <span className="serif" style={{ fontSize: 30, lineHeight: 1.05, marginTop: 8, color: TXT }}>{c.curto}</span>
        <span style={{ fontSize: 12, color: TXT3, marginTop: 4, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{c.alvo}</span>
        <span style={{ flex: 1 }} />
        <span style={{ display: 'flex', gap: 18, alignItems: 'flex-end' }}>
          {([['processos', <Contador key="n" valor={c.n} atraso={0.2} />], ['valor da causa', <Contador key="v" valor={c.valor} fmt={fmtBRLCurto} atraso={0.2} />], ['risco alto', <Contador key="p" valor={c.risco.alto} atraso={0.2} />]] as [string, ReactNode][]).map(([r, v], j) => (
            <span key={j} style={{ display: 'grid', gap: 2 }}>
              <span className="serif" style={{ fontSize: 22, color: j === 2 && c.risco.alto ? '#EAA597' : TXT, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{v}</span>
              <span className="eyebrow" style={{ fontSize: 8.5, color: TXT3, whiteSpace: 'nowrap', letterSpacing: '.12em' }}>{r}</span>
            </span>
          ))}
        </span>
        <span style={{ marginTop: 14 }}><BarraRisco r={c.risco} largura={L.c1w - 44} altura={3} atraso={0.4} /></span>
      </motion.div>

      {/* também aparece em: o rastreio entre carteiras como nota, com clique que troca */}
      {tb && (
        <motion.button {...ent(2)} {...hoverProps({ k: 'tambem', id: tb.grupo.id }, () => ({
          titulo: `Grupo econômico ${tb.grupo.raiz}`,
          linhas: tb.grupo.empresas.map(e => [semMatriz(e.nome), Object.entries(e.porCart).map(([k, n]) => `${fmtInt(n)} em ${nomeCurto(m.carts.find(x => x.id === k)?.nome ?? k)}`).join(' · ')] as [string, string]),
          nota: `Clique para abrir a Carteira ${nomeCurto(tb.cart.nome)}`,
        }))}
          onClick={() => { sair(); trocar(tb.cart.id) }} whileHover={reduz ? undefined : { x: 3 }}
          style={{ position: 'absolute', left: L.c1x, top: L.tbY, width: L.c1w, minHeight: L.tbH, textAlign: 'left', padding: '16px 22px', color: TXT,
            background: tbAceso ? 'var(--champ-fill)' : 'transparent', border: `1px solid ${tbAceso ? 'var(--champ-borda)' : 'rgba(210,190,140,.22)'}`,
            transition: 'background var(--t-marco) var(--ease), border-color var(--t-marco) var(--ease)' }}>
          <span className="eyebrow" style={{ fontSize: 9, color: CHAMP }}>Também aparece em</span>
          <span style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 8 }}>
            <span className="serif" style={{ fontSize: 22, color: TXT }}>Carteira {nomeCurto(tb.cart.nome)}</span>
            <span aria-hidden style={{ color: CHAMP, fontSize: 15 }}>→</span>
          </span>
          <span style={{ display: 'block', fontSize: 12.5, color: TXT2, marginTop: 4 }}>{semMatriz(tb.empresa)}, {fmtInt(tb.n)} processos</span>
          <span className="mono" style={{ display: 'block', fontSize: 10.5, color: TXT3, marginTop: 6 }}>grupo {tb.grupo.raiz}</span>
        </motion.button>
      )}

      {/* legenda da cena */}
      <AnimatePresence mode="wait">
        {legenda && (
          <motion.div key={cena} initial={reduz ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={suave('marco')}
            style={{ position: 'absolute', left: L.c1x, top: (tb ? L.tbY + L.tbH : L.cardY + L.cardH) + 28, width: L.c1w, borderTop: `1px solid ${legenda.cor}`, paddingTop: 10, fontSize: 12.5, lineHeight: 1.55, color: TXT2 }}>
            <div className="eyebrow" style={{ fontSize: 9, color: legenda.cor, marginBottom: 6 }}>{legenda.titulo}</div>
            {legenda.texto}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ---------------- coluna 2: teses ---------------- */}
      <motion.div {...ent(1)} style={{ position: 'absolute', left: L.c2x, top: L.y0, width: L.c2w, display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
        <span className="eyebrow" style={{ color: TXT3, fontSize: 10 }}>Teses</span>
        <span style={{ display: 'flex', gap: 12 }}>
          {(['alto', 'medio', 'baixo'] as RiscoK[]).map(k => (
            <span key={k} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 10.5, color: TXT3 }}>
              <span style={{ width: 6, height: 6, background: COR_RISCO[k], opacity: k === 'alto' ? 0.9 : 0.55 }} />{RISCO_CURTO[k]}
            </span>
          ))}
        </span>
      </motion.div>
      {L.deptPos.map((d, di) => (
        <motion.div key={d.nome} {...ent(2 + di)} style={{ position: 'absolute', left: L.c2x, top: d.y, width: L.c2w, height: L.DH, display: 'flex', alignItems: 'flex-end', paddingBottom: 6, borderBottom: '1px solid rgba(216,200,214,.08)' }}>
          <span className="eyebrow" style={{ fontSize: 9, color: TXT3 }}>{d.nome}</span>
        </motion.div>
      ))}
      {m.depts.flatMap(d => d.teses).map((t, i) => {
        const p = L.tesePos.get(t.id)!
        const ativo = on('teses', t.id)
        const aberta = teseAberta === t.id
        return (
          <motion.button key={t.id} {...ent(3 + i * 0.4, ativo ? 1 : ESMAECIDO)} {...hoverProps({ k: 'tese', id: t.id }, () => dicaTese(t))}
            onClick={() => setTeseAberta(x => (x === t.id ? null : t.id))} whileHover={reduz ? undefined : { x: 3 }}
            style={{ position: 'absolute', left: L.c2x, top: p.y, width: L.c2w, height: p.h, display: 'flex', alignItems: 'center', gap: 16, padding: '0 4px 0 14px',
              background: aberta ? 'var(--sup-3)' : hover?.k === 'tese' && hover.id === t.id ? 'var(--sup-2)' : 'transparent',
              border: 0, color: TXT, textAlign: 'left', transition: 'background .25s var(--ease)' }}>
            <span style={{ flex: 1, minWidth: 0, fontSize: 14, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: TXT }}>{t.nome}</span>
            <span style={{ width: barMax, display: 'flex' }}>
              <BarraRisco r={t.risco} largura={Math.max(4, (t.n / m.maxTese) * barMax)} altura={4} atraso={0.35 + i * 0.03} />
            </span>
            <span className="serif" style={{ width: 30, textAlign: 'right', fontSize: 18, fontVariantNumeric: 'tabular-nums', color: TXT }}><Contador valor={t.n} atraso={0.25 + i * 0.03} /></span>
          </motion.button>
        )
      })}

      {/* ---------------- coluna 3: do outro lado ---------------- */}
      <motion.div {...ent(2)} className="eyebrow" style={{ position: 'absolute', left: L.c3x, top: L.y0, color: TXT3, fontSize: 10 }}>Advogados da parte contrária</motion.div>
      {advsTop.map((a, i) => {
        const max = Math.max(1, ...advsTop.map(x => x.n))
        return (
          <motion.div key={a.id} {...ent(3 + i, opa('advs', a.id))} {...hoverProps({ k: 'adv', id: a.id }, () => ({
            titulo: a.nome, linhas: [['OAB', a.oab], ['Processos', fmtInt(a.n)], ['Teses', [...a.teses].map(t => m.teses.get(t)?.nome ?? t).join(', ')]],
            nota: a.alerta ? 'Rec. CNJ 159: concentração de ações. Indício, não prova.' : undefined,
          }))}
            style={{ position: 'absolute', left: L.c3x, top: L.advY + i * L.advRow, width: L.c3w, height: L.advRow, display: 'flex', alignItems: 'center', gap: 12, borderBottom: '1px solid rgba(216,200,214,.06)', cursor: 'default' }}>
            {a.alerta && <span aria-hidden style={{ width: 5, height: 5, borderRadius: '50%', background: ALERTA, flex: 'none' }} />}
            <span style={{ flex: 1, minWidth: 0, fontSize: 13, color: a.alerta ? '#F0C2B8' : TXT2, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{a.nome}</span>
            <span style={{ width: 40, height: 2, background: 'rgba(216,200,214,.08)', position: 'relative' }}>
              <motion.span initial={{ width: 0 }} animate={{ width: (a.n / max) * 40 }} transition={suave('lento', 0.4)} style={{ position: 'absolute', left: 0, top: 0, bottom: 0, background: a.alerta ? ALERTA : 'rgba(216,200,214,.45)' }} />
            </span>
            <span className="mono" style={{ width: 22, textAlign: 'right', fontSize: 11, color: TXT3 }}>{fmtInt(a.n)}</span>
          </motion.div>
        )
      })}
      {m.alertas.length > 0 && (
        <motion.div {...ent(5)} className="eyebrow" style={{ position: 'absolute', left: L.c3x, top: L.alY - L.CAB, color: TXT3, fontSize: 10 }}>
          Indícios Rec. CNJ 159 <span style={{ color: ALERTA }}>· {fmtInt(m.alertas.length)}</span>
        </motion.div>
      )}
      {m.alertas.slice(0, L.alN).map((a, i) => {
        const cor = a.gravidade === 'alta' ? ALERTA : a.gravidade === 'media' ? CHAMP : 'rgba(216,200,214,.3)'
        return (
          <motion.div key={a.id} {...ent(6 + i * 0.5, opa('alertas', a.id))} {...hoverProps({ k: 'alerta', id: a.id }, () => ({
            titulo: tituloAlerta(a.titulo, m), linhas: [['Regra', `Rec. CNJ 159 · ${a.regra}`], ['Gravidade', a.gravidade === 'media' ? 'média' : a.gravidade], ['Processos', fmtInt(a.procs.size)]],
            nota: 'Indício, não prova de litigância abusiva.',
          }))}
            onClick={() => { const t = a.teses[0]; if (t && m.teses.get(t)?.n) setTeseAberta(t) }}
            style={{ position: 'absolute', left: L.c3x, top: L.alY + i * (L.alH + L.alG), width: L.c3w, height: L.alH, ...SUP, borderLeft: `2px solid ${cor}`, padding: '0 14px',
              cursor: a.teses.length ? 'pointer' : 'default', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 4, overflow: 'hidden' }}>
            <span className="mono" style={{ fontSize: 10, color: a.gravidade === 'alta' ? ALERTA : TXT3 }}>{a.regra} · {fmtInt(a.procs.size)} proc.</span>
            <span style={{ fontSize: 12.5, lineHeight: 1.3, color: TXT2, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{tituloAlerta(a.titulo, m)}</span>
          </motion.div>
        )
      })}
      {m.alertas.length > L.alN && L.alN > 0 && (
        <motion.div {...ent(9)} style={{ position: 'absolute', left: L.c3x, top: L.alY + L.alN * (L.alH + L.alG) + 2, fontSize: 11.5, color: TXT3 }}>
          + {fmtInt(m.alertas.length - L.alN)} de gravidade menor
        </motion.div>
      )}

      {/* ---------------- painel: processos da tese ---------------- */}
      <AnimatePresence>
        {TeseAberta && (
          <motion.aside key="painel" initial={reduz ? false : { x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={reduz ? { opacity: 0 } : { x: 40, opacity: 0 }} transition={suave('marco')}
            style={{ position: 'absolute', top: L.y0 - 6, right: 0, bottom: 0, width: larguraPainel, background: 'var(--sup-2)', borderLeft: '1px solid rgba(216,200,214,.12)', zIndex: 4, display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: '22px 26px 16px', borderBottom: '1px solid rgba(216,200,214,.1)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <span className="eyebrow" style={{ fontSize: 9.5, color: TXT3 }}>{TeseAberta.dept}{TeseAberta.tribunal ? ` · ${TeseAberta.tribunal}` : ''} · {c.curto}</span>
                <button onClick={() => setTeseAberta(null)} aria-label="Fechar" style={{ background: 'transparent', border: 0, color: TXT2, fontSize: 18, lineHeight: 1 }}>×</button>
              </div>
              <div className="serif" style={{ fontSize: 26, color: TXT, marginTop: 6, lineHeight: 1.1 }}>{TeseAberta.nome}</div>
              <div style={{ display: 'flex', gap: 18, marginTop: 10, fontSize: 12, color: TXT2 }}>
                <span><b style={{ fontWeight: 500, color: TXT }}>{fmtInt(TeseAberta.n)}</b> processos</span>
                <span><b style={{ fontWeight: 500, color: TXT }}>{fmtBRLCurto(TeseAberta.valor)}</b> valor da causa (ref.)</span>
              </div>
              <div style={{ marginTop: 12 }}><BarraRisco r={TeseAberta.risco} largura={larguraPainel - 52} altura={4} /></div>
              <div className="mono" style={{ fontSize: 10.5, color: TXT3, marginTop: 6 }}>{riscoTexto(TeseAberta.risco)}</div>
            </div>
            <div style={{ overflowY: 'auto', overflowX: 'hidden', flex: 1, padding: '6px 12px 24px', scrollbarColor: 'rgba(216,200,214,.18) transparent', scrollbarWidth: 'thin' }}>
              {m.procs.filter(p => p.tese === TeseAberta.id).sort((a, b) => RISCOS.indexOf(a.risco) - RISCOS.indexOf(b.risco) || b.valor - a.valor).map((p, i) => (
                <motion.button key={p.id} initial={reduz ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={suave('base', Math.min(i, 14) * 0.03)}
                  onClick={() => abrirProcesso(p.cnj)} whileHover={reduz ? undefined : { x: 2, backgroundColor: 'rgba(122,75,107,.22)' }}
                  style={{ width: '100%', display: 'grid', gridTemplateColumns: '1fr auto auto', gap: 14, alignItems: 'center', padding: '10px 12px', background: 'transparent', border: 0, borderBottom: '1px solid rgba(216,200,214,.06)', textAlign: 'left', color: TXT }}>
                  <span className="mono" style={{ fontSize: 11, color: TXT, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{p.cnj}{p.diverge && <span style={{ color: CHAMP, marginLeft: 8, fontSize: 9.5 }}>· diverge da avaliação</span>}</span>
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
              background: 'var(--sup-2)', border: '1px solid rgba(216,200,214,.14)', boxShadow: '0 12px 34px rgba(12,5,12,.45)', padding: '12px 14px' }}>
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

import { useCallback, useEffect, useMemo, useState } from 'react'
import { AnimatePresence, animate, motion, useReducedMotion } from 'motion/react'
import { api, type NoGrafo } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { useApi } from '../../lib/useApi'
import { fmtBRLCurto, fmtInt } from '../../lib/format'
import { EASE, suave, surgir } from '../../lib/motion'
import Grafo3D, { type Foco } from './Grafo3D'
import Painel from './Painel'
import { cnjDe } from './tipos'

interface Resumo { processos: number; alto: number; valor: number; valorAlto: number; divergencias: number }

/** resumo da carteira selecionada; sem carteira, agrega todas */
function useResumo(carteira?: string) {
  const [r, setR] = useState<Resumo | null>(null)
  useEffect(() => {
    let vivo = true
    const ler = (d: any): Resumo => ({ processos: d.processos ?? 0, alto: d.risco?.alto?.processos ?? 0, valor: d.valor_causa_total ?? 0, valorAlto: d.risco?.alto?.valor_causa ?? 0, divergencias: d.divergencias ?? 0 })
    const ids = carteira ? Promise.resolve([carteira]) : api.carteiras().then(e => e.dados.map(c => c.id))
    ids.then(l => Promise.all(l.map(id => api.resumo(id).then(e => ler(e.dados)))))
      .then(rs => vivo && setR(rs.reduce((s, x) => ({ processos: s.processos + x.processos, alto: s.alto + x.alto, valor: s.valor + x.valor, valorAlto: s.valorAlto + x.valorAlto, divergencias: s.divergencias + x.divergencias }), { processos: 0, alto: 0, valor: 0, valorAlto: 0, divergencias: 0 })))
      .catch(() => vivo && setR(null))
    return () => { vivo = false }
  }, [carteira])
  return r
}

function Contador({ valor, fmt = fmtInt }: { valor: number; fmt?: (v: number) => string }) {
  const reduz = useReducedMotion()
  const [v, setV] = useState(0)
  useEffect(() => {
    if (reduz) { setV(valor); return }
    const c = animate(0, valor, { duration: 1.24, ease: EASE, onUpdate: setV })
    return () => c.stop()
  }, [valor, reduz])
  return <>{fmt(v)}</>
}

export default function GrafoPage() {
  const { carteira, abrirProcesso } = useApp()
  const reduz = !!useReducedMotion()
  const { dados, erro, carregando } = useApi(() => api.grafo({ carteira, limite: 1000 }), [carteira])
  const { dados: alertas } = useApi(() => api.alertas(carteira), [carteira])
  const resumo = useResumo(carteira)

  const [ocultos, setOcultos] = useState<Set<string>>(new Set())
  const [foco, setFoco] = useState<Foco | null>(null)
  const [resetN, setResetN] = useState(0)
  const [aberto, setAberto] = useState(true)
  useEffect(() => { setFoco(null) }, [carteira])

  const nos = dados?.nos ?? []
  const arestas = dados?.arestas ?? []
  const adj = useMemo(() => {
    const m = new Map<string, Set<string>>()
    const add = (a: string, b: string) => { if (!m.has(a)) m.set(a, new Set()); m.get(a)!.add(b) }
    arestas.forEach(a => { add(a.origem, a.destino); add(a.destino, a.origem) })
    return m
  }, [arestas])
  const contagem = useMemo(() => nos.reduce<Record<string, number>>((s, n) => ({ ...s, [n.tipo]: (s[n.tipo] ?? 0) + 1 }), {}), [nos])
  const idsExistentes = useMemo(() => new Set(nos.map(n => n.id)), [nos])

  const focarNo = useCallback((id: string) => setFoco({ id, ids: new Set([id, ...(adj.get(id) ?? [])]) }), [adj])
  const focarConjunto = useCallback((ids: string[]) => {
    const ok = ids.filter(i => idsExistentes.has(i))
    if (ok.length) setFoco({ ids: new Set(ok.flatMap(i => [i, ...(ok.length === 1 ? adj.get(i) ?? [] : [])])) })
  }, [adj, idsExistentes])

  const onClicar = useCallback((n: NoGrafo) => {
    if (n.tipo === 'Processo') abrirProcesso(cnjDe(n))
    else focarNo(n.id)
  }, [abrirProcesso, focarNo])

  const onAlerta = (a: any) => {
    const id = `al:${a.id}`
    if (idsExistentes.has(id)) focarNo(id)
    else focarConjunto((a.processos ?? []).map((p: string) => `p:${p}`))
  }
  const onRastro = (r: { entidade: string; processos: string[] }) => {
    const alvo = nos.find(n => n.rotulo.toLowerCase() === r.entidade.toLowerCase() && n.tipo !== 'Processo')
    if (alvo) focarNo(alvo.id)
    else focarConjunto(r.processos.map(p => `p:${p}`))
  }
  const verTudo = () => { setFoco(null); setResetN(n => n + 1) }
  const alternar = (t: string) => setOcultos(s => { const n = new Set(s); if (n.has(t)) n.delete(t); else n.add(t); return n })

  const pctAlto = resumo && resumo.valor ? Math.round((resumo.valorAlto / resumo.valor) * 100) : 0
  const nAlertas = alertas?.length ?? 0
  const LARG = 340

  return (
    <div className="moldura" style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      {/* palco 3D */}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('lento')} style={{ position: 'absolute', inset: 0 }}>
        {nos.length > 0 && (
          <Grafo3D nos={nos} arestas={arestas} adj={adj} ocultos={ocultos} foco={foco} resetN={resetN} reduz={reduz} onClicar={onClicar} desloc={{ x: aberto ? 20 : -80, y: -110 }} />
        )}
      </motion.div>

      {/* vinheta editorial para o texto respirar sobre o grafo */}
      <div aria-hidden style={{ position: 'absolute', inset: 0, pointerEvents: 'none', background: 'linear-gradient(180deg, rgba(28,14,27,.72) 0%, rgba(28,14,27,0) 34%), linear-gradient(0deg, rgba(28,14,27,.6) 0%, rgba(28,14,27,0) 22%)' }} />

      {/* título e indicadores */}
      <div style={{ position: 'absolute', top: 40, left: 48, right: aberto ? LARG + 48 : 96, pointerEvents: 'none', transition: 'right var(--t-lento) var(--ease)' }}>
        <motion.div variants={surgir} custom={0} initial="oculto" animate="visivel" className="eyebrow" style={{ color: 'var(--champ)' }}>
          Grafo da carteira · {carteira ? 'carteira selecionada' : 'todas as carteiras'}
        </motion.div>
        <AnimatePresence mode="wait">
          <motion.h1 key={`${carteira}-${resumo?.processos}`} variants={surgir} custom={1} initial="oculto" animate="visivel" exit={{ opacity: 0, transition: suave('rapido') }}
            className="serif" style={{ fontSize: 'clamp(34px, 3.6vw, 52px)', lineHeight: 1.04, letterSpacing: '-.01em', color: 'var(--porc)', margin: '14px 0 0', maxWidth: 640, fontWeight: 400 }}>
            {resumo ? <>{fmtInt(resumo.processos)} processos lidos, <em style={{ color: 'var(--gelo)' }}>{fmtInt(resumo.alto)} pedem atenção.</em></> : <span style={{ color: 'var(--gelo-3)' }}>Lendo a carteira…</span>}
          </motion.h1>
        </AnimatePresence>
        <div style={{ display: 'flex', gap: 0, marginTop: 30, flexWrap: 'wrap' }}>
          {[
            { r: 'Valor da causa · referência', v: <Contador valor={resumo?.valor ?? 0} fmt={fmtBRLCurto} /> },
            { r: 'Do valor em risco alto', v: <><Contador valor={pctAlto} />%</> },
            { r: 'Divergências · pauta de revisão', v: <Contador valor={resumo?.divergencias ?? 0} /> },
            { r: 'Alertas Rec. CNJ 159', v: <Contador valor={nAlertas} />, cor: nAlertas ? '#E07A6A' : undefined },
          ].map((k, i) => (
            <motion.div key={k.r} variants={surgir} custom={i + 2} initial="oculto" animate="visivel"
              style={{ padding: i ? '0 28px' : '0 28px 0 0', borderLeft: i ? '1px solid var(--linhaE)' : 0, minWidth: 150 }}>
              <div className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10 }}>{k.r}</div>
              <div className="serif" style={{ fontSize: 32, color: k.cor ?? 'var(--porc)', marginTop: 6, fontVariantNumeric: 'tabular-nums' }}>{k.v}</div>
            </motion.div>
          ))}
        </div>
      </div>

      {/* rodapé esquerdo: ver tudo + selo */}
      <div style={{ position: 'absolute', left: 48, bottom: 32, display: 'flex', alignItems: 'center', gap: 16 }}>
        <AnimatePresence>
          {foco && (
            <motion.button key="ver" initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }} transition={suave('base')}
              whileHover={{ y: -2, backgroundColor: 'rgba(210,190,140,1)', color: '#1C0E1B' }} onClick={verTudo}
              style={{ background: 'transparent', color: 'var(--champ)', border: '1px solid rgba(210,190,140,.6)', padding: '10px 18px' }}>
              <span className="eyebrow">← Ver tudo</span>
            </motion.button>
          )}
        </AnimatePresence>
        <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10, border: '1px solid var(--linhaE)', padding: '6px 10px' }}>Dados fictícios</span>
        <span style={{ color: 'var(--gelo-3)', fontSize: 12 }}>Arraste para girar · role para aproximar · clique num processo para aprofundar</span>
      </div>

      {/* estados */}
      <AnimatePresence>
        {(carregando || erro || (!carregando && nos.length === 0)) && (
          <motion.div key="estado" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={suave('base')}
            style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', pointerEvents: 'none' }}>
            <span className="eyebrow" style={{ color: 'var(--gelo-3)' }}>{erro ? `Não foi possível carregar o grafo · ${erro}` : carregando ? 'Montando o grafo…' : 'Sem nós para esta carteira'}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* lateral direita recolhível */}
      <motion.aside initial={false} animate={{ x: aberto ? 0 : LARG }} transition={reduz ? { duration: 0 } : suave('lento')}
        style={{ position: 'absolute', top: 0, right: 0, bottom: 0, width: LARG, background: 'rgba(28,14,27,.78)', backdropFilter: 'blur(8px)', borderLeft: '1px solid var(--linhaE)', zIndex: 3 }}>
        <button onClick={() => setAberto(a => !a)} aria-label={aberto ? 'Recolher painel' : 'Abrir painel'}
          style={{ position: 'absolute', left: -37, top: 24, width: 36, height: 36, background: 'rgba(28,14,27,.78)', border: '1px solid var(--linhaE)', borderRight: 0, color: 'var(--champ)', display: 'grid', placeItems: 'center' }}>
          <motion.span animate={{ rotate: aberto ? 0 : 180 }} transition={suave('base')} style={{ display: 'inline-block', fontSize: 14 }}>→</motion.span>
        </button>
        <Painel contagem={contagem} ocultos={ocultos} alternar={alternar} alertas={alertas ?? []} focoId={foco?.id} onAlerta={onAlerta} onRastro={onRastro} />
      </motion.aside>
    </div>
  )
}

import { useCallback, useEffect, useMemo, useState } from 'react'
import { AnimatePresence, animate, motion, useReducedMotion } from 'motion/react'
import { api, type NoGrafo } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { useApi } from '../../lib/useApi'
import { useMovel } from '../../lib/useMovel'
import { fmtBRLCurto, fmtInt } from '../../lib/format'
import { EASE, suave, surgir } from '../../lib/motion'
import Grafo3D, { type Foco } from './Grafo3D'
import Painel from './Painel'
import MapaOntologia from './MapaOntologia'
import { agregar, nomeCurto, tambemEm } from './mapaDados'
import { CATS_OCULTAS_PADRAO, cnjDe } from './tipos'

type Cena = 'geral' | 'rastreio' | 'litigancia' | 'alto'
const CENAS: [Cena, string][] = [['geral', 'Visão geral'], ['rastreio', 'Rastreio'], ['litigancia', 'Litigância abusiva'], ['alto', 'Risco alto']]
const FAIXA = 148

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
  return <>{fmt(Math.round(v))}</>
}

export default function GrafoPage() {
  const { carteira, setCarteira, abrirProcesso } = useApp()
  const reduz = !!useReducedMotion()
  // uma carteira por vez: a do seletor global; em "Todas", a escolhida aqui (padrão: a maior)
  const { dados: lista } = useApi(() => api.carteiras(), [carteira])
  const carts = useMemo(() => [...(lista ?? [])].sort((a, b) => b.processos - a.processos), [lista])
  const [local, setLocal] = useState<string | undefined>()
  const efetiva = carteira ?? (local && carts.some(c => c.id === local) ? local : carts[0]?.id)
  const trocar = (id: string) => { const k = id.replace(/^c:/, ''); if (carteira) setCarteira(k); else setLocal(k) }
  const pendente = () => new Promise<never>(() => {})
  const { dados, erro, carregando } = useApi(() => (efetiva ? api.grafo({ carteira: efetiva, limite: 1000 }) : pendente()), [efetiva])
  const { dados: alertas } = useApi(() => (efetiva ? api.alertas(efetiva) : pendente()), [efetiva])
  // o mapa lê o grafo inteiro para saber onde mais o grupo econômico aparece, mas desenha só a carteira atual
  const { dados: todo } = useApi(() => api.grafo({ limite: 1000 }), [carteira])
  const resumo = useResumo(efetiva)

  const [ocultos, setOcultos] = useState<Set<string>>(new Set())
  const [foco, setFoco] = useState<Foco | null>(null)
  const [resetN, setResetN] = useState(0)
  const [aberto, setAberto] = useState(true)
  const [catsOcultas, setCatsOcultas] = useState<Set<string>>(new Set(CATS_OCULTAS_PADRAO))
  const [cena, setCena] = useState<Cena>('geral')
  const [modo, setModo] = useState<'mapa' | '3d'>('mapa')
  const sem3d = useMovel() // no celular o 3D não é utilizável: só o mapa
  const mapa = modo === 'mapa' || sem3d
  const movel = useMovel('(max-width: 1023px)') && mapa // celular e tablet: mapa empilhado em lista
  useEffect(() => { setFoco(null); setCena('geral') }, [efetiva])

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
  const verTudo = () => { setFoco(null); setCena('geral'); setResetN(n => n + 1) }
  const alternar = (t: string) => setOcultos(s => { const n = new Set(s); if (n.has(t)) n.delete(t); else n.add(t); return n })
  const alternarCat = (t: string) => setCatsOcultas(s => { const n = new Set(s); if (n.has(t)) n.delete(t); else n.add(t); return n })

  // cenas da demo: cada uma move a câmera (1240ms) e aplica o destaque
  const cenas = useMemo(() => {
    const viz = (id: string) => [...(adj.get(id) ?? [])]
    const tipo = new Map(nos.map(n => [n.id, n.tipo]))
    // rastreio: o grupo econômico que aparece em mais de uma carteira (empresa → processos → carteira)
    const carteiraDe = (p: string) => viz(p).find(v => tipo.get(v) === 'Carteira')
    let rastreio: Set<string> | null = null
    let melhor = 0
    nos.filter(n => n.tipo === 'GrupoEconomico').forEach(g => {
      const emps = viz(g.id).filter(v => tipo.get(v) === 'Empresa')
      const procs = emps.flatMap(e => viz(e).filter(v => tipo.get(v) === 'Processo'))
      const carts = new Set(procs.map(carteiraDe).filter(Boolean) as string[])
      if (carts.size > melhor) {
        melhor = carts.size
        // empresa minoritária (a "surpresa" na outra carteira) entra com seus processos
        const porEmp = emps.map(e => ({ e, ps: viz(e).filter(v => tipo.get(v) === 'Processo') })).sort((a, b) => a.ps.length - b.ps.length)
        const extra = carts.size > 1 && porEmp.length > 1 ? porEmp[0].ps : []
        const escrit = [...carts].flatMap(c => viz(c).filter(v => tipo.get(v) === 'Escritorio'))
        rastreio = new Set([g.id, ...emps, ...carts, ...escrit, ...extra])
      }
    })
    const a13 = nos.find(n => n.tipo === 'Alerta' && String(n.props?.regra ?? '').endsWith('A13'))
    const lit = a13 ? new Set([a13.id, ...viz(a13.id), ...(a13.props?.entidades ?? []).flatMap((e: string) => [e, ...viz(e).filter(v => tipo.get(v) === 'Alerta')])]) : null
    const alto = new Set(nos.filter(n => n.tipo === 'Processo' && n.props?.risco === 'alto').map(n => n.id))
    return { rastreio: rastreio as Set<string> | null, lit, litId: a13?.id, alto }
  }, [nos, adj])

  const irCena = (c: Cena) => {
    setCena(c)
    if (mapa) return
    if (c === 'geral') { setFoco(null); setResetN(n => n + 1) }
    if (c === 'rastreio' && cenas.rastreio) setFoco({ ids: cenas.rastreio })
    if (c === 'litigancia' && cenas.lit) setFoco({ id: cenas.litId, ids: cenas.lit })
    if (c === 'alto') { setFoco({ ids: cenas.alto, voo: false }); setResetN(n => n + 1) }
  }

  const agMapa = useMemo(() => (todo && efetiva ? agregar(todo.nos, todo.arestas, alertas ?? [], `c:${efetiva}`) : null), [todo, alertas, efetiva])
  const dispMapa = {
    rastreio: !!(agMapa && efetiva && tambemEm(agMapa, `c:${efetiva}`)),
    litigancia: !!agMapa?.alertas.some(a => a.regra === 'A13' || a.advs.length),
    alto: !!agMapa?.procs.some(p => p.risco === 'alto'),
  }
  const nomeEf = carts.find(c => c.id === efetiva)?.nome
  const pctAlto = resumo && resumo.valor ? Math.round((resumo.valorAlto / resumo.valor) * 100) : 0
  const nAlertas = alertas?.length ?? 0
  const LARG = 340

  return (
    <div className={`moldura gp${movel ? ' gp-movel' : ''}`} style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      {/* mapa da ontologia (padrão) */}
      <AnimatePresence mode="wait">
        {mapa && todo && efetiva && (
          <motion.div key={efetiva} initial={reduz ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={reduz ? { opacity: 0 } : { opacity: 0, y: -6 }}
            transition={reduz ? { duration: 0 } : suave('marco')} className="gp-mapa" style={{ position: 'absolute', inset: 0 }}>
            <MapaOntologia movel={movel} nos={todo.nos} arestas={todo.arestas} alertas={alertas ?? []} cart={`c:${efetiva}`} cena={cena} topo={FAIXA} reduz={reduz} abrirProcesso={abrirProcesso} trocar={trocar} />
          </motion.div>
        )}
      </AnimatePresence>
      {/* palco 3D */}
      {!mapa && <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('lento')} style={{ position: 'absolute', inset: 0 }}>
        {nos.length > 0 && (
          <Grafo3D nos={nos} arestas={arestas} adj={adj} ocultos={ocultos} catsOcultas={catsOcultas} foco={foco} resetN={resetN} reduz={reduz} onClicar={onClicar}
            desloc={{ x: aberto ? LARG / 2 : 0, y: -FAIXA / 2 }} />
        )}
      </motion.div>}

      {/* vinheta inferior para o rodapé respirar */}
      <div aria-hidden className="gp-vinheta" style={{ position: 'absolute', inset: 0, pointerEvents: 'none', background: 'linear-gradient(0deg, rgba(28,14,27,.6) 0%, rgba(28,14,27,0) 18%)' }} />

      {/* faixa de título, indicadores e cenas: veludo translúcido, não cobre os nós */}
      <div className="gp-faixa" style={{ position: 'absolute', top: 0, left: 0, right: aberto && !mapa ? LARG : 0, height: FAIXA, pointerEvents: 'none', padding: '22px 40px 0', background: 'linear-gradient(180deg, rgba(28,14,27,.94) 0%, rgba(28,14,27,.82) 78%, rgba(28,14,27,0) 100%)', transition: 'right var(--t-lento) var(--ease)', zIndex: 2 }}>
        <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between', gap: 32, flexWrap: 'wrap' }}>
          <div style={{ minWidth: 0 }}>
            <motion.div variants={surgir} custom={0} initial="oculto" animate="visivel" style={{ display: 'flex', alignItems: 'center', gap: 14, pointerEvents: 'auto' }}>
              <span className="eyebrow" style={{ color: 'var(--champ)', fontSize: 10 }}>Mapa · {nomeEf ?? 'carteira'}</span>
              {!carteira && carts.length > 1 && (
                <span role="tablist" aria-label="Carteira no mapa" style={{ display: 'inline-flex', border: '1px solid rgba(216,200,214,.14)' }}>
                  {carts.map(c => {
                    const sel = c.id === efetiva
                    return (
                      <button key={c.id} role="tab" aria-selected={sel} onClick={() => setLocal(c.id)}
                        style={{ position: 'relative', background: 'transparent', border: 0, color: sel ? 'var(--porc)' : 'var(--gelo-3)', padding: '4px 12px', fontSize: 11.5, letterSpacing: '.04em', transition: 'color var(--t-rapido) var(--ease)' }}>
                        {sel && <motion.span layoutId="mapa-cart" transition={reduz ? { duration: 0 } : suave('marco')} style={{ position: 'absolute', inset: 0, background: 'rgba(122,75,107,.38)' }} />}
                        <span style={{ position: 'relative' }}>{nomeCurto(c.nome)}</span>
                      </button>
                    )
                  })}
                </span>
              )}
            </motion.div>
            <AnimatePresence mode="wait">
              <motion.h1 key={`${efetiva}-${resumo?.processos}`} variants={surgir} custom={1} initial="oculto" animate="visivel" exit={{ opacity: 0, transition: suave('rapido') }}
                className="serif gp-titulo" style={{ fontSize: 'clamp(24px, 2.2vw, 32px)', lineHeight: 1.08, letterSpacing: '-.01em', color: 'var(--porc)', margin: '8px 0 0', fontWeight: 400, whiteSpace: 'nowrap' }}>
                {resumo ? <>{fmtInt(resumo.processos)} processos, <em style={{ color: 'var(--gelo)' }}>{fmtInt(resumo.alto)} em risco alto.</em></> : <span style={{ color: 'var(--gelo-3)' }}>Carregando a carteira…</span>}
              </motion.h1>
            </AnimatePresence>
          </div>
          <div className="gp-kpis" style={{ display: 'flex', gap: 0 }}>
            {[
              { r: 'Valor da causa (ref.)', v: <Contador valor={resumo?.valor ?? 0} fmt={fmtBRLCurto} /> },
              { r: 'Do valor em risco alto', v: <><Contador valor={pctAlto} />%</> },
              { r: 'Indícios Rec. CNJ 159', v: <Contador valor={nAlertas} />, cor: nAlertas ? '#E07A6A' : undefined },
            ].map((k, i) => (
              <motion.div key={k.r} variants={surgir} custom={i + 2} initial="oculto" animate="visivel"
                style={{ padding: '0 18px', borderLeft: i ? '1px solid var(--linhaE)' : 0 }}>
                <div className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 9.5, whiteSpace: 'nowrap' }}>{k.r}</div>
                <div className="serif" style={{ fontSize: 24, color: k.cor ?? 'var(--porc)', marginTop: 4, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{k.v}</div>
              </motion.div>
            ))}
          </div>
        </div>
        {/* cenas da história */}
        <div role="tablist" aria-label="Destaques" className="gp-cenas" style={{ display: 'flex', gap: 8, marginTop: 16, alignItems: 'center', pointerEvents: 'auto' }}>
          <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 9.5, marginRight: 6 }}>Destacar</span>
          {CENAS.map(([c, rot], i) => {
            const on = cena === c
            const indisponivel = mapa
              ? (c === 'rastreio' && !dispMapa.rastreio) || (c === 'litigancia' && !dispMapa.litigancia) || (c === 'alto' && !dispMapa.alto)
              : (c === 'rastreio' && !cenas.rastreio) || (c === 'litigancia' && !cenas.lit) || (c === 'alto' && !cenas.alto.size)
            return (
              <motion.button key={c} role="tab" aria-selected={on} disabled={indisponivel} onClick={() => irCena(c)}
                variants={surgir} custom={i + 4} initial="oculto" animate="visivel" whileHover={indisponivel ? undefined : { y: -2 }}
                style={{ position: 'relative', background: 'transparent', border: `1px solid ${on ? 'rgba(210,190,140,.7)' : 'var(--linhaE)'}`, color: on ? '#1C0E1B' : indisponivel ? 'var(--gelo-3)' : 'var(--gelo)', padding: '7px 14px', fontSize: 12.5, opacity: indisponivel ? 0.5 : 1, transition: 'color var(--t-rapido) var(--ease), border-color var(--t-rapido) var(--ease)' }}>
                {on && <motion.span layoutId="cena-ativa" transition={reduz ? { duration: 0 } : suave('base')} style={{ position: 'absolute', inset: 0, background: 'var(--champ)', zIndex: 0 }} />}
                <span style={{ position: 'relative', zIndex: 1 }}>{rot}</span>
              </motion.button>
            )
          })}
          <span style={{ flex: 1 }} />
          <span role="group" aria-label="Modo de visualização" className="gp-modo" style={{ display: 'inline-flex', border: '1px solid rgba(216,200,214,.14)' }}>
            {([['mapa', 'Mapa'], ['3d', 'Grafo 3D']] as const).map(([m, rot]) => (
              <button key={m} aria-pressed={modo === m} onClick={() => { setModo(m); setFoco(null); setCena('geral') }}
                style={{ background: modo === m ? 'rgba(122,75,107,.38)' : 'transparent', border: 0, color: modo === m ? 'var(--porc)' : 'var(--gelo-3)', padding: '6px 12px', fontSize: 11.5, letterSpacing: '.04em', transition: 'background var(--t-rapido) var(--ease), color var(--t-rapido) var(--ease)' }}>
                {rot}
              </button>
            ))}
          </span>
        </div>
      </div>

      {/* rodapé esquerdo: ver tudo + selo */}
      <div className="gp-rodape" style={{ position: 'absolute', left: 48, bottom: 32, display: 'flex', alignItems: 'center', gap: 16 }}>
        <AnimatePresence>
          {foco && !mapa && (
            <motion.button key="ver" initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }} transition={suave('base')}
              whileHover={{ y: -2, backgroundColor: 'rgba(210,190,140,1)', color: '#1C0E1B' }} onClick={verTudo}
              style={{ background: 'transparent', color: 'var(--champ)', border: '1px solid rgba(210,190,140,.6)', padding: '10px 18px' }}>
              <span className="eyebrow">← Ver tudo</span>
            </motion.button>
          )}
        </AnimatePresence>
        <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10, border: '1px solid var(--linhaE)', padding: '6px 10px' }}>Dados fictícios</span>
        <span style={{ color: 'var(--gelo-3)', fontSize: 12 }}>{mapa ? 'Clique numa tese para ver os processos' : 'Arraste para girar, role para aproximar, clique num processo para abri-lo'}</span>
      </div>

      {/* estados */}
      <AnimatePresence>
        {(carregando || erro || (!carregando && nos.length === 0)) && (
          <motion.div key="estado" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={suave('base')}
            style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', pointerEvents: 'none' }}>
            <span className="eyebrow" style={{ color: 'var(--gelo-3)' }}>{erro ? `Não foi possível carregar o mapa · ${erro}` : carregando ? 'Carregando…' : 'Nenhum processo nesta carteira'}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* lateral direita recolhível (só no 3D) */}
      {!mapa && <motion.aside initial={false} animate={{ x: aberto ? 0 : LARG }} transition={reduz ? { duration: 0 } : suave('lento')}
        style={{ position: 'absolute', top: 0, right: 0, bottom: 0, width: LARG, background: 'rgba(28,14,27,.78)', backdropFilter: 'blur(8px)', borderLeft: '1px solid var(--linhaE)', zIndex: 3 }}>
        <button onClick={() => setAberto(a => !a)} aria-label={aberto ? 'Recolher painel' : 'Abrir painel'}
          style={{ position: 'absolute', left: -37, top: 24, width: 36, height: 36, background: 'rgba(28,14,27,.78)', border: '1px solid var(--linhaE)', borderRight: 0, color: 'var(--champ)', display: 'grid', placeItems: 'center' }}>
          <motion.span animate={{ rotate: aberto ? 0 : 180 }} transition={suave('base')} style={{ display: 'inline-block', fontSize: 14 }}>→</motion.span>
        </button>
        <Painel contagem={contagem} ocultos={ocultos} alternar={alternar} catsOcultas={catsOcultas} alternarCat={alternarCat} alertas={alertas ?? []} focoId={foco?.id} onAlerta={onAlerta} onRastro={onRastro} />
      </motion.aside>}
    </div>
  )
}

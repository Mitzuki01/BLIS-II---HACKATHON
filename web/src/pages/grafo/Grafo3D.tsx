import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph3D, { type ForceGraphMethods } from 'react-force-graph-3d'
import { AnimatePresence, motion } from 'motion/react'
import type { ArestaGrafo, NoGrafo } from '../../lib/api'
import { suave } from '../../lib/motion'
import { criarObjeto, easeMarca, type Anim } from './objetos'
import * as THREE from 'three'
import { CATS, catAresta, linhasTooltip, tipoCfg } from './tipos'

export interface Foco { id?: string; ids: Set<string>; voo?: boolean }
type No = NoGrafo & { ordem: number; x?: number; y?: number; z?: number; vx?: number; vy?: number; vz?: number; fx?: number; fy?: number; fz?: number }
type Ln = { source: string | No; target: string | No; tipo: string; cat: string }

const idDe = (v: string | No) => (typeof v === 'object' ? v.id : v)
// distância e rigidez por categoria de aresta: processo→tese curta e forte; processo→carteira longa e fraca
const LINK: Record<string, [number, number]> = {
  SOBRE_TESE: [60, 0.05], ENVOLVE: [48, 0.3], REPRESENTA: [34, 0.12], PARTE_EM: [170, 0.008],
  DEPTO: [140, 0.002], NA_CARTEIRA: [220, 0.004], ESTRUTURA: [70, 0.3],
}
const CARGA: Record<string, number> = { Carteira: -420, Escritorio: -160, GrupoEconomico: -300, Empresa: -220, Departamento: -260, Tese: -140, Alerta: -60, Advogado: -40, Processo: -34 }
const LADO_X = 360

/** força-alvo leve (força d3 própria): puxa cada nó para um ponto (x,y,z) com rigidez k */
function forcaAlvo(alvos: Map<string, { x?: number; y?: number; z?: number; k: number }>) {
  let nodes: No[] = []
  const f = (alpha: number) => {
    for (const n of nodes) {
      const a = alvos.get(n.id)
      if (!a) continue
      const k = a.k * alpha
      if (a.x != null) n.vx = (n.vx ?? 0) + (a.x - (n.x ?? 0)) * k
      if (a.y != null) n.vy = (n.vy ?? 0) + (a.y - (n.y ?? 0)) * k
      if (a.z != null) n.vz = (n.vz ?? 0) + (a.z - (n.z ?? 0)) * k
    }
  }
  f.initialize = (ns: No[]) => { nodes = ns }
  return f
}

export default function Grafo3D({ nos, arestas, adj, ocultos, catsOcultas, foco, resetN, reduz, onClicar, desloc = { x: 0, y: 0 } }: {
  nos: NoGrafo[]; arestas: ArestaGrafo[]; adj: Map<string, Set<string>>; ocultos: Set<string>; catsOcultas: Set<string>
  foco: Foco | null; resetN: number; reduz: boolean; onClicar: (n: NoGrafo) => void; desloc?: { x: number; y: number }
}) {
  const fg = useRef<ForceGraphMethods<any, any> | undefined>(undefined)
  const caixa = useRef<HTMLDivElement>(null)
  const tip = useRef<HTMLDivElement>(null)
  const mouse = useRef({ x: 0, y: 0 })
  const [tam, setTam] = useState({ w: 800, h: 600 })
  const [hover, setHover] = useState<No | null>(null)
  const focoRef = useRef(foco); focoRef.current = foco

  // dados memoizados: o force-graph muta x/y/z nos próprios objetos
  const dados = useMemo(() => {
    const ord = [...nos].sort((a, b) => tipoCfg(a.tipo).ordem - tipoCfg(b.tipo).ordem)
    const destaque = new Set(nos.filter(n => n.tipo === 'Alerta').flatMap(n => (n.props?.entidades ?? []) as string[]))
    const nodes: No[] = ord.slice(0, 1000).map((n, i) => ({ ...n, props: destaque.has(n.id) ? { ...n.props, destaque: true } : n.props, ordem: i }))
    const ids = new Set(nodes.map(n => n.id))
    const tipo = new Map(nodes.map(n => [n.id, n.tipo]))
    const links: Ln[] = arestas.filter(a => ids.has(a.origem) && ids.has(a.destino))
      .map(a => ({ source: a.origem, target: a.destino, tipo: a.tipo, cat: catAresta(a.tipo, tipo.get(a.origem)) }))
    return { nodes, links }
  }, [nos, arestas])
  const tipoPorId = useMemo(() => new Map(dados.nodes.map(n => [n.id, n.tipo])), [dados])

  // cache de objetos three por id, refeito só quando os dados mudam
  const anims = useMemo(() => new Map<string, Anim>(), [dados]) // eslint-disable-line react-hooks/exhaustive-deps
  const inicio = useRef(performance.now())
  useEffect(() => { inicio.current = performance.now() }, [dados])

  const passo = Math.min(30, 1200 / Math.max(1, dados.nodes.length))
  const nodeThreeObject = useCallback((n: No) => {
    let a = anims.get(n.id)
    if (!a) {
      a = criarObjeto(n, n.ordem * passo)
      const f = focoRef.current
      if (f && !f.ids.has(n.id)) a.alvo = 0.08
      anims.set(n.id, a)
    }
    return a.obj
  }, [anims, passo])

  // laço único de animação: cascata de entrada, esmaecer, hover, pulso dos alertas
  useEffect(() => {
    let raf = 0
    const tick = (now: number) => {
      const cam = fg.current?.camera()
      anims.forEach(a => {
        const e = reduz ? 1 : easeMarca((now - inicio.current - a.atraso) / 465)
        a.esc += ((a.hover ? 1.35 : 1) - a.esc) * (reduz ? 1 : 0.16)
        a.atual += (a.alvo - a.atual) * (reduz ? 1 : 0.09)
        let s = a.base * Math.max(e, 0.0001) * a.esc
        let op = a.atual * e
        if (a.pulsa && !reduz) { const ph = (Math.sin(now / 650) + 1) / 2; s *= 1 + 0.14 * ph; op *= 0.55 + 0.45 * ph }
        a.mesh.scale.setScalar(s)
        for (const m of a.mats) m.opacity = op
        if (a.rotulo) {
          a.rotulo.position.set(0, -a.base * 0.6, 0)
          ;(a.rotulo.material as THREE.SpriteMaterial).opacity = Math.min(1, (a.atual / a.opMax) * e) ** 1.6
        }
        if (a.vira && cam) a.mesh.quaternion.copy(cam.quaternion)
      })
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [anims, reduz])

  // destaque: hover tem prioridade sobre o foco; fora da vizinhança esmaece
  const vizHover = useMemo(() => (hover ? new Set([hover.id, ...(adj.get(hover.id) ?? [])]) : null), [hover, adj])
  useEffect(() => {
    anims.forEach((a, id) => {
      const noFoco = !foco || foco.ids.has(id)
      if (vizHover) a.alvo = vizHover.has(id) ? a.opMax : noFoco ? a.opMax * 0.22 : 0.05
      else a.alvo = noFoco ? a.opMax : 0.07
    })
  }, [foco, vizHover, anims])

  // foco: voa até o nó ou conjunto (mola da câmera, 1240ms)
  useEffect(() => {
    const g = fg.current
    if (!foco || !g || foco.voo === false) return
    const alvos = dados.nodes.filter(n => foco.ids.has(n.id))
    if (!alvos.length) return
    const c = alvos.reduce((s, n) => ({ x: s.x + (n.x ?? 0) / alvos.length, y: s.y + (n.y ?? 0) / alvos.length, z: s.z + (n.z ?? 0) / alvos.length }), { x: 0, y: 0, z: 0 })
    const raio = Math.max(...alvos.map(n => Math.hypot((n.x ?? 0) - c.x, (n.y ?? 0) - c.y, (n.z ?? 0) - c.z)))
    const dist = Math.min(1300, Math.max(190, raio * 3.2))
    g.cameraPosition({ x: c.x, y: c.y, z: c.z + dist }, c, reduz ? 0 : 1240)
  }, [foco, dados, reduz])

  // "Ver tudo" e enquadramento inicial
  const enquadrar = useCallback((ms: number) => fg.current?.zoomToFit(reduz ? 0 : ms, 110), [reduz])
  useEffect(() => { if (resetN > 0) enquadrar(1240) }, [resetN, enquadrar])
  const enquadrado = useRef(false)
  useEffect(() => { enquadrado.current = false }, [dados])

  // forças: carteiras em lados opostos (continentes), hubs com carga maior, profundidade achatada
  useEffect(() => {
    const g = fg.current
    if (!g) return
    const link = g.d3Force('link') as any
    link?.distance?.((l: Ln) => LINK[l.cat]?.[0] ?? 40)
    link?.strength?.((l: Ln) => LINK[l.cat]?.[1] ?? 0.2)
    const carga = g.d3Force('charge') as any
    carga?.strength?.((n: No) => CARGA[n.tipo] ?? -30)
    carga?.distanceMax?.(520)

    // lado de cada nó: −1/+1 pela carteira do processo; os demais herdam a média dos vizinhos
    const carts = dados.nodes.filter(n => n.tipo === 'Carteira').map(n => n.id).sort()
    const sinal = new Map<string, number>()
    carts.forEach((c, i) => sinal.set(c, carts.length > 1 ? (i / (carts.length - 1)) * 2 - 1 : 0))
    dados.links.forEach(l => { if (l.tipo === 'NA_CARTEIRA') sinal.set(idDe(l.source), sinal.get(idDe(l.target)) ?? 0) })
    for (let r = 0; r < 2; r++) {
      dados.nodes.forEach(n => {
        if (n.tipo === 'Processo' || n.tipo === 'Carteira') return
        const vs = [...(adj.get(n.id) ?? [])].filter(v => tipoPorId.get(v) !== 'Carteira' || n.tipo === 'Escritorio').map(v => sinal.get(v)).filter((v): v is number => v != null)
        if (vs.length) sinal.set(n.id, vs.reduce((a, b) => a + b, 0) / vs.length)
      })
    }
    const deps = dados.nodes.filter(n => n.tipo === 'Departamento').map(n => n.id)
    // teses formam a espinha central (as duas carteiras compartilham teses), agrupadas por departamento
    const depDe = (t: string) => [...(adj.get(t) ?? [])].find(v => tipoPorId.get(v) === 'Departamento') ?? ''
    const teses = dados.nodes.filter(n => n.tipo === 'Tese').map(n => n.id).sort((a, b) => deps.indexOf(depDe(a)) - deps.indexOf(depDe(b)))
    const passoT = Math.min(50, 540 / Math.max(1, teses.length - 1))
    const alvos = new Map<string, { x?: number; y?: number; z?: number; k: number }>()
    dados.nodes.forEach(n => {
      const s = sinal.get(n.id) ?? 0
      switch (n.tipo) {
        case 'Carteira': n.fx = s * (LADO_X + 150); n.fy = 60; n.fz = 0; break
        case 'Escritorio': alvos.set(n.id, { x: s * (LADO_X + 170), y: 190, z: 0, k: 0.3 }); break
        case 'Empresa': alvos.set(n.id, { x: s * (LADO_X - 40), y: 300, z: 0, k: 0.25 }); break
        case 'GrupoEconomico': alvos.set(n.id, { x: s * LADO_X * 0.8, y: 380, z: 0, k: 0.3 }); break
        case 'Departamento': n.fx = (deps.indexOf(n.id) - (deps.length - 1) / 2) * 230; n.fy = -350; n.fz = 0; break
        case 'Tese': n.fx = s * 20; n.fy = 250 - teses.indexOf(n.id) * passoT; n.fz = 0; break
        case 'Processo': alvos.set(n.id, { x: s * LADO_X, y: 20, z: 0, k: 0.16 }); break
        default: alvos.set(n.id, { x: s * LADO_X * 0.8, z: 0, k: 0.05 })
      }
    })
    g.d3Force('alvo', forcaAlvo(alvos) as any)
    g.d3ReheatSimulation()
    g.cameraPosition({ x: 0, y: 0, z: 1500 }, { x: 0, y: 0, z: 0 })
  }, [dados, adj, tipoPorId])

  // sem rotação automática: a leitura esquerda/direita das carteiras importa
  useEffect(() => {
    const c = fg.current?.controls() as any
    if (!c) return
    c.autoRotate = false
    c.enableDamping = true
    c.dampingFactor = 0.08
  }, [dados])

  useEffect(() => {
    const el = caixa.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setTam({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // desloca o centro óptico: o título ocupa o topo e o painel a direita
  useEffect(() => {
    const cam = fg.current?.camera() as any
    if (!cam?.setViewOffset) return
    cam.setViewOffset(tam.w, tam.h, desloc.x, desloc.y, tam.w, tam.h)
    cam.updateProjectionMatrix()
  }, [tam, desloc.x, desloc.y, dados])

  const posTip = () => {
    const t = tip.current
    if (!t) return
    const { x, y } = mouse.current
    const esq = x > tam.w - 320
    t.style.transform = `translate(${esq ? x - 300 : x + 18}px, ${y + 18}px)`
  }

  const nodeVisibility = useCallback((n: No) => !ocultos.has(n.tipo), [ocultos])
  // aresta "acesa": toca o nó em hover/foco, ou liga dois nós do conjunto em foco
  const acesa = useCallback((l: Ln): 0 | 1 | 2 => {
    const s = idDe(l.source), t = idDe(l.target)
    if (hover) return s === hover.id || t === hover.id ? 2 : 0
    if (!foco) return 0
    if (foco.id) return s === foco.id || t === foco.id ? 2 : foco.ids.has(s) && foco.ids.has(t) ? 1 : 0
    return foco.ids.has(s) && foco.ids.has(t) ? 2 : 0
  }, [hover, foco])
  const linkVisibility = useCallback((l: Ln) => {
    if (ocultos.has(tipoPorId.get(idDe(l.source)) ?? '') || ocultos.has(tipoPorId.get(idDe(l.target)) ?? '')) return false
    return !catsOcultas.has(l.cat) || acesa(l) > 0
  }, [ocultos, tipoPorId, catsOcultas, acesa])
  const linkColor = useCallback((l: Ln) => {
    const c = CATS[l.cat] ?? CATS.ESTRUTURA
    const ac = acesa(l)
    const op = ac === 2 ? 0.8 : ac === 1 ? 0.32 : hover || foco ? Math.min(0.03, c.base * 0.3) : c.base
    return `rgba(${c.rgb},${op})`
  }, [acesa, hover, foco])
  const linkWidth = useCallback((l: Ln) => (acesa(l) === 2 ? 0.45 : 0), [acesa])
  const particulas = useCallback((l: Ln) => (!reduz && !hover && foco?.id && acesa(l) === 2 ? 2 : 0), [foco, hover, reduz, acesa])

  const onHover = useCallback((n: No | null) => {
    setHover(prev => { if (prev) { const a = anims.get(prev.id); if (a) a.hover = false } return n })
    if (n) { const a = anims.get(n.id); if (a) a.hover = true }
    if (caixa.current) caixa.current.style.cursor = n ? 'pointer' : 'grab'
  }, [anims])

  const cfgHover = hover ? tipoCfg(hover.tipo) : null

  return (
    <div ref={caixa} style={{ position: 'absolute', inset: 0, cursor: 'grab' }}

      onMouseMove={e => { const r = caixa.current!.getBoundingClientRect(); mouse.current = { x: e.clientX - r.left, y: e.clientY - r.top }; posTip() }}>
      <ForceGraph3D
        ref={fg as any}
        width={tam.w} height={tam.h}
        graphData={dados as any}
        backgroundColor="rgba(0,0,0,0)"
        showNavInfo={false}
        controlType="orbit"
        nodeId="id"
        nodeLabel={() => ''}
        nodeThreeObject={nodeThreeObject as any}
        nodeVisibility={nodeVisibility as any}
        linkVisibility={linkVisibility as any}
        linkColor={linkColor as any}
        linkOpacity={1}
        linkWidth={linkWidth as any}
        linkResolution={4}
        linkDirectionalParticles={particulas as any}
        linkDirectionalParticleSpeed={0.0045}
        linkDirectionalParticleWidth={1.1}
        linkDirectionalParticleColor={() => '#D2BE8C'}
        cooldownTicks={220}
        onEngineStop={() => { if (!enquadrado.current) { enquadrado.current = true; enquadrar(1240) } }}
        d3AlphaDecay={0.025}
        d3VelocityDecay={0.32}
        enableNodeDrag={false}
        onNodeHover={onHover as any}
        onNodeClick={((n: No) => onClicar(n)) as any}
      />
      <div ref={tip} style={{ position: 'absolute', left: 0, top: 0, pointerEvents: 'none', zIndex: 4 }}>
        <AnimatePresence>
          {hover && cfgHover && (
            <motion.div key={hover.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 4, transition: suave('rapido') }} transition={suave('rapido')}
              style={{ width: 282, background: 'rgba(28,14,27,.92)', border: '1px solid var(--linhaE)', borderTop: `2px solid ${cfgHover.cor}`, padding: '14px 16px 12px', boxShadow: 'var(--sombra)', backdropFilter: 'blur(6px)' }}>
              <div className="eyebrow" style={{ color: 'var(--gelo-3)' }}>{cfgHover.rotulo}</div>
              <div className={hover.tipo === 'Processo' ? 'mono' : 'serif'} style={{ color: 'var(--porc)', fontSize: hover.tipo === 'Processo' ? 14 : 22, lineHeight: 1.2, margin: '6px 0 10px' }}>{hover.rotulo}</div>
              {linhasTooltip(hover, adj.get(hover.id)?.size ?? 0).map(([k, v]) => (
                <div key={k} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '5px 0', borderTop: '1px solid var(--linhaE)', fontSize: 12.5 }}>
                  <span style={{ color: 'var(--gelo-3)' }}>{k}</span><span style={{ color: 'var(--gelo)', textAlign: 'right' }}>{v}</span>
                </div>
              ))}
              {hover.tipo === 'Processo' && <div className="eyebrow" style={{ color: 'var(--champ)', marginTop: 8, fontSize: 10 }}>Clique para abrir o processo</div>}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph3D, { type ForceGraphMethods } from 'react-force-graph-3d'
import { AnimatePresence, motion } from 'motion/react'
import type { ArestaGrafo, NoGrafo } from '../../lib/api'
import { suave } from '../../lib/motion'
import { criarObjeto, easeMarca, type Anim } from './objetos'
import { linhasTooltip, tipoCfg } from './tipos'

export interface Foco { id?: string; ids: Set<string> }
type No = NoGrafo & { ordem: number; x?: number; y?: number; z?: number }
type Ln = { source: string | No; target: string | No; tipo: string }

const idDe = (v: string | No) => (typeof v === 'object' ? v.id : v)
const DIST: Record<string, number> = { NA_CARTEIRA: 95, PARTE_EM: 85, DO_DEPARTAMENTO: 55, SOBRE_TESE: 20, ENVOLVE: 30, ALVO: 60 }

export default function Grafo3D({ nos, arestas, adj, ocultos, foco, resetN, reduz, onClicar, desloc = { x: 0, y: 0 } }: {
  nos: NoGrafo[]; arestas: ArestaGrafo[]; adj: Map<string, Set<string>>; ocultos: Set<string>
  foco: Foco | null; resetN: number; reduz: boolean; onClicar: (n: NoGrafo) => void; desloc?: { x: number; y: number }
}) {
  const fg = useRef<ForceGraphMethods<any, any> | undefined>(undefined)
  const caixa = useRef<HTMLDivElement>(null)
  const tip = useRef<HTMLDivElement>(null)
  const mouse = useRef({ x: 0, y: 0 })
  const [tam, setTam] = useState({ w: 800, h: 600 })
  const [hover, setHover] = useState<No | null>(null)
  const [ocioso, setOcioso] = useState(true)
  const focoRef = useRef(foco); focoRef.current = foco

  // dados memoizados: o force-graph muta x/y/z nos próprios objetos
  const dados = useMemo(() => {
    const ord = [...nos].sort((a, b) => tipoCfg(a.tipo).ordem - tipoCfg(b.tipo).ordem)
    const nodes: No[] = ord.slice(0, 1000).map((n, i) => ({ ...n, ordem: i }))
    const ids = new Set(nodes.map(n => n.id))
    const links: Ln[] = arestas.filter(a => ids.has(a.origem) && ids.has(a.destino)).map(a => ({ source: a.origem, target: a.destino, tipo: a.tipo }))
    return { nodes, links }
  }, [nos, arestas])
  const tipoPorId = useMemo(() => new Map(dados.nodes.map(n => [n.id, n.tipo])), [dados])

  // cache de objetos three por id, refeito só quando os dados mudam
  const anims = useMemo(() => new Map<string, Anim>(), [dados]) // eslint-disable-line react-hooks/exhaustive-deps
  const inicio = useRef(performance.now())
  useEffect(() => { inicio.current = performance.now() }, [dados])

  const passo = Math.min(55, 1600 / Math.max(1, dados.nodes.length))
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
        a.obj.scale.setScalar(s)
        for (const m of a.mats) m.opacity = op
        if (a.vira && cam) a.obj.quaternion.copy(cam.quaternion)
      })
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [anims, reduz])

  // foco: esmaece fora da vizinhança e voa até o nó
  useEffect(() => {
    anims.forEach((a, id) => { a.alvo = !foco || foco.ids.has(id) ? a.opMax : 0.07 })
    const g = fg.current
    if (!foco || !g) return
    const alvos = foco.id ? dados.nodes.filter(n => n.id === foco.id) : dados.nodes.filter(n => foco.ids.has(n.id))
    if (!alvos.length) return
    const c = alvos.reduce((s, n) => ({ x: s.x + (n.x ?? 0) / alvos.length, y: s.y + (n.y ?? 0) / alvos.length, z: s.z + (n.z ?? 0) / alvos.length }), { x: 0, y: 0, z: 0 })
    const dist = foco.id ? Math.min(560, 150 + foco.ids.size * 3) : 280
    const r = Math.hypot(c.x, c.y, c.z)
    const pos = r < 1 ? { x: c.x, y: c.y, z: c.z + dist } : { x: c.x * (1 + dist / r), y: c.y * (1 + dist / r), z: c.z * (1 + dist / r) }
    g.cameraPosition(pos, c, reduz ? 0 : 1240)
  }, [foco, anims, dados, reduz])

  // "Ver tudo"
  useEffect(() => { if (resetN > 0) fg.current?.zoomToFit(reduz ? 0 : 1240, 70) }, [resetN, reduz])

  // forças + dolly-in inicial
  useEffect(() => {
    const g = fg.current
    if (!g) return
    const link = g.d3Force('link') as any
    link?.distance?.((l: Ln) => DIST[l.tipo] ?? 40)
    const carga = g.d3Force('charge') as any
    carga?.strength?.(-48)
    g.cameraPosition({ x: 0, y: 60, z: 1700 })
    const t = setTimeout(() => g.cameraPosition({ x: 0, y: 30, z: 640 }, { x: 0, y: 0, z: 0 }, reduz ? 0 : 2600), 80)
    return () => clearTimeout(t)
  }, [dados, reduz])

  // rotação lenta quando ocioso
  useEffect(() => {
    const c = fg.current?.controls() as any
    if (!c) return
    c.autoRotate = ocioso && !reduz && !foco
    c.autoRotateSpeed = 0.35
    c.enableDamping = true
    c.dampingFactor = 0.08
  }, [ocioso, reduz, foco, dados])
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const interagiu = () => {
    setOcioso(false)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setOcioso(true), 9000)
  }
  useEffect(() => () => clearTimeout(timer.current), [])

  useEffect(() => {
    const el = caixa.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setTam({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // desloca o centro óptico para baixo/à esquerda: o título ocupa o topo e o painel a direita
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
  const linkVisibility = useCallback((l: Ln) => !ocultos.has(tipoPorId.get(idDe(l.source)) ?? '') && !ocultos.has(tipoPorId.get(idDe(l.target)) ?? ''), [ocultos, tipoPorId])
  const linkColor = useCallback((l: Ln) => {
    if (!foco) return 'rgba(216,200,214,0.13)'
    return foco.ids.has(idDe(l.source)) && foco.ids.has(idDe(l.target)) ? 'rgba(216,200,214,0.5)' : 'rgba(216,200,214,0.025)'
  }, [foco])
  const particulas = useCallback((l: Ln) => (!reduz && foco?.id && (idDe(l.source) === foco.id || idDe(l.target) === foco.id) ? 2 : 0), [foco, reduz])

  const onHover = useCallback((n: No | null) => {
    setHover(prev => { if (prev) { const a = anims.get(prev.id); if (a) a.hover = false } return n })
    if (n) { const a = anims.get(n.id); if (a) a.hover = true }
    if (caixa.current) caixa.current.style.cursor = n ? 'pointer' : 'grab'
  }, [anims])

  const cfgHover = hover ? tipoCfg(hover.tipo) : null

  return (
    <div ref={caixa} style={{ position: 'absolute', inset: 0, cursor: 'grab' }}
      onPointerDown={interagiu} onWheel={interagiu}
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
        linkWidth={0}
        linkDirectionalParticles={particulas as any}
        linkDirectionalParticleSpeed={0.0045}
        linkDirectionalParticleWidth={1.1}
        linkDirectionalParticleColor={() => '#D2BE8C'}
        cooldownTicks={160}
        d3AlphaDecay={0.03}
        d3VelocityDecay={0.32}
        enableNodeDrag={false}
        onNodeHover={onHover as any}
        onNodeClick={((n: No) => { interagiu(); onClicar(n) }) as any}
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
              {hover.tipo === 'Processo' && <div className="eyebrow" style={{ color: 'var(--champ)', marginTop: 8, fontSize: 10 }}>Clique para aprofundar</div>}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

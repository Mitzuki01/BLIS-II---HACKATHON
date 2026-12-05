// Constelação do hero: processos (nós) presos às teses por arestas finas.
// Canvas 2D, simulação leve (repulsão + mola nas arestas + deriva lenta), amortecida, sem brilho.
import { useEffect, useRef } from 'react'
import { useReducedMotion } from 'motion/react'
import { api } from '../../lib/api'

type No = { id: string; tipo: 'processo' | 'tese' | 'empresa'; risco?: string; x: number; y: number; vx: number; vy: number; fase: number; r: number }
type Ar = { a: number; b: number; comp: number }

const COR: Record<string, string> = { alto: '#E07A6A', medio: '#D2BE8C', baixo: '#A7B7A2', nao_estimavel: 'rgba(216,200,214,.55)' }

// pseudo-aleatório determinístico: a constelação é a mesma a cada visita
function rng(seed = 7) { let s = seed; return () => ((s = (s * 16807) % 2147483647) / 2147483647) }

function gerar(): { nos: No[]; ar: Ar[] } {
  const r = rng(11)
  const nos: No[] = []; const ar: Ar[] = []
  const teses = 10
  for (let t = 0; t < teses; t++) nos.push(novo(`t${t}`, 'tese', r))
  nos.push(novo('e', 'empresa', r))
  const riscos = ['baixo', 'baixo', 'medio', 'medio', 'medio', 'alto', 'nao_estimavel']
  for (let i = 0; i < 110; i++) {
    const n = novo(`p${i}`, 'processo', r); n.risco = riscos[Math.floor(r() * riscos.length)]
    nos.push(n); const idx = nos.length - 1
    ar.push({ a: idx, b: Math.floor(r() * teses), comp: 46 + r() * 30 })
  }
  for (let t = 0; t < teses; t++) if (t % 3 === 0) ar.push({ a: t, b: teses, comp: 150 })
  return { nos, ar }
}

function novo(id: string, tipo: No['tipo'], r: () => number): No {
  return { id, tipo, x: (r() - 0.5) * 600, y: (r() - 0.5) * 420, vx: 0, vy: 0, fase: r() * Math.PI * 2, r: tipo === 'tese' ? 3.2 : tipo === 'empresa' ? 4.2 : 2 + r() * 1.6 }
}

async function daApi(): Promise<{ nos: No[]; ar: Ar[] } | null> {
  try {
    const { dados } = await api.grafo({ limite: 120 })
    const r = rng(23)
    const nos: No[] = []; const ix = new Map<string, number>()
    for (const n of dados.nos) {
      const tipo = n.tipo === 'Processo' ? 'processo' : n.tipo === 'Tese' ? 'tese' : n.tipo === 'Empresa' ? 'empresa' : null
      if (!tipo) continue
      const no = novo(n.id, tipo, r); if (tipo === 'processo') no.risco = n.props?.risco ?? 'nao_estimavel'
      ix.set(n.id, nos.length); nos.push(no)
    }
    const ar: Ar[] = []
    for (const a of dados.arestas) {
      if (!['SOBRE_TESE', 'ALVO', 'ENVOLVE'].includes(a.tipo)) continue
      const i = ix.get(a.origem), j = ix.get(a.destino)
      if (i == null || j == null) continue
      ar.push({ a: i, b: j, comp: a.tipo === 'SOBRE_TESE' ? 46 + r() * 30 : 150 })
    }
    return nos.length > 20 ? { nos, ar } : null
  } catch { return null }
}

export default function Constelacao({ style }: { style?: React.CSSProperties }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const reduzir = useReducedMotion()

  useEffect(() => {
    const cv = ref.current!; const ctx = cv.getContext('2d')!
    let { nos, ar } = gerar()
    let raf = 0, vivo = true, visivel = true, t0 = performance.now(), aquecido = 0
    const mouse = { x: 1e6, y: 1e6 }
    let W = 0, H = 0, dpr = 1

    const medir = () => {
      const b = cv.getBoundingClientRect(); dpr = Math.min(window.devicePixelRatio || 1, 2)
      W = b.width; H = b.height; cv.width = W * dpr; cv.height = H * dpr
    }
    medir()
    const ro = new ResizeObserver(() => { medir(); if (reduzir) desenhar(0) }); ro.observe(cv)

    daApi().then(d => { if (d && vivo) { nos = d.nos; ar = d.ar; aquecido = 0; if (reduzir) { for (let i = 0; i < 260; i++) passo(i * 16); desenhar(0) } } })

    function passo(t: number) {
      const n = nos.length
      const escala = Math.min(W, H) / 520 || 1
      // repulsão
      for (let i = 0; i < n; i++) {
        const a = nos[i]
        for (let j = i + 1; j < n; j++) {
          const b = nos[j]; let dx = a.x - b.x, dy = a.y - b.y; let d2 = dx * dx + dy * dy
          const hubs = a.tipo !== 'processo' && b.tipo !== 'processo'
          if (d2 > (hubs ? 90000 : 9000)) continue
          if (d2 < 1) d2 = 1
          const f = (hubs ? 260 : 22) / d2; dx *= f; dy *= f
          a.vx += dx; a.vy += dy; b.vx -= dx; b.vy -= dy
        }
      }
      // molas nas arestas
      for (const e of ar) {
        const a = nos[e.a], b = nos[e.b]; const dx = b.x - a.x, dy = b.y - a.y
        const d = Math.sqrt(dx * dx + dy * dy) || 1; const k = (d - e.comp * escala) * 0.009
        const fx = dx / d * k, fy = dy / d * k
        a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy
      }
      const ts = t / 1000
      for (const p of nos) {
        // centro + deriva lenta (cada nó com fase própria)
        p.vx += -p.x * 0.0022 + Math.sin(ts * 0.21 + p.fase) * 0.006
        p.vy += -p.y * 0.003 + Math.cos(ts * 0.17 + p.fase) * 0.006
        // cursor afasta de leve
        const mx = p.x - mouse.x, my = p.y - mouse.y, md = mx * mx + my * my
        if (md < 9000) { const f = (1 - md / 9000) * 0.12; const d = Math.sqrt(md) || 1; p.vx += mx / d * f; p.vy += my / d * f }
        p.vx *= 0.9; p.vy *= 0.9 // amortecimento alto: sem oscilação
        p.x += p.vx; p.y += p.vy
      }
    }

    function desenhar(_t: number) {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H)
      ctx.save(); ctx.translate(W / 2, H / 2)
      ctx.lineWidth = 0.6
      for (const e of ar) {
        const a = nos[e.a], b = nos[e.b]
        ctx.strokeStyle = a.tipo === 'processo' || b.tipo === 'processo' ? 'rgba(216,200,214,.13)' : 'rgba(210,190,140,.28)'
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke()
      }
      for (const p of nos) {
        if (p.tipo === 'processo') {
          ctx.fillStyle = COR[p.risco ?? ''] ?? COR.nao_estimavel
          ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill()
        } else {
          ctx.strokeStyle = p.tipo === 'empresa' ? '#D2BE8C' : 'rgba(216,200,214,.7)'; ctx.lineWidth = 1
          ctx.beginPath(); ctx.arc(p.x, p.y, p.r + 2.5, 0, Math.PI * 2); ctx.stroke()
          ctx.fillStyle = p.tipo === 'empresa' ? '#D2BE8C' : '#D8C8D6'
          ctx.beginPath(); ctx.arc(p.x, p.y, p.r * 0.55, 0, Math.PI * 2); ctx.fill()
          ctx.lineWidth = 0.6
        }
      }
      ctx.restore()
    }

    const loop = (t: number) => {
      if (!vivo) return
      if (visivel) {
        // aquecimento rápido nos primeiros quadros, depois deriva em tempo real
        const n = aquecido < 60 ? 4 : 1; aquecido++
        for (let i = 0; i < n; i++) passo(t - t0)
        desenhar(t)
      }
      raf = requestAnimationFrame(loop)
    }

    if (reduzir) { for (let i = 0; i < 260; i++) passo(i * 16); desenhar(0) }
    else raf = requestAnimationFrame(loop)

    const io = new IntersectionObserver(([e]) => { visivel = e.isIntersecting }); io.observe(cv)
    const mover = (e: PointerEvent) => { const b = cv.getBoundingClientRect(); mouse.x = e.clientX - b.left - W / 2; mouse.y = e.clientY - b.top - H / 2 }
    const sair = () => { mouse.x = 1e6; mouse.y = 1e6 }
    cv.addEventListener('pointermove', mover); cv.addEventListener('pointerleave', sair)
    return () => { vivo = false; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); cv.removeEventListener('pointermove', mover); cv.removeEventListener('pointerleave', sair) }
  }, [reduzir])

  return <canvas ref={ref} aria-hidden style={{ display: 'block', width: '100%', height: '100%', ...style }} />
}

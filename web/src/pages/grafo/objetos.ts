// Fábrica dos objetos three.js de cada nó. Criados uma vez por id (cache) e animados por mutação, nunca recriados no render.
import * as THREE from 'three'
import { corRiscoHex } from '../../lib/format'
import { raioProcesso, tipoCfg } from './tipos'

export interface Anim {
  obj: THREE.Object3D   // grupo devolvido ao force-graph
  mesh: THREE.Object3D  // forma animada (escala, giro)
  rotulo?: THREE.Sprite // rótulo dos hubs (tamanho constante na tela)
  mats: THREE.MeshLambertMaterial[] | THREE.MeshBasicMaterial[]
  base: number        // escala final
  atraso: number      // ms de atraso na cascata de entrada
  alvo: number        // opacidade-alvo (esmaece fora da vizinhança)
  atual: number       // opacidade corrente
  opMax: number       // opacidade plena do tipo
  pulsa: boolean      // alerta pulsando
  vira: boolean       // anel sempre de frente para a câmera
  hover: boolean
  esc: number         // escala corrente (fator de hover)
}

const GEO = {
  esfera: () => new THREE.SphereGeometry(1, 20, 14),
  octaedro: () => new THREE.OctahedronGeometry(1.25),
  cubo: () => new THREE.BoxGeometry(1.5, 1.5, 1.5),
  tetraedro: () => new THREE.TetrahedronGeometry(1.35),
  anel: () => new THREE.TorusGeometry(1, 0.11, 8, 48),
}

function lambert(cor: string, opacity: number) {
  const c = new THREE.Color(cor)
  // leve emissivo só para o tom não afundar no aubergine — não é brilho (sem bloom, sem aditivo)
  return new THREE.MeshLambertMaterial({ color: c, emissive: c.clone().multiplyScalar(0.28), transparent: true, opacity, depthWrite: true })
}

export function criarObjeto(no: { tipo: string; props: Record<string, any> }, atraso: number): Anim {
  const cfg = tipoCfg(no.tipo)
  let forma = cfg.forma
  let cor = cfg.cor
  let base = cfg.raio
  let opMax = 0.95
  let basic = false

  if (no.tipo === 'Processo') {
    const r = no.props?.risco as string | undefined
    base = raioProcesso(no.props?.valor_causa)
    if (!r || r === 'nao_estimavel') { forma = 'anel'; cor = '#D8C8D6'; opMax = 0.7; basic = true }
    else cor = corRiscoHex(r)
  }
  if (no.tipo === 'Alerta') { basic = true; opMax = 0.9 }

  const geo = GEO[forma]()
  const mat = basic ? new THREE.MeshBasicMaterial({ color: new THREE.Color(cor), transparent: true, opacity: 0 }) : lambert(cor, 0)
  const mesh = new THREE.Mesh(geo, mat)
  mesh.scale.setScalar(0.0001)
  if (no.tipo === 'Tese') mesh.rotation.set(0.4, 0.6, 0)
  if (forma === 'cubo') mesh.rotation.set(0.5, 0.7, 0)
  const grupo = new THREE.Group()
  grupo.add(mesh)
  const txt = textoRotulo(no)
  const rotulo = txt ? criarRotulo(txt, no.tipo) : undefined
  if (rotulo) grupo.add(rotulo)
  return { obj: grupo, mesh, rotulo, mats: [mat] as any, base, atraso, alvo: opMax, atual: 0, opMax, pulsa: no.tipo === 'Alerta', vira: forma === 'anel', hover: false, esc: 1 }
}

// ---------- rótulos (CanvasTexture; sem pacote extra) ----------
const ROTULADOS = new Set(['Carteira', 'Escritorio', 'GrupoEconomico', 'Empresa', 'Tese', 'Departamento', 'Alerta'])
const curto = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s)

/** texto do rótulo; vazio = sem rótulo (processos, advogados comuns) */
export function textoRotulo(no: { tipo: string; rotulo?: string; props: Record<string, any> }): string {
  const p = no.props ?? {}
  if (no.tipo === 'Advogado') return p.destaque ? `${p.oab ?? ''}` : ''
  if (!ROTULADOS.has(no.tipo)) return ''
  if (no.tipo === 'Alerta') {
    if (p.gravidade === 'baixa') return '' // só alertas alta/média têm rótulo fixo; os demais aparecem no hover
    const regra = String(p.regra ?? '').replace(/^rec159-/, '')
    return `${regra} · ${p.gravidade ?? ''}`
  }
  if (no.tipo === 'GrupoEconomico') return `Grupo econômico ${p.raiz ?? ''}`.trim()
  if (no.tipo === 'Carteira') return String(no.rotulo ?? p.nome ?? '').replace(/^Carteira /, '')
  return curto(String(no.rotulo ?? p.nome ?? ''), 34)
}

const ESTILO: Record<string, { fonte: string; px: number; cor: string; caixa?: boolean }> = {
  Carteira: { fonte: "'Instrument Serif', Georgia, serif", px: 22, cor: '#F4F1F3' },
  GrupoEconomico: { fonte: "'Instrument Serif', Georgia, serif", px: 18, cor: '#F4F1F3' },
  Escritorio: { fonte: "'DM Sans', system-ui, sans-serif", px: 12, cor: '#D8C8D6' },
  Empresa: { fonte: "'DM Sans', system-ui, sans-serif", px: 12, cor: '#F4F1F3' },
  Departamento: { fonte: "'DM Mono', ui-monospace, monospace", px: 11, cor: '#D8C8D6', caixa: true },
  Tese: { fonte: "'DM Sans', system-ui, sans-serif", px: 11.5, cor: '#D2BE8C' },
  Alerta: { fonte: "'DM Mono', ui-monospace, monospace", px: 10.5, cor: '#E07A6A', caixa: true },
  Advogado: { fonte: "'DM Mono', ui-monospace, monospace", px: 11, cor: '#E07A6A', caixa: true },
}
const DPR = 2
// fov padrão da câmera (50°): fração da altura da tela = escala / (2·tan(25°))
const K_FOV = 2 * Math.tan((50 / 2) * Math.PI / 180)

export function criarRotulo(texto: string, tipo: string): THREE.Sprite {
  const st = ESTILO[tipo] ?? ESTILO.Tese
  const cv = document.createElement('canvas')
  const tex = new THREE.CanvasTexture(cv)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.minFilter = THREE.LinearFilter
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false, depthWrite: false, opacity: 0, sizeAttenuation: false })
  const sp = new THREE.Sprite(mat)
  sp.renderOrder = 10
  sp.center.set(0.5, 1.35) // ancorado abaixo do nó
  const desenhar = () => {
    const ctx = cv.getContext('2d')!
    const t = st.caixa ? texto.toUpperCase() : texto
    const font = `${st.caixa ? 500 : 400} ${st.px * DPR}px ${st.fonte}`
    ctx.font = font
    const track = st.caixa ? st.px * DPR * 0.12 : 0
    const w = Math.ceil(ctx.measureText(t).width + track * t.length) + 16 * DPR
    const h = Math.ceil(st.px * DPR * 1.7)
    cv.width = w; cv.height = h
    ctx.font = font
    ;(ctx as any).letterSpacing = `${track}px`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    // halo veludo para ler sobre as arestas (sem brilho: só contorno escuro)
    ctx.lineWidth = 4 * DPR; ctx.strokeStyle = 'rgba(28,14,27,.85)'; ctx.lineJoin = 'round'
    ctx.strokeText(t, w / 2, h / 2)
    ctx.fillStyle = st.cor
    ctx.fillText(t, w / 2, h / 2)
    tex.needsUpdate = true
    const alturaTela = typeof window !== 'undefined' ? window.innerHeight : 860
    const sy = (h / DPR / alturaTela) * K_FOV
    sp.scale.set(sy * (w / h), sy, 1)
  }
  desenhar()
  if (typeof document !== 'undefined' && document.fonts?.ready) document.fonts.ready.then(desenhar)
  return sp
}

/** cubic-bezier(.2,.7,.2,1) aproximada (EASE da marca) para a entrada em cascata */
export const easeMarca = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3.2)

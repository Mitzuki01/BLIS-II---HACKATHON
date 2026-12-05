// Fábrica dos objetos three.js de cada nó. Criados uma vez por id (cache) e animados por mutação, nunca recriados no render.
import * as THREE from 'three'
import { corRiscoHex } from '../../lib/format'
import { raioProcesso, tipoCfg } from './tipos'

export interface Anim {
  obj: THREE.Object3D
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
  return { obj: mesh, mats: [mat] as any, base, atraso, alvo: opMax, atual: 0, opMax, pulsa: no.tipo === 'Alerta', vira: forma === 'anel', hover: false, esc: 1 }
}

/** cubic-bezier(.2,.7,.2,1) aproximada (EASE da marca) para a entrada em cascata */
export const easeMarca = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3.2)

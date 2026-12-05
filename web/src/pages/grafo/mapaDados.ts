// Agregação do grafo tipado para o mapa da ontologia: em vez de 168 nós, contagens por carteira, tese, advogado e grupo.
import type { ArestaGrafo, NoGrafo } from '../../lib/api'
import { cnjDe } from './tipos'

export type RiscoK = 'alto' | 'medio' | 'baixo' | 'nao_estimavel'
export const RISCOS: RiscoK[] = ['alto', 'medio', 'baixo', 'nao_estimavel']
export const RISCO_CURTO: Record<RiscoK, string> = { alto: 'alto', medio: 'médio', baixo: 'baixo', nao_estimavel: 'não estimável' }
export const COR_RISCO: Record<RiscoK, string> = { alto: '#E07A6A', medio: '#D2BE8C', baixo: '#A7B7A2', nao_estimavel: 'rgba(216,200,214,.28)' }

export interface ProcM { id: string; cnj: string; cart: string; tese: string; risco: RiscoK; valor: number; diverge: boolean; empresa?: string; advs: string[] }
export type Contagem = Record<RiscoK, number>
const zero = (): Contagem => ({ alto: 0, medio: 0, baixo: 0, nao_estimavel: 0 })

export interface CartM { id: string; nome: string; curto: string; escritorio: string; alvo: string; n: number; valor: number; risco: Contagem }
export interface TeseM { id: string; nome: string; dept: string; tribunal?: string; n: number; valor: number; risco: Contagem; porCart: Record<string, number> }
export interface DeptM { nome: string; n: number; teses: TeseM[] }
export interface AdvM { id: string; nome: string; oab: string; n: number; teses: Set<string>; alerta: boolean }
export interface EmpM { id: string; nome: string; cnpj: string; porCart: Record<string, number> }
export interface GrupoM { id: string; raiz: string; empresas: EmpM[]; carts: string[] }
export interface AlertaM { id: string; noId: string; regra: string; titulo: string; descricao: string; gravidade: string; procs: Set<string>; teses: string[]; advs: string[] }

export interface Mapa {
  procs: ProcM[]; porId: Map<string, ProcM>
  carts: CartM[]; teses: Map<string, TeseM>; depts: DeptM[]; advs: AdvM[]; grupos: GrupoM[]; alertas: AlertaM[]
  maxTese: number; total: number
}

const ORD_GRAV: Record<string, number> = { alta: 0, media: 1, baixa: 2 }

export function agregar(nos: NoGrafo[], arestas: ArestaGrafo[], alertasApi: any[], filtro?: string): Mapa {
  const no = new Map(nos.map(n => [n.id, n]))
  const empDe = new Map<string, string>(); const advsDe = new Map<string, string[]>()
  const deptTese = new Map<string, string>(); const escDe = new Map<string, string>(); const alvoDe = new Map<string, string>()
  const grupoEmps = new Map<string, string[]>()
  for (const a of arestas) {
    if (a.tipo === 'PARTE_EM') empDe.set(a.destino, a.origem)
    else if (a.tipo === 'REPRESENTA') advsDe.set(a.destino, [...(advsDe.get(a.destino) ?? []), a.origem])
    else if (a.tipo === 'DO_DEPARTAMENTO' && a.origem.startsWith('t:')) deptTese.set(a.origem, no.get(a.destino)?.rotulo ?? a.destino.replace(/^d:/, ''))
    else if (a.tipo === 'ORIGINOU_DE') escDe.set(a.origem, no.get(a.destino)?.rotulo ?? '')
    else if (a.tipo === 'ALVO') alvoDe.set(a.origem, no.get(a.destino)?.rotulo ?? '')
    else if (a.tipo === 'DO_GRUPO') grupoEmps.set(a.destino, [...(grupoEmps.get(a.destino) ?? []), a.origem])
  }

  const todos: ProcM[] = nos.filter(n => n.tipo === 'Processo').map(n => {
    const p = n.props ?? {}
    return { id: n.id, cnj: cnjDe(n), cart: `c:${p.carteira}`, tese: `t:${p.tese}`, risco: (RISCOS.includes(p.risco) ? p.risco : 'nao_estimavel') as RiscoK,
      valor: Number(p.valor_causa ?? 0), diverge: !!p.diverge, empresa: empDe.get(n.id), advs: advsDe.get(n.id) ?? [] }
  })
  const procs = filtro ? todos.filter(p => p.cart === filtro) : todos

  // carteiras sempre com o total da carteira (o filtro só recorta teses e fitas)
  const carts: CartM[] = nos.filter(n => n.tipo === 'Carteira').map(n => {
    const ps = todos.filter(p => p.cart === n.id)
    const risco = zero(); ps.forEach(p => risco[p.risco]++)
    return { id: n.id, nome: n.rotulo, curto: n.rotulo.replace(/^Carteira\s+/, ''), escritorio: escDe.get(n.id) ?? '—', alvo: alvoDe.get(n.id) ?? '—',
      n: ps.length, valor: ps.reduce((s, p) => s + p.valor, 0), risco }
  }).sort((a, b) => b.n - a.n)

  const teses = new Map<string, TeseM>()
  nos.filter(n => n.tipo === 'Tese').forEach(n => teses.set(n.id, { id: n.id, nome: n.rotulo, dept: deptTese.get(n.id) ?? n.props?.area ?? 'Outros', tribunal: n.props?.tribunal, n: 0, valor: 0, risco: zero(), porCart: {} }))
  procs.forEach(p => {
    const t = teses.get(p.tese); if (!t) return
    t.n++; t.valor += p.valor; t.risco[p.risco]++; t.porCart[p.cart] = (t.porCart[p.cart] ?? 0) + 1
  })
  const porDept = new Map<string, TeseM[]>()
  teses.forEach(t => porDept.set(t.dept, [...(porDept.get(t.dept) ?? []), t]))
  const depts: DeptM[] = [...porDept.entries()].map(([nome, ts0]) => ({ nome, ts: filtro ? ts0.filter(t => t.n > 0) : ts0 })).filter(d => d.ts.length).map(({ nome, ts }) => ({ nome, teses: ts.sort((a, b) => b.n - a.n || a.nome.localeCompare(b.nome)), n: ts.reduce((s, t) => s + t.n, 0) }))
    .sort((a, b) => b.n - a.n)

  const alertas: AlertaM[] = alertasApi.map(a => {
    const ent: string[] = a.entidades ?? []
    return { id: a.id, noId: `al:${a.id}`, regra: String(a.regra ?? '').replace(/^rec159-/, ''), titulo: a.titulo ?? '', descricao: a.descricao ?? '', gravidade: a.gravidade ?? 'baixa',
      procs: new Set<string>((a.processos ?? []).map((c: string) => `p:${c}`)), teses: ent.filter(e => e.startsWith('t:')), advs: ent.filter(e => e.startsWith('a:')) }
  }).filter(a => !filtro || procs.some(p => a.procs.has(p.id)))
    .sort((a, b) => (ORD_GRAV[a.gravidade] ?? 3) - (ORD_GRAV[b.gravidade] ?? 3) || b.procs.size - a.procs.size)
  const advComAlerta = new Set(alertas.flatMap(a => a.advs))

  const advs: AdvM[] = nos.filter(n => n.tipo === 'Advogado' && !n.props?.interno).map(n => {
    const ps = procs.filter(p => p.advs.includes(n.id))
    return { id: n.id, nome: n.rotulo, oab: n.props?.oab ?? n.id.replace(/^a:/, ''), n: ps.length, teses: new Set(ps.map(p => p.tese)), alerta: advComAlerta.has(n.id) }
  }).filter(a => a.n > 0).sort((a, b) => Number(b.alerta) - Number(a.alerta) || b.n - a.n || a.nome.localeCompare(b.nome))

  const grupos: GrupoM[] = nos.filter(n => n.tipo === 'GrupoEconomico').map(g => {
    const empresas = (grupoEmps.get(g.id) ?? []).map(e => {
      const porCart: Record<string, number> = {}
      todos.filter(p => p.empresa === e).forEach(p => { porCart[p.cart] = (porCart[p.cart] ?? 0) + 1 })
      const n = no.get(e)
      return { id: e, nome: n?.rotulo ?? e, cnpj: String(n?.props?.cnpj ?? ''), porCart }
    }).sort((a, b) => sum(b.porCart) - sum(a.porCart))
    const carts = [...new Set(empresas.flatMap(e => Object.keys(e.porCart)))]
    return { id: g.id, raiz: g.props?.raiz ?? g.rotulo.replace(/\D/g, ''), empresas, carts }
  }).sort((a, b) => b.carts.length - a.carts.length)

  return { procs, porId: new Map(todos.map(p => [p.id, p])), carts, teses, depts, advs, grupos, alertas,
    maxTese: Math.max(1, ...[...teses.values()].map(t => t.n)), total: procs.length }
}
const sum = (r: Record<string, number>) => Object.values(r).reduce((s, v) => s + v, 0)

/** Destaque derivado de um conjunto de processos: tudo que eles tocam acende. */
export interface Destaque { carts: Set<string>; teses: Set<string>; fitas: Set<string>; advs: Set<string>; alertas: Set<string>; grupos: Set<string>; empresas: Set<string> }
export const chaveFita = (c: string, t: string) => `${c}|${t}`

export function deProcessos(m: Mapa, ids: Iterable<string>, extra: Partial<Destaque> = {}): Destaque {
  const P = new Set(ids)
  const d: Destaque = { carts: new Set(), teses: new Set(), fitas: new Set(), advs: new Set(), alertas: new Set(), grupos: new Set(), empresas: new Set() }
  P.forEach(id => {
    const p = m.porId.get(id); if (!p) return
    d.carts.add(p.cart); d.teses.add(p.tese); d.fitas.add(chaveFita(p.cart, p.tese)); p.advs.forEach(a => d.advs.add(a))
    if (p.empresa) d.empresas.add(p.empresa)
  })
  m.alertas.forEach(a => { for (const p of a.procs) if (P.has(p)) { d.alertas.add(a.id); break } })
  m.grupos.forEach(g => { if (g.empresas.some(e => d.empresas.has(e.id))) d.grupos.add(g.id) })
  for (const k of Object.keys(extra) as (keyof Destaque)[]) extra[k]!.forEach(v => d[k].add(v))
  return d
}

/** Onde mais o grupo econômico desta carteira aparece: a outra carteira, a empresa e quantos processos. */
export interface TambemEm { grupo: GrupoM; cart: CartM; empresa: string; n: number }
export function tambemEm(m: Mapa, cart: string): TambemEm | null {
  for (const g of m.grupos) {
    if (!g.carts.includes(cart) || g.carts.length < 2) continue
    const outra = g.carts.find(c => c !== cart)!
    const c = m.carts.find(x => x.id === outra); if (!c) continue
    const emps = g.empresas.filter(e => e.porCart[outra]).sort((a, b) => b.porCart[outra] - a.porCart[outra])
    const n = emps.reduce((s, e) => s + e.porCart[outra], 0)
    return { grupo: g, cart: c, empresa: emps[0]?.nome ?? '', n }
  }
  return null
}
/** nome curto da carteira para rótulos: "Carteira Alfa Distribuidora" → "Alfa" */
export const nomeCurto = (nome: string) => nome.replace(/^Carteira\s+/i, '').split(/\s+/)[0] || nome

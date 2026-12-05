// Vocabulário visual dos nós do grafo (marca Baliza: sem brilho, raio 0, risco sempre com rótulo).
import type { NoGrafo } from '../../lib/api'
import { RISCO_ROTULO, fmtBRL, fmtInt, fmtPct, type Risco } from '../../lib/format'

export type Forma = 'esfera' | 'octaedro' | 'cubo' | 'tetraedro' | 'anel'
export interface TipoCfg { rotulo: string; plural: string; cor: string; forma: Forma; ordem: number; raio: number }

export const TIPOS: Record<string, TipoCfg> = {
  Carteira: { rotulo: 'Carteira', plural: 'Carteiras', cor: '#9A6789', forma: 'esfera', ordem: 0, raio: 8 },
  Escritorio: { rotulo: 'Escritório', plural: 'Escritórios', cor: '#9A6789', forma: 'esfera', ordem: 1, raio: 5.5 },
  Empresa: { rotulo: 'Empresa', plural: 'Empresas', cor: '#F4F1F3', forma: 'cubo', ordem: 2, raio: 5.5 },
  GrupoEconomico: { rotulo: 'Grupo econômico', plural: 'Grupos econômicos', cor: '#F4F1F3', forma: 'cubo', ordem: 3, raio: 6.5 },
  Departamento: { rotulo: 'Departamento', plural: 'Departamentos', cor: '#D8C8D6', forma: 'esfera', ordem: 4, raio: 5 },
  Tese: { rotulo: 'Tese', plural: 'Teses', cor: '#D2BE8C', forma: 'octaedro', ordem: 5, raio: 6 },
  Advogado: { rotulo: 'Advogado', plural: 'Advogados', cor: '#D8C8D6', forma: 'tetraedro', ordem: 6, raio: 5 },
  Processo: { rotulo: 'Processo', plural: 'Processos', cor: '#D2BE8C', forma: 'esfera', ordem: 7, raio: 3 },
  Alerta: { rotulo: 'Alerta Rec. CNJ 159', plural: 'Alertas', cor: '#E07A6A', forma: 'anel', ordem: 8, raio: 7 },
}
export const tipoCfg = (t: string): TipoCfg => TIPOS[t] ?? { rotulo: t, plural: t, cor: '#D8C8D6', forma: 'esfera', ordem: 9, raio: 4 }

/** raio do processo ∝ log(valor da causa) */
export const raioProcesso = (v?: number | null) => 1.6 + 1.15 * Math.log10(Math.max(v ?? 1000, 1000) / 1000)

export const cnjDe = (no: { id: string; rotulo: string }) => (no.rotulo && /\d{7}-\d{2}/.test(no.rotulo) ? no.rotulo : no.id.replace(/^p:/, ''))

const PERFIL: Record<string, string> = { aquisicao: 'Auditoria de aquisição', migracao: 'Migração de carteira' }

/** 2–3 linhas de propriedades formatadas para o tooltip editorial */
export function linhasTooltip(no: NoGrafo, _vizinhos: number): [string, string][] {
  const p = no.props ?? {}
  switch (no.tipo) {
    case 'Processo': return [
      ['Risco para o comprador', RISCO_ROTULO[(p.risco as Risco) ?? 'nao_estimavel'] ?? 'Não estimável'],
      ['Valor da causa (ref.)', fmtBRL(p.valor_causa)],
      p.diverge ? ['Avaliação anterior', 'Diverge: revisar'] : ['Êxito estimado', fmtPct(p.exito)],
    ]
    case 'Tese': return [['Departamento', p.area ?? '—'], ['Tribunal', p.tribunal ?? '—']]
    case 'Departamento': return []
    case 'Carteira': return [['Perfil', PERFIL[p.perfil] ?? p.perfil ?? '—'], ['Data de corte', p.data_corte ?? '—'], ['Recebida em', p.recebida_em ?? '—']]
    case 'Empresa': case 'GrupoEconomico': return [
      ...(p.cnpj && !String(p.cnpj).startsWith('NOME:') ? [['CNPJ', String(p.cnpj)] as [string, string]] : [])]
    case 'Alerta': return [['Gravidade', p.gravidade === 'media' ? 'média' : p.gravidade ?? '—'], ['Regra', `Rec. CNJ 159 · ${String(p.regra ?? '—').replace(/^rec159-/, '')}`], ['Processos', fmtInt((p.processos ?? []).length)]]
    case 'Advogado': return [['OAB', p.oab ?? '—']]
    default: return []
  }
}

/** categorias de aresta (legenda "Ligações"); as ocultas por padrão são redundantes ou densas demais */
export interface CatAresta { rotulo: string; rgb: string; base: number }
export const CATS: Record<string, CatAresta> = {
  SOBRE_TESE: { rotulo: 'Processo → tese', rgb: '210,190,140', base: 0.12 },
  ENVOLVE: { rotulo: 'Alerta → envolvidos', rgb: '224,122,106', base: 0.3 },
  ESTRUTURA: { rotulo: 'Carteira · empresa · grupo', rgb: '200,160,190', base: 0.55 },
  REPRESENTA: { rotulo: 'Advogado → processo', rgb: '216,200,214', base: 0.07 },
  PARTE_EM: { rotulo: 'Empresa → processo', rgb: '244,241,243', base: 0.06 },
  DEPTO: { rotulo: 'Processo → departamento', rgb: '216,200,214', base: 0.05 },
  NA_CARTEIRA: { rotulo: 'Processo → carteira', rgb: '154,103,137', base: 0.06 },
}
export const CATS_OCULTAS_PADRAO = ['PARTE_EM', 'DEPTO', 'NA_CARTEIRA']
export function catAresta(tipo: string, tipoOrigem?: string): string {
  if (tipo === 'DO_DEPARTAMENTO') return tipoOrigem === 'Processo' ? 'DEPTO' : 'ESTRUTURA'
  if (tipo === 'DO_GRUPO' || tipo === 'ALVO' || tipo === 'ORIGINOU_DE') return 'ESTRUTURA'
  return CATS[tipo] ? tipo : 'ESTRUTURA'
}

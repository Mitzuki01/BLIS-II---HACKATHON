// Vocabulário visual dos nós do grafo (marca Baliza: sem brilho, raio 0, risco sempre com rótulo).
import type { NoGrafo } from '../../lib/api'
import { RISCO_ROTULO, fmtBRL, fmtInt, fmtPct, type Risco } from '../../lib/format'

export type Forma = 'esfera' | 'octaedro' | 'cubo' | 'tetraedro' | 'anel'
export interface TipoCfg { rotulo: string; plural: string; cor: string; forma: Forma; ordem: number; raio: number }

export const TIPOS: Record<string, TipoCfg> = {
  Carteira: { rotulo: 'Carteira', plural: 'Carteiras', cor: '#9A6789', forma: 'esfera', ordem: 0, raio: 13 },
  Escritorio: { rotulo: 'Escritório', plural: 'Escritórios', cor: '#9A6789', forma: 'esfera', ordem: 1, raio: 11 },
  Empresa: { rotulo: 'Empresa', plural: 'Empresas', cor: '#F4F1F3', forma: 'cubo', ordem: 2, raio: 7 },
  GrupoEconomico: { rotulo: 'Grupo econômico', plural: 'Grupos econômicos', cor: '#F4F1F3', forma: 'cubo', ordem: 3, raio: 8 },
  Departamento: { rotulo: 'Departamento', plural: 'Departamentos', cor: '#D8C8D6', forma: 'esfera', ordem: 4, raio: 9 },
  Tese: { rotulo: 'Tese', plural: 'Teses', cor: '#D2BE8C', forma: 'octaedro', ordem: 5, raio: 6 },
  Advogado: { rotulo: 'Advogado', plural: 'Advogados', cor: '#D8C8D6', forma: 'tetraedro', ordem: 6, raio: 5 },
  Processo: { rotulo: 'Processo', plural: 'Processos', cor: '#D2BE8C', forma: 'esfera', ordem: 7, raio: 3 },
  Alerta: { rotulo: 'Alerta Rec. CNJ 159', plural: 'Alertas', cor: '#E07A6A', forma: 'anel', ordem: 8, raio: 7 },
}
export const tipoCfg = (t: string): TipoCfg => TIPOS[t] ?? { rotulo: t, plural: t, cor: '#D8C8D6', forma: 'esfera', ordem: 9, raio: 4 }

/** raio do processo ∝ log(valor da causa) */
export const raioProcesso = (v?: number | null) => 1.6 + 1.15 * Math.log10(Math.max(v ?? 1000, 1000) / 1000)

export const cnjDe = (no: { id: string; rotulo: string }) => (no.rotulo && /\d{7}-\d{2}/.test(no.rotulo) ? no.rotulo : no.id.replace(/^p:/, ''))

/** 2–3 linhas de propriedades formatadas para o tooltip editorial */
export function linhasTooltip(no: NoGrafo, vizinhos: number): [string, string][] {
  const p = no.props ?? {}
  switch (no.tipo) {
    case 'Processo': return [
      ['Risco', RISCO_ROTULO[(p.risco as Risco) ?? 'nao_estimavel'] ?? 'Não estimável'],
      ['Valor da causa · ref.', fmtBRL(p.valor_causa)],
      p.diverge ? ['Divergência', 'Pauta de revisão'] : ['Êxito estimado', fmtPct(p.exito)],
    ]
    case 'Tese': return [['Área', p.area ?? '—'], ['Tribunal', p.tribunal ?? '—'], ['Conexões', fmtInt(vizinhos)]]
    case 'Departamento': return [['Conexões', fmtInt(vizinhos)]]
    case 'Carteira': return [['Perfil', p.perfil ?? '—'], ['Data de corte', p.data_corte ?? '—'], ['Recebida em', p.recebida_em ?? '—']]
    case 'Empresa': case 'GrupoEconomico': return [
      ...(p.cnpj && !String(p.cnpj).startsWith('NOME:') ? [['CNPJ', String(p.cnpj)] as [string, string]] : []),
      ['Conexões', fmtInt(vizinhos)]]
    case 'Alerta': return [['Gravidade', p.gravidade ?? '—'], ['Regra', p.regra ?? '—'], ['Processos', fmtInt((p.processos ?? []).length)]]
    case 'Advogado': return [['OAB', p.oab ?? '—'], ['Conexões', fmtInt(vizinhos)]]
    default: return [['Conexões', fmtInt(vizinhos)]]
  }
}

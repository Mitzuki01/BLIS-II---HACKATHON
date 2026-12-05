// Regras de exibição (docs/ux/baliza-ux.json · regras_de_exibicao)
const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
const brlCurto = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', notation: 'compact', maximumFractionDigits: 1 })
export const fmtBRL = (v?: number | null) => (v == null ? '—' : brl.format(v))
export const fmtBRLCurto = (v?: number | null) => (v == null ? '—' : brlCurto.format(v))
export const fmtPct = (v?: number | null) => (v == null ? 'Não estimável' : `${Math.round(v)}%`) // sem casas
export const fmtInt = (v?: number | null) => (v == null ? '—' : new Intl.NumberFormat('pt-BR').format(v))

export type Risco = 'alto' | 'medio' | 'baixo' | 'nao_estimavel'
export const RISCO_ROTULO: Record<Risco, string> = { alto: 'Risco alto', medio: 'Risco médio', baixo: 'Risco baixo', nao_estimavel: 'Não estimável' }
/** cor do risco; `escuro` = sobre a moldura aubergine */
export const corRisco = (r: Risco | string | undefined, escuro = false) => {
  const m: Record<string, [string, string]> = { alto: ['var(--ra)', 'var(--raE)'], medio: ['var(--rm)', 'var(--rmE)'], baixo: ['var(--rb)', 'var(--rbE)'] }
  const par = m[r ?? ''] ?? ['var(--tinta-3)', 'var(--gelo-3)']
  return escuro ? par[1] : par[0]
}
export const corRiscoHex = (r?: string) => ({ alto: '#E07A6A', medio: '#D2BE8C', baixo: '#A7B7A2' } as Record<string, string>)[r ?? ''] ?? '#7A4B6B'
export const ORIGEM_ROTULO: Record<string, string> = { texto: 'Texto do PDF', ocr: 'OCR', regra: 'Regra da Baliza', llm: 'Leitura por IA', planilha: 'Planilha recebida', api: 'Consulta externa', seed: 'Base da demonstração', manual: 'Manual' }

/** "Próximo prazo: 12/01/2026 · Contestação" — o prazo vem da planilha/fonte; o Baliza não calcula prazo. */
export const fmtPrazo = (d?: string | null, desc?: string | null) => {
  if (!d) return null
  const [a, m, dia] = d.slice(0, 10).split('-')
  return `Próximo prazo: ${dia}/${m}/${a}${desc ? ` · ${desc}` : ''}`
}

// Cliente da API Baliza. Toda resposta vem num Envelope {dados, fontes, avisos, lacunas, atualizado_em}.
// Contratos: baliza/contracts.py. Docs interativas: http://localhost:8000/docs
import type { Risco } from './format'

export interface FonteRef { ref: string; trecho?: string | null }
export interface Envelope<T> { dados: T; fontes: FonteRef[]; avisos: string[]; lacunas: string[]; atualizado_em: string }
export interface Campo { valor: unknown; confianca: number; origem: string; fonte?: string | null; trecho?: string | null }
export interface Pessoa { nome: string; documento?: string | null; tipo?: string }
export interface Jurimetria { casos: number; procedente: number; parcial: number; improcedente: number; meses: number | string; condenacao: string; camaras: string; ic95?: unknown; fonte?: string; assunto_tpu?: unknown; consultado_em?: string }
export interface Julgado { orgao: string; sentido: 'favor' | 'contra'; texto: string; peso: string }
export interface Tese { id: string; nome: string; area: string; tribunal?: string; resumo?: string; jurimetria?: Jurimetria | null; julgados: Julgado[]; pro: string[]; contra: string[]; falta: string[]; nova?: boolean }
export interface Processo {
  id: string; carteira_id: string; tese?: string | null; departamento?: string | null; area?: string | null; tribunal?: string | null
  comarca?: string | null; vara?: string | null; parte_contraria?: Pessoa | null; empresa?: Pessoa | null; polo_empresa?: string | null
  advogado_adverso?: { nome: string; oab?: string | null } | null; distribuicao?: string | null; fase?: string | null; valor_causa?: number | null
  proximo_prazo?: string | null; prazo_descricao?: string | null
  resumo?: string | null; avaliacao_advogado?: string | null; exito_baliza?: number | null; risco_comprador: Risco; diverge: boolean
  sentido_divergencia?: string | null; nao_estimavel_motivo?: string | null; documentos: string[]; andamento: { data: string; evento: string }[]
  justificativa?: string | null; campos: Record<string, Campo>; lacunas: string[]; avisos?: string[]
}
export type LinhaProcesso = Pick<Processo, 'id' | 'carteira_id' | 'tese' | 'departamento' | 'comarca' | 'valor_causa' | 'avaliacao_advogado' | 'exito_baliza' | 'risco_comprador' | 'diverge' | 'sentido_divergencia' | 'fase' | 'proximo_prazo' | 'prazo_descricao'>
export interface CarteiraResumo { id: string; nome: string; perfil: string; processos: number; empresa_alvo?: string | null; escritorio_origem?: string | null }
export interface NoGrafo { id: string; tipo: string; rotulo: string; props: Record<string, any> }
export interface ArestaGrafo { origem: string; destino: string; tipo: string; props: Record<string, any> }
export interface EventoJob { job_id: string; etapa: string; processo?: string | null; mensagem: string; estado_ponto?: string | null; risco?: Risco | null; progresso?: number | null }

async function get<T>(path: string): Promise<Envelope<T>> {
  const r = await fetch(path)
  if (!r.ok) throw new Error(`${r.status} ${path}`)
  return r.json()
}
const qs = (o: Record<string, unknown>) => {
  const p = new URLSearchParams()
  Object.entries(o).forEach(([k, v]) => v !== undefined && v !== null && v !== '' && p.set(k, String(v)))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const api = {
  carteiras: () => get<CarteiraResumo[]>('/api/carteiras'),
  resumo: (carteira: string) => get<any>(`/api/carteiras/${carteira}/resumo`),
  processos: (f: { carteira?: string; risco?: string; departamento?: string; tese?: string; texto?: string; divergencia?: boolean; valor_min?: number; limite?: number } = {}) =>
    get<{ total: number; processos: LinhaProcesso[] }>(`/api/processos${qs(f)}`),
  processo: (cnj: string) => get<{ processo: Processo; tese: Tese | null }>(`/api/processos/${encodeURIComponent(cnj)}`),
  risco: (cnj: string) => get<any>(`/api/processos/${encodeURIComponent(cnj)}/risco`),
  sugestoes: (cnj: string) => get<any[]>(`/api/processos/${encodeURIComponent(cnj)}/sugestoes`),
  teses: (carteira?: string) => get<any[]>(`/api/teses${qs({ carteira })}`),
  tese: (id: string) => get<any>(`/api/teses/${id}`),
  tesesProcessos: (id: string, carteira?: string) => get<{ total: number; processos: LinhaProcesso[] }>(`/api/teses/${id}/processos${qs({ carteira })}`),
  departamentos: (carteira?: string) => get<{ departamento: string; processos: number }[]>(`/api/departamentos${qs({ carteira })}`),
  lacunas: (carteira?: string) => get<{ processo: string; lacuna: string }[]>(`/api/lacunas${qs({ carteira })}`),
  grafo: (f: { carteira?: string; foco?: string; limite?: number } = {}) => get<{ nos: NoGrafo[]; arestas: ArestaGrafo[] }>(`/api/grafo${qs(f)}`),
  rastreio: (q: string) => get<any[]>(`/api/rastreio${qs({ q })}`),
  alertas: (carteira?: string) => get<any[]>(`/api/alertas${qs({ carteira })}`),
  advogado: (oab: string) => get<any>(`/api/advogados/${oab}`),
  casos: (oab: string) => get<any[]>(`/api/advogados/${oab}/casos`),
  aceitar: (cnj: string, oab: string) => fetch(`/api/processos/${encodeURIComponent(cnj)}/aceitar${qs({ oab })}`, { method: 'POST' }).then(r => r.json()),
  recusar: (cnj: string, oab: string, motivo = '') => fetch(`/api/processos/${encodeURIComponent(cnj)}/recusar${qs({ oab, motivo })}`, { method: 'POST' }).then(r => r.json()),
  /** upload de carteira: devolve {job_id, carteira} */
  enviarCarteira: async (nome: string, perfil: string, files: File[]) => {
    const fd = new FormData(); fd.set('nome', nome); fd.set('perfil', perfil); files.forEach(f => fd.append('files', f))
    const r = await fetch('/api/carteiras', { method: 'POST', body: fd }); if (!r.ok) throw new Error(await r.text()); return r.json()
  },
  /** SSE dos eventos do job */
  eventos: (jobId: string, onEvento: (e: EventoJob) => void) => {
    // o backend nomeia cada evento SSE com a etapa (event: <etapa>), então escutamos todas
    const es = new EventSource(`/api/jobs/${jobId}/eventos`)
    const h = (m: MessageEvent) => { try { onEvento(JSON.parse(m.data)) } catch { /* ignora */ } }
    es.onmessage = h
    ;['recebimento', 'leitura', 'ocr', 'extracao', 'classificacao', 'jurimetria', 'estimativa', 'grafo', 'fim', 'erro']
      .forEach(et => es.addEventListener(et, h as EventListener))
    es.addEventListener('fim', () => es.close()); es.addEventListener('erro', () => es.close())
    return () => es.close()
  },
}

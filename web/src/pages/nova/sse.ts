// SSE do job com eventos NOMEADOS (o backend envia `event: <etapa>`), que `onmessage` não recebe.
// Escuta cada etapa por nome. Em reconexão o servidor reenvia tudo desde o início: pulamos o que já vimos.
import type { EventoJob } from '../../lib/api'

const ETAPAS_SSE = ['recebimento', 'leitura', 'ocr', 'extracao', 'classificacao', 'jurimetria', 'estimativa', 'grafo', 'fim', 'erro', 'message']

export function seguirJob(jobId: string, onEvento: (e: EventoJob) => void, onFalha: (msg: string) => void) {
  const es = new EventSource(`/api/jobs/${jobId}/eventos`)
  let vistos = 0
  let idx = 0
  let terminou = false
  let falhas = 0
  const fechar = () => { terminou = true; es.close() }

  const tratar = (m: MessageEvent) => {
    idx += 1
    if (idx <= vistos) return // replay após reconexão
    vistos = idx
    falhas = 0
    try {
      const ev = JSON.parse(m.data) as EventoJob
      if (ev.etapa === 'fim' || ev.etapa === 'erro') fechar()
      onEvento(ev)
    } catch { /* linha malformada: ignora */ }
  }
  ETAPAS_SSE.forEach(n => es.addEventListener(n, tratar as EventListener))
  es.onopen = () => { idx = 0 }
  es.onerror = () => {
    if (terminou) return
    falhas += 1
    if (es.readyState === EventSource.CLOSED || falhas > 4) {
      fechar()
      onFalha('A conexão com a leitura caiu antes do fim.')
    }
  }
  return fechar
}

// Mock de conversa num chat de IA com o conector Baliza. Blocos entram inteiros, em sequência (nunca letra a letra).
import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useInView, useReducedMotion } from 'motion/react'
import { suave } from '../../lib/motion'
import { fmtBRL } from '../../lib/format'

// Respostas reais das tools buscar_processos e explicar_risco sobre a carteira fictícia alfa-2026-12 (data/seed).
const CASOS = [
  { cnj: '1461293-57.2025.5.02.0063', valor: 407300, exito: 16, fonte: 'petição inicial, p. 1' },
  { cnj: '1413250-74.2022.5.02.0461', valor: 308500, exito: 17, fonte: 'planilha, linha 74' },
  { cnj: '1472136-61.2023.5.02.0011', valor: 300000, exito: 26, fonte: 'petição inicial, p. 1' },
]

type Bloco = { k: string; tipo: 'eu' | 'ferr' | 'ia' | 'pensando'; espera: number }
const ROTEIRO: Bloco[] = [
  { k: 'q1', tipo: 'eu', espera: 400 },
  { k: 'f1', tipo: 'ferr', espera: 900 },
  { k: 'r1', tipo: 'ia', espera: 1300 },
  { k: 'q2', tipo: 'eu', espera: 1600 },
  { k: 'f2', tipo: 'ferr', espera: 900 },
  { k: 'r2', tipo: 'ia', espera: 1300 },
]

export default function ChatMcp() {
  const ref = useRef<HTMLDivElement>(null)
  const visto = useInView(ref, { once: true, amount: 0.35 })
  const reduzir = useReducedMotion()
  const [n, setN] = useState(0)
  const [pensando, setPensando] = useState(false)

  useEffect(() => {
    if (reduzir) { setN(ROTEIRO.length); return }
    if (!visto || n >= ROTEIRO.length) return
    const prox = ROTEIRO[n]
    const ia = prox.tipo === 'ia'
    if (ia) setPensando(true)
    const t = setTimeout(() => { setPensando(false); setN(n + 1) }, prox.espera)
    return () => clearTimeout(t)
  }, [visto, n, reduzir])

  const mostrar = ROTEIRO.slice(0, n)
  return (
    <div ref={ref} className="lp-chat">
      <div className="barra">
        <span style={{ display: 'flex', gap: 6 }}>{[0, 1, 2].map(i => <i key={i} style={{ width: 8, height: 8, border: '1px solid var(--gelo-3)', display: 'inline-block' }} />)}</span>
        <span style={{ fontSize: 13, color: 'var(--gelo-2)', marginLeft: 8 }}>Chat de IA</span>
        <span className="eyebrow" style={{ marginLeft: 'auto', color: 'var(--gelo-3)', fontSize: 10, display: 'inline-flex', alignItems: 'center', gap: 7 }}>
          <i style={{ width: 6, height: 6, background: 'var(--rbE)', display: 'inline-block' }} />Conector Baliza · carteira de exemplo
        </span>
      </div>
      <div className="corpo" aria-live="polite">
        <AnimatePresence initial={false}>
          {mostrar.map(b => (
            <motion.div key={b.k} layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco')}
              className={b.tipo === 'eu' ? 'lp-bolha eu' : b.tipo === 'ia' ? 'lp-bolha ia' : 'lp-ferr'}>
              <Conteudo k={b.k} />
            </motion.div>
          ))}
          {pensando && (
            <motion.div key="pensando" layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={suave('rapido')}
              style={{ display: 'flex', gap: 5, padding: '6px 0' }}>
              {[0, 1, 2].map(i => (
                <motion.i key={i} animate={{ opacity: [0.25, 0.8, 0.25] }} transition={{ duration: 1.24, repeat: Infinity, delay: i * 0.16, ease: 'easeInOut' }}
                  style={{ width: 5, height: 5, background: 'var(--gelo)', display: 'inline-block' }} />
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

function Conteudo({ k }: { k: string }) {
  switch (k) {
    case 'q1': return <>Na carteira da Alfa, em quais processos de risco alto o escritório anterior marcou "possível"?</>
    case 'f1': return <>baliza · buscar_processos(carteira: "alfa-2026-12", risco: "alto", divergencia: true)</>
    case 'r1': return (
      <div>
        <p style={{ margin: '0 0 10px' }}>São 5 processos, todos trabalhistas, na tese de horas extras de cargo de confiança. Somam {fmtBRL(1521200)} em valor da causa. Os três maiores:</p>
        {CASOS.map(c => (
          <div key={c.cnj} className="lp-cnj">
            <span className="mono">{c.cnj}</span>
            <span className="eyebrow" style={{ color: 'var(--raE)', fontSize: 10 }}>Risco alto</span>
            <span className="val">{fmtBRL(c.valor)}</span>
            <span className="tese" style={{ gridColumn: '1 / -1', fontSize: 13 }}>Anterior: possível · êxito estimado {c.exito}% · fonte: {c.fonte}</span>
          </div>
        ))}
        <p style={{ margin: '10px 0 0', fontSize: 13, color: 'var(--gelo-3)' }}>Valor da causa é referência, não provisão. Dados fictícios.</p>
      </div>
    )
    case 'q2': return <>Por que o 1461293 sai como risco alto? O que falta para a defesa?</>
    case 'f2': return <>baliza · explicar_risco(cnj: "1461293-57.2025.5.02.0063")</>
    case 'r2': return (
      <div>
        <p style={{ margin: 0 }}>Êxito estimado de 16%. Ex-gerente de loja pede horas extras alegando que não tinha poder de gestão.</p>
        <p style={{ margin: '8px 0 0' }}><b>Contra a empresa:</b> testemunhas afirmam que o gerente não admitia nem demitia; a empresa controlava o ponto dos gerentes.</p>
        <p style={{ margin: '6px 0 0' }}><b>A favor:</b> gratificação de função de 40% paga em folha.</p>
        <p style={{ margin: '6px 0 0' }}><b>Falta nos autos:</b> fichas de registro com a descrição do cargo e atas de admissão assinadas pelo gerente.</p>
        <p className="mono" style={{ margin: '10px 0 0', fontSize: 11.5, color: 'var(--gelo-3)' }}>fontes: petição inicial, p. 1 e 3 · planilha da carteira, linha 82 · dados fictícios, estimativa heurística</p>
      </div>
    )
  }
  return null
}

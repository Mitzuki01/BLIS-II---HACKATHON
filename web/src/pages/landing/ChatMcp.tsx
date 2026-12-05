// Mock de conversa num chat de IA com o conector Baliza. Blocos entram inteiros, em sequência (nunca letra a letra).
import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useInView, useReducedMotion } from 'motion/react'
import { suave } from '../../lib/motion'
import { fmtBRL } from '../../lib/format'

const CASOS = [
  { cnj: '1641163-83.2024.4.03.6100', tese: 'ICMS na base do PIS/Cofins', valor: 1434900, exito: 34 },
  { cnj: '1631600-13.2024.4.03.6100', tese: 'ICMS na base do PIS/Cofins', valor: 1368800, exito: 34 },
  { cnj: '1461293-57.2025.5.02.0063', tese: 'Horas extras · cargo de confiança', valor: 407300, exito: 16 },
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
          <i style={{ width: 6, height: 6, background: 'var(--rbE)', display: 'inline-block' }} />Conector Baliza · OAB/SP 100.001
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
    case 'q1': return <>Quais processos de risco alto deram match comigo?</>
    case 'f1': return <>baliza · meus_casos()</>
    case 'r1': return (
      <div>
        <p style={{ margin: '0 0 10px' }}>Três processos de risco alto foram sugeridos para a OAB/SP 100.001:</p>
        {CASOS.map(c => (
          <div key={c.cnj} className="lp-cnj">
            <span className="mono">{c.cnj}</span>
            <span className="eyebrow" style={{ color: 'var(--raE)', fontSize: 10 }}>Risco alto</span>
            <span className="val">{fmtBRL(c.valor)}</span>
            <span className="tese" style={{ gridColumn: '1 / -1', fontSize: 13 }}>{c.tese} · êxito estimado {c.exito}%</span>
          </div>
        ))}
        <p style={{ margin: '10px 0 0', fontSize: 13, color: 'var(--gelo-3)' }}>Valor da causa como referência. Match é sugestão; aceite pendente.</p>
      </div>
    )
    case 'q2': return <>Por que o primeiro está em risco alto?</>
    case 'f2': return <>baliza · explicar_risco(cnj: "1641163-83.2024.4.03.6100")</>
    case 'r2': return (
      <div>
        <p style={{ margin: 0 }}>A avaliação recebida foi <em>Provável</em>. A estimativa do Baliza é de 34% de êxito: o entendimento dominante favorece a empresa, mas a ação foi ajuizada depois da data de corte da modulação.</p>
        <p className="mono" style={{ margin: '10px 0 0', fontSize: 11.5, color: 'var(--gelo-3)' }}>fontes: STF · repercussão geral · STF · embargos de declaração · inicial.pdf#p.4</p>
      </div>
    )
  }
  return null
}

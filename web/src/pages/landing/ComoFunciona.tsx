// "Como funciona": quatro passos; no desktop, o texto rola e a tela à direita fica presa e troca com o passo ativo.
import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useInView } from 'motion/react'
import { EASE, suave, surgir } from '../../lib/motion'

const PASSOS = [
  {
    t: <>A carteira entra <em>como chegou</em></>,
    p: 'Planilha do escritório anterior, zip com os autos, PDF avulso ou consulta pelo número CNJ ao DataJud e ao Basaltu. O arquivo original fica guardado para conferência.',
  },
  {
    t: <>Cada campo <em>com a página de origem</em></>,
    p: 'Valor da causa, parte contrária, fase e tese são extraídos por regra; documento digitalizado passa por OCR; a IA entra só nos campos abaixo de 80% de confiança. Cada campo leva o documento e a página de onde saiu.',
  },
  {
    t: <>Cruzamento <em>entre carteiras</em></>,
    p: 'Processos, partes, advogados e teses ficam ligados entre si. A mesma empresa aparece nas carteiras de escritórios diferentes, e padrões de ajuizamento viram alertas pelos itens 6, 7, 13 e 16 do Anexo A da Recomendação CNJ 159/2024: indício para revisão, não prova.',
  },
  {
    t: <>Advogado sugerido <em>pelo histórico na tese</em></>,
    p: 'O processo é sugerido a quem, no histórico de casos encerrados, vence acima do esperado naquela tese, descontada a carga atual. É sugestão: o advogado aceita ou recusa, e a recusa fica registrada.',
  },
]

export default function ComoFunciona() {
  const [ativo, setAtivo] = useState(0)
  return (
    <div className="grade">
      <div>
        {PASSOS.map((s, i) => <Passo key={i} i={i} ativo={ativo === i} onAtivo={() => setAtivo(i)} {...s} />)}
      </div>
      <div className="palco" aria-hidden>
        <div className="tela">
          <div className="eyebrow" style={{ color: 'var(--gelo-3)', display: 'flex', justifyContent: 'space-between', marginBottom: 24 }}>
            <span>Etapa {String(ativo + 1).padStart(2, '0')} / 04</span>
            <span style={{ display: 'flex', gap: 6 }}>
              {PASSOS.map((_, i) => <motion.i key={i} animate={{ width: i === ativo ? 22 : 8, background: i === ativo ? '#D2BE8C' : 'rgba(216,200,214,.3)' }} transition={suave('base')} style={{ height: 2, display: 'inline-block', alignSelf: 'center' }} />)}
            </span>
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={ativo} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={suave('base')}>
              <Visual i={ativo} />
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  )
}

function Passo({ i, t, p, ativo, onAtivo }: { i: number; t: React.ReactNode; p: string; ativo: boolean; onAtivo: () => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const meio = useInView(ref, { margin: '-48% 0px -48% 0px' })
  useEffect(() => { if (meio) onAtivo() }, [meio]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div ref={ref} className={`passo${ativo ? ' ativo' : ''}`}>
      <span className="num">{String(i + 1).padStart(2, '0')}</span>
      <h3>{t}</h3>
      <p>{p}</p>
      <div className="inline"><div className="tela"><Visual i={i} /></div></div>
    </div>
  )
}

function Visual({ i }: { i: number }) {
  return [<VIngestao />, <VLeitura />, <VGrafo />, <VMatch />][i]
}

const mono: React.CSSProperties = { fontFamily: 'var(--mono)', fontSize: 12 }
const Linha = ({ i, children, style }: { i: number; children: React.ReactNode; style?: React.CSSProperties }) => (
  <motion.div variants={surgir} custom={i} initial="oculto" whileInView="visivel" viewport={{ once: false, amount: 0.2 }} style={style}>{children}</motion.div>
)

function VIngestao() {
  const fontes = [
    ['carteira-alfa.xlsx', '128 processos', 'Planilha'],
    ['autos-alfa.zip', '359 documentos', 'Zip'],
    ['peticao-inicial.pdf', 'arquivo avulso', 'PDF'],
    ['DataJud · Basaltu', 'consulta por CNJ', 'API'],
  ]
  return (
    <div>
      {fontes.map(([a, b, c], k) => (
        <Linha key={a} i={k} style={{ display: 'grid', gridTemplateColumns: '64px 1fr auto', gap: 14, alignItems: 'center', padding: '14px 0', borderTop: '1px solid var(--linhaE)' }}>
          <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10 }}>{c}</span>
          <span style={{ ...mono, color: 'var(--porc)', fontSize: 13 }}>{a}</span>
          <span style={{ ...mono, color: 'var(--gelo-3)' }}>{b}</span>
        </Linha>
      ))}
      <Linha i={5} style={{ marginTop: 26, display: 'flex', alignItems: 'center', gap: 14 }}>
        <motion.span initial={{ scaleX: 0 }} whileInView={{ scaleX: 1 }} transition={{ duration: 0.665, ease: EASE, delay: 0.3 }} style={{ flex: 1, height: 1, background: 'var(--champ)', transformOrigin: 'left' }} />
        <span style={{ border: '1px solid rgba(210,190,140,.5)', padding: '10px 14px', color: 'var(--porc)', fontSize: 14 }}>Fila de leitura · <span className="mono">128</span> processos</span>
      </Linha>
    </div>
  )
}

function VLeitura() {
  const campos = [
    ['Parte contrária', 'A. C. I.', 'Texto do PDF', 'inicial, p. 1', 96],
    ['Departamento', 'Trabalhista', 'Regra', 'planilha, linha 82', 92],
    ['Valor da causa', 'R$ 407.300,00', 'OCR', 'inicial, p. 1', 72],
    ['Tese', 'Horas extras · cargo de confiança', 'IA', 'inicial, p. 3', 60],
  ] as const
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 18, ...mono, color: 'var(--gelo-2)' }}>
        {['Regra', 'OCR', 'IA'].map((x, k) => (
          <span key={x} style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
            {k > 0 && <span style={{ color: 'var(--gelo-3)' }}>→</span>}
            <span style={{ border: '1px solid var(--linhaE)', padding: '4px 9px', color: k === 2 ? 'var(--champ)' : undefined }}>{x}</span>
          </span>
        ))}
        <span style={{ color: 'var(--gelo-3)', marginLeft: 6 }}>IA só abaixo de 80%</span>
      </div>
      {campos.map(([c, v, o, f, conf], k) => (
        <Linha key={c} i={k} style={{ padding: '13px 0', borderTop: '1px solid var(--linhaE)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
            <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10 }}>{c}</span>
            <span style={{ ...mono, color: 'var(--gelo-3)', fontSize: 11 }}>{o} · {f}</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 110px 36px', gap: 12, alignItems: 'center', marginTop: 6 }}>
            <span style={{ color: 'var(--porc)', fontSize: 15 }}>{v}</span>
            <span style={{ height: 2, background: 'var(--linhaE)', position: 'relative' }}>
              <motion.span initial={{ scaleX: 0 }} whileInView={{ scaleX: conf / 100 }} transition={{ duration: 0.665, ease: EASE, delay: 0.15 + k * 0.06 }}
                style={{ position: 'absolute', inset: 0, background: conf < 80 ? 'var(--rmE)' : 'var(--gelo)', transformOrigin: 'left' }} />
            </span>
            <span style={{ ...mono, color: conf < 80 ? 'var(--rmE)' : 'var(--gelo-2)', textAlign: 'right' }}>{conf}%</span>
          </div>
        </Linha>
      ))}
    </div>
  )
}

function VGrafo() {
  // empresa no centro; duas carteiras (escritórios) com processos; aresta tracejada = mesma empresa
  const A = Array.from({ length: 7 }, (_, k) => ({ x: 70 + Math.cos(k * 0.9) * 48, y: 120 + Math.sin(k * 0.9) * 62 }))
  const B = Array.from({ length: 6 }, (_, k) => ({ x: 410 + Math.cos(k * 1.05 + 2) * 46, y: 140 + Math.sin(k * 1.05 + 2) * 58 }))
  const riscos = ['#A7B7A2', '#D2BE8C', '#E07A6A', '#D2BE8C', '#A7B7A2', '#D2BE8C', '#E07A6A']
  const d = (k: number) => ({ duration: 0.665, ease: EASE, delay: 0.1 + k * 0.04 })
  return (
    <div>
      <svg viewBox="0 0 480 290" style={{ width: '100%', height: 'auto', display: 'block' }}>
        {A.map((p, k) => <motion.line key={`a${k}`} x1={110} y1={120} x2={p.x} y2={p.y} stroke="rgba(216,200,214,.22)" strokeWidth={0.8} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={d(k)} />)}
        {B.map((p, k) => <motion.line key={`b${k}`} x1={380} y1={140} x2={p.x} y2={p.y} stroke="rgba(216,200,214,.22)" strokeWidth={0.8} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={d(k)} />)}
        <motion.path d="M110 120 Q 245 40 380 140" fill="none" stroke="#D2BE8C" strokeWidth={1} strokeDasharray="4 5" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.24, ease: EASE, delay: 0.5 }} />
        <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('base', 0.9)}>
          <rect x={170} y={52} width={150} height={24} fill="#1C0E1B" stroke="rgba(210,190,140,.5)" />
          <text x={245} y={68} textAnchor="middle" fill="#D2BE8C" style={{ font: '10px var(--mono)', letterSpacing: '.08em' }}>MESMA EMPRESA · CNPJ</text>
        </motion.g>
        {[...A, ...B].map((p, k) => <motion.circle key={k} cx={p.x} cy={p.y} r={4} fill={riscos[k % riscos.length]} initial={{ scale: 0 }} animate={{ scale: 1 }} transition={d(k)} />)}
        {[[110, 120, 'Carteira · Escritório A'], [380, 140, 'Carteira · Escritório B']].map(([x, y, t]) => (
          <g key={t as string}>
            <circle cx={x as number} cy={y as number} r={9} fill="none" stroke="#D8C8D6" />
            <circle cx={x as number} cy={y as number} r={3.5} fill="#D8C8D6" />
            <text x={x as number} y={(y as number) + 92} textAnchor="middle" fill="rgba(216,200,214,.7)" style={{ font: '11px var(--mono)' }}>{t}</text>
          </g>
        ))}
      </svg>
      <Linha i={3} style={{ marginTop: 14, display: 'flex', gap: 12, alignItems: 'center', borderTop: '1px solid var(--linhaE)', paddingTop: 16 }}>
        <span className="eyebrow" style={{ color: 'var(--raE)', border: '1px solid rgba(224,122,106,.45)', padding: '4px 8px', fontSize: 10 }}>Sinal</span>
        <span style={{ fontSize: 14, color: 'var(--gelo)' }}>12 autores, mesmo advogado, mesmo texto na inicial, 8 comarcas</span>
      </Linha>
      <Linha i={4} style={{ ...mono, color: 'var(--gelo-3)', marginTop: 8, fontSize: 11 }}>Rec. CNJ 159/2024, Anexo A, itens 7 e 13 · indício, não prova</Linha>
    </div>
  )
}

function VMatch() {
  const advs = [
    // sugerir_advogados("1461293-57.2025.5.02.0063") sobre o seed fictício, em ordem de sugestão
    ['Ana Lima', 'OAB/SP 100.001', 16, '14 casos na tese · carga 0/30'],
    ['Bruno Sato', 'OAB/SP 100.002', 17, '6 casos na tese · fora do departamento'],
    ['Carla Mendes', 'OAB/SP 100.003', 5, '8 casos na tese · carga 0/37'],
  ] as const
  return (
    <div>
      <Linha i={0} style={{ border: '1px solid var(--linhaE)', padding: '14px 16px', marginBottom: 18 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
          <span style={{ ...mono, color: 'var(--porc)', fontSize: 13 }}>1461293-57.2025.5.02.0063</span>
          <span className="eyebrow" style={{ color: 'var(--raE)', fontSize: 10, display: 'inline-flex', alignItems: 'center', gap: 6 }}><i style={{ width: 6, height: 6, background: 'var(--raE)', display: 'inline-block' }} />Risco alto</span>
        </div>
        <div style={{ fontSize: 14, color: 'var(--gelo-2)', marginTop: 6 }}>Horas extras · cargo de confiança · êxito estimado 16%</div>
      </Linha>
      {advs.map(([n, o, g, x], k) => (
        <Linha key={n} i={k + 1} style={{ display: 'grid', gridTemplateColumns: '1fr 120px 40px', gap: 14, alignItems: 'center', padding: '13px 0', borderTop: '1px solid var(--linhaE)' }}>
          <div>
            <div style={{ color: 'var(--porc)', fontSize: 15 }}>{n} <span style={{ ...mono, color: 'var(--gelo-3)', fontSize: 11, marginLeft: 6 }}>{o}</span></div>
            <div style={{ fontSize: 12.5, color: 'var(--gelo-3)', marginTop: 3 }}>{x}</div>
          </div>
          <span style={{ height: 2, background: 'var(--linhaE)', position: 'relative' }}>
            <motion.span initial={{ scaleX: 0 }} whileInView={{ scaleX: g / 20 }} transition={{ duration: 0.665, ease: EASE, delay: 0.2 + k * 0.06 }}
              style={{ position: 'absolute', inset: 0, background: k === 0 ? 'var(--champ)' : 'var(--gelo-2)', transformOrigin: 'left' }} />
          </span>
          <span style={{ ...mono, color: k === 0 ? 'var(--champ)' : 'var(--gelo-2)', textAlign: 'right' }}>+{g}</span>
        </Linha>
      ))}
      <Linha i={5} style={{ ...mono, fontSize: 11, color: 'var(--gelo-3)', marginTop: 14 }}>pontos acima do esperado na tese · sugestão, aceite pendente</Linha>
    </div>
  )
}

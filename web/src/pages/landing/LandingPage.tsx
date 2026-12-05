import { useCallback, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView, useMotionValueEvent, useReducedMotion, useScroll } from 'motion/react'
import { Marca } from '../../components/AppShell'
import { EASE, T, cascata, suave, surgir } from '../../lib/motion'
import { fmtBRLCurto, fmtInt } from '../../lib/format'
import Constelacao from './Constelacao'
import ComoFunciona from './ComoFunciona'
import ChatMcp from './ChatMcp'
import { Contador, NumeroVivo } from './Numeros'
import './landing.css'

const rolarPara = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })

export default function LandingPage() {
  return (
    <div className="lp escuro">
      <Cabecalho />
      <Hero />
      <FaixaNumeros />
      <Perda />
      <section id="como" className="lp-como moldura lp-moldura">
        <div className="lp-wrap">
          <Titulo eb="Como funciona" t={<>Da planilha recebida <em>ao advogado sugerido.</em></>} />
          <ComoFunciona />
        </div>
      </section>
      <Mcp />
      <Jurimetria />
      <Rodape />
    </div>
  )
}

function Cabecalho() {
  const { scrollY } = useScroll()
  const [cheio, setCheio] = useState(false)
  useMotionValueEvent(scrollY, 'change', y => setCheio(y > 32))
  return (
    <header className={`lp-head${cheio ? ' cheio' : ''}`}>
      <div className="lp-wrap">
        <Link to="/" aria-label="Baliza" style={{ textDecoration: 'none' }}><Marca /></Link>
        <nav>
          <a href="#como" onClick={e => { e.preventDefault(); rolarPara('como') }}>Como funciona</a>
          <a href="#mcp" onClick={e => { e.preventDefault(); rolarPara('mcp') }}>Chat de IA</a>
          <a href="#jurimetria" onClick={e => { e.preventDefault(); rolarPara('jurimetria') }}>Jurimetria</a>
        </nav>
        <Link to="/app" className="lp-btn linha peq">Abrir a demonstração <span className="seta">→</span></Link>
      </div>
    </header>
  )
}

function Hero() {
  const reduzir = useReducedMotion()
  const sobe = (i: number) => ({ initial: reduzir ? false : { y: '105%' }, animate: { y: 0 }, transition: { duration: T.camera, ease: EASE, delay: 0.15 + i * 0.12 } })
  return (
    <section className="lp-hero moldura">
      <div className="ceu"><Constelacao /></div>
      <div className="lp-wrap">
        <div className="grade">
          <div>
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('lento', 0.05)} style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <span className="eyebrow" style={{ color: 'var(--gelo-3)' }}>Due diligence de contencioso · M&amp;A e migração de carteira</span>
            </motion.div>
            <h1>
              <span className="mask"><motion.span style={{ display: 'block' }} {...sobe(0)}>A carteira inteira,</motion.span></span>
              <span className="mask"><motion.em style={{ display: 'block' }} {...sobe(1)}>com a fonte de cada número.</motion.em></span>
            </h1>
            <motion.p className="sub" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={suave('lento', 0.6)}>
              Segunda opinião sobre a carteira de processos da empresa-alvo, antes do signing. Cada processo lido, classificado por risco para o comprador e ligado ao documento e à página de onde veio.
            </motion.p>
            <motion.div className="ctas" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={suave('lento', 0.75)}>
              <Link to="/app" className="lp-btn champ">Abrir a carteira de exemplo <span className="seta">→</span></Link>
              <button className="lp-btn linha" onClick={() => rolarPara('mcp')}>Conectar ao chat de IA</button>
            </motion.div>
          </div>
        </div>
      </div>
      <motion.div className="legenda eyebrow" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('lento', 1.1)} style={{ fontSize: 10 }}>
        <span><i style={{ background: 'var(--raE)' }} />Risco alto</span>
        <span><i style={{ background: 'var(--rmE)' }} />Risco médio</span>
        <span><i style={{ background: 'var(--rbE)' }} />Risco baixo</span>
        <span className="lp-selo" style={{ padding: '4px 8px' }}>Dados fictícios na demonstração</span>
      </motion.div>
    </section>
  )
}

function Titulo({ eb, t, lead }: { eb: string; t: React.ReactNode; lead?: string }) {
  return (
    <motion.div variants={cascata} initial="oculto" whileInView="visivel" viewport={{ once: true, amount: 0.4 }}>
      <motion.div variants={surgir} custom={0} className="eyebrow lp-eb">{eb}</motion.div>
      <motion.h2 variants={surgir} custom={1} className="lp-tit">{t}</motion.h2>
      {lead && <motion.p variants={surgir} custom={2} className="lp-lead">{lead}</motion.p>}
    </motion.div>
  )
}

const NUMEROS: { v: React.ReactNode; rot: string; fonte: string }[] = [
  { v: <><Contador valor={75.5} casas={1} /><small>mi</small></>, rot: 'processos pendentes na Justiça brasileira no fim de 2025', fonte: 'CNJ · estoque de 2025' },
  { v: <><Contador valor={3} atraso={0.1} /><small>a</small> <Contador valor={7} atraso={0.1} /><small>m</small></>, rot: 'tempo médio de tramitação de um processo pendente', fonte: 'CNJ · estoque de 2025' },
  { v: <><Contador valor={76} atraso={0.2} /><small>%</small></>, rot: 'das companhias do IBrX-100 divulgam contingências conforme o CPC 25', fonte: 'Contabilidade Vista & Revista · UFMG' },
  { v: <><small style={{ marginLeft: 0, marginRight: 6 }}>R$</small><Contador valor={10.7} casas={1} atraso={0.3} /><small>bi</small></>, rot: 'de prejuízo com litigância predatória em 2020, em apenas 2 assuntos', fonte: 'Nota Técnica 1/2022 · CI-TJMG' },
]

function FaixaNumeros() {
  return (
    <section className="lp-num" aria-label="O contencioso brasileiro em números">
      <motion.div className="lp-wrap grade" variants={cascata} initial="oculto" whileInView="visivel" viewport={{ once: true, amount: 0.3 }}>
        {NUMEROS.map((n, i) => (
          <motion.div key={i} className="item" variants={surgir} custom={i}>
            <div className="valor">{n.v}</div>
            <p className="rot">{n.rot}</p>
            <div className="fonte">fonte: {n.fonte}</div>
          </motion.div>
        ))}
      </motion.div>
    </section>
  )
}

// slider em escala log: 100 a 50.000 processos
const MIN = 100, MAX = 50000
const deSlider = (s: number) => { const n = MIN * Math.pow(MAX / MIN, s / 1000); const passo = n < 1000 ? 10 : n < 10000 ? 100 : 500; return Math.round(n / passo) * passo }
const paraSlider = (n: number) => Math.round(1000 * Math.log(n / MIN) / Math.log(MAX / MIN))

function Perda() {
  const [s, setS] = useState(() => paraSlider(5000))
  const n = deSlider(s)
  const hMin = n * 1, hMax = n * 3
  const cMin = hMin * 194, cMax = hMax * 765
  const fInt = useCallback((v: number) => fmtInt(Math.round(v)), [])
  const fBRL = useCallback((v: number) => fmtBRLCurto(v), [])
  const visivel = ['Classificação de cada processo como remota, possível ou provável (CPC 25), feita pelo escritório que defende a empresa.', 'Provisão no balanço definida a partir dessa classificação.', 'Escrow, holdback e indenização no contrato calibrados pelo mesmo número.']
  const invisivel: [string, boolean][] = [
    ['"Possível" que era "provável": a provisão fica abaixo do necessário e a diferença aparece no balanço do comprador, sem escrow que a cubra.', true],
    ['Prazo em curso, audiência próxima ou procuração faltando, que a planilha do escritório anterior não mostra.', true],
    ['Caso difícil distribuído a quem nunca ganhou aquela tese.', true],
  ]
  return (
    <section className="lp-perda">
      <div className="lp-wrap">
        <Titulo eb="Onde o valor escapa" t={<>Perda visível <em>× perda invisível</em></>} lead="A parte visível entra no preço. A invisível aparece depois do fechamento." />
        <div className="cols">
          <Coluna eb="Visível · entra no preço" titulo="O que já entra na negociação" itens={visivel.map(t => [t, false])} />
          <Coluna eb="Invisível · fica na operação" titulo="O que não tem número público" itens={invisivel} />
        </div>
        <motion.div className="lp-calc" initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: 0.4 }} transition={suave('lento')}>
          <div>
            <label className="eyebrow lbl" htmlFor="lp-n">Processos na carteira</label>
            <div className="big"><NumeroVivo valor={n} f={fInt} /><small>processos</small></div>
            <input id="lp-n" className="lp-range" type="range" min={0} max={1000} value={s} onChange={e => setS(+e.target.value)}
              style={{ ['--p' as string]: `${s / 10}%` }} aria-valuetext={`${fmtInt(n)} processos`} />
            <div className="nota" style={{ display: 'flex', justifyContent: 'space-between' }}><span>100</span><span>50.000</span></div>
          </div>
          <div>
            <span className="eyebrow lbl">Horas de triagem <span className="lp-premissa" style={{ color: 'var(--rmE)', borderColor: 'rgba(210,190,140,.4)' }}>premissa</span></span>
            <div className="big"><NumeroVivo valor={hMin} f={fInt} /> <small style={{ marginLeft: 0 }}>a</small> <NumeroVivo valor={hMax} f={fInt} /></div>
            <div className="nota">1 a 3 h por processo</div>
          </div>
          <div>
            <span className="eyebrow lbl">Custo da triagem manual <span className="lp-premissa" style={{ color: 'var(--rmE)', borderColor: 'rgba(210,190,140,.4)' }}>premissa</span></span>
            <div className="big" style={{ fontSize: 'clamp(28px, 2.8vw, 42px)' }}><NumeroVivo valor={cMin} f={fBRL} /> <small style={{ marginLeft: 0 }}>a</small> <NumeroVivo valor={cMax} f={fBRL} /></div>
            <div className="nota">hora de advogado: R$ 194 a R$ 765 (tabela OAB-SP)</div>
          </div>
        </motion.div>
      </div>
    </section>
  )
}

function Coluna({ eb, titulo, itens }: { eb: string; titulo: string; itens: [string, boolean][] }) {
  return (
    <motion.div className="col" variants={cascata} initial="oculto" whileInView="visivel" viewport={{ once: true, amount: 0.3 }}>
      <motion.div variants={surgir} className="eyebrow lp-eb">{eb}</motion.div>
      <motion.h3 variants={surgir} custom={1}>{titulo}</motion.h3>
      <ul>
        {itens.map(([t, premissa], i) => (
          <motion.li key={i} variants={surgir} custom={i + 2}>
            <span className="n">{String(i + 1).padStart(2, '0')}</span>
            <span>{t}{premissa && <span className="lp-premissa">hipótese</span>}</span>
          </motion.li>
        ))}
      </ul>
    </motion.div>
  )
}

function Mcp() {
  const url = useMemo(() => `${typeof location !== 'undefined' ? location.origin : ''}/mcp/?k=demo-ana`, [])
  const [copiado, setCopiado] = useState(false)
  const copiar = async () => {
    try { await navigator.clipboard.writeText(url) } catch {
      const t = document.createElement('textarea'); t.value = url; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove()
    }
    setCopiado(true); setTimeout(() => setCopiado(false), 1800)
  }
  return (
    <section id="mcp" className="lp-mcp">
      <div className="lp-wrap grade">
        <div>
          <Titulo eb="Conector MCP" t={<>A carteira, <em>no chat de IA do escritório.</em></>}
            lead="As consultas da plataforma no chat de IA que o escritório já usa, pelo protocolo MCP: buscar processos, explicar o risco, consultar a jurimetria da tese, conferir citações. Cada resposta traz a fonte." />
          <motion.div initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={suave('lento', 0.2)}>
            <div className="lp-url">
              <code>{url}</code>
              <button onClick={copiar} aria-live="polite">{copiado ? 'Copiado' : 'Copiar'}</button>
            </div>
            <ol className="lp-passos-mcp">
              <li>Copie a URL do conector de demonstração.</li>
              <li>No chat de IA, adicione um conector personalizado com essa URL.</li>
              <li>Pergunte sobre a carteira.</li>
            </ol>
            <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)', marginTop: 16 }}>demonstração: acesso por token na URL · OAuth 2.1 previsto para produção</div>
          </motion.div>
        </div>
        <ChatMcp />
      </div>
    </section>
  )
}

// data/seed/enriquecimento_basaltu.json (consulta ao Basaltu em 05/12/2026)
const JURI = [
  { tema: 'Negativação indevida', assunto: 'Inclusão indevida em cadastro de inadimplentes', n: 92462, p: [26, 37, 37] },
  { tema: 'Tarifas bancárias', assunto: 'Tarifas', n: 11031, p: [10, 35, 54] },
]
const CORES_J = ['rgba(210, 190, 140, .78)', 'rgba(216, 200, 214, .34)', 'rgba(216, 200, 214, .12)']
const ROT_J = ['Procedente', 'Parcial', 'Improcedente']

function Jurimetria() {
  return (
    <section id="jurimetria" className="lp-juri">
      <div className="lp-wrap">
        <Titulo eb="Jurimetria · dados reais" t={<>Uma consulta por tese, <em>aplicada a cada processo.</em></>}
          lead="Sentenças do TJSP de 2021 a 2024, pelo assunto da tabela processual do CNJ. Procedente: pedido do autor acolhido, ou seja, a empresa ré perdeu. Taxa histórica, não previsão." />
        <div className="cartao">
          {JURI.map((j, i) => <LinhaJuri key={j.tema} j={j} i={i} />)}
          <div className="pe">
            <div className="lp-leg">{ROT_J.map((r, k) => <span key={r}><i style={{ background: CORES_J[k], border: k === 2 ? '1px solid var(--hair-2)' : undefined }} />{r}</span>)}</div>
            <span className="lp-selo claro mono" style={{ fontSize: 11 }}>fonte: Basaltu · sentenças do TJSP</span>
          </div>
        </div>
      </div>
    </section>
  )
}

function LinhaJuri({ j, i }: { j: typeof JURI[number]; i: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const visto = useInView(ref, { once: true, amount: 0.6 })
  const reduzir = useReducedMotion()
  return (
    <div className="linha" ref={ref}>
      <div>
        <div className="tema">{j.tema}</div>
        <div className="meta">TJSP · 2021–2024 · assunto CNJ: {j.assunto}</div>
      </div>
      <div className="n"><Contador valor={j.n} atraso={i * 0.1} /><small>sentenças</small></div>
      <div className="lp-barra" role="img" aria-label={ROT_J.map((r, k) => `${r} ${j.p[k]}%`).join(', ')}>
        {j.p.map((v, k) => (
          <motion.div key={k} initial={reduzir ? false : { width: 0 }} animate={{ width: visto || reduzir ? `${v}%` : 0 }}
            transition={{ duration: T.camera, ease: EASE, delay: 0.15 + i * 0.12 + k * 0.08 }}
            style={{ background: CORES_J[k], color: k === 0 ? 'var(--a950)' : 'var(--porc)' }}>
            {v}%
          </motion.div>
        ))}
      </div>
    </div>
  )
}

function Rodape() {
  return (
    <footer className="lp-pe moldura">
      <div className="lp-wrap">
        <div className="topo">
          <div>
            <Marca />
            <p className="frase">Cada percentual <em>com a fonte ao lado.</em></p>
          </div>
          <Link to="/app" className="lp-btn champ">Abrir a carteira de exemplo <span className="seta">→</span></Link>
        </div>
        <div className="base eyebrow" style={{ fontSize: 10 }}>
          <span>BLIS II · 2026</span>
          <span className="lp-selo" style={{ padding: '4px 8px' }}>Dados fictícios na demonstração</span>
          <span>Estimativa de êxito, sem promessa de resultado</span>
        </div>
      </div>
    </footer>
  )
}

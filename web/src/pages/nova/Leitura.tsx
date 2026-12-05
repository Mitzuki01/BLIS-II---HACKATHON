// Leitura ao vivo: trilho das etapas, grade de pontos (um por processo), diário e contador. Ao fim, cartão de conclusão.
import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { useNavigate } from 'react-router-dom'
import { animate, AnimatePresence, LayoutGroup, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react'
import type { EventoJob } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { corRisco, RISCO_ROTULO, type Risco } from '../../lib/format'
import { mola, suave, surgir, T } from '../../lib/motion'
import { rotuloCampo } from '../processo/Abas'
import { PERFIL_ROTULO, Seta, type Perfil } from './comum'
import { seguirJob } from './sse'

const ETAPAS: { id: string; rotulo: string; inclui: string[] }[] = [
  { id: 'recebimento', rotulo: 'Recebimento', inclui: ['recebimento'] },
  { id: 'leitura', rotulo: 'Leitura', inclui: ['leitura'] },
  { id: 'ocr', rotulo: 'OCR', inclui: ['ocr'] },
  { id: 'extracao', rotulo: 'Extração', inclui: ['extracao'] },
  { id: 'classificacao', rotulo: 'Classificação', inclui: ['classificacao'] },
  { id: 'estimativa', rotulo: 'Estimativa', inclui: ['jurimetria', 'estimativa'] },
  { id: 'grafo', rotulo: 'Gravação', inclui: ['grafo', 'fim'] },
]
const idxEtapa = (e: string) => ETAPAS.findIndex(x => x.inclui.includes(e))
const VERBO: Record<string, string> = {
  recebimento: 'Recebido', leitura: 'Lendo as peças', ocr: 'OCR', extracao: 'Extraindo campos', classificacao: 'Classificando',
  jurimetria: 'Jurimetria', estimativa: 'Estimativa', grafo: 'Gravação', fim: 'Concluído', erro: 'Erro',
}

// As mensagens do pipeline são técnicas (`regras: cnj=0.95`, `departamento=X (0.94)`): o diário mostra a versão legível.
const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`
const minusc = (t: string) => t.charAt(0).toLowerCase() + t.slice(1)
const tesePalavras = (slug: string) => slug.replace(/-/g, ' ').replace(/^\w/, c => c.toUpperCase())
function mensagemLegivel(etapa: string, msg: string): string {
  let m: RegExpExecArray | null
  if (etapa === 'recebimento') {
    if ((m = /^(.*): (\d+) processo\(s\) lido\(s\)$/.exec(msg))) return `${m[1]}: ${plural(+m[2], 'processo encontrado', 'processos encontrados')}`
    if ((m = /^recebido \((.*), (\d+) documento\(s\)\)$/.exec(msg))) return `Recebido (${m[1]}, ${plural(+m[2], 'documento', 'documentos')})`
  }
  if (etapa === 'leitura' && (m = /^(\d+) documento\(s\), (\d+) página\(s\)$/.exec(msg)))
    return `${plural(+m[1], 'documento lido', 'documentos lidos')}, ${plural(+m[2], 'página', 'páginas')}`
  if (etapa === 'ocr' && (m = /^(\d+) página\(s\) sem texto; OCR em (\d+)$/.exec(msg)))
    return `${plural(+m[1], 'página digitalizada', 'páginas digitalizadas')}; texto recuperado em ${m[2]}`
  if (etapa === 'extracao') {
    if (msg.startsWith('regras:')) {
      const pares = msg.slice(7).split(',').map(x => x.trim().split('=')).filter(x => x[0])
      if (!pares.length) return 'Nenhum campo encontrado no texto'
      const baixos = pares.filter(([, c]) => Number(c) < 0.8).length
      return `Encontrado no texto: ${pares.map(([k]) => minusc(rotuloCampo(k))).join(', ')}` + (baixos ? ` (${baixos} a conferir)` : '')
    }
    if ((m = /^IA: ([^·]*)(?: · (.*))?$/.exec(msg))) {
      const campos = m[1].split(',').map(k => minusc(rotuloCampo(k.trim()))).join(', ')
      if (m[2] && /IA indisponível/.test(m[2])) return `IA indisponível; ${campos} ficam para conferência manual`
      return `IA consultada para: ${campos}. Revisar.`
    }
  }
  if (etapa === 'classificacao' && (m = /^departamento=(.*?) \([\d.]+\) · tese=(\S*)( \(nova\))?$/.exec(msg))) {
    const dep = m[1] === 'None' ? 'Departamento não identificado' : m[1]
    const tese = !m[2] || m[2] === 'None' ? 'tese não identificada' : `tese ${tesePalavras(m[2])}${m[3] ? ' (nova)' : ''}`
    return `${dep} · ${tese}`
  }
  if (etapa === 'estimativa' && (m = /^risco (\w+)(.*)$/.exec(msg))) {
    const r = RISCO_ROTULO[m[1] as Risco] ?? m[1]
    const resto = m[2].replace(/ · avisos: (\d+)/, (_, n) => ` · ${plural(+n, 'aviso', 'avisos')}`)
    return (m[1] === 'nao_estimavel' ? r : `${r} para o comprador`) + resto
  }
  if (etapa === 'grafo') {
    if ((m = /^grafo: (\d+) processo\(s\)/.exec(msg))) return `${plural(+m[1], 'processo gravado', 'processos gravados')} na base`
    if (/^grafo indisponível/.test(msg)) return 'Base indisponível; a carteira fica disponível nesta sessão'
  }
  return msg
}

type EstadoPonto = 'recebido' | 'em_analise' | 'estimado' | 'nao_estimavel' | 'fora_do_escopo'
interface Ponto { chave: string; cnj: string; estado: EstadoPonto; risco?: Risco | null }
interface Linha { id: number; etapa: string; texto: string; cnj?: string | null }

const ehTmp = (p?: string | null) => !!p && /^TMP-\d+$/.test(p)
const mmss = (ms: number) => { const s = Math.max(0, Math.floor(ms / 1000)); return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` }

function humanizaErro(msg: string) {
  if (/conector de arquivo|D3/i.test(msg)) return 'A leitura deste formato de planilha ainda não está disponível neste ambiente. Envie os autos em PDF ou tente de novo em instantes.'
  if (/nenhum processo/i.test(msg)) return 'Não encontramos nenhum processo nos arquivos enviados. Confira se há uma coluna com o número CNJ.'
  if (/conex/i.test(msg)) return 'Perdemos a conexão com a leitura antes do fim. A carteira pode ter sido lida mesmo assim; tente de novo para acompanhar.'
  return 'A leitura parou antes do fim. Confira os arquivos e tente de novo.'
}

/** número que conta até o valor */
function Conta({ valor }: { valor: number }) {
  const mv = useMotionValue(0)
  const txt = useTransform(mv, v => Math.round(v).toLocaleString('pt-BR'))
  const reduz = useReducedMotion()
  useEffect(() => { if (reduz) { mv.set(valor); return } const c = animate(mv, valor, { duration: T.lento * 1.6, ease: [0.2, 0.7, 0.2, 1] }); return () => c.stop() }, [valor, reduz, mv])
  return <motion.span>{txt}</motion.span>
}

function PontoVisual({ p }: { p: Ponto }) {
  const cor = p.estado === 'estimado' ? corRisco(p.risco ?? undefined, true) : undefined
  const base = { width: 14, height: 14, borderRadius: '50%', display: 'block' } as const
  const estilo =
    p.estado === 'recebido' ? { ...base, background: 'rgba(216,200,214,.28)' }
      : p.estado === 'em_analise' ? { ...base, background: 'var(--ameixa)', border: '1.5px solid var(--gelo-2)' }
        : p.estado === 'estimado' ? { ...base, background: cor }
          : p.estado === 'nao_estimavel' ? { ...base, background: 'transparent', border: '1.5px solid var(--gelo-2)' }
            : { ...base, background: 'transparent', border: '1.5px dashed var(--gelo-3)' }
  const rotulo = p.estado === 'estimado' ? RISCO_ROTULO[(p.risco ?? 'nao_estimavel') as Risco]
    : { recebido: 'Recebido', em_analise: 'Em análise', nao_estimavel: 'Não estimável', fora_do_escopo: 'Fora do escopo' }[p.estado]
  return (
    <motion.li layout initial={{ opacity: 0, scale: 0.4 }} animate={{ opacity: 1, scale: 1 }} transition={mola} title={`${p.cnj} · ${rotulo}`}
      style={{ listStyle: 'none', padding: 4 }}>
      <motion.span className={p.estado === 'em_analise' ? 'nv-pulsa' : undefined} animate={estilo} transition={suave('base')} style={base} />
    </motion.li>
  )
}

const LEGENDA: { rotulo: string; estilo: CSSProperties }[] = [
  { rotulo: 'Recebido', estilo: { background: 'rgba(216,200,214,.28)' } },
  { rotulo: 'Em análise', estilo: { background: 'var(--ameixa)', border: '1.5px solid var(--gelo-2)' } },
  { rotulo: 'Risco baixo', estilo: { background: 'var(--rbE)' } },
  { rotulo: 'Risco médio', estilo: { background: 'var(--rmE)' } },
  { rotulo: 'Risco alto', estilo: { background: 'var(--raE)' } },
  { rotulo: 'Não estimável', estilo: { border: '1.5px solid var(--gelo-2)' } },
]

export default function Leitura({ jobId, carteira, inicio, nome, perfil, exemplo, onFim, onTentarDeNovo, onTrocarArquivos }: {
  jobId: string; carteira: string; inicio: number; nome: string; perfil: Perfil; exemplo: boolean
  onFim: () => void; onTentarDeNovo: () => void; onTrocarArquivos: () => void
}) {
  const { setCarteira } = useApp()
  const nav = useNavigate()
  const reduz = useReducedMotion()
  const [pontos, setPontos] = useState<Ponto[]>([])
  const [diario, setDiario] = useState<Linha[]>([])
  const [etapaMax, setEtapaMax] = useState(-1)
  const [etapaAtual, setEtapaAtual] = useState<string | null>(null)
  const [progresso, setProgresso] = useState(0)
  const [lidos, setLidos] = useState(0)
  const [estado, setEstado] = useState<'lendo' | 'fim' | 'erro'>('lendo')
  const [erro, setErro] = useState<string>('')
  const [agora, setAgora] = useState(Date.now())
  const [duracao, setDuracao] = useState<number | null>(null)
  const fila = useRef<EventoJob[]>([])
  const seq = useRef(0)

  // relógio
  useEffect(() => { if (estado !== 'lendo') return; const t = setInterval(() => setAgora(Date.now()), 250); return () => clearInterval(t) }, [estado])

  // um evento por vez, num ritmo legível (a leitura real pode ser mais rápida que o olho)
  const aplicar = (ev: EventoJob) => {
    const i = idxEtapa(ev.etapa)
    if (i >= 0) { setEtapaMax(m => Math.max(m, i)); setEtapaAtual(ETAPAS[i].id) }
    if (typeof ev.progresso === 'number') setProgresso(p => (ev.etapa === 'recebimento' && !ev.processo ? p : Math.max(p, ev.progresso!)))
    const m = /(\d+) processo\(s\) lido\(s\)/.exec(ev.mensagem)
    if (ev.etapa === 'recebimento' && !ev.processo && m) setLidos(n => n + Number(m[1]))

    if (ev.processo) {
      setPontos(ps => {
        const proc = ev.processo!
        const novoEstado = (ev.estado_ponto as EstadoPonto | null) ?? null
        let k = ps.findIndex(p => p.chave === proc || p.cnj === proc)
        const out = [...ps]
        if (k < 0 && novoEstado !== 'recebido') {
          // o pipeline troca o TMP-n pelo CNJ extraído: renomeia o ponto em análise mais recente
          for (let j = out.length - 1; j >= 0; j--) if (out[j].estado === 'em_analise' || out[j].estado === 'recebido') { k = j; break }
          if (k >= 0) out[k] = { ...out[k], cnj: proc }
        }
        if (k < 0) { out.push({ chave: `${proc}#${out.length}`, cnj: proc, estado: novoEstado ?? 'recebido' }); return out }
        const atual = out[k]
        const est: EstadoPonto = novoEstado ?? (atual.estado === 'recebido' && ['leitura', 'ocr', 'extracao', 'classificacao', 'jurimetria'].includes(ev.etapa) ? 'em_analise' : atual.estado)
        out[k] = { ...atual, cnj: ehTmp(atual.cnj) && !ehTmp(proc) ? proc : atual.cnj, estado: est, risco: ev.risco ?? atual.risco }
        return out
      })
    }

    // planilha sem autos: "0 documentos lidos, 0 páginas" é ruído no diário
    const semDocumentos = ev.etapa === 'leitura' && /^0 documento\(s\)/.test(ev.mensagem)
    if (ev.etapa !== 'fim' && !semDocumentos) {
      seq.current += 1
      const linha: Linha = { id: seq.current, etapa: ev.etapa, texto: mensagemLegivel(ev.etapa, ev.mensagem), cnj: ehTmp(ev.processo) ? null : ev.processo }
      setDiario(d => [linha, ...d].slice(0, 14))
    }
    if (ev.etapa === 'fim') { setProgresso(1); setDuracao(Date.now() - inicio); setEstado('fim'); onFim() }
    if (ev.etapa === 'erro') { setErro(ev.mensagem); setDuracao(Date.now() - inicio); setEstado('erro') }
  }
  const aplicarRef = useRef(aplicar); aplicarRef.current = aplicar

  useEffect(() => {
    const parar = seguirJob(jobId, ev => fila.current.push(ev), msg => fila.current.push({ job_id: jobId, etapa: 'erro', mensagem: msg }))
    const passo = reduz ? 0 : 110
    const t = setInterval(() => {
      // fila longa: drena em lotes para não atrasar demais
      const n = fila.current.length > 30 ? 4 : 1
      for (let i = 0; i < n && fila.current.length; i++) aplicarRef.current(fila.current.shift()!)
    }, passo || 16)
    return () => { parar(); clearInterval(t) }
  }, [jobId, reduz])

  const contagem = useMemo(() => {
    const c = { alto: 0, medio: 0, baixo: 0, nao_estimavel: 0 }
    pontos.forEach(p => {
      if (p.estado === 'estimado' && p.risco && p.risco in c) c[p.risco as keyof typeof c] += 1
      else if (p.estado === 'nao_estimavel' || (p.estado === 'estimado' && (!p.risco || p.risco === 'nao_estimavel'))) c.nao_estimavel += 1
    })
    return c
  }, [pontos])
  const concluidos = pontos.filter(p => ['estimado', 'nao_estimavel', 'fora_do_escopo'].includes(p.estado)).length
  const total = Math.max(lidos, pontos.length)
  const tempo = mmss((duracao ?? agora - inicio))
  const iAtual = etapaAtual ? ETAPAS.findIndex(e => e.id === etapaAtual) : -1

  const irPara = (rota: string) => { setCarteira(carteira); nav(rota) }

  return (
    <div className="nv-leitura" style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 380px', gap: 0, border: '1px solid var(--linhaE)', background: 'rgba(28,14,27,.28)', minHeight: 'calc(100vh - 220px)' }}>
      {/* coluna principal */}
      <div style={{ padding: 'clamp(28px, 3.4vw, 48px)', display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 16, alignItems: 'baseline', flexWrap: 'wrap' }}>
          <p className="eyebrow" style={{ margin: 0, color: 'var(--champ)' }}>{estado === 'fim' ? '04 · Resultado' : '03 · Leitura ao vivo'}</p>
          <span style={{ fontSize: 12.5, color: 'var(--gelo-2)', display: 'inline-flex', gap: 10, alignItems: 'center' }}>
            {PERFIL_ROTULO[perfil]}
            {exemplo && <span className="eyebrow" style={{ fontSize: 10, color: 'var(--champ)', border: '1px solid rgba(210,190,140,.4)', padding: '3px 7px' }}>Dados fictícios</span>}
          </span>
        </div>
        <h1 className="serif" style={{ fontSize: 'clamp(36px, 4.2vw, 54px)', lineHeight: 1.04, margin: '16px 0 30px', color: 'var(--porc)', letterSpacing: '-.01em' }}>
          {estado === 'fim' ? <>Leitura <em style={{ color: 'var(--champ)' }}>concluída.</em></> : estado === 'erro' ? <>A leitura <em style={{ color: 'var(--champ)' }}>parou.</em></> : <>Lendo <em style={{ color: 'var(--champ)' }}>{nome}</em></>}
        </h1>

        {/* trilho das etapas */}
        <LayoutGroup id="etapas-leitura">
          <ol style={{ display: 'grid', gridTemplateColumns: `repeat(${ETAPAS.length}, 1fr)`, listStyle: 'none', margin: '0 0 36px', padding: 0, borderTop: '1px solid var(--linhaE)' }}>
            {ETAPAS.map((e, i) => {
              const aceso = i <= etapaMax, atual = i === iAtual && estado === 'lendo'
              return (
                <li key={e.id} style={{ position: 'relative', padding: '14px 8px 0 0' }}>
                  {atual && <motion.span layoutId="nv-etapa" transition={mola} style={{ position: 'absolute', left: 0, right: 8, top: -1, height: 2, background: 'var(--champ)', zIndex: 1 }} />}
                  <motion.span initial={false} animate={{ scaleX: aceso ? 1 : 0 }} transition={suave('lento')} style={{ position: 'absolute', left: 0, right: 8, top: -1, height: 1, background: 'var(--gelo-2)', transformOrigin: 'left' }} />
                  <span className="mono" style={{ display: 'block', fontSize: 10.5, color: aceso ? 'var(--champ)' : 'var(--gelo-3)', transition: 'color var(--t-base) var(--ease)' }}>{String(i + 1).padStart(2, '0')}</span>
                  <span style={{ display: 'block', marginTop: 4, fontSize: 13, color: atual ? 'var(--porc)' : aceso ? 'var(--gelo)' : 'var(--gelo-3)', transition: 'color var(--t-base) var(--ease)' }}>{e.rotulo}</span>
                </li>
              )
            })}
          </ol>
        </LayoutGroup>

        <AnimatePresence mode="wait">
          {estado === 'erro' ? (
            <motion.div key="erro" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={suave('marco')}
              style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', maxWidth: 620 }}>
              <span style={{ width: 28, height: 28, borderRadius: '50%', border: '1.5px solid var(--raE)', display: 'grid', placeItems: 'center', color: 'var(--raE)', fontSize: 15, marginBottom: 20 }}>!</span>
              <p className="serif" style={{ fontSize: 30, lineHeight: 1.2, margin: '0 0 12px', color: 'var(--porc)' }}>Não conseguimos <em>terminar esta leitura.</em></p>
              <p style={{ fontSize: 15, lineHeight: 1.6, color: 'var(--gelo)', margin: '0 0 14px' }}>{humanizaErro(erro)}</p>
              <p className="mono" style={{ fontSize: 11.5, lineHeight: 1.5, color: 'var(--gelo-3)', margin: '0 0 30px', wordBreak: 'break-word' }}>Detalhe técnico: {erro}</p>
              <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
                <button className="nv-btn nv-claro" onClick={onTentarDeNovo}>Tentar de novo <Seta /></button>
                <button className="nv-btn nv-contorno" onClick={onTrocarArquivos}>Trocar arquivos</button>
              </div>
            </motion.div>
          ) : estado === 'fim' ? (
            <motion.div key="fim" variants={{ visivel: { transition: { staggerChildren: 0.06 } } }} initial="oculto" animate="visivel" exit={{ opacity: 0 }}
              style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
              <motion.div variants={surgir} className="nv-cartao" style={{ padding: 'clamp(26px, 3vw, 40px)' }}>
                <p className="eyebrow" style={{ margin: 0, color: 'var(--ameixa)' }}>Carteira pronta · {tempo}</p>
                <p className="serif" style={{ fontSize: 'clamp(44px, 5vw, 68px)', lineHeight: 1, margin: '14px 0 6px', color: 'var(--tinta)' }}>
                  <Conta valor={pontos.length} /> <em style={{ fontSize: '.5em', color: 'var(--vinho)' }}>{pontos.length === 1 ? 'processo lido' : 'processos lidos'}</em>
                </p>
                <div style={{ height: 22 }} />
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0,1fr))', borderTop: '1px solid var(--linha)' }}>
                  {(['alto', 'medio', 'baixo', 'nao_estimavel'] as const).map((r, i) => (
                    <motion.div key={r} variants={surgir} custom={i} style={{ padding: '18px 16px 4px 0', borderRight: i < 3 ? '1px solid var(--linha)' : 0, paddingLeft: i ? 16 : 0 }}>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: 12.5, color: 'var(--tinta-2)' }}>
                        <span style={{ width: 8, height: 8, borderRadius: '50%', background: r === 'nao_estimavel' ? 'transparent' : corRisco(r), border: `1.5px solid ${corRisco(r)}` }} />
                        {RISCO_ROTULO[r]}
                      </span>
                      <span className="serif" style={{ display: 'block', fontSize: 38, lineHeight: 1.1, marginTop: 6, color: 'var(--tinta)' }}><Conta valor={contagem[r]} /></span>
                    </motion.div>
                  ))}
                </div>
              </motion.div>
              <motion.div variants={surgir} style={{ display: 'flex', gap: 12, marginTop: 24, flexWrap: 'wrap' }}>
                <button className="nv-btn nv-claro" onClick={() => irPara('/app/mapa')}>Ver no mapa <Seta /></button>
                <button className="nv-btn nv-contorno" onClick={() => irPara('/app/carteira')}>Ver carteira</button>
              </motion.div>
              <motion.ul variants={surgir} style={{ display: 'flex', flexWrap: 'wrap', gap: 2, margin: '32px 0 0', padding: 0 }} aria-label="Processos lidos">
                {pontos.map(p => <PontoVisual key={p.chave} p={p} />)}
              </motion.ul>
            </motion.div>
          ) : (
            <motion.div key="lendo" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, y: -8 }} transition={suave('base')}
              style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
              <motion.ul layout style={{ display: 'flex', flexWrap: 'wrap', gap: 2, alignContent: 'flex-start', margin: 0, padding: 0, flex: 1, minHeight: 140 }} aria-label="Processos em leitura">
                {pontos.map(p => <PontoVisual key={p.chave} p={p} />)}
                {!pontos.length && <li style={{ listStyle: 'none', fontSize: 13.5, color: 'var(--gelo-3)' }}>Abrindo os arquivos…</li>}
              </motion.ul>
              <ul style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 20px', listStyle: 'none', margin: '24px 0 0', padding: 0 }}>
                {LEGENDA.map(l => (
                  <li key={l.rotulo} style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: 12, color: 'var(--gelo-2)' }}>
                    <span style={{ width: 9, height: 9, borderRadius: '50%', ...l.estilo }} />{l.rotulo}
                  </li>
                ))}
              </ul>
            </motion.div>
          )}
        </AnimatePresence>

        {/* rodapé: contador e progresso */}
        <div style={{ marginTop: 32 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 10 }}>
            <span style={{ fontSize: 14, color: 'var(--gelo)' }}>
              <span className="mono" style={{ color: 'var(--porc)' }}>{concluidos}</span> de <span className="mono" style={{ color: 'var(--porc)' }}>{total || '—'}</span> processos
              <span style={{ color: 'var(--gelo-3)' }}> · </span><span className="mono" style={{ color: 'var(--gelo-2)' }}>{tempo}</span>
            </span>
            <span className="mono" style={{ fontSize: 12, color: 'var(--gelo-2)' }}>{Math.round(progresso * 100)}%</span>
          </div>
          <div style={{ height: 2, background: 'var(--linhaE)', position: 'relative', overflow: 'hidden' }}>
            <motion.div initial={false} animate={{ scaleX: progresso }} transition={suave('lento')}
              style={{ position: 'absolute', inset: 0, transformOrigin: 'left', background: estado === 'erro' ? 'var(--raE)' : 'var(--champ)' }} />
          </div>
        </div>
      </div>

      {/* diário ao vivo */}
      <aside style={{ borderLeft: '1px solid var(--linhaE)', background: 'rgba(28,14,27,.4)', padding: '28px 26px', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
          <span className="eyebrow" style={{ color: 'var(--gelo-2)' }}>Registro da leitura</span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: 11.5, color: estado === 'lendo' ? 'var(--champ)' : 'var(--gelo-3)' }}>
            <span className={estado === 'lendo' ? 'nv-pulsa' : undefined} style={{ width: 6, height: 6, borderRadius: '50%', background: 'currentColor' }} />
            {estado === 'lendo' ? 'ao vivo' : estado === 'fim' ? 'encerrado' : 'interrompido'}
          </span>
        </div>
        <div style={{ position: 'relative', flex: 1, minHeight: 360 }}>
        <ol style={{ listStyle: 'none', margin: 0, padding: 0, overflow: 'hidden', position: 'absolute', inset: 0, WebkitMaskImage: 'linear-gradient(to bottom, #000 80%, transparent)', maskImage: 'linear-gradient(to bottom, #000 80%, transparent)' }}>
          {diario.map((l, i) => (
              <motion.li key={l.id} initial={reduz ? false : { opacity: 0 }} animate={{ opacity: i === 0 ? 1 : Math.max(0.35, 1 - i * 0.06) }} transition={suave('marco')}
                style={{ position: 'relative', display: 'block', padding: '11px 0', borderBottom: '1px solid var(--linhaE)' }}>
                <span className="eyebrow" style={{ display: 'block', fontSize: 9.5, color: i === 0 ? 'var(--champ)' : 'var(--gelo-3)', marginBottom: 4 }}>{VERBO[l.etapa] ?? l.etapa}</span>
                <span style={{ fontSize: 13, lineHeight: 1.45, color: i === 0 ? 'var(--porc)' : 'var(--gelo)', wordBreak: 'break-word' }}>{l.texto}</span>
                {l.cnj && <span className="mono" style={{ display: 'block', marginTop: 3, fontSize: 11.5, color: 'var(--champ)' }}>{l.cnj}</span>}
              </motion.li>
            ))}
          {!diario.length && estado === 'lendo' && <li style={{ fontSize: 13, color: 'var(--gelo-3)' }}>Aguardando o servidor…</li>}
        </ol>
        </div>
      </aside>
    </div>
  )
}

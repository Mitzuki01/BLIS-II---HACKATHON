import { useState, type ReactNode } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { api, type Campo, type Julgado, type Jurimetria, type Processo, type Tese } from '../../lib/api'
import { fmtInt, ORIGEM_ROTULO } from '../../lib/format'
import { EASE, mola, suave } from '../../lib/motion'
import { BarraFina, Contador, Rotulo, Secao, SeloFicticio, Vazio } from './ui'

// ---------- formatos locais da API (explicar_risco / sugestões) ----------
export interface JurimetriaReal {
  casos: number; procedente: number; parcial: number; improcedente: number; meses?: number | null
  ic95?: Record<'procedente' | 'parcial' | 'improcedente', [number, number]> | null
  sentencas_total?: number; acordos?: number; sem_merito?: number
  assunto_tpu?: { codigo?: number; nome?: string; caminho?: string } | null
  periodo?: { from?: string; to?: string } | null
  avisos?: string[]; fonte?: string; consultado_em?: string
}
export interface Precedente { id?: string; titulo?: string; tribunal?: string; tipo?: string; numero?: string; trecho?: string; link?: string; situacao?: string; data?: string; nome?: string; url?: string }
export interface RiscoDados {
  exito_baliza: number | null; risco_comprador: string; avaliacao_recebida?: string | null; diverge: boolean
  sentido_divergencia?: string | null; nao_estimavel_motivo?: string | null; justificativa?: string | null
  a_favor: string[]; contra: string[]; o_que_falta: string[]; jurimetria?: Jurimetria | null; julgados: Julgado[]
  jurimetria_real?: JurimetriaReal | null; precedentes?: Precedente[]; normas?: Precedente[]
}
export interface Sugestao { cnj: string; oab: string; score: number; motivo: string; status?: string; nome?: string }

const AVISO_BASALTU: Record<string, string> = {
  annual_granularity: 'Granularidade anual',
  counted_per_subject: 'Contado por assunto',
  historical_rate_not_prediction: 'Frequência histórica, não previsão',
  stale_copy: 'Cópia local, pode estar defasada',
}
const mesAno = (s?: string) => (s ? s.split('-').reverse().join('/') : '')

// ---------- Jurimetria ----------
const DIST = [
  { k: 'procedente', rot: 'Procedente', cor: 'var(--vinho)' },
  { k: 'parcial', rot: 'Parcial', cor: 'var(--ameixa)' },
  { k: 'improcedente', rot: 'Improcedente', cor: 'var(--gelo)' },
] as const

function Distribuicao({ j, escuro = false }: { j: { procedente: number; parcial: number; improcedente: number }; escuro?: boolean }) {
  const total = j.procedente + j.parcial + j.improcedente || 1
  return (
    <div>
      <div style={{ display: 'flex', height: 14, gap: 2, overflow: 'hidden' }}>
        {DIST.map((d, i) => (
          <motion.div key={d.k} initial={{ flexGrow: 0.0001 }} animate={{ flexGrow: j[d.k] / total }} transition={{ duration: 0.9, ease: EASE, delay: 0.1 + i * 0.06 }}
            style={{ flexBasis: 0, background: escuro && d.k === 'improcedente' ? 'var(--gelo-3)' : d.cor, minWidth: 2 }} />
        ))}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', marginTop: 14 }}>
        {DIST.map(d => (
          <div key={d.k} style={{ display: 'grid', gap: 4 }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ width: 8, height: 8, background: escuro && d.k === 'improcedente' ? 'var(--gelo-3)' : d.cor, border: d.k === 'improcedente' && !escuro ? '1px solid rgba(59,31,61,.25)' : 0 }} />
              <Rotulo cor={escuro ? 'var(--gelo-2)' : undefined}>{d.rot}</Rotulo>
            </span>
            <span className="serif" style={{ fontSize: 34, lineHeight: 1, color: escuro ? 'var(--porc)' : 'var(--tinta)' }}><Contador valor={j[d.k]} sufixo="%" /></span>
          </div>
        ))}
      </div>
    </div>
  )
}

function Numero({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div style={{ display: 'grid', gap: 6, padding: '16px 0', borderTop: '1px solid var(--linha)' }}>
      <Rotulo>{rotulo}</Rotulo>
      <div className="serif" style={{ fontSize: 26, lineHeight: 1.1, color: 'var(--tinta)' }}>{children}</div>
    </div>
  )
}

function BlocoBasaltu({ r }: { r: JurimetriaReal }) {
  return (
    <motion.div className="moldura" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.12)}
      style={{ padding: '26px 28px 24px', borderLeft: '2px solid var(--champ)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 16, flexWrap: 'wrap' }}>
        <Rotulo cor="var(--champ)">Jurimetria real TJSP · Basaltu</Rotulo>
        <span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)' }}>
          {r.periodo?.from && `${mesAno(r.periodo.from)} – ${mesAno(r.periodo.to)}`}
        </span>
      </div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 14, margin: '14px 0 4px' }}>
        <span className="serif" style={{ fontSize: 56, lineHeight: 1, color: 'var(--porc)' }}><Contador valor={r.casos} formatar={fmtInt} /></span>
        <span style={{ fontSize: 13, color: 'var(--gelo-2)' }}>sentenças de mérito{r.assunto_tpu?.nome && <> · assunto <em className="serif" style={{ fontSize: 16 }}>{r.assunto_tpu.nome}</em></>}</span>
      </div>
      {r.sentencas_total != null && (
        <div className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)', marginBottom: 22 }}>
          {fmtInt(r.sentencas_total)} sentenças no total · {fmtInt(r.sem_merito)} sem mérito · {fmtInt(r.acordos)} acordo(s)
        </div>
      )}
      <div style={{ display: 'grid', gap: 18 }}>
        {DIST.map((d, i) => {
          const ic = r.ic95?.[d.k]
          const v = r[d.k]
          return (
            <div key={d.k} style={{ display: 'grid', gridTemplateColumns: '120px 70px 1fr', alignItems: 'center', gap: 16 }}>
              <Rotulo cor="var(--gelo-2)">{d.rot}</Rotulo>
              <span className="serif" style={{ fontSize: 30, lineHeight: 1, color: 'var(--porc)' }}><Contador valor={v} sufixo="%" /></span>
              <div>
                <div style={{ position: 'relative', height: 18 }}>
                  <div style={{ position: 'absolute', left: 0, right: 0, top: 8.5, height: 1, background: 'var(--linhaE)' }} />
                  {ic && (
                    <motion.div initial={{ opacity: 0, scaleX: 0 }} animate={{ opacity: 1, scaleX: 1 }} transition={{ duration: 0.7, ease: EASE, delay: 0.25 + i * 0.08 }}
                      style={{ position: 'absolute', top: 5, height: 8, left: `${ic[0]}%`, width: `${ic[1] - ic[0]}%`, background: 'rgba(210,190,140,.28)', borderLeft: '1px solid var(--champ)', borderRight: '1px solid var(--champ)' }} />
                  )}
                  <motion.div initial={{ left: '0%' }} animate={{ left: `${v}%` }} transition={{ duration: 0.9, ease: EASE, delay: 0.2 + i * 0.08 }}
                    style={{ position: 'absolute', top: 2, width: 2, height: 14, marginLeft: -1, background: 'var(--champ)' }} />
                </div>
                {ic && <div className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-3)', marginTop: 2 }}>IC 95% · {ic[0]}–{ic[1]}%</div>}
              </div>
            </div>
          )
        })}
      </div>
      <div style={{ marginTop: 22, paddingTop: 14, borderTop: '1px solid var(--linhaE)', display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        {(r.avisos ?? []).map(a => (
          <span key={a} className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-2)', border: '1px solid var(--linhaE)', padding: '3px 7px' }}>{AVISO_BASALTU[a] ?? a}</span>
        ))}
        <span className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-3)', marginLeft: 'auto' }}>
          {r.fonte}{r.consultado_em && ` · ${new Date(r.consultado_em).toLocaleDateString('pt-BR')}`}
        </span>
      </div>
    </motion.div>
  )
}

export function AbaJurimetria({ risco, tese }: { risco: RiscoDados | null; tese: Tese | null }) {
  const j = risco?.jurimetria ?? tese?.jurimetria
  const real = risco?.jurimetria_real
  if (!j && !real) return <Vazio titulo={<>Sem jurimetria <em>para esta tese.</em></>} texto="A tese ainda não tem casos comparáveis na base. A estimativa, se houver, vem das regras e dos pontos do processo." />
  return (
    <div>
      {real && <div style={{ marginBottom: 36 }}><BlocoBasaltu r={real} /></div>}
      {j && (
        <Secao titulo={`Jurimetria da tese${tese ? ` · ${tese.nome}` : ''}`} extra={<SeloFicticio />} i={1}>
          <Distribuicao j={j} />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', columnGap: 32, marginTop: 26 }}>
            <Numero rotulo="Casos comparáveis"><Contador valor={j.casos} formatar={fmtInt} /></Numero>
            <Numero rotulo="Duração média">{typeof j.meses === 'number' ? <><Contador valor={j.meses} /> <span style={{ fontSize: 16, color: 'var(--tinta-2)' }}>meses</span></> : j.meses}</Numero>
            <Numero rotulo="Condenação típica">{j.condenacao}</Numero>
            <Numero rotulo="Órgãos julgadores"><span style={{ fontSize: 18 }}>{j.camaras}</span></Numero>
          </div>
        </Secao>
      )}
      <div style={{ display: 'flex', gap: 10, alignItems: 'baseline', fontSize: 13, color: 'var(--tinta-2)' }}>
        <span style={{ color: 'var(--champ)' }}>◆</span>
        <span><em className="serif" style={{ fontSize: 16 }}>Frequência histórica orienta, não é a estimativa.</em> O êxito da Baliza pondera também os julgados e os pontos deste processo.</span>
      </div>
    </div>
  )
}

// ---------- Jurisprudência ----------
const SENTIDO = {
  favor: { rot: 'A favor da empresa', cor: 'var(--rb)' },
  contra: { rot: 'Contra a empresa', cor: 'var(--ra)' },
}
const trechoLimpo = (t?: string) => (!t || t.includes('```') || t.trim().startsWith('#') ? null : t)

function CartaoPrecedente({ p, i }: { p: Precedente; i: number }) {
  const link = p.link || p.url
  const trecho = trechoLimpo(p.trecho)
  return (
    <motion.div className="pp-cartao" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.1 + i * 0.05)}
      style={{ background: 'var(--branco)', border: '1px solid var(--linha)', padding: '16px 20px', display: 'grid', gap: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'baseline' }}>
        <Rotulo>{[p.tribunal, p.tipo, p.numero && `nº ${p.numero}`].filter(Boolean).join(' · ') || 'Norma'}</Rotulo>
        {link && <a className="pp-link mono" href={link} target="_blank" rel="noreferrer" style={{ fontSize: 11.5, whiteSpace: 'nowrap' }}>Abrir fonte ↗</a>}
      </div>
      <div className="serif" style={{ fontSize: 19, lineHeight: 1.25 }}>{p.titulo || p.nome}</div>
      {trecho && <div style={{ fontSize: 13.5, lineHeight: 1.55, color: 'var(--tinta-2)' }}>{trecho}</div>}
      {p.situacao && <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)' }}>{p.situacao}</div>}
    </motion.div>
  )
}

export function AbaJurisprudencia({ risco, tese }: { risco: RiscoDados | null; tese: Tese | null }) {
  const julgados = risco?.julgados ?? tese?.julgados ?? []
  const precedentes = risco?.precedentes ?? []
  const normas = risco?.normas ?? []
  if (!julgados.length && !precedentes.length && !normas.length)
    return <Vazio titulo={<>Sem julgados <em>vinculados.</em></>} texto="Nenhum julgado ou precedente foi associado a esta tese até agora." />
  return (
    <div>
      {julgados.length > 0 && (
        <Secao titulo="Julgados que pesam na tese" extra={<SeloFicticio />}>
          <div style={{ display: 'grid', gap: 12 }}>
            {julgados.map((j, i) => {
              const s = SENTIDO[j.sentido] ?? SENTIDO.contra
              return (
                <motion.div key={i} className="pp-cartao" initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} transition={suave('marco', i * 0.05)}
                  style={{ background: 'var(--branco)', border: '1px solid var(--linha)', borderLeft: `3px solid ${s.cor}`, padding: '18px 22px', display: 'grid', gap: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Rotulo>{j.orgao}</Rotulo>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5 }}>
                      <span style={{ width: 8, height: 8, borderRadius: '50%', background: s.cor }} />{s.rot}
                    </span>
                  </div>
                  <div className="serif" style={{ fontSize: 21, lineHeight: 1.3 }}>{j.texto}</div>
                  <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-2)' }}>Peso · {j.peso}</div>
                </motion.div>
              )
            })}
          </div>
        </Secao>
      )}
      {precedentes.length > 0 && (
        <Secao titulo="Precedentes reais · Basaltu" i={1}>
          <div style={{ display: 'grid', gap: 10 }}>{precedentes.map((p, i) => <CartaoPrecedente key={p.id ?? i} p={p} i={i} />)}</div>
        </Secao>
      )}
      {normas.length > 0 && (
        <Secao titulo="Normas · Basaltu" i={2}>
          <div style={{ display: 'grid', gap: 10 }}>{normas.map((p, i) => <CartaoPrecedente key={p.id ?? i} p={p} i={i} />)}</div>
        </Secao>
      )}
    </div>
  )
}

// ---------- Pontos ----------
function Lista({ itens, cor, vazado = false }: { itens: string[]; cor: string; vazado?: boolean }) {
  if (!itens.length) return <div style={{ fontSize: 13, color: 'var(--tinta-3)' }}>Nada registrado.</div>
  return (
    <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gap: 10 }}>
      {itens.map((t, i) => (
        <motion.li key={i} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={suave('base', 0.08 + i * 0.05)}
          style={{ display: 'grid', gridTemplateColumns: '14px 1fr', gap: 10, fontSize: 14.5, lineHeight: 1.5 }}>
          <span style={{ width: 8, height: 8, marginTop: 7, borderRadius: '50%', background: vazado ? 'transparent' : cor, border: `1.5px solid ${cor}` }} />
          {t}
        </motion.li>
      ))}
    </ul>
  )
}

export function AbaPontos({ risco, processo }: { risco: RiscoDados | null; processo: Processo }) {
  const favor = risco?.a_favor ?? [], contra = risco?.contra ?? [], falta = risco?.o_que_falta ?? []
  const just = risco?.justificativa ?? processo.justificativa
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 28 }}>
        <Secao titulo={`A favor · ${favor.length}`}><Lista itens={favor} cor="var(--rb)" /></Secao>
        <Secao titulo={`Contra · ${contra.length}`} i={1}><Lista itens={contra} cor="var(--ra)" /></Secao>
      </div>
      <Secao titulo={`O que falta · ${falta.length}`} i={2}>
        <div style={{ background: 'rgba(210,190,140,.14)', borderLeft: '2px solid var(--champ)', padding: '16px 20px' }}>
          <Lista itens={falta} cor="var(--rm)" vazado />
        </div>
      </Secao>
      {just && (
        <Secao titulo="Por que o percentual" i={3}>
          <blockquote className="serif" style={{ margin: 0, fontSize: 21, lineHeight: 1.4, color: 'var(--tinta)', paddingLeft: 18, borderLeft: '1px solid var(--linha)' }}>{just}</blockquote>
        </Secao>
      )}
      <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 28 }}>
        <Secao titulo="Andamento" i={4}>
          {processo.andamento.length ? (
            <div style={{ position: 'relative', paddingLeft: 22 }}>
              <motion.div initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ duration: 0.9, ease: EASE, delay: 0.2 }}
                style={{ position: 'absolute', left: 3.5, top: 6, bottom: 6, width: 1, background: 'var(--ameixa)', transformOrigin: 'top' }} />
              {processo.andamento.map((a, i) => {
                const ultimo = i === processo.andamento.length - 1
                return (
                  <motion.div key={i} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={suave('base', 0.3 + i * 0.12)}
                    style={{ position: 'relative', paddingBottom: ultimo ? 0 : 18 }}>
                    <span style={{ position: 'absolute', left: -22, top: 5, width: 8, height: 8, borderRadius: '50%', background: ultimo ? 'var(--vinho)' : 'var(--porc)', border: '1.5px solid var(--vinho)' }} />
                    <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)' }}>{a.data}</div>
                    <div style={{ fontSize: 14.5, marginTop: 2, fontWeight: ultimo ? 500 : 400 }}>{a.evento}</div>
                  </motion.div>
                )
              })}
            </div>
          ) : <div style={{ fontSize: 13, color: 'var(--tinta-3)' }}>Sem andamentos registrados.</div>}
        </Secao>
        <Secao titulo={`Documentos · ${processo.documentos.length}`} i={5}>
          <div style={{ display: 'grid', gap: 8 }}>
            {processo.documentos.length ? processo.documentos.map((d, i) => (
              <motion.div key={i} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('base', 0.3 + i * 0.05)}
                style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13.5, padding: '9px 12px', background: 'var(--branco)', border: '1px solid var(--linha)' }}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--ameixa)" strokeWidth="1.5" aria-hidden><path d="M6 3h8l4 4v14H6z M14 3v4h4" /></svg>
                {d}
              </motion.div>
            )) : <div style={{ fontSize: 13, color: 'var(--tinta-3)' }}>Nenhum documento recebido.</div>}
          </div>
        </Secao>
      </div>
    </div>
  )
}

// ---------- Proveniência ----------
const ROTULO_CAMPO = (k: string) => k.replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase())
const valorTexto = (v: unknown): string => {
  if (v == null || v === '') return '—'
  if (typeof v === 'number') return new Intl.NumberFormat('pt-BR').format(v)
  if (typeof v === 'object') return (v as any).nome ?? JSON.stringify(v)
  return String(v)
}

// `doc-ab12cd34#p3` → PDF de origem aberto na página citada; planilha/datajud/basalto seguem como texto.
const FONTE_DOC = /^(doc-[\w.-]+)#p(\d+)$/
export function FonteChip({ fonte }: { fonte?: string | null }) {
  const m = fonte ? FONTE_DOC.exec(fonte) : null
  if (!m) return <span className="mono" style={{ fontSize: 11, color: 'var(--vinho)' }}>{fonte ?? 'sem fonte registrada'}</span>
  const [, doc, pag] = m
  return (
    <span style={{ display: 'inline-flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }}>
      <a className="pp-link mono" href={`/api/documentos/${encodeURIComponent(doc)}#page=${pag}`} target="_blank" rel="noreferrer"
        onClick={e => e.stopPropagation()} title={`Abrir ${doc}.pdf na página ${pag}`}
        style={{ fontSize: 11, alignSelf: 'flex-start' }}>
        {fonte}
      </a>
      <a className="pp-fonte-abrir mono" href={`/api/documentos/${encodeURIComponent(doc)}#page=${pag}`} target="_blank" rel="noreferrer"
        onClick={e => e.stopPropagation()}>
        abrir página {pag} ↗
      </a>
    </span>
  )
}

export function AbaProveniencia({ campos }: { campos: Record<string, Campo> }) {
  const [aberto, setAberto] = useState<string | null>(null)
  const linhas = Object.entries(campos ?? {})
  if (!linhas.length)
    return (
      <Vazio titulo={<>Este processo veio <em>da base.</em></>}
        texto="Não houve extração campo a campo: os dados chegaram estruturados (carteira de demonstração). Quando a carteira vem em PDF ou planilha, aqui aparece cada campo com a confiança da leitura, a origem (texto, OCR, regra, IA, planilha) e o trecho exato de onde saiu." />
    )
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: '1.1fr 1.4fr 1fr .8fr', gap: 14, padding: '0 14px 10px', borderBottom: '1px solid var(--linha)' }}>
        {['Campo', 'Valor', 'Confiança', 'Origem'].map(h => <Rotulo key={h}>{h}</Rotulo>)}
      </div>
      {linhas.map(([k, c], i) => {
        const pct = Math.round((c.confianca <= 1 ? c.confianca * 100 : c.confianca))
        const revisar = pct < 80 && c.origem === 'llm'
        const cor = `color-mix(in srgb, var(--champ) ${pct}%, var(--gelo))`
        const abre = aberto === k
        return (
          <motion.div key={k} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={suave('base', i * 0.04)} style={{ borderBottom: '1px solid var(--linha)' }}>
            <div className="pp-linha-campo" onClick={() => setAberto(abre ? null : k)}
              style={{ display: 'grid', gridTemplateColumns: '1.1fr 1.4fr 1fr .8fr', gap: 14, padding: '13px 14px', alignItems: 'center' }}>
              <span style={{ fontSize: 13, color: 'var(--tinta-2)' }}>{ROTULO_CAMPO(k)}</span>
              <span style={{ fontSize: 14, fontWeight: 500 }}>{valorTexto(c.valor)}</span>
              <span style={{ display: 'grid', gap: 5 }}>
                <span style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span className="mono" style={{ fontSize: 11.5 }}>{pct}%</span>
                  {revisar && <span className="mono" style={{ fontSize: 9.5, color: 'var(--rm)', letterSpacing: '.06em' }}>REVISADO POR IA</span>}
                </span>
                <BarraFina frac={pct / 100} cor={cor} atraso={0.1 + i * 0.04} />
              </span>
              <span className="mono" style={{ fontSize: 11.5, color: 'var(--tinta-2)', display: 'flex', justifyContent: 'space-between' }}>
                {ORIGEM_ROTULO[c.origem] ?? c.origem}
                <motion.span animate={{ rotate: abre ? 90 : 0 }} transition={suave('rapido')} style={{ color: 'var(--tinta-3)' }}>›</motion.span>
              </span>
            </div>
            <AnimatePresence initial={false}>
              {abre && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={suave('base')} style={{ overflow: 'hidden' }}>
                  <div style={{ padding: '0 14px 16px', display: 'grid', gap: 6 }}>
                    <FonteChip fonte={c.fonte} />
                    {c.trecho && <em className="serif" style={{ fontSize: 17, lineHeight: 1.4, color: 'var(--tinta-2)' }}>“{c.trecho}”</em>}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        )
      })}
      <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)', marginTop: 14 }}>Clique numa linha para ver o trecho de origem; fontes em PDF abrem na página citada.</div>
    </div>
  )
}

// ---------- Advogados ----------
type Decisao = 'aceito' | 'recusado' | null

export function AbaAdvogados({ cnj, oab, sugestoes, avisos }: { cnj: string; oab: string; sugestoes: Sugestao[]; avisos: string[] }) {
  const [decisao, setDecisao] = useState<Decisao>(null)
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)
  const decidir = async (d: 'aceito' | 'recusado') => {
    setEnviando(true); setErro(null)
    try { await (d === 'aceito' ? api.aceitar(cnj, oab) : api.recusar(cnj, oab)); setDecisao(d) }
    catch (e) { setErro(String(e)) } finally { setEnviando(false) }
  }
  const ordenadas = [...sugestoes].sort((a, b) => b.score - a.score)
  return (
    <div>
      <Secao titulo={`Sua decisão · OAB ${oab}`}>
        <div style={{ background: 'var(--branco)', border: '1px solid var(--linha)', padding: '20px 22px', minHeight: 84, display: 'flex', alignItems: 'center' }}>
          <AnimatePresence mode="wait" initial={false}>
            {decisao ? (
              <motion.div key="feito" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }} transition={mola}
                style={{ display: 'flex', alignItems: 'center', gap: 14, width: '100%' }}>
                <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden>
                  <motion.circle cx="17" cy="17" r="15" fill="none" stroke={decisao === 'aceito' ? 'var(--rb)' : 'var(--tinta-3)'} strokeWidth="1.5"
                    initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.5, ease: EASE }} />
                  <motion.path d={decisao === 'aceito' ? 'M11 17.5l4 4 8-9' : 'M12 12l10 10M22 12L12 22'} fill="none" stroke={decisao === 'aceito' ? 'var(--rb)' : 'var(--tinta-3)'} strokeWidth="1.8"
                    initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.35, ease: EASE, delay: 0.35 }} />
                </svg>
                <div style={{ flex: 1 }}>
                  <div className="serif" style={{ fontSize: 22 }}>{decisao === 'aceito' ? <>Caso aceito. <em>Está na sua mesa.</em></> : <>Caso recusado. <em>Volta para o matching.</em></>}</div>
                  <div className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)', marginTop: 2 }}>Registrado para {oab}</div>
                </div>
                <button className="pp-botao vazado" onClick={() => setDecisao(null)}>Desfazer</button>
              </motion.div>
            ) : (
              <motion.div key="decidir" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={suave('rapido')}
                style={{ display: 'flex', alignItems: 'center', gap: 12, width: '100%', flexWrap: 'wrap' }}>
                <div style={{ flex: 1, minWidth: 220, fontSize: 13.5, color: 'var(--tinta-2)', lineHeight: 1.5 }}>
                  Sugestão não é atribuição: <strong style={{ color: 'var(--tinta)', fontWeight: 500 }}>o caso só é seu quando você aceita.</strong>
                </div>
                <button className="pp-botao vazado" disabled={enviando} onClick={() => decidir('recusado')}>Recusar</button>
                <button className="pp-botao cheio" disabled={enviando} onClick={() => decidir('aceito')}>{enviando ? 'Enviando…' : 'Aceitar caso'}</button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        {erro && <div className="mono" style={{ fontSize: 11.5, color: 'var(--ra)', marginTop: 8 }}>Não foi possível registrar: {erro}</div>}
      </Secao>
      <Secao titulo="Advogados sugeridos" i={1}>
        {ordenadas.length ? (
          <div style={{ display: 'grid', gap: 10 }}>
            {ordenadas.map((s, i) => {
              const pct = Math.round(s.score <= 1 ? s.score * 100 : s.score)
              const eu = s.oab === oab
              return (
                <motion.div key={s.oab} className="pp-cartao" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.08 + i * 0.05)}
                  style={{ background: 'var(--branco)', border: `1px solid ${eu ? 'var(--champ)' : 'var(--linha)'}`, padding: '16px 20px', display: 'grid', gridTemplateColumns: '1fr 150px', gap: 20, alignItems: 'center' }}>
                  <div style={{ display: 'grid', gap: 6 }}>
                    <div style={{ display: 'flex', gap: 10, alignItems: 'baseline' }}>
                      <span className="serif" style={{ fontSize: 20 }}>{s.nome ?? s.oab}</span>
                      {s.nome && <span className="mono" style={{ fontSize: 11, color: 'var(--tinta-3)' }}>{s.oab}</span>}
                      {eu && <span className="eyebrow" style={{ fontSize: 9.5, color: 'var(--rm)' }}>Você</span>}
                      {s.status && s.status !== 'sugerido' && <span className="eyebrow" style={{ fontSize: 9.5, color: 'var(--tinta-3)' }}>{s.status}</span>}
                    </div>
                    <div style={{ fontSize: 13, lineHeight: 1.5, color: 'var(--tinta-2)' }}>{s.motivo}</div>
                  </div>
                  <div style={{ display: 'grid', gap: 6 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                      <Rotulo>Aderência</Rotulo>
                      <span className="serif" style={{ fontSize: 24, lineHeight: 1 }}><Contador valor={pct} sufixo="%" /></span>
                    </div>
                    <BarraFina frac={pct / 100} cor="var(--vinho)" atraso={0.15 + i * 0.05} />
                  </div>
                </motion.div>
              )
            })}
          </div>
        ) : (
          <Vazio titulo={<>Sem sugestões <em>por enquanto.</em></>} texto={avisos[0] ?? 'Nenhum advogado com histórico suficiente nesta tese.'} />
        )}
      </Secao>
    </div>
  )
}

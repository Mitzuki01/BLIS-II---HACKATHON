// Painel de aprofundamento do processo (issue #14 · H2). Abre sobre qualquer tela, desliza da direita.
import { useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { api, type Processo } from '../../lib/api'
import { useApi } from '../../lib/useApi'
import { useApp } from '../../lib/contexto'
import { corRisco, fmtBRL, fmtPrazo, RISCO_ROTULO, type Risco } from '../../lib/format'
import { EASE, mola, suave } from '../../lib/motion'
import { ArcGauge } from '../../components/ArcGauge'
import { RiscoTag } from '../../components/RiscoTag'
import { AbaAdvogados, AbaJurimetria, AbaJurisprudencia, AbaPontos, AbaProveniencia, rotuloCampo, type RiscoDados, type Sugestao } from './Abas'
import { Esqueleto, Rotulo } from './ui'
import './processo.css'

const ABAS = ['Jurimetria', 'Jurisprudência', 'Pontos', 'Proveniência', 'Advogados'] as const
type Aba = typeof ABAS[number]

export default function ProcessoPainel({ cnj, onFechar }: { cnj: string; onFechar: () => void }) {
  const { carteira, abrirProcesso, oab } = useApp()
  const reduz = useReducedMotion()
  const [aba, setAba] = useState<Aba>('Jurimetria')
  const rolagem = useRef<HTMLDivElement>(null)

  const proc = useApi(() => api.processo(cnj), [cnj])
  const risco = useApi(() => api.risco(cnj) as Promise<any>, [cnj])
  const sug = useApi(() => api.sugestoes(cnj), [cnj])
  const lista = useApi(() => api.processos({ carteira, limite: 200 }), [carteira])

  const p = proc.dados?.processo
  const tese = proc.dados?.tese ?? null
  const r = (risco.dados ?? null) as RiscoDados | null

  // navegação ←/→ na ordem da carteira
  const ids = lista.dados?.processos.map(x => x.id) ?? []
  const idx = ids.indexOf(cnj)
  const anterior = idx > 0 ? ids[idx - 1] : null
  const proximo = idx >= 0 && idx < ids.length - 1 ? ids[idx + 1] : null

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement
      if (alvo && /INPUT|TEXTAREA|SELECT/.test(alvo.tagName)) return
      if (e.key === 'Escape') onFechar()
      else if (e.key === 'ArrowLeft' && anterior) abrirProcesso(anterior)
      else if (e.key === 'ArrowRight' && proximo) abrirProcesso(proximo)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onFechar, abrirProcesso, anterior, proximo])

  useEffect(() => { rolagem.current?.scrollTo({ top: 0, behavior: reduz ? 'auto' : 'smooth' }) }, [cnj, reduz])

  const rodape = useMemo(() => {
    const avisos = new Set<string>(), lacunas = new Set<string>()
    for (const e of [proc.env, risco.env]) { e?.avisos.forEach(a => avisos.add(a)); e?.lacunas.forEach(l => lacunas.add(l)) }
    p?.avisos?.forEach(a => avisos.add(a))
    // lacuna vem como chave interna (`valor_causa`) ou `chave: motivo`
    p?.lacunas.forEach(l => {
      const [k, ...resto] = l.split(': ')
      if (!/^[a-z_]+$/.test(k)) { lacunas.add(l); return }
      lacunas.add(resto.length ? `${rotuloCampo(k)}: ${resto.join(': ')}` : `${rotuloCampo(k)}: não encontrado nos documentos`)
    })
    return { avisos: [...avisos], lacunas: [...lacunas] }
  }, [proc.env, risco.env, p])

  return (
    <>
      <motion.div key="veu" onClick={onFechar} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={suave('base')}
        style={{ position: 'fixed', inset: 0, zIndex: 50, background: 'rgba(28,14,27,.52)', backdropFilter: 'blur(2px)' }} />
      <motion.aside key="painel" className="escuro pp-painel" role="dialog" aria-modal aria-label={`Aprofundamento do processo ${cnj}`}
        initial={reduz ? { opacity: 0 } : { opacity: 0, x: 48 }} animate={{ opacity: 1, x: 0 }} exit={reduz ? { opacity: 0 } : { opacity: 0, x: 48 }} transition={reduz ? { duration: 0.01 } : suave('marco')}
        style={{ position: 'fixed', top: 0, right: 0, bottom: 0, width: 'min(720px, 100vw)', zIndex: 51, background: 'var(--veludo)', borderLeft: '1px solid var(--hair)', boxShadow: '-24px 0 60px rgba(10,4,10,.4)', display: 'flex', flexDirection: 'column' }}>
        <div ref={rolagem} className="pp-rolagem" style={{ flex: 1, overflowY: 'auto', overflowX: 'hidden' }}>
          {/* ---------- moldura: cabeçalho + resumo ---------- */}
          <header className="moldura pp-cab" style={{ padding: '22px 36px 32px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Rotulo cor="var(--champ)">Processo</Rotulo>
              {idx >= 0 && <span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)', marginLeft: 10 }}>{idx + 1} de {ids.length}</span>}
              <div style={{ flex: 1 }} />
              <button className="pp-icone" aria-label="Processo anterior (←)" title="Anterior (←)" disabled={!anterior} onClick={() => anterior && abrirProcesso(anterior)}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M15 5l-7 7 7 7" /></svg>
              </button>
              <button className="pp-icone" aria-label="Próximo processo (→)" title="Próximo (→)" disabled={!proximo} onClick={() => proximo && abrirProcesso(proximo)}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M9 5l7 7-7 7" /></svg>
              </button>
              <button className="pp-icone" aria-label="Fechar (Esc)" title="Fechar (Esc)" onClick={onFechar} style={{ marginLeft: 6 }}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M6 6l12 12M18 6L6 18" /></svg>
              </button>
            </div>

            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={cnj} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -16 }} transition={suave('base')}>
                <h2 className="mono pp-cnj" style={{ margin: '18px 0 10px', fontSize: 30, fontWeight: 400, letterSpacing: '.01em', color: 'var(--porc)' }}>{cnj}</h2>
                {p ? (
                  <>
                    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 0', fontSize: 13.5, color: 'var(--gelo-2)' }}>
                      {[p.departamento, tese?.nome ?? p.tese, p.comarca, p.vara].filter(Boolean).map((t, i) => (
                        <span key={i}>{i > 0 && <span style={{ margin: '0 9px', color: 'var(--gelo-3)' }}>·</span>}{t}</span>
                      ))}
                    </div>
                    <div style={{ marginTop: 16, display: 'flex', alignItems: 'center', gap: 18, flexWrap: 'wrap' }}>
                      <span style={{ padding: '5px 10px', border: '1px solid var(--linhaE)' }}><RiscoTag risco={p.risco_comprador} escuro /></span>
                      <span style={{ display: 'inline-flex', alignItems: 'baseline', gap: 8 }}>
                        <span className="serif" style={{ fontSize: 22, color: 'var(--porc)' }}>{fmtBRL(p.valor_causa)}</span>
                        <span className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-3)' }}>valor da causa · não é provisão</span>
                      </span>
                    </div>
                  </>
                ) : proc.erro ? (
                  <div style={{ color: 'var(--raE)', fontSize: 13.5 }}>Não foi possível carregar o processo ({proc.erro}).</div>
                ) : (
                  <div style={{ display: 'grid', gap: 10 }}><Esqueleto escuro w="80%" h={14} /><Esqueleto escuro w={110} h={14} /></div>
                )}
              </motion.div>
            </AnimatePresence>

            {/* Resumo para a decisão */}
            <div style={{ marginTop: 30, paddingTop: 24, borderTop: '1px solid var(--linhaE)' }}>
              <Rotulo cor="var(--gelo-3)">Resumo</Rotulo>
              {p ? <Resumo key={cnj} p={p} resumoTese={tese?.resumo} /> : (
                <div style={{ display: 'grid', gap: 12, marginTop: 16 }}>
                  <Esqueleto escuro h={24} /><Esqueleto escuro w="70%" h={24} />
                  <div style={{ display: 'flex', gap: 40, marginTop: 14 }}><Esqueleto escuro w={170} h={110} /><Esqueleto escuro w={170} h={110} /></div>
                </div>
              )}
            </div>
          </header>

          {/* ---------- abas ---------- */}
          <nav role="tablist" className="pp-abas" style={{ position: 'sticky', top: 0, zIndex: 2, display: 'flex', gap: 28, padding: '0 36px', background: 'rgba(28,14,27,.82)', backdropFilter: 'blur(10px)', borderBottom: '1px solid var(--linha)' }}>
            {ABAS.map(a => (
              <button key={a} role="tab" aria-selected={aba === a} className="pp-aba" onClick={() => setAba(a)}>
                {a}
                {a === 'Proveniência' && p && Object.keys(p.campos ?? {}).length > 0 && <span className="mono" style={{ fontSize: 10, marginLeft: 5, color: 'var(--tinta-3)' }}>{Object.keys(p.campos).length}</span>}
                {a === 'Advogados' && (sug.dados?.length ?? 0) > 0 && <span className="mono" style={{ fontSize: 10, marginLeft: 5, color: 'var(--tinta-3)' }}>{sug.dados!.length}</span>}
                {aba === a && <motion.span layoutId="pp-aba-indicador" transition={mola} style={{ position: 'absolute', left: 0, right: 0, bottom: -1, height: 2, background: 'var(--vinho)' }} />}
              </button>
            ))}
          </nav>

          <div className="pp-corpo" style={{ padding: '32px 36px 24px', minHeight: 420 }}>
            {!p || risco.carregando ? (
              <div style={{ display: 'grid', gap: 14 }}>
                <Esqueleto w={180} h={11} /><Esqueleto h={150} /><Esqueleto w="60%" h={14} /><Esqueleto w="85%" h={14} /><Esqueleto h={90} />
              </div>
            ) : (
              <AnimatePresence mode="wait" initial={false}>
                <motion.div key={aba + cnj} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25, ease: EASE }}>
                  {aba === 'Jurimetria' && <AbaJurimetria risco={r} tese={tese} />}
                  {aba === 'Jurisprudência' && <AbaJurisprudencia risco={r} tese={tese} />}
                  {aba === 'Pontos' && <AbaPontos risco={r} processo={p} />}
                  {aba === 'Proveniência' && <AbaProveniencia campos={p.campos} teseNome={tese?.nome} />}
                  {aba === 'Advogados' && <AbaAdvogados key={cnj} cnj={cnj} oab={oab} sugestoes={(sug.dados ?? []) as Sugestao[]} avisos={sug.env?.avisos ?? []} />}
                </motion.div>
              </AnimatePresence>
            )}
          </div>

          {/* ---------- rodapé: lacunas e avisos ---------- */}
          {(rodape.lacunas.length > 0 || rodape.avisos.length > 0) && (
            <footer className="pp-rodape" style={{ margin: '0 36px', padding: '18px 0 30px', borderTop: '1px solid var(--linha)', display: 'grid', gap: 8 }}>
              {rodape.lacunas.map(l => (
                <div key={l} style={{ display: 'flex', gap: 10, fontSize: 12, color: 'var(--tinta-2)' }}>
                  <span className="eyebrow" style={{ fontSize: 9.5, color: 'var(--rm)', minWidth: 52 }}>Lacuna</span>{l}
                </div>
              ))}
              {rodape.avisos.map(a => (
                <div key={a} style={{ display: 'flex', gap: 10, fontSize: 12, color: 'var(--tinta-3)' }}>
                  <span className="eyebrow" style={{ fontSize: 9.5, minWidth: 52 }}>Aviso</span>{a}
                </div>
              ))}
            </footer>
          )}
        </div>
      </motion.aside>
    </>
  )
}

function Resumo({ p, resumoTese }: { p: Processo; resumoTese?: string }) {
  const base = (p.resumo ?? resumoTese ?? '').trim().replace(/\.$/, '')
  const estimavel = p.exito_baliza != null
  const leitura = estimavel
    ? `Êxito estimado de ${Math.round(p.exito_baliza!)}%: ${RISCO_ROTULO[p.risco_comprador as Risco].toLowerCase()} para o comprador.`
    : `Êxito não estimado: ${(p.nao_estimavel_motivo ?? 'faltam dados').replace(/\.$/, '').toLowerCase()}.`
  const corArco = corRisco(p.risco_comprador, true)
  return (
    <>
      <motion.p className="serif" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.05)}
        style={{ margin: '12px 0 0', fontSize: 27, lineHeight: 1.25, color: 'var(--porc)', maxWidth: 620 }}>
        {base && <>{base}. </>}<em style={{ color: 'var(--champ)' }}>{leitura}</em>
      </motion.p>

      <div className="pp-resumo-grade" style={{ display: 'grid', gridTemplateColumns: 'auto auto 1fr', gap: 36, alignItems: 'end', marginTop: 26 }}>
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.12)}>
          {estimavel ? <ArcGauge valor={p.exito_baliza} rotulo="Êxito estimado" cor={corArco} tamanho={170} /> : (
            <div style={{ width: 200 }}>
              <div className="serif" style={{ fontSize: 34, lineHeight: 1.05, color: 'var(--porc)' }}>Não <em>estimável</em></div>
              <div style={{ fontSize: 13, lineHeight: 1.5, color: 'var(--gelo-2)', marginTop: 8 }}>{p.nao_estimavel_motivo ?? 'Faltam dados para estimar.'}</div>
              <Rotulo cor="var(--gelo-3)" style={{ marginTop: 10 }}>Êxito estimado</Rotulo>
            </div>
          )}
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.18)}
          style={{ borderLeft: '1px solid var(--linhaE)', paddingLeft: 30, minWidth: 150 }}>
          <div className="serif" style={{ fontSize: 38, lineHeight: 1, color: p.avaliacao_advogado ? 'var(--porc)' : 'var(--gelo-3)' }}>
            {p.avaliacao_advogado ?? 'Não informada'}
          </div>
          <Rotulo cor="var(--gelo-2)" style={{ marginTop: 12 }}>Avaliação do escritório anterior</Rotulo>
          <div className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-3)', marginTop: 4 }}>como veio na carteira</div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', 0.24)} style={{ justifySelf: 'end', textAlign: 'right' }}>
          {p.diverge ? (
            <div style={{ display: 'inline-grid', gap: 6, textAlign: 'left', border: '1px solid rgba(210,190,140,.5)', padding: '10px 14px', background: 'rgba(210,190,140,.07)' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: 'var(--champ)' }}>
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden><path d="M3 19h18 M4 19a8 8 0 0 1 12-6.93 M7.5 19a4.5 4.5 0 0 1 2.25-3.9" /></svg>
                <span className="eyebrow" style={{ fontSize: 10.5 }}>Diverge do escritório anterior</span>
              </span>
              {p.sentido_divergencia && <span className="serif" style={{ fontSize: 20, color: 'var(--porc)', whiteSpace: 'nowrap' }}>Baliza vê <em style={{ color: 'var(--champ)' }}>{p.sentido_divergencia}</em></span>}
              <span className="mono" style={{ fontSize: 10.5, color: 'var(--gelo-3)' }}>indício para revisar, não prova</span>
            </div>
          ) : (
            <span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)' }}>{estimavel && p.avaliacao_advogado ? 'Sem divergência' : ''}</span>
          )}
          <div className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)', marginTop: 14 }}>{p.fase}{p.distribuicao && ` · desde ${p.distribuicao}`}</div>
          {p.proximo_prazo && <div className="mono" style={{ fontSize: 11.5, color: 'var(--champ)', marginTop: 6 }} title="Prazo como veio da planilha/fonte; o Baliza não calcula prazo processual">{fmtPrazo(p.proximo_prazo, p.prazo_descricao)}</div>}
        </motion.div>
      </div>
    </>
  )
}

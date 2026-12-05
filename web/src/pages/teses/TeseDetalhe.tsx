import { useEffect, useState } from 'react'
import { motion } from 'motion/react'
import { api, type LinhaProcesso } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { fmtBRL, fmtBRLCurto, fmtInt, fmtPct } from '../../lib/format'
import { suave, surgir } from '../../lib/motion'
import { RiscoTag } from '../../components/RiscoTag'
import { Contador } from './Contador'
import { BarraEmpilhada, RISCOS, SENTIDOS, type TeseResumo } from './comum'

const sec = (i: number) => ({ initial: 'oculto', animate: 'visivel', custom: i, variants: surgir }) as const
const Seta = () => <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M3 9 9 3M4 3h5v5" /></svg>

function LinhaJuri({ rot, v, cor, ic, atraso }: { rot: string; v: number | null | undefined; cor: string; ic?: [number, number]; atraso: number }) {
  return (
    <div className="ts-linha">
      <span>{rot}</span>
      <div className="trilho">
        <motion.span style={{ width: `${v ?? 0}%`, background: cor }} initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={suave('lento', atraso)} />
        {ic && <motion.span className="ic" style={{ left: `${ic[0]}%`, width: `${Math.max(ic[1] - ic[0], .6)}%` }} initial={{ opacity: 0 }} animate={{ opacity: .55 }} transition={suave('base', atraso + .5)} />}
      </div>
      <span className="pct">{fmtPct(v)}{ic && <small>IC95 {ic[0]}–{ic[1]}%</small>}</span>
    </div>
  )
}

export function TeseDetalhe({ id, resumo, carteira, onVoltar }: { id: string; resumo?: TeseResumo; carteira?: string; onVoltar: () => void }) {
  const { abrirProcesso } = useApp()
  const [t, setT] = useState<any>(null)
  const [procs, setProcs] = useState<LinhaProcesso[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    let vivo = true
    api.tese(id).then(e => vivo && setT(e.dados)).catch(e => vivo && setErro(String(e)))
    api.tesesProcessos(id, carteira).then(e => vivo && setProcs(e.dados.processos)).catch(() => vivo && setProcs([]))
    return () => { vivo = false }
  }, [id, carteira])

  const nome = resumo?.nome ?? t?.nome ?? id
  const dep = resumo?.departamento ?? t?.area
  const jf = t?.jurimetria
  const jr = t?.jurimetria_real
  const precedentes: any[] = t?.precedentes ?? []
  const normas: any[] = t?.normas ?? []
  const julgados: any[] = t?.julgados ?? []
  const ordenados = [...(procs ?? [])].sort((a, b) => (b.valor_causa ?? 0) - (a.valor_causa ?? 0))

  return (
    <div>
      <motion.button className="ts-voltar eyebrow" onClick={onVoltar} initial={{ opacity: 0, x: 6 }} animate={{ opacity: 1, x: 0 }} transition={suave('base', .2)}>
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M12 7H2M6 3 2 7l4 4" /></svg>
        Todas as teses
      </motion.button>

      <motion.header layoutId={`tese-${id}`} className="ts-hero" transition={{ layout: suave('lento') }}>
        <div>
          <motion.span className="eyebrow" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('base', .3)}>
            {dep}{t?.tribunal ? ` · ${t.tribunal}` : ''}{t?.nova ? ' · tese nova' : ''}
          </motion.span>
          <motion.h1 layoutId={`tese-nome-${id}`} transition={suave('lento')}>{nome}</motion.h1>
          <motion.p initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', .35)}>{t?.resumo ?? (erro ? 'Não foi possível carregar a tese.' : ' ')}</motion.p>
        </div>
        <motion.div className="ts-hero-nums" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('marco', .4)}>
          <div><div className="v">{resumo ? <Contador valor={resumo.processos} /> : '—'}</div><div className="k">Processos</div></div>
          <div><div className="v">{fmtBRLCurto(resumo?.valor_causa)}</div><div className="k">Valor da causa · referência</div></div>
          <div><div className="v">{resumo?.exito_medio == null ? '—' : <Contador valor={resumo.exito_medio} formato={v => `${Math.round(v)}%`} />}</div><div className="k">Êxito médio Baliza</div></div>
          <div style={{ alignSelf: 'end' }}>
            {resumo && <BarraEmpilhada atraso={.5} partes={RISCOS.map(r => ({ v: resumo.risco[r.k] ?? 0, cor: r.k === 'nao_estimavel' ? 'rgba(216,200,214,.25)' : `var(--${r.k === 'alto' ? 'raE' : r.k === 'medio' ? 'rmE' : 'rbE'})`, rot: r.rot }))} />}
            <div className="k">{resumo ? RISCOS.filter(r => resumo.risco[r.k]).map(r => `${resumo.risco[r.k]} ${r.rot}`).join(' · ') : 'Risco'}</div>
          </div>
        </motion.div>
      </motion.header>

      {/* Jurimetria */}
      <motion.section className="ts-secao" {...sec(3)}>
        <span className="eyebrow">Jurimetria</span>
        <h3>Como o tribunal <em>costuma decidir.</em></h3>
        <div className="ts-juri">
          <div className="ts-bloco">
            <div className="cab"><div><span className="eyebrow">Base da demonstração</span><b>{jf ? `${fmtInt(jf.casos)} casos` : '—'}</b></div><span className="ts-fic">Dados fictícios</span></div>
            {jf ? <>
              {SENTIDOS.map((s, i) => <LinhaJuri key={s.k} rot={s.rot} v={jf[s.k]} cor={s.cor} atraso={.4 + i * .08} />)}
              <dl className="ts-meta">
                <dt>Tempo até a sentença</dt><dd>{jf.meses != null ? `${jf.meses} meses` : '—'}</dd>
                <dt>Condenação típica</dt><dd>{jf.condenacao ?? '—'}</dd>
                <dt>Órgãos julgadores</dt><dd>{jf.camaras ?? '—'}</dd>
              </dl>
            </> : <p className="ts-nota">Sem jurimetria para esta tese.</p>}
          </div>
          <div className="ts-bloco">
            <div className="cab">
              <div><span className="eyebrow">TJSP · Painel de Estatísticas do CNJ</span><b>{jr ? `n = ${fmtInt(jr.casos)} sentenças` : 'Jurimetria real'}</b></div>
              {jr && <span className="ts-real">Dado real · Basaltu</span>}
            </div>
            {jr ? <>
              {SENTIDOS.map((s, i) => <LinhaJuri key={s.k} rot={s.rot} v={jr[s.k]} cor={s.cor} ic={jr.ic95?.[s.k]} atraso={.5 + i * .08} />)}
              <dl className="ts-meta">
                {jr.assunto_tpu && <><dt>Assunto TPU</dt><dd>{jr.assunto_tpu.codigo} · {jr.assunto_tpu.nome}</dd></>}
                {jr.periodo && <><dt>Período</dt><dd>{jr.periodo.from} a {jr.periodo.to}</dd></>}
                {jr.acordos != null && <><dt>Acordos · sem mérito</dt><dd>{fmtInt(jr.acordos)} · {fmtInt(jr.sem_merito)}</dd></>}
                {jr.consultado_em && <><dt>Consultado em</dt><dd>{new Date(jr.consultado_em).toLocaleDateString('pt-BR')}</dd></>}
              </dl>
              <p className="ts-nota">Frequência histórica orienta, não é a estimativa. Contagem por assunto e por ano de julgamento; o traço marca o intervalo de confiança de 95%.</p>
            </> : <p className="ts-nota">Ainda sem consulta ao acervo real para esta tese. A estimativa da Baliza usa a base da demonstração.</p>}
          </div>
        </div>
      </motion.section>

      {(precedentes.length > 0 || normas.length > 0) && (
        <motion.section className="ts-secao" {...sec(4)}>
          <span className="eyebrow">Fontes conferidas</span>
          <h3>Precedentes <em>e normas.</em></h3>
          <div className="ts-refs">
            <div>
              {precedentes.slice(0, 5).map(p => (
                <a key={p.id} className="ts-ref" href={p.link || undefined} target="_blank" rel="noreferrer">
                  <div className="t"><span>{p.titulo}</span>{p.link && <Seta />}</div>
                  {p.trecho && <div className="s">{p.trecho}</div>}
                  <div className="m">{[p.tipo, p.situacao, p.data && new Date(p.data).toLocaleDateString('pt-BR')].filter(Boolean).join(' · ')}</div>
                </a>
              ))}
              {precedentes.length === 0 && <p className="ts-nota">Nenhum precedente encontrado.</p>}
            </div>
            <div>
              {normas.slice(0, 5).map(n => (
                <a key={`${n.urn}-${n.artigo}`} className="ts-ref" href={n.link || undefined} target="_blank" rel="noreferrer">
                  <div className="t"><span>{n.norma}{n.rotulo ? `, ${n.rotulo}` : ''}</span>{n.link && <Seta />}</div>
                  {n.trecho && <div className="s">{n.trecho}</div>}
                  {n.correspondencia && <div className="m">Correspondência {n.correspondencia}</div>}
                </a>
              ))}
              {normas.length === 0 && <p className="ts-nota">Nenhuma norma vinculada.</p>}
            </div>
          </div>
        </motion.section>
      )}

      {t && (
        <motion.section className="ts-secao" {...sec(5)}>
          <span className="eyebrow">Mérito</span>
          <h3>O que ajuda, o que pesa <em>e o que falta.</em></h3>
          <div className="ts-pcf">
            {[['A favor da empresa', t.pro, 'var(--rb)'], ['Contra a empresa', t.contra, 'var(--ra)'], ['Falta nos autos', t.falta, 'var(--rm)']].map(([rot, itens, cor]) => (
              <div key={rot as string}>
                <h4 style={{ color: cor as string }}><i style={{ background: cor as string }} />{rot as string}</h4>
                <ul>{(itens as string[] ?? []).map((x, i) => <li key={i}>{x}</li>)}</ul>
                {(itens as string[] ?? []).length === 0 && <p className="ts-nota">Nada registrado.</p>}
              </div>
            ))}
          </div>
          {julgados.length > 0 && (
            <div className="ts-julg">
              {julgados.map((j, i) => (
                <div key={i} className="j">
                  <span className="s" style={{ color: j.sentido === 'favor' ? 'var(--rb)' : 'var(--ra)' }}>{j.sentido === 'favor' ? 'A favor' : 'Contra'}</span>
                  <span>{j.texto}</span>
                  <span className="o">{j.orgao}<br />{j.peso}</span>
                </div>
              ))}
              <p className="ts-nota" style={{ marginTop: 8 }}>Julgados ilustrativos da demonstração. Dados fictícios.</p>
            </div>
          )}
        </motion.section>
      )}

      <motion.section className="ts-secao" {...sec(6)}>
        <span className="eyebrow">Processos da tese</span>
        <h3>{procs ? <>{fmtInt(procs.length)} processos <em>nesta tese.</em></> : 'Processos'}</h3>
        <div className="ts-procs">
          {ordenados.map((p, i) => (
            <motion.div key={p.id} className={`ts-proc ${p.diverge ? 'div' : ''}`} onClick={() => abrirProcesso(p.id)} role="button" tabIndex={0}
              onKeyDown={e => e.key === 'Enter' && abrirProcesso(p.id)}
              initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', .5 + Math.min(i, 14) * .04)}>
              <div><div className="cnj">{p.id}</div><div className="sub">{p.comarca ?? '—'}</div></div>
              <div className="sub">{p.fase ?? ''}{p.diverge && <span style={{ color: p.sentido_divergencia === 'menos risco' ? 'var(--ameixa)' : 'var(--ra)', marginLeft: 8, fontFamily: 'var(--mono)', fontSize: 10, letterSpacing: '.08em', textTransform: 'uppercase' }}>diverge · {p.sentido_divergencia}</span>}</div>
              <div className="r">{fmtBRL(p.valor_causa)}</div>
              <div className="sub">{p.avaliacao_advogado ?? <i>Sem avaliação</i>} → <span style={{ color: 'var(--a900)' }}>{fmtPct(p.exito_baliza)}</span></div>
              <div><RiscoTag risco={p.risco_comprador} /></div>
              <div className="seta"><svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M2 7h10M8 3l4 4-4 4" /></svg></div>
            </motion.div>
          ))}
          {procs && procs.length === 0 && <div className="ts-vazio">Nenhum processo desta tese na carteira.</div>}
          {!procs && <div className="ts-vazio" style={{ opacity: .5 }}>Carregando processos…</div>}
        </div>
        <p className="ts-nota" style={{ marginTop: 10 }}>Valor da causa é referência; não é perda esperada nem provisão. Divergência é pauta de revisão.</p>
      </motion.section>
    </div>
  )
}

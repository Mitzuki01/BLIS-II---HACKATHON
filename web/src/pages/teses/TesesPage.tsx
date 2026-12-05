import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AnimatePresence, LayoutGroup, motion, useReducedMotion } from 'motion/react'
import { api } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { fmtBRLCurto, fmtInt, fmtPct } from '../../lib/format'
import { mola, suave, surgir } from '../../lib/motion'
import { Contador } from './Contador'
import { TeseDetalhe } from './TeseDetalhe'
import { BarraEmpilhada, RISCOS, SENTIDOS, type TeseResumo } from './comum'
import './teses.css'

export default function TesesPage() {
  const { tese } = useParams()
  const { carteira } = useApp()
  const nav = useNavigate()
  const [teses, setTeses] = useState<TeseResumo[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [dep, setDep] = useState<string>('Todos')

  useEffect(() => {
    let vivo = true
    setErro(null)
    api.teses(carteira).then(e => vivo && setTeses(e.dados as TeseResumo[])).catch(e => vivo && setErro(String(e)))
    return () => { vivo = false }
  }, [carteira])

  // ao trocar entre grade e detalhe, volta ao topo da área rolável
  useEffect(() => { document.querySelector('main')?.scrollTo({ top: 0 }) }, [tese])

  const deps = useMemo(() => {
    const m = new Map<string, number>()
    teses?.forEach(t => m.set(t.departamento, (m.get(t.departamento) ?? 0) + 1))
    return [...m.entries()]
  }, [teses])
  const visiveis = (teses ?? []).filter(t => dep === 'Todos' || t.departamento === dep).sort((a, b) => b.processos - a.processos)
  const atual = teses?.find(t => t.id === tese)

  if (erro) return <div className="ts"><div className="ts-vazio">Não foi possível carregar as teses.<div className="mono" style={{ fontSize: 12, marginTop: 10 }}>{erro}</div></div></div>

  return (
    <div className="ts">
      <LayoutGroup id="teses">
        {tese
          ? <TeseDetalhe key={`d-${tese}`} id={tese} resumo={atual} carteira={carteira} onVoltar={() => nav('/app/teses')} />
          : (
            <div key="grade">
              <motion.header className="ts-cab" initial="oculto" animate="visivel" variants={surgir}>
                <div>
                  <div className="eyebrow">Teses da carteira <span className="ts-fic">Dados fictícios</span></div>
                  <h1 className="ts-titulo">{teses ? <>{fmtInt(teses.length)} teses, <em>cada uma com seu tribunal.</em></> : <span style={{ opacity: .3 }}>Agrupando por tese…</span>}</h1>
                </div>
                <p className="ts-sub">Processos que discutem a mesma coisa se movem juntos. Abra uma tese para ver a jurimetria, os precedentes e o que falta provar.</p>
              </motion.header>

              <motion.div className="ts-chips" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('marco', .15)}>
                {[['Todos', teses?.length ?? 0] as [string, number], ...deps].map(([d, q]) => (
                  <button key={d} className={`ts-chip ${dep === d ? 'on' : ''}`} onClick={() => setDep(d)} aria-pressed={dep === d}>
                    {dep === d && <motion.span className="fundo" layoutId="ts-chip-fundo" transition={mola} />}
                    <span className="rot">{d}<span className="q">{q}</span></span>
                  </button>
                ))}
              </motion.div>

              <motion.div className="ts-grade" layout>
                <AnimatePresence mode="popLayout">
                  {visiveis.map((t, i) => <Cartao key={t.id} t={t} i={i} onAbrir={() => nav(`/app/teses/${t.id}`)} />)}
                </AnimatePresence>
              </motion.div>
              {teses && visiveis.length === 0 && <div className="ts-vazio">Nenhuma tese neste departamento.</div>}
            </div>
          )}
      </LayoutGroup>
    </div>
  )
}

function Cartao({ t, i, onAbrir }: { t: TeseResumo; i: number; onAbrir: () => void }) {
  const reduzir = useReducedMotion()
  const totalRisco = RISCOS.reduce((s, r) => s + (t.risco[r.k] ?? 0), 0)
  const atraso = 0.15 + Math.min(i, 10) * 0.05
  return (
    <motion.div layoutId={`tese-${t.id}`} className="ts-card" role="button" tabIndex={0}
      onClick={onAbrir} onKeyDown={e => (e.key === 'Enter' || e.key === ' ') && onAbrir()}
      initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, scale: .98, transition: suave('rapido') }}
      whileHover={reduzir ? undefined : { y: -3 }}
      transition={{ layout: suave('lento'), opacity: suave('marco', atraso), y: suave('marco', atraso) }}>
      <div className="topo">
        <div>
          <span className="eyebrow">{t.departamento}</span>
          <motion.h2 layoutId={`tese-nome-${t.id}`} transition={suave('lento')}>{t.nome}</motion.h2>
        </div>
        {t.nova && <span className="ts-nova">Tese nova</span>}
      </div>
      <div className="ts-nums">
        <div><div className="v"><Contador valor={t.processos} /></div><div className="k">Processos</div></div>
        <div><div className="v">{fmtBRLCurto(t.valor_causa)}</div><div className="k">Valor da causa</div></div>
        <div><div className="v">{t.exito_medio == null ? '—' : <Contador valor={t.exito_medio} formato={v => `${Math.round(v)}%`} />}</div><div className="k">Êxito médio</div></div>
      </div>
      <div>
        <div className="ts-barra-rot"><span>Risco do comprador</span><span>{fmtInt(totalRisco)}</span></div>
        <BarraEmpilhada atraso={atraso + .1} partes={RISCOS.map(r => ({ v: t.risco[r.k] ?? 0, cor: r.cor, rot: r.rot }))} />
        <div className="ts-leg">
          {RISCOS.filter(r => (t.risco[r.k] ?? 0) > 0).map(r => (
            <span key={r.k}><i style={{ background: r.k === 'nao_estimavel' ? 'transparent' : r.cor, border: `1.5px solid ${r.k === 'nao_estimavel' ? 'var(--tinta-3)' : r.cor}` }} />{t.risco[r.k]} {r.rot}</span>
          ))}
        </div>
      </div>
      {t.jurimetria && (
        <div>
          <div className="ts-barra-rot"><span>Jurimetria · {fmtInt(t.jurimetria.casos)} casos</span><span>ilustrativa</span></div>
          <BarraEmpilhada atraso={atraso + .2} partes={SENTIDOS.map(s => ({ v: t.jurimetria![s.k], cor: s.cor, rot: s.rot }))} />
          <div className="ts-leg">{SENTIDOS.map(s => <span key={s.k}><i style={{ background: s.cor }} />{s.rot} {fmtPct(t.jurimetria![s.k])}</span>)}</div>
        </div>
      )}
      <svg className="ts-ir" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M3 8h10M9 4l4 4-4 4" /></svg>
    </motion.div>
  )
}

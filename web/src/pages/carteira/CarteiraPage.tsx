import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, LayoutGroup, motion, useReducedMotion } from 'motion/react'
import { api, type CarteiraResumo, type LinhaProcesso } from '../../lib/api'
import { useApp } from '../../lib/contexto'
import { fmtBRL, fmtBRLCurto, fmtInt, fmtPct, RISCO_ROTULO } from '../../lib/format'
import { mola, suave, surgir } from '../../lib/motion'
import { ArcGauge } from '../../components/ArcGauge'
import { RiscoTag } from '../../components/RiscoTag'
import { Contador } from './Contador'
import './carteira.css'

type Filtro = { tipo: 'todos' | 'alto' | 'div' | 'ne' } | { tipo: 'dep'; dep: string }
type Coluna = 'id' | 'comarca' | 'dep' | 'valor' | 'aval' | 'exito' | 'risco' | 'div'
const PERFIL: Record<string, string> = { aquisicao: 'Auditoria de aquisição', migracao: 'Migração de carteira' }
const ORDEM_RISCO: Record<string, number> = { alto: 3, medio: 2, baixo: 1, nao_estimavel: 0 }
const ORDEM_AVAL: Record<string, number> = { Provável: 3, Possível: 2, Remota: 1 }

const COLUNAS: { k: Coluna; rot: string; r?: boolean }[] = [
  { k: 'id', rot: 'Processo' }, { k: 'comarca', rot: 'Comarca' }, { k: 'dep', rot: 'Departamento · tese' },
  { k: 'valor', rot: 'Valor da causa', r: true }, { k: 'aval', rot: 'Avaliação recebida' }, { k: 'exito', rot: 'Êxito Baliza', r: true },
  { k: 'risco', rot: 'Risco comprador' }, { k: 'div', rot: 'Divergência' },
]

const chave = (p: LinhaProcesso, k: Coluna): string | number => {
  switch (k) {
    case 'id': return p.id
    case 'comarca': return p.comarca ?? ''
    case 'dep': return `${p.departamento ?? ''} ${p.tese ?? ''}`
    case 'valor': return p.valor_causa ?? -1
    case 'aval': return ORDEM_AVAL[p.avaliacao_advogado ?? ''] ?? (p.avaliacao_advogado ? 0.5 : -1)
    case 'exito': return p.exito_baliza ?? -1
    case 'risco': return ORDEM_RISCO[p.risco_comprador] ?? 0
    case 'div': return p.diverge ? (p.sentido_divergencia === 'mais risco' ? 2 : 1) : 0
  }
}
const normal = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

function baixarCSV(linhas: LinhaProcesso[], nomes: Record<string, string>, arquivo: string) {
  const cab = ['Processo', 'Comarca', 'Departamento', 'Tese', 'Fase', 'Valor da causa (referência)', 'Avaliação recebida', 'Êxito Baliza', 'Risco do comprador', 'Divergência']
  const esc = (v: unknown) => { const s = v == null ? '' : String(v); return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }
  const corpo = linhas.map(p => [
    p.id, p.comarca, p.departamento, nomes[p.tese ?? ''] ?? p.tese, p.fase,
    p.valor_causa == null ? '' : p.valor_causa.toLocaleString('pt-BR', { minimumFractionDigits: 2 }),
    p.avaliacao_advogado ?? 'Sem avaliação', fmtPct(p.exito_baliza), RISCO_ROTULO[p.risco_comprador],
    p.diverge ? `Diverge (${p.sentido_divergencia ?? 'revisar'})` : '',
  ].map(esc).join(';'))
  const blob = new Blob(['﻿' + [cab.join(';'), ...corpo].join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a'); a.href = url; a.download = arquivo; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export default function CarteiraPage() {
  const { carteira: ctxCarteira, abrirProcesso } = useApp()
  const reduzir = useReducedMotion()
  const [carteiras, setCarteiras] = useState<CarteiraResumo[]>([])
  const [resumo, setResumo] = useState<any>(null)
  const [linhas, setLinhas] = useState<LinhaProcesso[] | null>(null)
  const [deps, setDeps] = useState<{ departamento: string; processos: number }[]>([])
  const [alertas, setAlertas] = useState<any[]>([])
  const [nomesTese, setNomesTese] = useState<Record<string, string>>({})
  const [erro, setErro] = useState<string | null>(null)
  const [filtro, setFiltro] = useState<Filtro>({ tipo: 'todos' })
  const [busca, setBusca] = useState('')
  const [achadosServidor, setAchadosServidor] = useState<Set<string>>(new Set())
  const [ordem, setOrdem] = useState<{ k: Coluna; desc: boolean }>({ k: 'risco', desc: true })

  useEffect(() => { api.carteiras().then(e => setCarteiras(e.dados)).catch(() => {}) }, [])
  const id = ctxCarteira ?? carteiras[0]?.id
  const meta = carteiras.find(c => c.id === id)

  useEffect(() => {
    if (!id) return
    let vivo = true
    setErro(null); setLinhas(null); setResumo(null); setFiltro({ tipo: 'todos' })
    Promise.all([api.resumo(id), api.processos({ carteira: id, limite: 5000 }), api.departamentos(id), api.alertas(id).catch(() => null), api.teses(id).catch(() => null)])
      .then(([r, p, d, a, t]) => {
        if (!vivo) return
        setResumo(r.dados); setLinhas(p.dados.processos); setDeps(d.dados); setAlertas(a?.dados ?? [])
        setNomesTese(Object.fromEntries((t?.dados ?? []).map((x: any) => [x.id, x.nome])))
      })
      .catch(e => vivo && setErro(String(e)))
    return () => { vivo = false }
  }, [id])

  // busca no servidor cobre as partes (nome da parte contrária), que a linha não traz
  useEffect(() => {
    const q = busca.trim()
    if (!id || q.length < 3) { setAchadosServidor(new Set()); return }
    const t = setTimeout(() => {
      api.processos({ carteira: id, texto: q, limite: 5000 }).then(e => setAchadosServidor(new Set(e.dados.processos.map(p => p.id)))).catch(() => {})
    }, 220)
    return () => clearTimeout(t)
  }, [busca, id])

  const passa = (p: LinhaProcesso, f: Filtro) =>
    f.tipo === 'todos' ? true : f.tipo === 'alto' ? p.risco_comprador === 'alto' : f.tipo === 'div' ? p.diverge
      : f.tipo === 'ne' ? p.risco_comprador === 'nao_estimavel' : 'dep' in f && p.departamento === f.dep

  const visiveis = useMemo(() => {
    if (!linhas) return []
    const q = normal(busca.trim())
    const r = linhas.filter(p => passa(p, filtro) && (!q || achadosServidor.has(p.id) ||
      normal([p.id, p.comarca, p.tese, nomesTese[p.tese ?? ''], p.departamento].filter(Boolean).join(' ')).includes(q)))
    const s = ordem.desc ? -1 : 1
    return r.sort((a, b) => {
      const x = chave(a, ordem.k), y = chave(b, ordem.k)
      const c = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'pt-BR')
      return c !== 0 ? c * s : (b.valor_causa ?? 0) - (a.valor_causa ?? 0)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [linhas, filtro, busca, achadosServidor, ordem, nomesTese])

  const contagem = (f: Filtro) => linhas?.filter(p => passa(p, f)).length ?? 0
  const igual = (f: Filtro) => f.tipo === filtro.tipo && (f.tipo !== 'dep' || (filtro.tipo === 'dep' && filtro.dep === f.dep))
  const ordenar = (k: Coluna) => setOrdem(o => o.k === k ? { k, desc: !o.desc } : { k, desc: k !== 'id' && k !== 'comarca' && k !== 'dep' })

  if (erro) return <div className="ct-sem" style={{ padding: 80 }}>Não foi possível ler a carteira. <span className="mono" style={{ fontSize: 12, display: 'block', marginTop: 12 }}>{erro}</span></div>

  const R = resumo
  const alto = R?.risco?.alto ?? { processos: 0, valor_causa: 0 }
  const kpis: { f: Filtro; rot: string; v: number; d: string; cls?: string }[] = R ? [
    { f: { tipo: 'todos' }, rot: 'Processos lidos', v: R.processos, d: `${fmtBRLCurto(R.valor_causa_total)} em valor da causa` },
    { f: { tipo: 'alto' }, rot: 'Risco alto', v: alto.processos, d: `${fmtBRLCurto(alto.valor_causa)} em valor da causa`, cls: 'alto' },
    { f: { tipo: 'div' }, rot: 'Divergências', v: R.divergencias, d: `${R.divergencias_mais_risco} com mais risco que o recebido` },
    { f: { tipo: 'ne' }, rot: 'Sem estimativa', v: R.sem_estimativa, d: 'Não estimável · falta dado' },
  ] : []
  const chips: { f: Filtro; rot: string }[] = [
    { f: { tipo: 'todos' }, rot: 'Todos' }, { f: { tipo: 'alto' }, rot: 'Risco alto' },
    { f: { tipo: 'div' }, rot: 'Divergências' }, { f: { tipo: 'ne' }, rot: 'Sem estimativa' },
  ]

  return (
    <div className="ct">
      <section className="ct-centro">
        <motion.div className="ct-topo" initial="oculto" animate="visivel" variants={surgir}>
          <div>
            <div className="ct-eyebrow eyebrow">
              <span>{PERFIL[meta?.perfil ?? ''] ?? 'Carteira'}</span><span className="sep" />
              <span>{meta?.nome ?? '…'}</span><span className="ct-fic">Dados fictícios</span>
            </div>
            <h1 className="ct-titulo">
              {R ? <>{fmtInt(R.processos)} processos lidos, <em>{fmtInt(alto.processos)} pedem atenção.</em></> : <span style={{ opacity: .3 }}>Lendo a carteira…</span>}
            </h1>
          </div>
          <button className="ct-baixar" disabled={!linhas} onClick={() => baixarCSV(visiveis, nomesTese, `baliza-${id}.csv`)}>
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.4"><path d="M7 1v8M3.5 5.5 7 9l3.5-3.5M1.5 12.5h11" /></svg>
            Baixar planilha
          </button>
        </motion.div>

        <motion.div className="ct-kpis" initial="oculto" animate={R ? 'visivel' : 'oculto'} variants={{ visivel: { transition: { staggerChildren: 0.05, delayChildren: 0.08 } } }}>
          {kpis.map(k => (
            <motion.button key={k.rot} className={`ct-kpi ${k.cls ?? ''}`} variants={surgir} onClick={() => setFiltro(k.f)}
              whileTap={reduzir ? undefined : { y: 1 }} aria-pressed={igual(k.f)}>
              <span className="eyebrow">{k.rot}</span>
              <span className="v"><Contador valor={k.v} formato={v => fmtInt(Math.round(v))} /></span>
              <span className="d">{k.d}</span>
              <svg className="seta" width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="M3 9 9 3M4 3h5v5" /></svg>
              {igual(k.f) && <motion.span className="barra" layoutId="ct-kpi-ativo" transition={mola} />}
            </motion.button>
          ))}
        </motion.div>

        <LayoutGroup id="ct-chips">
          <motion.div className="ct-filtros" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={suave('marco', .25)}>
            {chips.map(c => <Chip key={c.rot} rot={c.rot} q={contagem(c.f)} on={igual(c.f)} onClick={() => setFiltro(c.f)} />)}
            {deps.length > 0 && <span className="ct-chip-sep" />}
            {deps.map(d => <Chip key={d.departamento} rot={d.departamento} q={d.processos} on={igual({ tipo: 'dep', dep: d.departamento })} onClick={() => setFiltro({ tipo: 'dep', dep: d.departamento })} />)}
            <label className="ct-busca">
              <svg width="13" height="13" viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth="1.3"><circle cx="5.5" cy="5.5" r="4.2" /><path d="m8.6 8.6 3.4 3.4" /></svg>
              <input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Número, comarca, tese ou parte" />
              {busca && <button onClick={() => setBusca('')} style={{ border: 0, background: 'none', color: 'inherit', padding: 0 }} aria-label="Limpar busca">×</button>}
            </label>
          </motion.div>
        </LayoutGroup>

        <div className="ct-tab-wrap">
          <table className="ct-tab">
            <thead>
              <tr>{COLUNAS.map(c => (
                <th key={c.k} className={`${c.r ? 'r' : ''} ${ordem.k === c.k ? 'ord' : ''} ${ordem.k === c.k && ordem.desc ? 'desc' : ''}`} onClick={() => ordenar(c.k)}>
                  {c.rot}<span className="o">↑</span>
                </th>))}
              </tr>
            </thead>
            <tbody>
              <AnimatePresence initial={false}>
                {visiveis.map((p, i) => (
                  <motion.tr key={p.id} className={p.diverge ? 'div' : ''} onClick={() => abrirProcesso(p.id)}
                    layout={reduzir ? false : 'position'}
                    initial={{ opacity: 0, y: linhas && i < 20 ? 10 : 0 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: suave('rapido') }}
                    transition={{ ...mola, opacity: suave('base', Math.min(i, 16) * 0.025) }}>
                    <td><span className="cnj">{p.id}</span></td>
                    <td title={p.comarca ?? undefined}><span className="com">{p.comarca ?? '—'}</span></td>
                    <td title={`${p.departamento ?? ''} · ${nomesTese[p.tese ?? ''] ?? p.tese ?? ''}`}><span className="dep">{p.departamento ?? '—'}</span><span className="tese">{nomesTese[p.tese ?? ''] ?? p.tese ?? 'Sem tese'}</span></td>
                    <td className="r num">{fmtBRL(p.valor_causa)}</td>
                    <td>{p.avaliacao_advogado ? <span style={{ fontSize: 12.5 }}>{p.avaliacao_advogado}</span> : <span className="vazio">Sem avaliação</span>}</td>
                    <td className="r num">{p.exito_baliza == null ? <span className="ne">Não estimável</span> : fmtPct(p.exito_baliza)}</td>
                    <td><RiscoTag risco={p.risco_comprador} /></td>
                    <td>{p.diverge ? <span className={`ct-flag ${p.sentido_divergencia === 'menos risco' ? 'menos' : ''}`}>
                      <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.3"><path d={p.sentido_divergencia === 'menos risco' ? 'M6 2v8M2.5 6.5 6 10l3.5-3.5' : 'M6 10V2M2.5 5.5 6 2l3.5 3.5'} /></svg>
                      {p.sentido_divergencia ?? 'revisar'}</span> : <span className="vazio" style={{ fontStyle: 'normal' }}>—</span>}</td>
                  </motion.tr>
                ))}
              </AnimatePresence>
            </tbody>
          </table>
          {linhas && visiveis.length === 0 && <div className="ct-sem">Nenhum processo com esse filtro.</div>}
          {!linhas && <div className="ct-sem" style={{ opacity: .5 }}>Carregando processos…</div>}
        </div>
        <div className="ct-rodape">
          <span>{fmtInt(visiveis.length)} de {fmtInt(linhas?.length ?? 0)} processos · {fmtBRLCurto(visiveis.reduce((s, p) => s + (p.valor_causa ?? 0), 0))} em valor da causa</span>
          <span>Valor da causa é referência; não é perda esperada nem provisão.</span>
        </div>
      </section>

      <Lado resumo={R} meta={meta} deps={deps} alertas={alertas} nomesTese={nomesTese} />
    </div>
  )
}

function Chip({ rot, q, on, onClick }: { rot: string; q: number; on: boolean; onClick: () => void }) {
  return (
    <button className={`ct-chip ${on ? 'on' : ''}`} onClick={onClick} aria-pressed={on}>
      {on && <motion.span className="fundo" layoutId="ct-chip-fundo" transition={mola} />}
      <span className="rot">{rot}<span className="q">{fmtInt(q)}</span></span>
    </button>
  )
}

function Lado({ resumo: R, meta, deps, alertas, nomesTese }: { resumo: any; meta?: CarteiraResumo; deps: { departamento: string; processos: number }[]; alertas: any[]; nomesTese: Record<string, string> }) {
  const pesa = useMemo(() => {
    if (!R) return []
    const itens: { fato: string; consequencia: string; cor?: string }[] = []
    const a = R.risco?.alto
    if (a?.processos) itens.push({ fato: `${fmtInt(a.processos)} processos em risco alto somam ${fmtBRLCurto(a.valor_causa)} em valor da causa`, consequencia: `${fmtPct(R.pct_valor_risco_alto)} do total: é por aqui que a negociação de preço começa.`, cor: 'var(--raE)' })
    if (R.divergencias) itens.push({ fato: `${fmtInt(R.divergencias)} avaliações recebidas divergem da Baliza, ${fmtInt(R.divergencias_mais_risco)} para mais risco`, consequencia: 'entram na pauta de revisão com o escritório de origem antes do fechamento.' })
    const topo = Object.entries(R.por_tese ?? {}).sort((x: any, y: any) => y[1] - x[1])[0] as [string, number] | undefined
    if (topo) itens.push({ fato: `A tese ${nomesTese[topo[0]] ?? topo[0]} concentra ${fmtInt(topo[1])} processos`, consequencia: 'uma mudança de entendimento no tribunal move a carteira inteira dessa tese.' })
    if (R.sem_estimativa) itens.push({ fato: `${fmtInt(R.sem_estimativa)} processos não têm estimativa`, consequencia: 'faltam documentos para medir; peça-os antes de precificar.', cor: 'var(--gelo-3)' })
    if (R.sem_avaliacao_advogado) itens.push({ fato: `${fmtInt(R.sem_avaliacao_advogado)} processos chegaram sem avaliação do advogado anterior`, consequencia: 'cobre a avaliação na due diligence; sem ela não há com o que comparar.' })
    alertas.slice(0, 3).forEach(al => itens.push({ fato: al.titulo, consequencia: 'indício para revisão, não prova de litigância abusiva.', cor: 'var(--rmE)' }))
    return itens
  }, [R, alertas, nomesTese])

  const cascataLado = { visivel: { transition: { staggerChildren: 0.06, delayChildren: 0.15 } } }
  return (
    <motion.aside className="ct-lado" initial="oculto" animate={R ? 'visivel' : 'oculto'} variants={cascataLado}>
      <motion.div variants={surgir}>
        <span className="eyebrow">Leitura da carteira</span>
        <h3>Onde o risco <em>se concentra.</em></h3>
      </motion.div>
      <motion.div variants={surgir} className="ct-medidores">
        <div><ArcGauge valor={R?.pct_valor_risco_alto} cor="var(--raE)" tamanho={150} /><div className="leg">do valor da causa está em risco alto</div></div>
        <div><ArcGauge valor={R?.pct_processos_divergem} cor="var(--champ)" tamanho={150} /><div className="leg">dos processos divergem da avaliação recebida</div></div>
      </motion.div>
      <motion.div variants={surgir}>
        <span className="eyebrow">O que chegou</span>
        <dl className="ct-kv">
          <dt>Carteira</dt><dd>{meta?.nome ?? '—'}</dd>
          {meta?.empresa_alvo && <><dt>Empresa</dt><dd>{meta.empresa_alvo}</dd></>}
          <dt>Perfil</dt><dd>{PERFIL[meta?.perfil ?? ''] ?? meta?.perfil ?? '—'}</dd>
          <dt>Processos</dt><dd>{fmtInt(R?.processos)}</dd>
          <dt>Valor da causa</dt><dd>{fmtBRL(R?.valor_causa_total)}</dd>
          {deps.map(d => <FragmentoKV key={d.departamento} k={d.departamento} v={`${fmtInt(d.processos)} processos`} />)}
          <dt>Teses</dt><dd>{fmtInt(Object.keys(R?.por_tese ?? {}).length)}</dd>
          <dt>Sem avaliação</dt><dd>{fmtInt(R?.sem_avaliacao_advogado)}</dd>
        </dl>
      </motion.div>
      <motion.div variants={surgir}>
        <span className="eyebrow">O que pesa no negócio</span>
        <ul className="ct-pesa">
          {pesa.map((p, i) => (
            <motion.li key={i} style={{ ['--cor' as any]: p.cor }} initial={{ opacity: 0, x: 6 }} animate={{ opacity: 1, x: 0 }} transition={suave('marco', 0.4 + i * 0.05)}>
              <b>{p.fato}</b>: {p.consequencia}
            </motion.li>
          ))}
        </ul>
      </motion.div>
      <motion.p variants={surgir} className="ct-aviso">
        Dados fictícios. Valor da causa é referência, não perda esperada nem provisão. Divergência é pauta de revisão, não prova de erro do outro advogado.
      </motion.p>
    </motion.aside>
  )
}

const FragmentoKV = ({ k, v }: { k: string; v: string }) => <><dt>{k}</dt><dd>{v}</dd></>

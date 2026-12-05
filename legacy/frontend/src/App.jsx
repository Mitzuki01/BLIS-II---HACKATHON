import React, { useEffect, useState } from 'react'

const api = (p, m) => fetch('/api/' + p, m ? { method: 'POST' } : {}).then(r => r.json())
const HOJE = '2026-12-05'
const diasAte = d => Math.ceil((new Date(d) - new Date(HOJE)) / 86400000)
const fmtD = d => new Date(d + 'T00:00:00').toLocaleDateString('pt-BR')
const fmt$ = v => v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
const lvl = e => e == null ? 'nao' : e >= 70 ? 'alto' : e >= 40 ? 'medio' : 'baixo'
const LVL = { alto: 'Alto', medio: 'Médio', baixo: 'Baixo', nao: 'não estimável' }
const DESF = { perda: 'condenação (desfavorável)', vitoria: 'improcedência (favorável)', acordo: 'acordo homologado' }

const NAV = [
  ['carteira', 'Carteira'], ['conciliacao', 'Conciliação'], ['processos', 'Processos'],
  ['teses', 'Teses'], ['urgencias', 'Urgências'], ['lacunas', 'Lacunas'], ['plano', 'Plano de 90 dias'],
]
const NAV2 = [['demo', 'Demo · testes T2 / T3'], ['pacote', 'Cérebro & IA']]

export default function App() {
  const [page, setPage] = useState('carteira')
  const [resumo, setResumo] = useState(null)
  useEffect(() => { api('resumo').then(setResumo) }, [])
  const nav = ([k, l]) => <a key={k} className={page === k ? 'active' : ''} onClick={() => setPage(k)}>{l}</a>
  return (
    <div className="app">
      <aside>
        <div className="logo">Baliza <em>Transição</em></div>
        <div className="tag">carteira judicial · recebida organizada</div>
        <div className="handoff">
          Recebendo de <b>{resumo?.escritorioAnterior || '…'}</b><br />
          Cliente: <b>{resumo?.cliente || '…'}</b><br />
          Fontes: planilha · autos · tribunal
        </div>
        <nav>{NAV.map(nav)}<div className="sec">Prova</div>{NAV2.map(nav)}</nav>
      </aside>
      <main>
        {page === 'carteira' && <Carteira />}
        {page === 'conciliacao' && <Conciliacao goProc={id => { setPage('processos'); setTimeout(() => window.__verProc?.(id), 300) }} />}
        {page === 'processos' && <Processos />}
        {page === 'teses' && <Teses goProc={id => { setPage('processos'); setTimeout(() => window.__verProc?.(id), 300) }} />}
        {page === 'urgencias' && <Urgencias />}
        {page === 'lacunas' && <Lacunas />}
        {page === 'plano' && <Plano />}
        {page === 'demo' && <Demo />}
        {page === 'pacote' && <Pacote />}
      </main>
    </div>
  )
}

const Card = ({ title, children, style }) => <div className="card" style={style}><h3>{title}</h3>{children}</div>
const FRow = ({ k, v, s }) => <div className="frow"><span className="k">{k}</span><span className="v">{v}</span><span className="s fonte">{s}</span></div>

function Carteira() {
  const [r, setR] = useState(null), [urg, setUrg] = useState([])
  useEffect(() => { api('resumo').then(setR); api('urgencias').then(setUrg) }, [])
  if (!r) return <div className="loading">…</div>
  return <>
    <h1>Carteira recebida</h1>
    <p className="sub">{r.cliente} · {r.totalProcessos} processos · execução {r.execucaoId} · dados fictícios</p>
    <div className="grid c4">
      {[[r.totalProcessos, 'processos'], [r.casados + ' casados', r.paraRevisar + ' para revisar'],
        [r.urgencias, 'urgências'], [r.estimativaMedia != null ? r.estimativaMedia + '%' : '—', 'estimativa média de perda*']]
        .map(([v, s], i) => <div className="card" key={i}><div className="kpi">{v}</div><div className="kpi-s">{s}</div></div>)}
    </div>
    <p className="disc">*estimativa heurística v0 — não calibrada contra desfechos reais. Valor da causa × estimativa não é provisão contábil.</p>
    <div className="grid c2" style={{ marginTop: 6 }}>
      <Card title="Urgências">{urg.slice(0, 6).map((u, i) => (
        <div key={i} className={'aviso' + (u.data && diasAte(u.data) <= 5 ? ' crit' : '')}>
          <b>{u.id}</b><span style={{ flex: 1 }}>{u.autor} × {u.reu} — {u.texto}{u.data ? ` em ${fmtD(u.data)} (${diasAte(u.data)}d)` : ''}</span>
          <span className="fonte">{u.fonte}</span></div>))}
      </Card>
      <Card title="Avisos">
        {(r.avisosConciliacao || []).map((a, i) => <div key={i} className="aviso"><span className="badge b-info">{a.tipo}</span><span style={{ flex: 1 }}>{a.texto}</span></div>)}
        {(r.avisosDuvidosos || []).map((a, i) => <div key={i} className="aviso crit"><span className="badge b-conflito">vínculo duvidoso</span><span style={{ flex: 1 }}>{a}</span></div>)}
        <div className="aviso"><span className="badge b-sim">simulado</span><span style={{ flex: 1 }}>Jurisprudência e estatística de tribunal desta demo são simuladas — marcadas como tal em toda resposta.</span></div>
      </Card>
    </div>
  </>
}

function Conciliacao({ goProc }) {
  const [c, setC] = useState(null)
  useEffect(() => { api('conciliacao').then(setC) }, [])
  if (!c) return <div className="loading">…</div>
  return <>
    <h1>Conciliação</h1><p className="sub">O mesmo processo na planilha, nos autos e no tribunal — ou o motivo de não bater.</p>
    <Card title="Regra declarada (a ligação entre as entradas)" style={{ marginBottom: 14 }}>
      <table><thead><tr><th>Regra</th><th>Resultado</th></tr></thead><tbody>
        {c.regra.map((r, i) => <tr key={i}><td>{r.regra}</td><td><span className={'badge b-' + r.resultado}>{r.resultado.replace('_', ' ')}</span></td></tr>)}
      </tbody></table>
    </Card>
    <Card title="Registros">
      <table><thead><tr><th>Processo</th><th>Autor × Réu</th><th>Fontes</th><th>Status</th><th>Motivo</th></tr></thead><tbody>
        {c.itens.map(i => <tr key={i.id} className="clk" onClick={() => goProc(i.id)}>
          <td><b>{i.id}</b><br /><span className="mono">{i.cnj}</span></td>
          <td>{i.autor} × {i.reu}</td>
          <td className="fonte">{i.fontes.map((f, j) => <div key={j}>{f}</div>)}</td>
          <td><span className={'badge b-' + i.status}>{i.status.replace('_', ' ')}</span></td>
          <td style={{ color: 'var(--mut)', fontSize: 12 }}>{i.motivo}</td></tr>)}
      </tbody></table>
    </Card>
  </>
}

function Processos() {
  const [ps, setPs] = useState([]), [q, setQ] = useState(''), [det, setDet] = useState(null)
  useEffect(() => { api('processos').then(setPs) }, [])
  useEffect(() => { window.__verProc = async id => setDet(await api('processos/' + id)); return () => delete window.__verProc }, [])
  const vis = ps.filter(p => (p.cnj + p.autor + p.tese + p.id).toLowerCase().includes(q.toLowerCase()))
  return <>
    <h1>Processos</h1><p className="sub">Ficha com fonte por campo — a avaliação do anterior é preservada como veio.</p>
    <div className="toolbar"><input type="text" placeholder="buscar por nº, parte ou tese…" onChange={e => setQ(e.target.value)} /></div>
    <Card title={`${vis.length} processos`}>
      <table><thead><tr><th>ID / CNJ</th><th>Partes</th><th>Tese</th><th>Fase</th><th>Baliza (perda)</th><th>Anterior</th><th>Docs</th></tr></thead><tbody>
        {vis.map(p => <tr key={p.id} className="clk" onClick={async () => setDet(await api('processos/' + p.id))}>
          <td><b>{p.id}</b><br /><span className="mono">{p.cnj}</span></td>
          <td>{p.autor} × {p.reu}{p.polo === 'ativo' && <span className="badge b-info"> polo ativo</span>}</td>
          <td style={{ fontSize: 12, color: 'var(--mut)' }}>{p.tese}{p.estrategico && <><br />{p.estrategico}</>}</td>
          <td><span className="badge b-acc">{p.fase}</span></td>
          <td>{p.fase === 'encerrado'
            ? <span className="badge b-nao">{DESF[p.desfecho] || p.desfecho}</span>
            : <span className={'badge b-' + lvl(p.baliza.estimativa)}>{p.baliza.estimativa != null ? p.baliza.estimativa + '%' : LVL.nao}</span>}</td>
          <td className="mono">{p.avaliacaoAnterior || <i>vazio</i>}</td>
          <td className="mono">{p.documentos.faltantes.length ? '-' + p.documentos.faltantes.length : 'ok'}</td>
        </tr>)}
      </tbody></table>
    </Card>
    {det && <Ficha p={det} />}
  </>
}

function Ficha({ p }) {
  const b = p.baliza
  return <div className="card" style={{ marginTop: 14 }}>
    <h3>Ficha — {p.id}</h3>
    <FRow k="nº CNJ" v={<span className="mono">{p.cnj}</span>} s={p.fontes?.cnj} />
    <FRow k="partes" v={`${p.autor} × ${p.reu}`} s={p.fontes?.partes} />
    <FRow k="juízo" v={p.vara} s={p.fontes?.juizo} />
    <FRow k="classe / fase" v={`${p.classe} · ${p.fase}`} s={p.fontes?.fase} />
    <FRow k="valor da causa" v={fmt$(p.valorCausa)} s={p.fontes?.valor_causa} />
    <FRow k="nota do anterior" v={'“' + p.notaAnterior + '”'} s={p.fontes?.nota_anterior} />
    <FRow k="documentos" v={<>{p.documentos.presentes.length} presentes{p.documentos.faltantes.length > 0 && <> · <b style={{ color: '#E08480' }}>faltam: {p.documentos.faltantes.join(', ')}</b></>}</>} s="" />
    <div className="grid c2" style={{ marginTop: 14 }}>
      <div className="card" style={{ borderColor: 'var(--acc)' }}>
        <h3>Risco do Baliza (v0)</h3>
        <div className="kpi">{b.estimativa != null ? b.estimativa + '%' : '—'} <span className={'badge b-' + lvl(b.estimativa)} style={{ fontSize: 11 }}>{(b.status || '').replaceAll('_', ' ')}</span></div>
        <p style={{ fontSize: 12.5, color: 'var(--mut)', marginTop: 8 }}>{b.justificativa}</p>
        {(b.evidencias || []).map((e, i) => <div key={i} className="lacuna" style={{ borderStyle: 'solid' }}>· {e}</div>)}
        {(b.limitacoes || []).map((l, i) => <div key={i} className="lacuna">⚠ {l}</div>)}
      </div>
      <div className="card">
        <h3>Avaliação do escritório anterior</h3>
        <div className="kpi" style={{ fontSize: 22 }}>{p.avaliacaoAnterior || <i>vazio</i>}</div>
        <div className="fonte" style={{ marginTop: 4 }}>planilha#L{p.linha} — como veio, sem conversão</div>
        <p style={{ fontSize: 12.5, color: 'var(--mut)', marginTop: 12 }}><b style={{ color: 'var(--acc)' }}>Comparação:</b> {p.comparacao}</p>
        <p style={{ fontSize: 12.5, color: 'var(--mut)', marginTop: 6 }}>Provisão do anterior: {fmt$(p.provisaoAnterior)} <span className="fonte">planilha#L{p.linha}</span></p>
        <p className="disc">valor da causa × estimativa não é provisão contábil</p>
      </div>
    </div>
  </div>
}

function Teses({ goProc }) {
  const [t, setT] = useState(null)
  useEffect(() => { api('teses').then(setT) }, [])
  if (!t) return <div className="loading">…</div>
  return <>
    <h1>Teses</h1><p className="sub">Agrupamento pela questão — síntese e jurisprudência uma vez por tese.</p>
    <div className="grid c2">{Object.entries(t).map(([slug, x]) => <Card key={slug} title={x.questao}>
      <FRow k="processos" v={`${x.n} (${x.encerrados} encerrados)`} />
      <FRow k="desfecho na carteira" v={x.taxa || '—'} />
      <FRow k="estatística do juízo" v={x.stat_tribunal ? x.stat_tribunal + '% condenação' : '—'} s={<span className="badge b-sim">simulado</span>} />
      <FRow k="risco médio Baliza" v={x.risco_medio != null ? x.risco_medio + '%' : '—'} />
      <FRow k="argumento central" v={<span style={{ fontSize: 12, color: 'var(--mut)' }}>{x.argumento}</span>} />
      <FRow k="jurisprudência" v={<span style={{ fontSize: 12 }}>{x.jurisprudencia.map((j, i) => <span key={i}>{j.ref} <span className="badge b-sim">simulado</span> </span>)}</span>} />
      <div style={{ marginTop: 8 }}>{x.processos.map(id => <span key={id} className="badge b-acc chip" onClick={() => goProc(id)}>{id}</span>)}</div>
    </Card>)}</div>
  </>
}

function Urgencias() {
  const [u, setU] = useState([])
  useEffect(() => { api('urgencias').then(setU) }, [])
  return <>
    <h1>Urgências</h1><p className="sub">Prazo em curso, audiência ≤15 dias, procuração faltando — cada uma com a fonte.</p>
    <Card title={`${u.length} urgências`}>
      <table><thead><tr><th>Processo</th><th>Urgência</th><th>Quando</th><th>Fonte</th></tr></thead><tbody>
        {u.map((x, i) => <tr key={i}>
          <td><b>{x.id}</b> <span className="mono">{x.cnj}</span></td><td>{x.texto}</td>
          <td>{x.data ? <>{fmtD(x.data)} <span className={'badge ' + (diasAte(x.data) <= 5 ? 'b-alto' : 'b-medio')}>{diasAte(x.data)}d</span></> : <span className="badge b-alto">pendente</span>}</td>
          <td className="fonte">{x.fonte || '—'}</td></tr>)}
      </tbody></table>
    </Card>
  </>
}

function Lacunas() {
  const [l, setL] = useState([])
  useEffect(() => { api('lacunas').then(setL) }, [])
  return <>
    <h1>Lacunas</h1><p className="sub">O que falta e de quem pedir — campo sem fonte vira lacuna, nunca chute.</p>
    <Card title={`${l.length} lacunas`}>
      {l.map((x, i) => <div key={i} className="lacuna"><b style={{ color: 'var(--ink)' }}>{x.id}</b> <span className="badge b-info">{x.tipo}</span> {x.desc}</div>)}
    </Card>
  </>
}

function Plano() {
  const [ps, setPs] = useState([])
  useEffect(() => { api('plano').then(setPs) }, [])
  return <>
    <h1>Plano de 90 dias</h1><p className="sub">Ordenado por prazo, depois risco, depois valor.</p>
    <Card title="Fila de trabalho">
      <table><thead><tr><th>#</th><th>Processo</th><th>Ação imediata</th><th>Prazo</th><th>Risco</th><th>Valor da causa</th></tr></thead><tbody>
        {ps.slice(0, 15).map((p, i) => <tr key={p.id}>
          <td className="mono">{String(i + 1).padStart(2, '0')}</td>
          <td><b>{p.id}</b> {p.autor} × {p.reu}</td>
          <td>{p.urgencias?.[0]?.texto || (p.semProcuracao ? 'regularizar procuração' : p.autosIlegivel ? 'resolver ilegibilidade dos autos' : 'acompanhar')}</td>
          <td>{p.urgencias?.[0] ? fmtD(p.urgencias[0].data) : '—'}</td>
          <td><span className={'badge b-' + lvl(p.baliza.estimativa)}>{p.baliza.estimativa != null ? p.baliza.estimativa + '%' : LVL.nao}</span></td>
          <td className="mono">{fmt$(p.valorCausa)}</td></tr>)}
      </tbody></table>
    </Card>
    <p className="disc">Ordenação: prazo → risco → valor. Estimativa heurística v0; valor da causa × estimativa não é provisão contábil.</p>
  </>
}

function Demo() {
  const [r, setR] = useState(null), [c, setC] = useState(null), [out, setOut] = useState(null), [ia, setIa] = useState('— selecione uma pergunta —')
  useEffect(() => { api('resumo').then(setR); api('conciliacao').then(setC) }, [])
  const n = s => c ? c.itens.filter(i => i.status === s).length : '…'
  const ing = async t => {
    setOut('chamando pipeline Python…')
    setOut(await api('demo/' + t, true))
  }
  const perguntas = ['Quais são as urgências desta carteira?', 'Como está o P-17 e qual o risco?', 'O que falta documentar?', 'A decisão de ontem no 100…-08 é do P-08?']
  const pergunta = async i => {
    if (i === 0) { const u = await api('urgencias'); setIa(`URGÊNCIAS (${u.length})\n\n` + u.map(x => `• ${x.id} — ${x.texto}${x.data ? ' em ' + fmtD(x.data) : ''}`).join('\n') + '\n\n{fonte em cada item · lacunas sempre declaradas}') }
    if (i === 1) { const p = await api('processos/P-17'); setIa(`P-17 · ${p.autor} × ${p.reu}\n\nfase: ${p.fase}\nBaliza: ${p.baliza.estimativa != null ? p.baliza.estimativa + '%' : 'não estimável'} (${p.baliza.status})\nanterior: "${p.avaliacaoAnterior || 'vazio'}" — planilha#L${p.linha}\n\n${p.baliza.justificativa}`) }
    if (i === 2) { const l = await api('lacunas'); setIa(`LACUNAS (${l.length})\n\n` + l.slice(0, 10).map(x => `• ${x.id}: ${x.desc}`).join('\n') + '\n\n{campo sem fonte vira lacuna — nada completado de memória}') }
    if (i === 3) { const r = await api('resumo'); setIa(`VÍNCULO DUVIDOSO — revisar\n\n${r.avisosDuvidosos?.[0] || 'rode o teste T3 para gerar o aviso.'}\n\n{regra de conciliação: partes+vara não batem → sem vínculo}`) }
  }
  return <>
    <h1>Demo — prova de atualização</h1>
    <p className="sub">Entrada nova muda só o que ela afeta; dado duvidoso vira revisão, não alteração.</p>
    <div className="grid c3">
      <Card title="T1 · caso normal"><p style={{ fontSize: 12.5, color: 'var(--mut)' }}>Carteira de {r?.totalProcessos} processos: {n('casado')} casados, {n('provavel')} prováveis, {n('sem_par')} sem par, {n('conflito')} conflito.</p></Card>
      <Card title="T2 · movimento novo"><p style={{ fontSize: 12.5, color: 'var(--mut)' }}>Entra a <b>sentença de procedência no P-17</b> (R$ 8.000). Só o P-17 muda. <b>O backend chama o pipeline Python.</b></p>
        <button className="btn" style={{ marginTop: 10 }} onClick={() => ing('t2')}>Ingerir sentença do P-17</button></Card>
      <Card title="T3 · armadilha"><p style={{ fontSize: 12.5, color: 'var(--mut)' }}>Decisão com número <b>quase igual</b> ao do P-08, outras partes e vara. Nada muda: "vínculo duvidoso".</p>
        <button className="btn" style={{ marginTop: 10 }} onClick={() => ing('t3')}>Ingerir decisão quase-P-08</button></Card>
    </div>
    {typeof out === 'string' && <div className="aviso" style={{ marginTop: 14 }}>{out}</div>}
    {out && out.teste === 'T2' && out.resultado === 'ok' && <Card title={`T2 — só o ${out.alvo} mudou (${out.demais_processos_alterados} alterados além dele)`} style={{ marginTop: 14 }}>
      <div className="diff">
        <div className="card"><h3>Antes</h3>
          <div className="chg old">fase: {out.antes.fase}</div>
          <div className="chg old">estimativa: {out.antes.estimativa}%</div>
          <div className="chg old">urgência: {(out.antes.urgencias || []).join(', ') || '—'}</div></div>
        <div className="card"><h3>Depois</h3>
          <div className="chg new">fase: {out.depois.fase}</div>
          <div className="chg new">estimativa: {out.depois.estimativa}%</div>
          <div className="chg new">urgência: {(out.depois.urgencias || []).join(', ')}</div></div>
      </div>
      <p className="fonte" style={{ marginTop: 10 }}>fonte: {out.fonte} — ficha anterior em _historico/</p>
    </Card>}
    {out && out.teste === 'T3' && <Card title="T3 — nada mudou no P-08" style={{ marginTop: 14 }}>
      <div className="aviso crit"><span className="badge b-conflito">vínculo duvidoso</span><span style={{ flex: 1 }}>{out.mensagem}</span></div>
      <p className="disc">Regra: sem casamento por CNJ nem por partes+vara, o movimento não toca em ficha nenhuma.</p>
    </Card>}
    <Card title="Perguntas da IA do escritório (formato MCP, sempre com fonte)" style={{ marginTop: 14 }}>
      <div className="grid c2">
        <div>{perguntas.map((q, i) => <button key={i} className="qbtn" onClick={() => pergunta(i)}>{q}</button>)}</div>
        <div><div className="resposta">{ia}</div></div>
      </div>
    </Card>
  </>
}

function Pacote() {
  const [p, setP] = useState(null)
  useEffect(() => { api('processos/P-17').then(setP) }, [])
  return <>
    <h1>Cérebro &amp; integração com a IA</h1>
    <p className="sub">Python produz o cérebro (Markdown + _indice.json); Spring Boot o serve via API; React consome.</p>
    <div className="grid c2">
      <Card title="Pipeline (Python — stdlib)"><div className="mono" style={{ lineHeight: 1.9 }}>
        data/ficticio/ → planilha, autos, tribunal<br />
        pipeline/gerar_ficticio.py (40 processos)<br />
        pipeline/pipeline.py · normalizar → conciliar<br />
        · extrair → risco → montar_cerebro<br />
        cerebro/varejo-aurora/_indice.json + fichas .md<br />
        incremental.py · T2/T3 (chamado pelo Java)</div></Card>
      <Card title="Backend + Front"><div className="mono" style={{ lineHeight: 1.9 }}>
        Spring Boot (Java 21) — /api/*<br />
        GET  resumo · processos[/&#123;id&#125;] · conciliacao<br />
        GET  urgencias · lacunas · teses · plano<br />
        POST demo/t2 · demo/t3 → python3 incremental.py<br />
        React (Vite) — proxy /api → :8080</div></Card>
    </div>
    {p && <Card title="Amostra de ficha (cerebro/processos/p-17.md)" style={{ marginTop: 14 }}>
      <pre className="mono" style={{ whiteSpace: 'pre-wrap', lineHeight: 1.7, fontSize: 11.5 }}>{`---
tipo: processo
id: ${p.id}
cnj: "${p.cnj}"
status_conciliacao: ${p.statusConciliacao}
fase: ${p.fase}
avaliacao_anterior: "${p.avaliacaoAnterior || ''}"   # preservada como veio
avaliacao_anterior_fonte: "planilha#L${p.linha}"
baliza_estimativa: ${p.baliza.estimativa ?? 'null'}
baliza_status: ${p.baliza.status}
atualizado_em: ${p.atualizado_em}
---`}</pre>
    </Card>}
  </>
}

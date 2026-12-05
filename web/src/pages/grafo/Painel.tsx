import { useEffect, useState } from 'react'
import { AnimatePresence, LayoutGroup, motion } from 'motion/react'
import { api } from '../../lib/api'
import { fmtInt } from '../../lib/format'
import { mola, suave, surgir } from '../../lib/motion'
import { CATS, TIPOS, type Forma } from './tipos'

export function Glifo({ forma, cor, vazado = false, t = 14 }: { forma: Forma; cor: string; vazado?: boolean; t?: number }) {
  const p = { fill: vazado ? 'none' : cor, stroke: cor, strokeWidth: 1.4 }
  return (
    <svg width={t} height={t} viewBox="0 0 14 14" aria-hidden style={{ flex: 'none' }}>
      {forma === 'esfera' && <circle cx="7" cy="7" r="5.2" {...p} />}
      {forma === 'octaedro' && <path d="M7 1.2 12.8 7 7 12.8 1.2 7Z" {...p} />}
      {forma === 'cubo' && <rect x="2.2" y="2.2" width="9.6" height="9.6" {...p} />}
      {forma === 'tetraedro' && <path d="M7 1.6 12.6 12H1.4Z" {...p} />}
      {forma === 'anel' && <circle cx="7" cy="7" r="5" fill="none" stroke={cor} strokeWidth="1.6" />}
    </svg>
  )
}

const Secao = ({ titulo, extra, children, i }: { titulo: string; extra?: React.ReactNode; children: React.ReactNode; i: number }) => (
  <motion.section variants={surgir} custom={i} initial="oculto" animate="visivel" style={{ padding: '22px 24px', borderBottom: '1px solid var(--linhaE)' }}>
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 14 }}>
      <span className="eyebrow" style={{ color: 'var(--champ)' }}>{titulo}</span>{extra}
    </div>
    {children}
  </motion.section>
)

interface Rastro { tipo: string; entidade: string; nomes?: string[]; carteiras: { id: string; nome: string; escritorio?: string | null }[]; processos: string[] }

export default function Painel({ contagem, ocultos, alternar, catsOcultas, alternarCat, alertas, focoId, onAlerta, onRastro }: {
  contagem: Record<string, number>; ocultos: Set<string>; alternar: (t: string) => void
  catsOcultas: Set<string>; alternarCat: (c: string) => void
  alertas: any[]; focoId?: string; onAlerta: (a: any) => void; onRastro: (r: Rastro) => void
}) {
  const [q, setQ] = useState('')
  const [res, setRes] = useState<Rastro[] | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [escolhido, setEscolhido] = useState<string | null>(null)

  useEffect(() => {
    if (q.trim().length < 3) { setRes(null); return }
    let vivo = true
    setBuscando(true)
    const t = setTimeout(() => {
      api.rastreio(q.trim()).then(e => vivo && setRes(e.dados as Rastro[])).catch(() => vivo && setRes([])).finally(() => vivo && setBuscando(false))
    }, 320)
    return () => { vivo = false; clearTimeout(t) }
  }, [q])

  const tipos = Object.entries(TIPOS).filter(([t]) => contagem[t])

  return (
    <div style={{ height: '100%', overflowY: 'auto', overflowX: 'hidden' }}>
      <Secao titulo="Legenda e filtros" i={0} extra={<span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)' }}>{fmtInt(Object.values(contagem).reduce((a, b) => a + b, 0))} nós</span>}>
        <LayoutGroup>
          {tipos.map(([t, cfg]) => {
            const on = !ocultos.has(t)
            return (
              <motion.button layout key={t} onClick={() => alternar(t)} whileHover={{ x: 3 }} transition={suave('rapido')}
                aria-pressed={on}
                style={{ display: 'flex', alignItems: 'center', gap: 12, width: '100%', background: 'none', border: 0, padding: '8px 0', color: on ? 'var(--gelo)' : 'var(--gelo-3)', textAlign: 'left', transition: 'color var(--t-rapido) var(--ease)' }}>
                <motion.span animate={{ opacity: on ? 1 : 0.35 }} transition={suave('rapido')} style={{ display: 'inline-flex' }}>
                  <Glifo forma={cfg.forma} cor={cfg.cor} />
                </motion.span>
                <span style={{ flex: 1, fontSize: 13.5 }}>{cfg.plural}</span>
                <span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)' }}>{fmtInt(contagem[t])}</span>
                <span style={{ display: 'flex', justifyContent: on ? 'flex-end' : 'flex-start', width: 28, height: 14, padding: 2, border: `1px solid ${on ? 'rgba(210,190,140,.6)' : 'var(--linhaE)'}`, transition: 'border-color var(--t-rapido) var(--ease)' }}>
                  <motion.span layout transition={mola} style={{ width: 8, height: 8, background: on ? 'var(--champ)' : 'var(--gelo-3)' }} />
                </span>
              </motion.button>
            )
          })}
        </LayoutGroup>
        <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px dashed var(--linhaE)', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '7px 12px', fontSize: 12, color: 'var(--gelo-2)' }}>
          {([['#E07A6A', 'Risco alto'], ['#D2BE8C', 'Risco médio'], ['#A7B7A2', 'Risco baixo']] as const).map(([c, r]) => (
            <span key={r} style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Glifo forma="esfera" cor={c} t={10} />{r}</span>
          ))}
          <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Glifo forma="anel" cor="#D8C8D6" t={10} />Não estimável</span>
          <span style={{ gridColumn: '1 / -1', color: 'var(--gelo-3)', fontSize: 11.5 }}>Tamanho do processo ∝ log do valor da causa (referência).</span>
        </div>
        <div className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10, margin: '18px 0 6px' }}>Ligações</div>
        {Object.entries(CATS).map(([c, cfg]) => {
          const on = !catsOcultas.has(c)
          return (
            <motion.button key={c} onClick={() => alternarCat(c)} whileHover={{ x: 3 }} transition={suave('rapido')} aria-pressed={on}
              style={{ display: 'flex', alignItems: 'center', gap: 12, width: '100%', background: 'none', border: 0, padding: '6px 0', color: on ? 'var(--gelo)' : 'var(--gelo-3)', textAlign: 'left', fontSize: 12.5, transition: 'color var(--t-rapido) var(--ease)' }}>
              <span aria-hidden style={{ width: 18, height: 0, borderTop: `2px solid rgba(${cfg.rgb},${on ? 0.9 : 0.3})`, flex: 'none' }} />
              <span style={{ flex: 1 }}>{cfg.rotulo}</span>
              <span style={{ display: 'flex', justifyContent: on ? 'flex-end' : 'flex-start', width: 28, height: 14, padding: 2, border: `1px solid ${on ? 'rgba(210,190,140,.6)' : 'var(--linhaE)'}` }}>
                <motion.span layout transition={mola} style={{ width: 8, height: 8, background: on ? 'var(--champ)' : 'var(--gelo-3)' }} />
              </span>
            </motion.button>
          )
        })}
        <p style={{ margin: '8px 0 0', fontSize: 11.5, color: 'var(--gelo-3)', lineHeight: 1.45 }}>Passe o mouse num nó para acender as ligações dele, mesmo as ocultas.</p>
      </Secao>

      <Secao titulo="Alertas · Rec. CNJ 159" i={1} extra={<span className="mono" style={{ fontSize: 11, color: 'var(--gelo-3)' }}>{fmtInt(alertas.length)}</span>}>
        {alertas.length === 0 && <p style={{ margin: 0, fontSize: 13, color: 'var(--gelo-3)' }}>Nenhum indício na carteira.</p>}
        {alertas.map((a, i) => {
          const ativo = focoId === `al:${a.id}`
          return (
            <motion.button key={a.id} variants={surgir} custom={i} initial="oculto" animate="visivel" whileHover={{ x: 3 }} onClick={() => onAlerta(a)}
              style={{ display: 'block', width: '100%', textAlign: 'left', background: ativo ? 'rgba(224,122,106,.08)' : 'none', border: 0, borderLeft: `2px solid ${ativo ? '#E07A6A' : 'rgba(224,122,106,.45)'}`, padding: '10px 12px', marginBottom: 8, color: 'var(--gelo)', transition: 'background var(--t-rapido) var(--ease)' }}>
              <div className="eyebrow" style={{ color: '#E07A6A', fontSize: 10 }}>{a.regra} · gravidade {a.gravidade}</div>
              <div style={{ fontSize: 13.5, lineHeight: 1.4, margin: '5px 0 4px' }}>{a.titulo}</div>
              <div style={{ fontSize: 11.5, color: 'var(--gelo-3)' }}>{fmtInt(a.processos?.length ?? 0)} processo(s) · indício para revisão, não prova</div>
            </motion.button>
          )
        })}
      </Secao>

      <Secao titulo="Rastrear entidade" i={2}>
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="Nome, CNPJ, OAB…"
          style={{ width: '100%', background: 'rgba(216,200,214,.05)', border: '1px solid var(--linhaE)', color: 'var(--porc)', padding: '10px 12px', fontSize: 13.5, outline: 'none' }}
          onFocus={e => (e.currentTarget.style.borderColor = 'rgba(210,190,140,.6)')} onBlur={e => (e.currentTarget.style.borderColor = 'var(--linhaE)')} />
        <div style={{ minHeight: 18, marginTop: 10 }}>
          {buscando && <span className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10 }}>Buscando…</span>}
          {!buscando && res && res.length === 0 && <span style={{ fontSize: 12.5, color: 'var(--gelo-3)' }}>Nada encontrado.</span>}
        </div>
        <AnimatePresence mode="popLayout">
          {!buscando && res?.map((r, i) => {
            const escrit = new Set(r.carteiras.map(c => c.escritorio).filter(Boolean)).size
            const n = r.carteiras.length
            const frase = n > 1
              ? `Aparece em ${n} carteiras${escrit > 1 ? ` de ${escrit} escritórios diferentes` : ''}`
              : 'Aparece em 1 carteira'
            const chave = r.tipo + r.entidade
            return (
              <motion.button layout key={chave} variants={surgir} custom={i} initial="oculto" animate="visivel" exit={{ opacity: 0, transition: suave('rapido') }}
                whileHover={{ x: 3 }} onClick={() => { setEscolhido(chave); onRastro(r) }}
                style={{ display: 'block', width: '100%', textAlign: 'left', background: escolhido === chave ? 'rgba(210,190,140,.08)' : 'none', border: '1px solid var(--linhaE)', padding: '12px 14px', marginBottom: 8, color: 'var(--gelo)' }}>
                <div className="eyebrow" style={{ color: 'var(--gelo-3)', fontSize: 10 }}>{r.tipo}</div>
                <div className="serif" style={{ fontSize: 19, color: 'var(--porc)', margin: '4px 0' }}>{r.entidade}</div>
                <div style={{ fontSize: 12.5, color: n > 1 ? 'var(--champ)' : 'var(--gelo-2)' }}>{frase} · {fmtInt(r.processos.length)} processo(s)</div>
              </motion.button>
            )
          })}
        </AnimatePresence>
      </Secao>
    </div>
  )
}

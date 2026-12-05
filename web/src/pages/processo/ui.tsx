import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { animate, motion, useReducedMotion } from 'motion/react'
import { EASE, suave } from '../../lib/motion'

/** Número que conta até o valor (sem casas por padrão). */
export function Contador({ valor, sufixo = '', formatar }: { valor: number; sufixo?: string; formatar?: (n: number) => string }) {
  const reduz = useReducedMotion()
  const [n, setN] = useState(reduz ? valor : 0)
  useEffect(() => {
    if (reduz) { setN(valor); return }
    const c = animate(0, valor, { duration: 0.9, ease: EASE, onUpdate: setN })
    return () => c.stop()
  }, [valor, reduz])
  const r = Math.round(n)
  return <>{formatar ? formatar(r) : r}{sufixo}</>
}

export function Rotulo({ children, cor = 'var(--tinta-3)', style }: { children: ReactNode; cor?: string; style?: CSSProperties }) {
  return <div className="eyebrow" style={{ color: cor, fontSize: 10.5, ...style }}>{children}</div>
}

export function Esqueleto({ w = '100%', h = 14, escuro = false, style }: { w?: number | string; h?: number; escuro?: boolean; style?: CSSProperties }) {
  return <div className={`pp-esq${escuro ? ' escuro' : ''}`} style={{ width: w, height: h, ...style }} />
}

export function SeloFicticio({ escuro = false }: { escuro?: boolean }) {
  return (
    <span className="eyebrow" style={{
      fontSize: 9.5, padding: '3px 7px', whiteSpace: 'nowrap',
      color: escuro ? 'var(--gelo-2)' : 'var(--tinta-3)', border: `1px dashed ${escuro ? 'var(--linhaE)' : 'rgba(59,31,61,.25)'}`,
    }}>Dados fictícios</span>
  )
}

/** Título de seção: eyebrow + linha fina */
export function Secao({ titulo, extra, children, i = 0 }: { titulo: string; extra?: ReactNode; children: ReactNode; i?: number }) {
  return (
    <motion.section initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco', i * 0.06)} style={{ marginBottom: 36 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
        <Rotulo>{titulo}</Rotulo>
        <div style={{ flex: 1, height: 1, background: 'var(--linha)' }} />
        {extra}
      </div>
      {children}
    </motion.section>
  )
}

export function Vazio({ titulo, texto }: { titulo: ReactNode; texto: ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={suave('marco')}
      style={{ border: '1px solid var(--linha)', padding: '36px 32px', background: 'var(--branco)', display: 'grid', gap: 10 }}>
      <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="var(--ameixa)" strokeWidth="1.3" aria-hidden>
        <path d="M4 6a8 2.5 0 1 0 16 0a8 2.5 0 1 0-16 0z M4 6v12a8 2.5 0 0 0 16 0V6 M4 12a8 2.5 0 0 0 16 0" />
      </svg>
      <div className="serif" style={{ fontSize: 24, lineHeight: 1.15, color: 'var(--tinta)' }}>{titulo}</div>
      <div style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--tinta-2)', maxWidth: 480 }}>{texto}</div>
    </motion.div>
  )
}

/** Barra fina que cresce até a fração (0..1) */
export function BarraFina({ frac, cor, trilho = 'rgba(59,31,61,.08)', h = 4, atraso = 0 }: { frac: number; cor: string; trilho?: string; h?: number; atraso?: number }) {
  return (
    <div style={{ height: h, background: trilho, position: 'relative', overflow: 'hidden' }}>
      <motion.div initial={{ scaleX: 0 }} animate={{ scaleX: Math.max(0, Math.min(1, frac)) }} transition={{ duration: 0.8, ease: EASE, delay: atraso }}
        style={{ position: 'absolute', inset: 0, background: cor, transformOrigin: 'left' }} />
    </div>
  )
}

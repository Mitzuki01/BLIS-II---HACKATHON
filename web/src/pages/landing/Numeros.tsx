// Números que contam até o valor: ao entrar na viewport (Contador) ou ao mudar (NumeroVivo).
import { useEffect, useRef, useState } from 'react'
import { animate, useInView, useReducedMotion } from 'motion/react'
import { EASE, T } from '../../lib/motion'

const fmt = (v: number, casas: number) => new Intl.NumberFormat('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas }).format(v)

export function Contador({ valor, casas = 0, atraso = 0 }: { valor: number; casas?: number; atraso?: number }) {
  const ref = useRef<HTMLSpanElement>(null)
  const visto = useInView(ref, { once: true, margin: '0px 0px -12% 0px' })
  const reduzir = useReducedMotion()
  useEffect(() => {
    const el = ref.current; if (!el) return
    if (reduzir) { el.textContent = fmt(valor, casas); return }
    if (!visto) { el.textContent = fmt(0, casas); return }
    const c = animate(0, valor, { duration: T.camera + 0.4, ease: EASE, delay: atraso, onUpdate: v => { el.textContent = fmt(v, casas) } })
    return () => c.stop()
  }, [visto, valor, casas, atraso, reduzir])
  return <span ref={ref} style={{ fontVariantNumeric: 'tabular-nums' }}>{fmt(reduzir ? valor : 0, casas)}</span>
}

/** número que desliza do valor anterior até o novo, formatado por `f` */
export function NumeroVivo({ valor, f }: { valor: number; f: (v: number) => string }) {
  const [txt, setTxt] = useState(() => f(valor))
  const atual = useRef(valor)
  const reduzir = useReducedMotion()
  useEffect(() => {
    if (reduzir) { atual.current = valor; setTxt(f(valor)); return }
    const c = animate(atual.current, valor, { duration: T.base, ease: EASE, onUpdate: v => { atual.current = v; setTxt(f(v)) } })
    return () => c.stop()
  }, [valor, f, reduzir])
  return <span style={{ fontVariantNumeric: 'tabular-nums' }}>{txt}</span>
}

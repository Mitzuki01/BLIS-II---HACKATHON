import { useEffect, useRef, useState } from 'react'
import { animate, useReducedMotion } from 'motion/react'
import { EASE } from '../../lib/motion'
import { fmtInt } from '../../lib/format'

/** número que conta até o valor; em trocas, parte do valor anterior (não do zero) */
export default function Contador({ valor, fmt = fmtInt, duracao = 1.24, atraso = 0 }: { valor: number; fmt?: (v: number) => string; duracao?: number; atraso?: number }) {
  const reduz = useReducedMotion()
  const [v, setV] = useState(reduz ? valor : 0)
  const atual = useRef(reduz ? valor : 0)
  useEffect(() => {
    if (reduz) { atual.current = valor; setV(valor); return }
    const c = animate(atual.current, valor, { duration: duracao, ease: EASE, delay: atraso, onUpdate: x => { atual.current = x; setV(x) } })
    return () => c.stop()
  }, [valor, reduz, duracao, atraso])
  return <>{fmt(Math.round(v))}</>
}

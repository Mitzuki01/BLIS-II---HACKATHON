import { useEffect, useState } from 'react'
import { animate, useReducedMotion } from 'motion/react'
import { EASE } from '../../lib/motion'

/** Número que conta até o valor (sem quique). Respeita prefers-reduced-motion. */
export function Contador({ valor, formato = v => String(Math.round(v)), duracao = 1.1 }: {
  valor: number; formato?: (v: number) => string; duracao?: number
}) {
  const reduzir = useReducedMotion()
  const [atual, setAtual] = useState(reduzir ? valor : 0)
  useEffect(() => {
    if (reduzir) { setAtual(valor); return }
    const c = animate(atual, valor, { duration: duracao, ease: EASE, onUpdate: setAtual })
    return () => c.stop()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [valor, reduzir])
  return <span style={{ fontVariantNumeric: 'tabular-nums' }}>{formato(atual)}</span>
}

// Movimento da marca: mola sem quique (criticamente amortecida). Use estes presets em vez de inventar curvas.
import type { Transition, Variants } from 'motion/react'

export const EASE = [0.2, 0.7, 0.2, 1] as const
export const T = { rapido: 0.25, base: 0.37, marco: 0.465, lento: 0.665, camera: 1.24 }

export const mola: Transition = { type: 'spring', stiffness: 260, damping: 32, mass: 1 } // ζ≈1, sem overshoot
export const molaLenta: Transition = { type: 'spring', stiffness: 120, damping: 22 }
export const suave = (d: keyof typeof T = 'base', delay = 0): Transition => ({ duration: T[d], ease: EASE, delay })

export const surgir: Variants = {
  oculto: { opacity: 0, y: 14 },
  visivel: (i: number = 0) => ({ opacity: 1, y: 0, transition: suave('marco', i * 0.06) }),
}
export const cascata: Variants = { visivel: { transition: { staggerChildren: 0.05 } } }
export const painelDireita: Variants = {
  fechado: { x: '100%' },
  aberto: { x: 0, transition: suave('lento') },
}

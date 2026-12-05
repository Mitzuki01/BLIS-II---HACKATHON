import { motion } from 'motion/react'
import { EASE } from '../lib/motion'

/** Medidor em arco (semicírculo) que varre até o valor. valor 0..100; null = Não estimável. */
export function ArcGauge({ valor, rotulo, cor = 'var(--champ)', escuro = true, tamanho = 160 }: {
  valor: number | null | undefined; rotulo?: string; cor?: string; escuro?: boolean; tamanho?: number
}) {
  const r = 70, c = Math.PI * r
  const frac = valor == null ? 0 : Math.max(0, Math.min(100, valor)) / 100
  const trilho = escuro ? 'rgba(216,200,214,.16)' : 'rgba(59,31,61,.12)'
  return (
    <div style={{ width: tamanho, textAlign: 'center' }}>
      <svg viewBox="0 0 160 90" width={tamanho} height={tamanho * 0.5625} aria-label={rotulo}>
        <path d="M10 80 A70 70 0 0 1 150 80" fill="none" stroke={trilho} strokeWidth={8} />
        <motion.path d="M10 80 A70 70 0 0 1 150 80" fill="none" stroke={cor} strokeWidth={8}
          strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - frac) }}
          transition={{ duration: 1.1, ease: EASE }} />
      </svg>
      <div className="serif" style={{ fontSize: tamanho * 0.22, lineHeight: 1, marginTop: -tamanho * 0.2, color: escuro ? 'var(--porc)' : 'var(--tinta)' }}>
        {valor == null ? '—' : `${Math.round(valor)}%`}
      </div>
      {rotulo && <div className="eyebrow" style={{ marginTop: 8, color: escuro ? 'var(--gelo-2)' : 'var(--tinta-2)' }}>{rotulo}</div>}
    </div>
  )
}

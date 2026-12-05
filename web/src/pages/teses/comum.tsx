import { motion } from 'motion/react'
import { suave } from '../../lib/motion'

export interface TeseResumo {
  id: string; nome: string; departamento: string; processos: number; valor_causa: number
  risco: Partial<Record<'alto' | 'medio' | 'baixo' | 'nao_estimavel', number>>; exito_medio: number | null
  jurimetria?: { casos: number; procedente: number; parcial: number; improcedente: number } | null; nova?: boolean
}

export const RISCOS = [
  { k: 'alto', rot: 'alto', cor: 'var(--ra)' }, { k: 'medio', rot: 'médio', cor: 'var(--rm)' },
  { k: 'baixo', rot: 'baixo', cor: 'var(--rb)' }, { k: 'nao_estimavel', rot: 'não estimável', cor: 'rgba(59,31,61,.16)' },
] as const
export const SENTIDOS = [
  { k: 'procedente', rot: 'Procedente', cor: 'var(--vinho)' }, { k: 'parcial', rot: 'Parcial', cor: 'var(--ameixa)' },
  { k: 'improcedente', rot: 'Improcedente', cor: 'var(--gelo)' },
] as const

/** Barra empilhada que cresce da esquerda em cascata. */
export function BarraEmpilhada({ partes, atraso = 0 }: { partes: { v: number; cor: string; rot: string }[]; atraso?: number }) {
  const total = partes.reduce((s, p) => s + p.v, 0) || 1
  return (
    <div className="ts-barra" role="img" aria-label={partes.map(p => `${p.rot}: ${p.v}`).join(', ')}>
      {partes.filter(p => p.v > 0).map((p, i) => (
        <motion.span key={p.rot} style={{ flex: `${p.v / total} 1 0`, background: p.cor }}
          initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={suave('lento', atraso + i * 0.06)} />
      ))}
    </div>
  )
}


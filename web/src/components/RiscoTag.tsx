import { corRisco, RISCO_ROTULO, type Risco } from '../lib/format'

/** Régua de risco: sempre ponto + rótulo escrito. Vermelho nunca vira superfície. */
export function RiscoTag({ risco, escuro = false }: { risco: Risco; escuro?: boolean }) {
  const cor = corRisco(risco, escuro)
  const vazio = risco === 'nao_estimavel'
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, color: escuro ? 'var(--gelo)' : 'var(--tinta)' }}>
      <span style={{ width: 8, height: 8, borderRadius: '50%', background: vazio ? 'transparent' : cor, border: `1.5px solid ${cor}` }} />
      {RISCO_ROTULO[risco]}
    </span>
  )
}

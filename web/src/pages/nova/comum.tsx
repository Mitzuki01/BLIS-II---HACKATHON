// Peças compartilhadas entre os passos da nova análise.
export type Perfil = 'aquisicao' | 'migracao'
export const PERFIL_ROTULO: Record<Perfil, string> = { aquisicao: 'Auditoria de aquisição', migracao: 'Migração de carteira' }

export const Seta = () => (
  <svg className="nv-seta" width="16" height="10" viewBox="0 0 16 10" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden><path d="M0 5h14M10 1l4 4-4 4" /></svg>
)

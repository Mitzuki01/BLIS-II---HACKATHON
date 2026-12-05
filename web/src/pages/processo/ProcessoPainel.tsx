// Placeholder: painel de aprofundamento (subagent "processo").
export default function ProcessoPainel({ cnj, onFechar }: { cnj: string; onFechar: () => void }) {
  return <div onClick={onFechar} style={{ position: 'fixed', inset: 0, background: 'rgba(28,14,27,.5)', zIndex: 50 }}><div style={{ position: 'absolute', right: 0, top: 0, bottom: 0, width: 660, background: '#fff', padding: 30 }}>{cnj}</div></div>
}

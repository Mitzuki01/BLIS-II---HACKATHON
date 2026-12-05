import { useEffect, useState } from 'react'
import type { Envelope } from './api'

/** useApi(() => api.teses(carteira), [carteira]) → { env, dados, erro, carregando } */
export function useApi<T>(fn: () => Promise<Envelope<T>>, deps: unknown[]) {
  const [env, setEnv] = useState<Envelope<T> | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [carregando, setCarregando] = useState(true)
  useEffect(() => {
    let vivo = true
    setCarregando(true); setErro(null)
    fn().then(e => vivo && setEnv(e)).catch(e => vivo && setErro(String(e))).finally(() => vivo && setCarregando(false))
    return () => { vivo = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return { env, dados: env?.dados ?? null, erro, carregando }
}

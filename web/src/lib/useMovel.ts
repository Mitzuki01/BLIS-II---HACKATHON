import { useEffect, useState } from 'react'

/** true abaixo de 768 px (celular): telas que dependem de layout absoluto trocam para lista empilhada */
export function useMovel(consulta = '(max-width: 767px)') {
  const [m, setM] = useState(() => typeof window !== 'undefined' && window.matchMedia(consulta).matches)
  useEffect(() => {
    const mq = window.matchMedia(consulta)
    const f = () => setM(mq.matches)
    f(); mq.addEventListener('change', f)
    return () => mq.removeEventListener('change', f)
  }, [consulta])
  return m
}

import { createContext, useContext } from 'react'

export interface ContextoApp {
  carteira: string | undefined          // id da carteira selecionada (undefined = todas)
  setCarteira: (id: string | undefined) => void
  abrirProcesso: (cnj: string) => void  // abre o painel de aprofundamento sobre qualquer tela
  oab: string                           // advogado "logado" na demo
}
export const Ctx = createContext<ContextoApp>(null as unknown as ContextoApp)
export const useApp = () => useContext(Ctx)

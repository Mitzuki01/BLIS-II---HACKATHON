// Carteira de exemplo (dados fictícios): 10 linhas de data/ficticio/planilha_anterior.csv, montadas em memória como File.
export const CSV_EXEMPLO = `Processo,Autor,Vara,Assunto,Valor da causa,Fase,Prognostico,Provisao (R$),Ultima atualizacao,Observacoes
2758018-21.2022.8.26.0100,Maria Souza Campos,2a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 15,000.00",conhecimento,possivel,"R$ 5,000.00",2026-11-20,juiza costuma fixar dano moral em 5k
3803326-56.2023.8.26.0100,Maria Souza Campos,2a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 22,000.00",conhecimento,provavel,"R$ 7,500.00",2026-11-20,juiza costuma fixar dano moral em 5k
4848634-91.2024.8.26.0100,Jose Ferreira Lima,2a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 18,000.00",conhecimento,remoto,"R$ 6,500.00",2026-11-20,juiza costuma fixar dano moral em 5k
5901861-10.2025.8.26.0100,Paula Regina Alves,5a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 25,000.00",conhecimento,60%,"R$ 9,000.00",2026-11-20,cliente autoriza acordo ate 3k nessa tese
6947169-58.2022.8.26.0100,Rita de Cassia Prado,5a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 20,000.00",sentenca,possivel,"R$ 7,000.00",2026-11-20,cliente autoriza acordo ate 3k nessa tese
7992477-93.2023.8.26.0100,Helio Martins,5a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 14,000.00",encerrado,provavel,"R$ 5,000.00",2026-11-20,acordo oferecido antes da sentenca; cliente recusou
9037785-31.2024.8.26.0100,Nadia Regina Falcao,5a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 30,000.00",conhecimento,possivel,"R$ 10,500.00",2026-11-20,cliente autoriza acordo ate 3k nessa tese
1083093-20.2025.8.26.0100,Sandra Bueno,5a Vara Civel do Foro Central,Inclusao indevida em cadastro de inadimplentes,"R$ 16,000.00",encerrado,possivel,"R$ 5,500.00",2026-11-20,acordo oferecido antes da sentenca; cliente recusou
2057130-45.2022.8.26.0100,Claudio Reis,7a Vara Civel do Foro Regional de Pinheiros,Inclusao indevida em cadastro de inadimplentes,"R$ 11,000.00",encerrado,remoto,"R$ 4,000.00",2026-11-20,acordo oferecido antes da sentenca; cliente recusou
3149952-63.2023.8.26.0100,Debora Anhaia,7a Vara Civel do Foro Regional de Pinheiros,Cobranca indevida no cartao da loja,"R$ 19,000.00",conhecimento,provavel,"R$ 6,500.00",2026-11-20,testemunha do autor e ex-empregado
`

export const arquivoExemplo = () => new File([CSV_EXEMPLO], 'carteira-exemplo.csv', { type: 'text/csv' })

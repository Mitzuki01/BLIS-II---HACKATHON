# Baliza · pitch de 4 minutos + 3 de perguntas

Roteiro montado sobre a régua de 100 pontos da banca:

| Critério | Pontos |
|---|---|
| Engenharia de contexto | 30 |
| Funcionamento e correção | 25 |
| Rastreabilidade e risco | 20 |
| Valor para a equipe | 15 |
| Pitch | 10 |

A banca pede que se comece pela dor.

## Roteiro (4:00)

| Tempo | Tela | Fala (essência) | Critério |
|---|---|---|---|
| 0:00–0:35 | Landing, seção perda visível × invisível | "Um escritório vai comprar uma carteira de 5.000 processos. Hoje alguém lê processo por processo: de 1 a 3 horas cada, ou seja, de 5 a 15 mil horas (premissa declarada). A classificação remota, possível ou provável do CPC 25 é feita à mão e decide provisão e escrow. O tempo poupado é o do associado que fazia a triagem; o erro que queremos evitar é comprar como 'possível' um processo que é 'provável'." | Valor (15) |
| 0:35–1:05 | Landing, seção "Como funciona" | "Baliza lê a carteira (planilha, zip, PDF, Basaltu), extrai cada campo com fonte e confiança, monta o grafo da carteira e sugere advogados da equipe pelo histórico na tese. O advogado consulta tudo no chat de IA que já usa, via MCP." | Contexto (30) |
| 1:05–1:50 | `/app/mapa` (Alfa) → cena "Rastreio" → clicar no cartão "Também aparece em: Beta" → cena "Litigância abusiva" | "Duas carteiras de escritórios diferentes. O grafo mostra que a mesma empresa, pela raiz do CNPJ, está nas duas. Aqui um advogado de MG representa 12 autores com a mesma petição: item 13 do Anexo A da Recomendação CNJ 159/2024. É indício para revisão, não prova." | Rastreabilidade (20) |
| 1:50–2:30 | Painel do processo: aba Proveniência, depois Jurimetria | "Cada número tem fonte: documento e página, ou linha da planilha, com a confiança. A regra extrai primeiro e a IA só entra quando a confiança fica abaixo de 80%; a saída dela passa pelo mesmo validador. A jurimetria desta tese é real, do TJSP via Basaltu: 92 mil sentenças de negativação, 2021 a 2024." | Rastreabilidade + Contexto |
| 2:30–3:20 | **Claude com o MCP conectado (ao vivo)** | Perguntar: "Quais processos de risco alto deram match comigo?", depois "A Alfa Distribuidora aparece em outra carteira?", depois "Aceite o caso X". "O advogado não sai do chat. Cada resposta traz a fonte e diz o que é fictício. Antes de citar jurisprudência, o modelo confere a citação no acervo do Basaltu (ferramenta `conferir_citacoes`)." | **Contexto (30)** |
| 3:20–3:50 | `docs/evidencia.md` (tabela) | "Dois testes, cada rodada com entrada, esperado, observado e fonte; 8 de 9 passaram. T1: rastreio e alertas, caso positivo e negativo. T2: extração de PDF com fonte e página e uma injeção de instrução ignorada. A rodada que falhou: reenviar o PDF cria carteira nova em vez de atualizar o processo. E no PDF ambíguo a IA escolheu um dos dois valores sem sinalizar o conflito. No eval de 20 PDFs, só regras acerta 78,1% dos campos; regras + IA, 99,4%, a US$ 4,07 por mil documentos." | Funcionamento (25) |
| 3:50–4:00 | — | "Limitações: carteiras e advogados fictícios (só a jurimetria do Basaltu é real); risco heurístico ainda não calibrado contra desfecho. O advogado revisa e assina." | Honestidade |

## Perguntas prováveis (3 min)

- **"Por que grafo e não planilha?"** A mesma empresa, a mesma parte ou o mesmo advogado aparecendo em carteiras de escritórios diferentes é uma pergunta de relação. Em Cypher ela é uma consulta; numa planilha seria um cruzamento manual.
- **"E se a IA errar?"** A IA só preenche campos com confiança baixa. O resultado passa pelo mesmo validador (o dígito do CNJ, por exemplo) e fica marcado como "IA" na proveniência. No eval, houve 1 erro com confiança alta em 160 campos, vindo da regra e não da IA (réu "União" contra "União (Fazenda Nacional)").
- **"LGPD?"** O CPF é guardado com HMAC, não em claro. Os dados de exemplo são fictícios. O Bedrock roda em us-east-1 (ponto em aberto para produção: região sa-east-1 ou inferência em território nacional).
- **"Como calcula a ganhabilidade?"** O resultado observado é comparado com o esperado pela jurimetria da tese. Ganhar um caso difícil vale mais. Um encolhimento bayesiano (k = 5) impede que 2 casos ganhos virem 100%. Inspirado em Mojon, Mahari e Lera, "Lawyer skill", Nature Computational Science (2025).
- **"Fine-tuning?"** Não fizemos, por falta de tempo. Medimos antes: o Haiku com o schema corrigido chegou a 99,4% no eval. O próximo passo seria usar o próprio eval mais o LeNER-Br para afinar um modelo menor.

## Bastidores (equipe)

Vídeo de backup:

1. Grave a tela em 1440×900, seguindo o roteiro acima, com narração.
2. Inclua obrigatoriamente o trecho do Claude com o MCP, com as 3 perguntas.
3. Exporte em MP4 com menos de 100 MB e deixe local e num link (Drive), porque o túnel pode cair.

Checklist antes do palco:

- [ ] `curl <url>/api/saude` responde `ok`
- [ ] MCP conectado no Claude (`/mcp/?k=demo-ana`), com as 3 perguntas testadas
- [ ] Credenciais AWS válidas (o Bedrock responde)
- [ ] Abas abertas: landing, `/app`, painel do processo, `docs/evidencia.md`
- [ ] Vídeo de backup no notebook

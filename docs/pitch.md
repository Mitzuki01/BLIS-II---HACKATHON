# Baliza · pitch de 4 minutos + 3 de perguntas

O pitch está montado sobre a régua de 100 pontos da banca:

| Critério | Pontos |
|---|---|
| Engenharia de contexto | 30 |
| Funcionamento e correção | 25 |
| Rastreabilidade e risco | 20 |
| Valor para a equipe | 15 |
| Pitch | 10 |

A regra da banca: **começar pela dor**.

## Roteiro (4:00)

| Tempo | Tela | Fala (essência) | Critério |
|---|---|---|---|
| 0:00–0:35 | Landing, seção perda visível × invisível | "Um escritório vai comprar uma carteira de 5.000 processos. Hoje alguém lê processo por processo: de 1 a 3 horas cada, ou seja, de 5 a 15 mil horas (premissa declarada). A classificação remota, possível ou provável do CPC 25 é feita à mão e decide provisão e escrow. Quem ganha tempo é o associado que triava; o erro que evitamos é comprar um 'possível' que na verdade é 'provável'." | Valor (15) |
| 0:35–1:05 | Landing, seção "Como funciona" | "Baliza lê a carteira (planilha, zip, PDF, Basaltu), extrai cada campo com fonte e confiança, monta a ontologia em grafo e sugere o advogado certo para cada caso. Tudo chega ao advogado dentro do chat de IA que ele já usa, via MCP." | Contexto (30) |
| 1:05–1:50 | `/app` grafo: cena "Rastreio entre carteiras", depois "Litigância abusiva" | "Duas carteiras de escritórios diferentes. O grafo mostra que a mesma empresa, pela raiz do CNPJ, está nas duas. Aqui um advogado de MG representa 12 autores com a mesma petição: item 13 do Anexo A da Recomendação CNJ 159/2024. É indício para revisão, não prova." | Rastreabilidade (20) |
| 1:50–2:30 | Painel do processo: aba Proveniência, depois Jurimetria | "Cada número tem fonte: documento e página, ou linha da planilha, com a confiança. A regra extrai primeiro e a IA só entra quando a confiança fica abaixo de 80%; a saída dela passa pelo mesmo validador. A jurimetria é real, do TJSP via Basaltu: 92 mil sentenças de negativação." | Rastreabilidade + Contexto |
| 2:30–3:20 | **Claude com o MCP conectado (ao vivo)** | Perguntar: "Quais processos de risco alto deram match comigo?", depois "A Alfa Distribuidora aparece em outra carteira?", depois "Aceite o caso X". "O advogado não sai do chat. A IA recebe só o que importa para a decisão, com a fonte, e não inventa jurisprudência: as citações são conferidas no acervo do Basaltu." | **Contexto (30)** |
| 3:20–3:50 | `docs/evidencia.md` (tabela) | "Dois testes, cada um com entrada, esperado, observado e fonte. T1: rastreio e alertas, com o caso positivo e o negativo. T2: extração de PDF com fonte e página, com o caso ambíguo indo para a IA e uma injeção de instrução ignorada. No eval de 20 PDFs, só regras acerta 78%; regras + IA acerta 99,4%, a US$ 4 por mil documentos." | Funcionamento (25) |
| 3:50–4:00 | — | "Limitações: carteiras e advogados fictícios (só a jurimetria do Basaltu é real); risco heurístico ainda não calibrado contra desfecho. O advogado revisa e assina." | Honestidade |

## Perguntas prováveis (3 min)

- **"Por que grafo e não planilha?"** A mesma empresa, a mesma parte ou o mesmo advogado aparecendo em carteiras de escritórios diferentes é uma pergunta de relação. Em Cypher ela é uma consulta; numa planilha seria um cruzamento manual.
- **"E se a IA errar?"** A IA só preenche campos com confiança baixa. O resultado passa pelo mesmo validador (o dígito do CNJ, por exemplo) e fica marcado como "IA" na proveniência. No eval, os erros com confiança alta foram 1 em 160 campos.
- **"LGPD?"** O CPF é guardado com HMAC, não em claro. Os dados de exemplo são fictícios. O Bedrock roda em us-east-1 (ponto em aberto para produção: região sa-east-1 ou inferência em território nacional).
- **"Como calcula a ganhabilidade?"** O resultado observado é comparado com o esperado pela jurimetria da tese. Ganhar um caso difícil vale mais. Há shrinkage bayesiano para que 2 casos ganhos não virem 100% (inspirado em Bradley-Terry, Nature Computational Science 2025).
- **"Fine-tuning?"** Não fizemos, por falta de tempo. Medimos primeiro: o Haiku com schema correto chegou a 99,4% no eval. O próximo passo seria usar o próprio eval mais o LeNER-Br para afinar um modelo menor.

## Vídeo de backup (gravar assim que a demo estiver estável)

1. Grave a tela em 1440×900, seguindo o roteiro acima, com narração.
2. Inclua obrigatoriamente o trecho do Claude com o MCP, com as 3 perguntas.
3. Exporte em MP4 com menos de 100 MB e deixe local e num link (Drive), porque o túnel pode cair.

## Checklist antes de subir no palco

- [ ] `curl <url>/api/saude` responde `ok`
- [ ] MCP conectado no Claude (`/mcp/?k=demo-ana`), com as 3 perguntas testadas
- [ ] Credenciais AWS válidas (o Bedrock responde)
- [ ] Abas abertas: landing, `/app`, painel do processo, `docs/evidencia.md`
- [ ] Vídeo de backup no notebook

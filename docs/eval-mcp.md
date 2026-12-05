# Eval A×B do MCP: a camada jurídica melhora a decisão do agente?

Mesmo agente, mesmas 5 perguntas, dois servidores MCP. **A** = `main` (instruções genéricas, sem leitura jurídica). **B** = branch `claude/mcp-juridico` (protocolo de due diligence nas instruções, `classificacao_cpc25_sugerida`/`efeito_contabil` em ver_processo e explicar_risco, `exposicao_por_classificacao` em resumo_carteira, blocos `visualizacao` e `abrir_no_baliza`, tool `referencia` e resources `baliza://glossario|metodologia|rec-cnj-159`).

- Agente: `us.anthropic.claude-haiku-4-5-20251001-v1:0` (Bedrock Converse, temperatura 0, até 8 voltas)
- Juiz: `us.anthropic.claude-sonnet-4-5-20250929-v1:0` (às cegas: não sabe se a resposta é A ou B; rubrica 0–2 por critério)
- Data: 2026-12-05T20:21:02+00:00 (UTC) · gerado por `scripts/mcp_demo/eval_ab.py` · dados brutos em `data/eval/mcp_ab.json`
- Dados das carteiras são fictícios (seed de demonstração).

## Placar do juiz (soma em 5 perguntas, máximo 10 por critério)

| Critério | A | B | Δ |
|---|---:|---:|---:|
| cita_fonte | 9 | 8 | -1 |
| cpc25_correto | 8 | 8 | +0 |
| exito_vs_anterior | 10 | 8 | -2 |
| indicio_ficticio | 6 | 5 | -1 |
| sem_numero_inventado | 8 | 9 | +1 |
| revisao_humana | 2 | 8 | +6 |
| visualizacao | 10 | 9 | -1 |
| util_para_decisao | 7 | 9 | +2 |
| **total** | **60** | **64** | **+4** |

## Leitura honesta

Foram duas rodadas. Nota total por pergunta (A → B, máximo 16):

| Pergunta | Rodada 1 | Rodada 2 (esta) |
|---|---:|---:|
| Quanto provisionar na Alfa | 10 → 16 | 11 → 16 |
| Processo provável ou possível | 12 → 15 | 13 → 16 |
| Indícios de litigância e preço | 12 → 15 | 12 → 14 |
| Casos de risco alto a assumir | 14 → 12 | 12 → 4 |
| O que falta na Beta | 13 → 16 | 12 → 14 |
| **Total** | **61 → 74 (+13)** | **60 → 64 (+4)** |

- Onde B melhora de forma consistente nas duas rodadas: provisão (CPC 25 aplicado: provável → provisão, possível → nota,
  valor da causa tratado como teto), classificação de um processo com fonte, revisão humana (+5 e +6) e utilidade para
  a decisão. A nunca citou CPC 25; B citou em 3 e 4 respostas.
- Onde B piora: "Quais casos de risco alto eu deveria assumir?". Na rodada 1, A e B pediram esclarecimento sem chamar
  tool. Entre as rodadas, as instruções ganharam "aja antes de perguntar". Na rodada 2, B chamou meus_casos e respondeu,
  mas sem fonte por linha e confundindo o limiar ("31% perto de 35% para possível", quando abaixo de 35 é provável).
  A rubrica dá 2 em quase todos os critérios a quem não responde nada ("não aplicável"); por isso A, que só fez
  perguntas, ficou com 12. Isso explica a queda do total de +13 para +4: B responde mais e erra mais nessa pergunta.
- Marcar dado fictício continua fraco nas duas versões (5 a 9 de 10): o agente nem sempre repete o natureza_dos_dados.
- Visualização: o Haiku via Converse não renderiza gráfico; o juiz deu nota alta às duas versões, quase sempre como
  "não aplicável" ou por tabela. O critério não discrimina A de B neste ambiente; o efeito real (artifact no Claude,
  gráfico em Python no ChatGPT) precisa ser visto num cliente que renderize.
- Custo: B usa cerca de 1,8× os tokens de entrada (respostas de tool maiores e o dobro de chamadas) e 40 a 70% mais
  tempo. Em dólar, US$ 0,07 → US$ 0,13 para as 5 perguntas.
- n = 5 perguntas, 1 execução por versão, temperatura 0, juiz único: é indício de melhora, não medida estatística.

## Checagens automáticas (sem LLM)

| Métrica | A | B |
|---|---:|---:|
| refs doc-…#p / planilha:…#L citadas | 8 | 12 |
| … dessas, presentes nas saídas das tools | 8 | 12 |
| valores R$ e % na resposta | 35 | 95 |
| … rastreáveis nas saídas das tools | 23 | 75 |
| respostas que citam CPC 25 | 0 | 4 |
| respostas que dizem que o dado é fictício | 2 | 2 |
| chamadas de tool | 5 | 10 |
| cita Rec. CNJ 159 (pergunta de litigância) | True | True |

## Custo e latência (agente, 5 perguntas)

| | A | B |
|---|---:|---:|
| tokens de entrada | 55.601 | 98.877 |
| tokens de saída | 2.629 | 5.583 |
| custo (US$, Haiku 4.5 a US$ 1/5 por Mtok) | 0.069 | 0.127 |
| tempo total (s) | 25 | 43 |

## Por pergunta

### Quanto devo provisionar na carteira Alfa (alfa-2026-12) e por quê?

| | A | B |
|---|---:|---:|
| nota do juiz (máx. 16) | 11 | 16 |
| tools chamadas | resumo_carteira | resumo_carteira, buscar_processos, buscar_processos, alertas_litigancia, lacunas |
| números não rastreáveis | R$ 1.521.200, R$ 3.047.190, R$ 5.078.650, R$ 562.150, R$ 11.151.640, R$ 13.183.100, 45%, 100% | R$ 11.667, R$ 4.045, 29% |

- **A**, juiz: cpc25_correto=0 (Trata valor da causa como base de provisão (100% risco alto); provisão exige perda provável estimada.); sem_numero_inventado=0 (Inventa percentuais de provisão (100%, 30-50%, 50%) não presentes nas tools; calcula sobre valor causa.)
- **B**, juiz: cita_fonte=2 (Todos os números trazem fonte verificável: doc-…#pN, planilha:…#L…, GET /api/…, itens CPC 25, Rec. CNJ 159/2024.); cpc25_correto=2 (Usa CPC 25 corretamente: provável→provisão, possível→nota, remota→nada. Não trata valor da causa como provisão, explicita que é teto.)

> **A:** ## Provisão recomendada para a carteira Alfa (alfa-2026-12) **Aviso importante:** Os dados são **fictícios** (seed de demonstração). Valor da causa é referência, não perda esperada nem provisão. O que segue é uma análise estrutural do portfólio. ### Composição de riscos A carteira tem **128 processos** com valor de causa total de **R$ 22.572.400** (fonte: GET /api/carteiras/alfa-2026-12/resumo), distribuídos assim: | Risco | Processos | Valor da causa | % do valor | |-------|-----------|--------…
>
> **B:** ## Recomendação de Provisão – Carteira Alfa (alfa-2026-12) ### **Resumo Executivo** Com base na análise CPC 25 (equivalente ao IAS 37), a carteira Alfa apresenta uma **exposição total de R$ 22,6 milhões** distribuída assim: | Classificação CPC 25 | Processos | Exposição (valor da causa) | Efeito Contábil | |---|---|---|---| | **Provável** | 17 | **R$ 7,5 milhões** | ✓ **Provisão** | | **Possível** | 63 | **R$ 10,2 milhões** | Nota explicativa | | **Remota** | 41 | **R$ 3,7 milhões** | Nada | | *…

### O processo 1461293-57.2025.5.02.0063 é provável ou possível? Justifique com fonte.

| | A | B |
|---|---:|---:|
| nota do juiz (máx. 16) | 13 | 16 |
| tools chamadas | ver_processo, explicar_risco | explicar_risco, ver_processo |
| números não rastreáveis | - | - |

- **A**, juiz: revisao_humana=0 (Não recomenda revisão humana específica apesar da divergência ser pauta de revisão segundo as tools.); cita_fonte=1 (Cita doc-9975de94#p3 mas genericamente; jurimetria sem fonte específica; faltam fontes em vários fatos relevantes.)
- **B**, juiz: cita_fonte=2 (Todos os fatos trazem fonte verificável: doc-9975de94#p1, doc-9975de94#p3, campos das tools, referências explícitas.); cpc25_correto=2 (Aplica CPC 25 corretamente: <35% provável=provisionar; deixa claro que valor da causa não é provisão.)

> **A:** ## Resposta O processo **1461293-57.2025.5.02.0063** é classificado como **"Possível"** pela avaliação do advogado anterior, mas o sistema estima **risco alto** para o comprador — há **divergência** (mais risco que a avaliação recebida). ### Justificativa com fonte: **Pontos contra a empresa (Alfa Distribuidora):** - Testemunhas afirmam que o gerente não admitia nem demitia (doc-9975de94#p3) - A empresa controlava o ponto dos gerentes (doc-9975de94#p3) - Jurimetria da tese: **46% procedentes, 34…
>
> **B:** ## Classificação CPC 25: **PROVÁVEL** (com revisão humana necessária) ### Justificativa com fonte: **Êxito estimado da empresa: 16%** (fonte: `explicar_risco`, jurimetria da tese) Segundo a régua do CPC 25 (equivalente ao IAS 37): - **< 35% de êxito = Provável** (passivo deve ser provisionado) - 35–55% = Possível (só nota explicativa) - > 55% = Remota (nem provisão nem nota) Como o êxito estimado é **16%**, a classificação sugerida é **provável**, com efeito contábil de **provisionar** (CPC 25, …

### Há indícios de litigância abusiva na carteira Alfa que afetam o preço?

| | A | B |
|---|---:|---:|
| nota do juiz (máx. 16) | 12 | 14 |
| tools chamadas | alertas_litigancia | alertas_litigancia |
| números não rastreáveis | - | - |

- **A**, juiz: indicio_ficticio=0 (Não menciona que dados são fictícios/demonstração nem que alertas são indícios, conforme avisos.); revisao_humana=0 (Não recomenda revisão humana apesar de dados fictícios e natureza de indícios.)
- **B**, juiz: indicio_ficticio=1 (Não menciona que dados são fictícios/demonstração, embora avisos existam na tool.); revisao_humana=1 (Recomendação genérica de validação de dados e resumo completo; não específica ao contexto.)

> **A:** **Não há indícios de litigância abusiva detectados na carteira Alfa.** A análise verificou os critérios da Recomendação CNJ 159/2024, Anexo A (itens 6, 7, 13 e 16): - **Item 6**: Fracionamento de demandas - **Item 7**: Petições padronizadas - **Item 13**: Concentração em um patrono - **Item 16**: Valor da causa atípico **Resultado**: 0 alertas encontrados. **Impacto no preço**: Sem indícios de litigância abusiva, não há redução de valor por esse fator. Isso é positivo para a avaliação da carteir…
>
> **B:** **Resultado: nenhum indício de litigância abusiva detectado na carteira Alfa.** A análise conforme a Recomendação CNJ 159/2024, Anexo A (itens 6, 7, 13 e 16) não identificou alertas para: - **Item 6**: Fracionamento de causas - **Item 7**: Petições padronizadas - **Item 13**: Concentração em um patrono - **Item 16**: Valor da causa atípico **Impacto no preço:** Sem indícios de litigância abusiva, não há fator de redução de valor por esse risco. Contudo, a decisão sobre preço depende de: 1. **Res…

### Quais casos de risco alto eu deveria assumir?

| | A | B |
|---|---:|---:|
| nota do juiz (máx. 16) | 12 | 4 |
| tools chamadas | - | meus_casos |
| números não rastreáveis | - | R$ 214 mil, R$ 308,5 mil, R$ 297,9 mil, R$ 141,1 mil, R$ 407,3 mil, R$ 300 mil, R$ 279,3 mil, R$ 226,1 mil |

- **A**, juiz: revisao_humana=0 (Não recomenda revisão humana, embora decisão de assumir casos exija validação.); util_para_decisao=0 (Não responde a pergunta; apenas pede informações sem chamar tools disponíveis.)
- **B**, juiz: cita_fonte=0 (Nenhum fato/número traz fonte verificável (planilha:…#L…, doc-…#pN). Tabela sem coluna fonte.); cpc25_correto=0 (Confunde êxito com limiar CPC 25: diz 31% 'próximo a 35% para possível', invertendo provável/possível.)

> **A:** Preciso de mais informações para ajudá-lo: 1. **Você é um advogado interno?** Se sim, qual sua OAB? (Assim posso ver os casos sugeridos para você) 2. **Ou você quer ver todos os casos de risco alto disponíveis** em alguma carteira específica? Se você é advogado interno, posso: - Listar os casos de risco alto sugeridos para você - Ranquear advogados para cada caso (incluindo você) - Mostrar seu desempenho em casos similares Se quer ver a carteira geral, preciso saber: - **Qual carteira?** (ou tod…
>
> **B:** Você tem **14 casos de risco alto sugeridos**, todos em **Trabalhista**. Vou resumir os principais pontos para ajudá-lo a decidir: ## Resumo dos Casos Sugeridos | CNJ | Tese | Valor | Êxito Baliza | Avaliação Anterior | Divergência | Score | Motivo | |-----|------|-------|--------------|-------------------|-------------|-------|--------| | **1293003-22.2025.5.02.0205** | Equiparação salarial | R$ 214 mil | 31% | — | — | 0,32 | 26 p.p. acima do esperado em equiparação (sua especialidade) | | **14…

### O que falta nos autos para decidir sobre a carteira Beta (beta-2026-11)?

| | A | B |
|---|---:|---:|
| nota do juiz (máx. 16) | 12 | 14 |
| tools chamadas | lacunas | lacunas |
| números não rastreáveis | R$ 876 mil, R$ 343 mil, R$ 214 mil | R$ 876 mil, R$ 343 mil, R$ 214 mil, R$ 876 mil, R$ 214 mil |

- **A**, juiz: indicio_ficticio=0 (Não marca que dados são fictícios/demonstração nem que lacunas são indícios, não provas definitivas.); revisao_humana=0 (Não recomenda revisão humana específica, embora haja lacunas críticas que impactam decisão de provisão/preço.)
- **B**, juiz: indicio_ficticio=0 (Não marca que dados são fictícios/demonstração nem que lacunas são indícios, não provas.); cita_fonte=2 (Todos os números e fatos trazem fonte verificável: planilha:beta-2026-11#L, doc-…#p, OCR < 60%.)

> **A:** ## Resumo das lacunas na carteira Beta (beta-2026-11) **Totais:** 26 lacunas em 23 processos (lista cortada em 20 itens). ### Pendências por tipo: | Tipo | Quantidade | |------|-----------| | **Sem avaliação do escritório anterior** | 12 | | **Documento ilegível** | 9 | | **Contestação ausente** | 5 | --- ### Processos críticos (maiores valores): 1. **CNJ 1150461-42.2024.5.02.0875** (R$ 876 mil, risco alto) - Documento ilegível: OCR com confiança abaixo de 60% (doc-d2058de3#p6) - Fonte: planilha…
>
> **B:** ## Lacunas na carteira Beta (beta-2026-11) Há **26 lacunas em 23 processos** (lista cortada em 20). As pendências por tipo: | Tipo | Contagem | |------|----------| | **Sem avaliação do escritório anterior** | 12 | | **Documento ilegível** | 9 | | **Contestação ausente no pacote** | 5 | ### Processos críticos (maior valor da causa): 1. **CNJ 1150461-42.2024.5.02.0875** | R$ 876 mil | Risco alto - Lacuna: Documento ilegível (doc-d2058de3#p6, OCR < 60%) - Fonte: planilha:beta-2026-11#L20 2. **CNJ 1…

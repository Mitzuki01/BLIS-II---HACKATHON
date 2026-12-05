---
titulo: "Baliza · 09 · concorrentes (produto A, riscos; produto B, transição)"
descricao: "Tudo o que o Baliza sabe sobre concorrentes até 05/dez/2026, para o time de desenvolvimento: no produto A (estimativa de risco de contingências, M&A e provisão) e no produto B (Baliza Transição, migração de carteira com cérebro). Por fornecedor, o que anuncia e o que não aparece; a matriz dos diferenciais; as referências de engenharia de contexto; o que é commodity e o que precisa ser construído bem; as 12 perguntas de comparação. Fontes públicas, quase todas de fornecedor, sem auditoria."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
fontes: ["[[contingencias-judiciais-ma-mapa-de-mercado]] (13/nov)", "[[concorrentes-por-que-baliza]] (conferência de 03/dez)", "[[baliza-fabio-floh-ehts]] (03/dez)", "[[baliza-migracao-de-carteira]] (05/dez)", "Guia e palestras do BLIS II (05/dez)"]
tags: [baliza, transicao, dev, concorrencia, mercado]
---

# Baliza · concorrentes

## Como ler este documento

- **Fontes:** páginas públicas lidas em três rodadas (13/nov, 03/dez e 05/dez). Quase tudo é material do próprio fornecedor. "Anuncia" quer dizer que o fornecedor diz ter: ninguém do time contratou, viu demo privada ou mediu.
- **"Nada encontrado"** significa que não achamos anúncio público, e não que a função não exista.
- Nenhum número de fornecedor foi auditado.
- **Para que serve ao dev:** saber o que já é commodity (não gastar tempo competindo aí) e o que precisa ser construído com cuidado, porque é onde o Baliza se diferencia (seção 5).

---

## 1. Produto A · estimativa de risco de contingências (M&A e provisão)

### 1.1 Núcleo analítico: sobreposição alta

| Fornecedor | O que anuncia | O que não aparece | Leitura |
|---|---|---|---|
| **Looplex** | Avaliação probabilística por pedido, por processo e por carteira, com evidência e revisão humana. **Está no roadmap do 1º tri/2027**, numa proposta pública ao TCU | Comparação com a avaliação do advogado; conversa por processo | **A ameaça mais próxima** em desenho. Acompanhar |
| **Finch** | Gestão de contingências: decisões, êxito, desembolsos, política de contingenciamento, jurimetria em massa. Case próprio: excesso de provisão de R$ 3 mi, 11 mil processos em 20 dias | Segunda opinião estruturada contra o advogado; método por especialista | Concorre no problema econômico (provisão). Aponta excesso de provisão, o que é o mais perto da nossa comparação |
| **Deep Legal (Starian)** | Jurimetria de carteira, Predição Cível com probabilidades | Comparação; evidência por processo | Benchmark de estimativa |
| **Neoway Legal (B3)** | Ganho ou perda, valor provável em caso de perda, planejamento | Idem | Não é só dado: tem estimativa |
| **Kurier** | Analytics, K-IA (assistente), probabilidade de êxito, API | Comparação; separar tendência histórica de avaliação individual | Benchmark e possível canal; tem conversa parcial (K-IA) |
| **AlphaJuris** (lançado em jul/2026) | Probabilidade de êxito "científica": DataJud mais histórico do escritório, com inferência bayesiana | Não confronta: estima do zero. Mira o escritório pequeno, não a carteira de M&A | O mais parecido em método de probabilidade |
| **EHTS · Predict** | Provisão, custo de carregamento e cenário de acordo **processo a processo**, com uma operação de BPO (gente lendo) e seguro garantia. Comprador: o CFO. Desde 2013 | Pesquisa por tese; conversa por processo; produto de M&A | Adjacente: forte em revisão de provisão no balanço. Declara o mesmo limite ético que nós (entrega dado e risco; quem decide é quem assina) |
| **Deep / Legal AI** | Previsões cíveis e trabalhistas, score de propensão | — | Marca distinta da Deep Legal |
| **Turivius** | Jurisprudência, extração e **jurimetria por tese** | Produto de carteira | Fonte de comparáveis e possível parceira |

### 1.2 Diligência, dados e gestão (encostam no produto A)

| Empresa | Oferta pública | Relação com o Baliza |
|---|---|---|
| Kronoos | Dossiê de compliance, API | Aprofundamento depois de identificar os processos |
| upLexis | upMiner, FoxyIA (análise de peças), APIs | Objeção provável: "já fazemos com a FoxyIA" |
| Benner | Gestão jurídica com IA e jurimetria | Revisão extraordinária em compra e venda |
| Escavador | API processual, resumo por IA | Infraestrutura de dados; o Baliza seria a camada analítica |
| Starian / Projuris | Gestão jurídica, analytics, consolidação (dona de Projuris, Deep Legal e Oystr) | Estratégica: pode empacotar tudo |
| Jusbrasil / Digesto | Dados, APIs, IA (MinutaIA em 2026) | Distribuição e dados |
| Thomson Reuters | Legal One Analytics, módulo de contingências | Posterior |
| Docket, Netrin | Documental, due diligence, risco de terceiro | Casos materiais |
| BigDataCorp | APIs e datasets | Insumo |
| Linkana, idwall | Background check | Distante |

### 1.3 Globais

| Empresa | O que faz | Leitura |
|---|---|---|
| **Harvey** | Diligência e memorando de riscos para M&A; Vault (acervo aplicado a tarefas jurídicas) | Pode absorver o orçamento do escritório. Segundo o Rafael, hoje é o que o mercado usa, "quando muito", junto com a planilha |
| **Legora** | **Tabular Review**: uma linha por documento, uma coluna por pergunta, fonte por célula. Comprou a empresa que criou o método. Parceria com o Cescon Barrieu no Brasil | Substituto na parte documental e na interface. É a referência de UX para "fonte por achado" |

### 1.4 Matriz dos diferenciais (conferência de 03/dez)

| | 1. Confronta com a avaliação do advogado | 2. Pesquisa por tese (custo cai com volume) | 3. Método escrito por especialista da área | 4. Conversa com cada processo da carteira |
|---|---|---|---|---|
| **Baliza** | sim | sim | sim | sim |
| Looplex | nada encontrado (revisão só no roadmap) | nada encontrado | árvore de decisão para conteúdo, não para critério de risco | nada encontrado |
| Finch | em parte (aponta excesso de provisão) | em parte (jurimetria em massa) | nada encontrado | nada encontrado |
| AlphaJuris | não (estima do zero) | em parte (estatística por área e tribunal) | nada encontrado | nada encontrado |
| EHTS Predict | em parte (revisa provisão para o CFO) | nada encontrado | nada encontrado | nada encontrado |
| Harvey e Legora | não | não | não | em parte (conversa e grade de documentos, voltadas a contratos) |
| Deep Legal, Kurier, Neoway | nada além da estimativa de êxito | nada encontrado | nada encontrado | Kurier em parte (K-IA) |

**Conclusão do produto A:** estimar a chance de êxito **não é novidade**. Ninguém anuncia a coluna 1 inteira: estimar **sem olhar** a avaliação do advogado e depois mostrar onde diverge, com a evidência. Frase do pitch: "o único que junta as quatro colunas para a carteira que troca de mãos".

**Sinais de consolidação:** Starian (Projuris, Deep Legal, Oystr), Jusbrasil (Digesto), upLexis, B3 (Neoway), Thomson Reuters (Casetext). Um grande pode empacotar o mesmo produto para o mesmo comprador, então especialização de uso não protege sozinha.

---

## 2. Produto B · Baliza Transição (migração de carteira com cérebro)

| Quem | O que faz na migração | Lê autos com IA | Risco ou êxito | Compara com o escritório anterior | Base de conhecimento |
|---|---|---|---|---|---|
| **Cria.AI** (grupo Preâmbulo) | Página dedicada à "migração de carteiras": leitura integral e extração orientada por processo, resumo estruturado, prazos e audiências da carteira inteira, campos definidos pelo escritório, saída para sistema de gestão, planilha ou relatório. Diz ter absorvido **mais de 400 mil processos**; cases: FMR Advocacia (1.200 h economizadas), Pellon & Associados, Mascarenhas Barbosa (230 mil processos ativos). Foco: contencioso de massa. Também gera peças "com estilo e precedentes do escritório" | **sim** | não aparece | não aparece | não aparece |
| **Preâmbulo · CPJ-3C** | Software de gestão: migração de dados, monitoramento retroativo de publicações, alertas, workflow, parametrização de campos. Diz gerir mais de 50% das carteiras do Banco do Brasil; case de 200 mil processos | só na classificação de publicações | não | não | não |
| **Finch** | Guia de troca de sistema em ondas (casos novos, depois prazos, depois gestão) com dois sistemas em paralelo; gestão de contingência contínua | não na migração | sim, como gestão contínua, não na troca | não | não |
| **Legal One, Projuris, ADVBOX, Astrea, AdvPlan** | Troca de software jurídico: importar CNJ e OABs, rodar em paralelo por um ciclo de prazos | não | Legal One e Projuris têm contingência contínua | não | não |
| **Pact · Analytics 360** | Artigo de 31/08/2026: diagnóstico, saneamento, auditoria e enriquecimento da base; defende preservar o histórico de risco (CPC 25) e o significado dos campos na troca | não | como princípio | como princípio | como princípio |
| **Harvey, Legora, Clio** (lá fora) | Ferramentas genéricas: cofre de documentos, revisão tabular, resumo de caso para passagem de bastão. Nenhum produto empacotado de transição de carteira | sim | não empacotado | não | o cofre do escritório |

**Conclusão do produto B:**

1. **A metade operacional já existe e tem escala:** ler autos na migração, extrair campos, levantar prazos. A Cria.AI faz isso com cases grandes. Competir na leitura é perder.
2. **O espaço livre está acima da extração:** carteira conferida entre fontes, com regra explícita; risco revisado lado a lado com a avaliação do anterior; agrupamento por tese; e o **cérebro** com fonte por campo, vigência, histórico e lacunas, que o escritório liga à IA que já usa.
3. **Risco de cópia:** a Cria.AI já tem os autos lidos e já gera peças com o estilo do escritório. Somar risco e uma base é um passo curto para ela. A vantagem precisa estar no método de risco confrontado, na conciliação com regra e na qualidade do cérebro (fonte, vigência, lacuna, MCP).

---

## 3. Referências de engenharia de contexto (citadas no BLIS II)

| Referência | O que é | Por que importa |
|---|---|---|
| **Strattum** | Startup brasileira de engenharia de contexto: o "cérebro da companhia" sobre Salesforce, HubSpot, Databricks, Drive e SharePoint | Referência de como recortar um company brain |
| **Legora Tabular Review** | Coluna por pergunta, fonte por célula, 10 mil documentos sem abrir um por um | O modelo da nossa extração (`05` §3) |
| **Harvey Vault** | Acervo aplicado a tarefas jurídicas | O modelo da trilha 2 do guia |
| **Databricks, Microsoft, Google, Neo4j** | Plataformas no gráfico de portabilidade semântica × expressividade ontológica mostrado na palestra | Não existe uma solução única. O nosso caminho (Markdown, índice e MCP) maximiza a portabilidade |

## 4. O que já é commodity (não gastar tempo competindo aqui)

- Upload, OCR, resumo por IA e chat sobre documento.
- Extração de campos de autos e de prazos.
- Tabela com duas colunas de avaliação e relatório gerado por IA.
- Base de jurisprudência sozinha: Jusbrasil, Kurier, Escavador e Turivius têm bases grandes.

## 5. O que precisa ser construído com cuidado (onde o Baliza se diferencia)

1. **Estimativa sem ancoragem e comparação honesta:** o modelo não vê a avaliação do anterior; a comparação só acontece quando as escalas são comparáveis; e há "não estimável" com o motivo.
2. **Fonte por campo e "lacuna em vez de chute":** é o que separa o cérebro de um resumo.
3. **Conciliação com regra declarada:** casado, provável, sem par e conflito, cada um com o motivo.
4. **Agrupamento por tese:** custo menor no volume, e a ficha de tese como ativo do escritório.
5. **Vigência e histórico:** uma movimentação nova muda só o que afeta, com o antes e o depois.
6. **Portabilidade:** MCP e um pacote que funciona na IA que o escritório já usa, sem prender o escritório a nós.
7. **Método examinável:** evento, perspectiva, data de corte, versão do método e revisor registrados.

## 6. As 12 perguntas para comparar qualquer fornecedor

1. Lê os autos, só a movimentação, ou os dois? Que peças havia?
2. A chance é de qual evento, para qual parte, em qual horizonte?
3. É frequência histórica, score ou probabilidade individual? Como se avalia?
4. Mostra a evidência de cada conclusão?
5. Os comparáveis consideram matéria, fase, fatos e virada de entendimento?
6. Pedidos múltiplos, acordo e resultado parcial têm tratamento próprio?
7. A avaliação original fica preservada ao lado da revisão?
8. Sabe não estimar e dizer por quê?
9. Exporta para a diligência, com registro de alterações?
10. É produto contratável hoje, ou customização e roadmap?
11. Qual a cobertura efetiva do tribunal, com prazo, volume e preço para a mesma carteira?
12. Entrega por integração? Em que condições?

Lembrete de método: concordar com o advogado mede alinhamento, não acurácia. Discordar não prova erro dele.

## 7. Fontes públicas

- [Cria.AI, migração de carteiras](https://criaai.app.br/migracao-de-carteiras/)
- [Preâmbulo, carteira de processos](https://preambulo.com.br/blog/carteira-de-processos/)
- [Pact, mudança de sistema jurídico](https://pactbr.com/analytics/mudanca-sistema-juridico-inteligencia-historica/)
- [Finch, trocar de software jurídico](https://www.finchsolucoes.com.br/blog-finch/trocar-de-software-juridico-quando-e-como-migrar)
- [AdvPlan, trocar de software](https://advplan.com.br/como-trocar-de-software-juridico)
- [Monitor Mercantil, case Finch](https://monitormercantil.com.br/excesso-de-provisionamento-em-acoes-gera-prejuizos/)
- [Estado de Minas, AlphaJuris](https://www.em.com.br/networking-e-negocios/2026/07/amp/7465130-alphajuris-leva-jurimetria-cientifica-para-a-advocacia-brasileira.html)
- [Looplex, proposta ao TCU](https://sites.tcu.gov.br/etec/docs/Looplex-proposta-de-projeto-publica.pdf)
- [Legora, litígio](https://legora.com/solutions/litigation) e [Legora com o Cescon Barrieu](https://legora.com/newsroom/cescon-barrieu-partners-with-legora)
- [Harvey, litigation management](https://www.harvey.ai/en-US/blog/litigation-management-software)
- [Clio, resumo de caso por IA](https://www.clio.com/resources/ai-for-lawyers/ai-case-summary/)

---
titulo: "Baliza Transição · 01 · PRD"
descricao: "Documento de requisitos do Baliza Transição (05/dez/2026): problema, usuários, histórias, escopo do MVP, fora de escopo, critérios de aceite, os dois testes exigidos pelo guia do BLIS II e as métricas."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, prd]
---

# Baliza Transição · PRD

## 1. Problema

Quando uma empresa troca de escritório, o escritório que recebe a carteira herda dados soltos:

- uma planilha do escritório anterior, com notas em texto livre e avaliações de risco em formatos misturados;
- os autos em PDF;
- os e-mails da transição;
- o que está no tribunal.

As três fontes não batem. O número do processo vem com um dígito trocado, um processo está na planilha e não no tribunal, outro já foi encerrado mas consta como ativo.

**Quem sofre:** o coordenador do contencioso do escritório que recebe a carteira.
**Quando trava:** nas primeiras duas semanas, quando ele precisa saber o que existe, o que é urgente e quanto vale cada caso.
**Quanto custa errar:** prazo perdido (revelia, recurso deserto), audiência sem preposto, provisão errada informada ao cliente e semanas de associados conferindo planilha.

E mesmo quando a conferência termina, o conhecimento do escritório anterior se perde: por que provisionou assim, que tese funciona naquele juízo, o que o cliente autoriza.

## 2. Usuários

| Usuário | O que quer |
|---|---|
| Coordenador do contencioso (quem recebe) | Saber o que herdou, o que é urgente e qual é o plano |
| Advogado responsável pelo caso | Abrir um processo e ter tudo com a fonte: partes, decisões, notas do anterior e risco |
| Sócio | A visão da carteira: risco total, teses e casos estratégicos |
| A IA do escritório | Consultar o cérebro e receber só o que se aplica, com a evidência |

## 3. Histórias do MVP

1. Como coordenador, subo a planilha do anterior, os autos e o export do tribunal e recebo a **carteira conferida**: o mesmo processo nas três fontes, os pares prováveis com o motivo, e o que ficou sem par.
2. Como coordenador, vejo as **urgências**: prazo em curso, audiência nos próximos 15 dias, procuração faltando.
3. Como advogado, abro a **ficha do processo**: partes e advogados, juízo, fase, cronologia de decisões, pedidos e valores, notas do anterior, documentos presentes e faltantes, e o risco do Baliza ao lado da avaliação do anterior. Cada informação traz a fonte.
4. Como sócio, vejo as **teses**: os processos agrupados por tese, com a taxa de êxito desta carteira, a jurisprudência possível e a jurimetria.
5. Como qualquer pessoa do escritório, pergunto à **minha IA** (via MCP ou pelo pacote) coisas como "quais processos da tese de negativação estão com audiência este mês?" e recebo a resposta com a fonte.
6. Quando uma **movimentação nova** entra, só o que ela afeta muda (a ficha, a urgência e a tese), e o histórico fica guardado.

## 4. Escopo do MVP (hoje)

**Entra:**
- Carteira conferida (reconciliação entre a planilha, os autos e os metadados).
- Fichas de processo, parte, juízo, decisão, nota do anterior, documento e lacuna.
- Teses, com o agrupamento e a taxa de êxito na carteira.
- Risco do Baliza: estimativa heurística percentual, comparação com o anterior, jurimetria (sobre a base fictícia) e jurisprudência possível.
- Documentos faltantes e urgências.
- Plano de 90 dias, em versão simples: a lista ordenada por prazo, depois risco, depois valor.
- Servidor MCP somente leitura, mais um pacote Markdown para baixar.
- Uma tela de demonstração.

**Fica fora (depois):**
- Login e vários clientes.
- Integração com sistemas de gestão jurídica.
- Tribunal ao vivo e cálculo de prazo.
- Estilo e formatação das peças (mimetismo).
- Política do cliente com alçada de acordo.
- Leitura de e-mail real.

## 5. Critérios de aceite (do guia do BLIS II)

1. **Dor real**, com usuário e tarefa definidos (seção 1).
2. **Contexto ligado à IA**: pelo menos duas entradas relevantes (a planilha do anterior e os autos mais os metadados), com uma **regra explícita** de ligação. Exemplo: "este registro da planilha é o mesmo processo deste andamento porque o número normalizado bate, ou porque partes e vara batem". A IA consome a camada durante a execução, pelo MCP.
3. **Evidência e dois testes**, cada um com entrada, resultado esperado, resultado observado e fonte verificável. O que for simulado precisa estar identificado.

## 6. Os dois testes da demo

| Teste | Entrada | Esperado |
|---|---|---|
| **T1 · caso normal** | A carteira de 40 processos é processada | Os pares casados, os 2 prováveis e os 2 sem par aparecem com o motivo; a urgência da audiência em 10 dias aparece; a IA responde "quais as urgências?" com a fonte |
| **T2 · muda uma entrada** | Entra no fluxo do tribunal uma sentença de procedência no processo P-17 | Só o P-17 muda: a fase vai para sentença, o prazo de recurso vira urgência, o risco é recalculado e a taxa da tese dele é atualizada; os outros 39 ficam iguais; o histórico mostra o antes e o depois |
| **T3 · reserva (armadilha)** | Entra uma decisão com número quase igual ao do P-08, mas com outras partes | Nada muda no P-08; a decisão vira "vínculo duvidoso, revisar" |

## 7. Métricas

- Percentual de processos casados automaticamente e precisão do casamento.
- Urgências encontradas que a planilha do anterior não mostrava.
- Fração de campos do cérebro com fonte (meta: 100%).
- Fração de respostas da IA com fonte e sem afirmação sem lastro, nos testes.
- Tempo de processamento da carteira (40 processos).

## 8. O que dizer na banca como limitação real

A estimativa é heurística, ainda não calibrada contra desfechos reais. Os dados são fictícios. A conferência ainda não lida com homônimos sem número de processo.

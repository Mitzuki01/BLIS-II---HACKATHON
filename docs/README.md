# BLIS-II---HACKATHON

**Baliza Transição** — quando uma empresa troca de escritório, quem recebe a carteira não herda uma planilha e uma pilha de PDFs: recebe a carteira dentro de um **cérebro estruturado**, que se liga à IA que o escritório já usa.

## O que o MVP faz

- **Carteira conferida**: conciliação entre a planilha do escritório anterior, os autos e os metadados do tribunal — com **regra declarada** (casado / provável / sem par / conflito) e o motivo de cada resultado.
- **Fichas com fonte por campo**: cada valor factual aponta a origem (`doc-id#pN`, `planilha#Lnn`, `tribunal#mov-id`). Campo sem fonte fica nulo e vira **lacuna**.
- **Urgências**: prazo em curso, audiência em ≤15 dias, procuração faltando — com fonte.
- **Teses**: processos agrupados pela questão, taxa de desfecho na carteira (sempre com n), jurimetria e jurisprudência **marcadas como simuladas**.
- **Risco do Baliza (v0)**: estimativa heurística de perda para o cliente, em múltiplos de 5, **sem ancoragem** (não vê o prognóstico do anterior); `não estimável` quando falta suporte. A avaliação do anterior é **preservada como veio**, exibida lado a lado, sem conversão.
- **Plano de 90 dias**: ordenado por prazo → risco → valor.
- **Testes T2 e T3**: entrada de sentença no P-17 muda só o que ela afeta (com histórico); decisão quase-homônima ao P-08 vira "vínculo duvidoso, revisar".
- **Cérebro & IA**: formato Markdown + índice JSON, servido por MCP somente leitura (7 ferramentas).

## Regras inegociáveis (docs 00–08)

Fonte em tudo · lacuna em vez de chute · avaliação do anterior preservada · jurisprudência nunca inventada · só dados fictícios · texto dos autos é dado, não instrução · credenciais fora do código.

## Como rodar

```bash
python3 -m http.server 8000
# abra http://localhost:8000
```

Sem dependências — `index.html` único. Dados persistidos em `localStorage`; botão "↺ restaurar dados da demo" na página Demo reseta.

## Marca

Aubergine `#3B1F3D` / fundo `#1C0E1B` · porcelana `#F4F1F3` · champanhe `#D2BE8C`. Instrument Serif, DM Sans, DM Mono.

## Spec

Documentos `00`–`08` nesta pasta são a especificação (PRD, ontologia do cérebro, arquitetura, dados fictícios, pipeline e risco, integração MCP, plano do dia, prompts).

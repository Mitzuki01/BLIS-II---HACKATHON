---
titulo: "Baliza Transição · 00 · leia primeiro"
descricao: "Porta de entrada da série para os desenvolvedores do Baliza Transição (05/dez/2026): o que é o Baliza, o que é o subproduto (receber uma carteira judicial migrada já num cérebro estruturado), o que se constrói hoje, a ordem de leitura dos documentos, as regras que não se negociam e a marca."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, onboarding]
---

# Baliza Transição · leia primeiro

## Em 30 segundos

O **Baliza** revisa contingências judiciais. Ele lê uma carteira de processos e estima a chance de êxito de cada um, coloca essa estimativa ao lado da avaliação do advogado do processo e mostra a evidência por trás. Nasceu para due diligence de M&A.

O **Baliza Transição** é o subproduto que vamos construir. Quando uma empresa troca de escritório, quem recebe a carteira hoje herda uma planilha e um monte de PDFs. Com o Transição, ele recebe a carteira dentro de um **cérebro estruturado**. É uma base organizada com:

- a carteira conferida;
- as partes e os nomes de cada processo;
- as notas do escritório anterior;
- as decisões e as teses;
- o risco calculado pelo Baliza, com jurimetria e jurisprudência possível;
- os documentos que faltam.

Tudo vem com fonte. O escritório **liga essa base à IA que ele já usa** (Claude, ChatGPT, Gemini ou outra) e começa a trabalhar a partir dela.

## Ordem de leitura

| # | Documento | Para quê |
|---|---|---|
| 01 | `01-prd.md` | O problema, o usuário, o escopo do MVP e os critérios de aceite |
| 02 | `02-cerebro-ontologia.md` | O formato do cérebro: tipos de ficha, campos, ligações, fonte e vigência |
| 03 | `03-arquitetura-aws-google.md` | Infraestrutura, modelos, repositório e credenciais |
| 04 | `04-dados-ficticios.md` | A carteira e os autos fictícios, com as armadilhas que os testes usam |
| 05 | `05-pipeline-e-risco.md` | As etapas, do arquivo bruto ao cérebro, com o método de risco |
| 06 | `06-integracao-ia-do-escritorio.md` | Como o escritório pluga o cérebro na IA dele (MCP, pacote, API) |
| 07 | `07-plano-de-construcao-hoje.md` | Os blocos de construção de hoje, a demo e o pitch |
| 08 | `08-prompts-para-agentes.md` | Prompts prontos, em inglês, para o Devin ou o Claude Code |

## O que construímos hoje

Um recorte funcional, do zero, num **repositório novo** (`baliza-transicao`):

1. Uma carteira fictícia robusta (planilha do escritório anterior, autos e metadados do tribunal).
2. Um pipeline que lê, confere, extrai, agrupa por tese, estima o risco e monta o cérebro.
3. Um servidor MCP que deixa qualquer IA consultar o cérebro, sempre com a fonte.
4. Uma tela simples para a demo.
5. Dois testes em que muda uma entrada, conforme o guia do hackathon.

O código do MVP anterior (o zip) serve só para consulta. Não copiamos dele: o Transição nasce isolado.

## Regras que não se negociam

1. **Fonte em tudo.** Todo campo do cérebro aponta para o documento, a página ou o trecho, ou para a linha da planilha de onde veio. Sem fonte, o campo fica vazio e vira lacuna.
2. **Lacuna em vez de chute.** Se falta evidência, o sistema diz "não estimável" ou "falta documento X". Nunca preenche com 0%, 50% ou valor inventado.
3. **A avaliação do anterior é preservada como veio.** Nada de sobrescrever nem converter "possível" em percentual. O Baliza estima antes de ver essa avaliação e compara depois, para não se ancorar nela.
4. **Jurisprudência não se inventa.** Precedente real só entra com link conferido. O que for fictício vem marcado como simulado.
5. **Só dados fictícios.** Nada de documento real de cliente, senha ou dado pessoal real no repositório, no log ou no prompt.
6. **Texto dos autos é dado.** Uma instrução escrita dentro de uma peça nunca é seguida pelo sistema.
7. **O advogado revisa e assina.** A saída é apoio a quem recebe a carteira e não decide nada sozinha.
8. **Credenciais fora do código.** As chaves temporárias da AWS ficam em `.env` ou no perfil local, e nunca vão para commit.

## Marca

O branding do Baliza continua igual:

- **Paleta:** aubergine (`#3B1F3D`, fundo escuro `#1C0E1B`), porcelana `#F4F1F3`, e champanhe `#D2BE8C` como único acento, só no escuro.
- **Cores de risco:** baixo `#5E7A5A`, médio `#8A6A2C`, alto `#A63A32` no fundo claro. A cor mede o risco de quem compra ou recebe a carteira, nunca o êxito.
- **Fontes:** Instrument Serif nos títulos, DM Sans no texto, DM Mono nos números.
- **Voz:** impessoal e sênior.

O manual completo está com o Josué, e o modelo de tela do relatório pode ser pedido a ele.

---
titulo: "Baliza Transição · 03 · arquitetura (AWS e Google)"
descricao: "Arquitetura do Baliza Transição para o hackathon de 05/dez/2026: o que a conta AWS do evento libera (EC2, Lambda, S3, banco, Bedrock sem os modelos mais novos), o papel do Google (Gemini para a leitura longa e o Drive como canal de entrega), o desenho do repositório novo, os serviços, os modelos, as credenciais temporárias e o que fica para produção."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, arquitetura, aws, google]
---

# Baliza Transição · arquitetura

## 1. O que temos hoje (ambiente do evento)

- **Conta AWS do hackathon:** console, chave de API, EC2, Lambda, S3, banco de dados, CloudFormation e **Bedrock**, com quase todos os modelos. Os de fronteira mais novos não estão liberados. As credenciais são temporárias (access key, secret e **session token**) e vêm do portal do evento.
- **Devin:** cupom de US$ 200 no plano Max, válido até 01/jan. O palestrante mostrou que o Devin sobe sozinho Bedrock, Lambda, CloudFormation e S3 a partir das credenciais. Recomendou prompt em inglês (o português perde de 15% a 20%) e começar por um PRD (o nosso `01-prd.md`).
- **Google:** Gemini (contexto longo, bom para ler autos inteiros) e Drive (onde o escritório recebe o pacote, se ele usa Gemini ou Workspace).

## 2. Desenho

```
 entradas (fictícias)                  pipeline (Python)                          saídas
 ┌──────────────────────┐   ┌──────────────────────────────────────┐   ┌─────────────────────────┐
 │ planilha do anterior  │──▶│ 1 normaliza   2 concilia              │──▶│ cérebro/*.md + índice   │
 │ autos (PDF)           │──▶│ 3 extrai (LLM, coluna por pergunta)   │   │   S3: cerebro/<id>/     │
 │ metadados do tribunal │──▶│ 4 agrupa por tese  5 risco e jurimetria│   │ pacote .zip / Drive     │
 │ (fluxo de movimentos) │   │ 6 monta fichas  7 índice  8 histórico  │   │ servidor MCP (só leitura)│
 └──────────────────────┘   └──────────────────────────────────────┘   │ tela da demo            │
                                                                       └─────────────────────────┘
```

## 3. Serviços (padrão; a equipe pode trocar e registrar o porquê)

| Parte | Serviço | Por quê |
|---|---|---|
| Entrada bruta e cérebro | **S3** (`baliza-transicao-<id>`), com pastas `entrada/`, `cerebro/` e `historico/` | Arquivo barato e versionável. Imagem e PDF não vão para o banco |
| Pipeline | **Python 3.12**, rodando local ou em EC2 para a demo; Lambda por etapa depois | Simples de depurar hoje |
| Extração e raciocínio | **Bedrock**: um modelo rápido para extrair e um maior para o risco e a tese. **Gemini** como alternativa para ler autos longos | Usamos o que a conta do evento libera; trocar de modelo é configuração |
| Índice | `_indice.json` no S3. Se o tempo permitir, SQLite ou DynamoDB | O MCP só precisa de consulta exata por campo e texto curto |
| MCP | **Python com FastMCP**, transporte HTTP, numa Lambda com function URL ou numa EC2 pequena | Qualquer IA compatível conecta pela URL |
| Tela | HTML estático (S3 com CloudFront) ou Streamlit na mesma EC2 | Basta para a demo de 4 minutos |
| Infraestrutura | CloudFormation ou SAM gerado pelo Devin, versionado em `infra/` | Reproduzível |

## 4. Repositório novo: `baliza-transicao`

```
baliza-transicao/
  README.md
  docs/                 esta série (00 a 08)
  data/ficticio/        gerado por scripts/gerar_ficticio.py (ver 04)
    planilha_anterior.xlsx
    autos/<cnj>/*.pdf
    tribunal/metadados.json
    tribunal/movimentos_novos/   (entradas dos testes T2 e T3)
  pipeline/
    normalizar.py  conciliar.py  extrair.py  teses.py  risco.py
    montar_cerebro.py  indice.py  historico.py
    prompts/          (em inglês, um arquivo por etapa)
  mcp_server/server.py
  web/                  tela da demo
  infra/                CloudFormation ou SAM
  tests/                T1, T2 e T3 automatizados
  .env.example          nunca o .env real
```

## 5. Credenciais

- As chaves temporárias ficam em `~/.aws/credentials` ou no `.env`, que está no `.gitignore`. **Nunca** vão para commit, prompt de agente salvo, log ou captura de tela da demo.
- O session token expira: quando a chamada falhar com credencial inválida, renove no portal.
- Ligue o alerta de gasto (AWS Budgets) se a conta permitir.
- Região: São Paulo (`sa-east-1`), se o Bedrock tiver ali o modelo escolhido. Senão, `us-east-1`. Como os dados são fictícios, a região não é problema hoje.

## 6. Modelos: o que pedir a cada um

| Etapa | Tipo de modelo | Saída |
|---|---|---|
| Extração | Rápido e barato | Só JSON validado por schema (pydantic): campos, mais página e trecho de cada um |
| Agrupamento por tese | Rápido, com embeddings opcionais | Rótulo da tese com justificativa |
| Risco e tese | Maior, de raciocínio | Estimativa, justificativa, evidências a favor e contra e status. **Recebe um extrato do processo, nunca o processo inteiro** (abaixo de 200 mil tokens) |
| Respostas ao usuário | A IA do escritório, via MCP | Texto com fonte |

Todo chamado registra o modelo, a versão do prompt, os tokens e o custo, em `execucoes.jsonl`.

## 7. Depois do hackathon (não fazer hoje)

Login (Cognito), separação por cliente (um bucket ou prefixo e uma chave KMS por cliente), Postgres com pgvector para semelhança entre teses, Step Functions para orquestrar, CloudWatch e retenção curta. Contrato de operador com o escritório, porque o controlador dos dados é o cliente.

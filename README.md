# Baliza Transição — MVP (BLIS II Hackathon)

Quando uma empresa troca de escritório, quem recebe a carteira herda planilha + PDFs que não batem. O Baliza Transição entrega a carteira dentro de um **cérebro estruturado** (Markdown + frontmatter + índice JSON), com fonte por campo, que a IA do escritório consulta.

## Stack

| Camada | Tecnologia | Papel |
|---|---|---|
| Pipeline | **Python 3** (stdlib pura) | gera dados fictícios, normaliza, concilia, extrai, calcula risco Baliza v0 e monta o cérebro (`cerebro/`) |
| Backend | **Java 21 + Spring Boot 3** | lê `cerebro/_indice.json` e expõe API REST; T2/T3 chamam o Python via processo |
| Frontend | **React 18 + Vite** | SPA consumindo a API; build servido pelo próprio Spring Boot |

## Como rodar

```bash
# 1. Pipeline: gera dados fictícios e monta o cérebro
cd pipeline && python3 run_all.py

# 2. Backend + front empacotado (porta 8080)
cd ../backend && mvn package -DskipTests
java -jar target/transicao-0.0.1.jar
# abra http://localhost:8080
```

Desenvolvimento do front: `cd frontend && npm install && npm run dev` (Vite em :5173 com proxy `/api` → :8080). Para re-empacotar: `npm run build && cp -r dist/* ../backend/src/main/resources/static/`.

## API

`GET /api/resumo · /api/processos · /api/processos/{id} · /api/conciliacao · /api/urgencias · /api/lacunas · /api/teses · /api/plano · /api/historico`
`POST /api/demo/t2 · /api/demo/t3` → invoca `pipeline/incremental.py`

## Critérios da spec (docs/00–08)

- **Conciliação com regra declarada**: casado / provável / sem_par / conflito, com motivo e fontes dos dois lados. Gabarito: 36 casados, 2 prováveis, 1 sem par, 1 conflito.
- **Fonte por campo**: `doc-id#pN`, `planilha#Lnn`, `tribunal#mov-id`. Sem fonte → nulo + lacuna.
- **Risco Baliza v0**: heurística em múltiplos de 5, sem ancoragem no prognóstico do anterior; `não estimável` quando falta suporte. Anterior preservado verbatim, lado a lado.
- **Testes**: T1 (carteira processada), T2 (sentença no P-17 → só ele muda, antes/depois + `_historico/`), T3 (quase-P-08 → vínculo duvidoso).
- **Segurança**: injeção de instrução nos autos detectada e descartada; jurisprudência marcada `simulado`; 100% dados fictícios (CNJs com DV real mod-97; CPF/CNPJ/OAB inválidos de propósito).

## Estrutura

```
pipeline/    gerar_ficticio.py · pipeline.py (7 etapas) · incremental.py · run_all.py
data/        ficticio/ (planilha, autos, tribunal, gabarito) + processado/
cerebro/     varejo-aurora/ — fichas .md, LEIA-PRIMEIRO, _indice.json, _historico/
backend/     Spring Boot — CerebroService lê _indice.json; ApiController expõe /api/*
frontend/    React + Vite (build → backend/.../static/)
docs/        especificação 00–08
```
# BLIS-II---HACKATHON

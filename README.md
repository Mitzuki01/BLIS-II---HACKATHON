# Baliza · BLIS II

**Dor.** Quem compra uma carteira de processos (M&A) ou a recebe de outro escritório herda uma planilha, PDFs e a classificação de risco de quem a montou. Conferir processo por processo leva de 1 a 3 horas cada (premissa declarada em [docs/fundamentacao.md](docs/fundamentacao.md)), e a classificação remoto/possível/provável do CPC 25 define provisão e escrow.

**O que faz.**
- Extrai de planilha e PDF os campos de cada processo (CNJ, valor da causa, partes, OAB, vara, tese) com fonte (`documento#página` ou `planilha#linha`) e confiança. Regras primeiro; a IA (Claude Haiku 4.5 no Bedrock) só preenche campo com confiança abaixo de 0,8, e a saída passa pelo mesmo validador. Campo sem fonte fica como lacuna.
- Monta um grafo (Neo4j) de carteiras, processos, partes, advogados e teses. Com ele, rastreia a mesma empresa (raiz do CNPJ) entre carteiras de escritórios diferentes e aponta indícios de litigância abusiva (Rec. CNJ 159/2024, Anexo A, itens 6, 7, 13 e 16). Indício, não prova.
- Estima o risco para o comprador por tese e mostra, ao lado, a avaliação do escritório anterior como veio.
- Sugere advogado da equipe por histórico na tese e entrega tudo ao chat de IA do escritório por um servidor MCP (21 ferramentas).

**Demo.** https://baliza.gztfnhm8ksw2c.us-east-1.cs.amazonlightsail.com · MCP: `https://baliza.gztfnhm8ksw2c.us-east-1.cs.amazonlightsail.com/mcp/?k=demo-ana`
(Claude Code: `claude mcp add --transport http baliza "<URL do MCP>"`; claude.ai: Settings → Connectors → Add custom connector.)

**Rodar.**
```bash
make setup && cp .env.example .env   # sem Neo4j/AWS: BALIZA_BACKEND=memory lê data/seed/*.json
make dev                              # API em :8000 (docs em /docs, MCP em /mcp/?k=demo-ana)
cd web && npm ci && npm run dev       # front (proxy para :8000)
make test
# ou tudo numa imagem: docker build -t baliza . && docker run -p 8000:8000 --env-file .env baliza
```

**Evidência.** [docs/evidencia.md](docs/evidencia.md) (dois testes, 8 de 9 rodadas passaram, falha registrada) · [docs/eval.md](docs/eval.md) (extração em 20 PDFs: só regras 78,1%, regras + IA 99,4%) · [docs/ontologia.md](docs/ontologia.md) (grafo e revisão jurídica) · [docs/conversa-mcp.md](docs/conversa-mcp.md) (conversa real com o MCP) · [docs/pitch.md](docs/pitch.md).

**O que é simulado.** Carteiras, escritórios, empresas, partes e advogados são fictícios (`scripts/seed/`). A jurimetria por tese é fictícia, exceto os blocos vindos do Basaltu (TJSP/DataJud, reais). Os PDFs dos testes são sintéticos. Os tokens MCP `demo-ana` e `demo-bruno` são de demonstração. O risco é heurístico e não foi calibrado contra desfecho real. Extração, Bedrock, Neo4j e MCP rodam de verdade.

Código: contratos em `baliza/contracts.py`, serviços (API e MCP) em `baliza/services/`, ontologia em `baliza/graph/schema.cypher`, ingestão em `baliza/ingest/`, front em `web/`.

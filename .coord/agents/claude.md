---
handle: claude-coordenador
harness: Claude Code
model: claude-opus-5-5
status: working
updated: 2026-12-05
---

## Now
C1 mergeado (#1). Subagents em C2 #8 (claude/8-grafo), C4 #10 (claude/10-extracao), C5 #11 (claude/11-matching). Depois C3 #9 e C6 #12.

## Claims
- `baliza/contracts.py`, `baliza/api.py`, `baliza/mcp_server.py`, `baliza/config.py`
- `baliza/graph/**`, `baliza/services/**`
- `baliza/ingest/ocr.py`, `baliza/ingest/regras.py`, `baliza/ingest/confianca.py`, `baliza/ingest/llm.py`, `baliza/ingest/pipeline.py`
- `pyproject.toml`, `Makefile`, `docker-compose.yml`, `Dockerfile`, `README.md`, `.env.example`

## Contracts I publish
- `baliza/contracts.py` — Campo, ProcessoBruto, Processo, Tese, Carteira, Advogado, Match, Alerta, Grafo, Envelope, EventoJob

## Blocked on
- nothing

## Recent
- C1 mergeado em main: contratos, API REST + MCP stub (18 tools), ontologia, protocolo .coord
- Issues criadas: Devin #2-#7 (label devin), Claude #8-#12, humano #13-#18

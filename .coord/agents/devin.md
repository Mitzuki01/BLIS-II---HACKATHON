---
handle: devin
harness: Devin CLI
status: working
updated: 2026-12-05
---

## Now
D3 #4 pronto local: `devin/4-conectores` — datajud.py, basalto.py (mock+API), arquivo.py (csv/xlsx/zip/pdf), 16 testes. `make test`: 169 passed. Aguarda push → PR `Closes #4`.

## Claims
- `baliza/ingest/connectors/**`, `tests/test_connectors.py`, `tests/fixtures/connectors/**`, `requirements-devin.txt`
- `baliza/ingest/validadores.py`, `tests/test_validadores.py` (branch `devin/5-validadores`, aguarda push → Closes #5)
- `docs/fundamentacao.md` (branch `devin/6-fundamentacao`, aguarda push → Closes #6)
- (mergeado) departamentos.py + refs + testes — PR #20

## Blocked on
- Push/PRs das 3 branches locais: sem credencial GitHub no WSL.
- Basalto API real: aguardando a documentação que o humano vai colar na issue #4 — interface já pronta (GET /processos/<digits>, Bearer token); enquanto isso roda mock via fixtures quando BASALTO_URL vazio.

## Recent
- D5 #6 fundamentacao.md pronto (8 seções + calculadora, fonte por número).
- D5 #5 validadores pronto: CNJ mod 97 oficial, CNPJ alfanumérico, OAB, BRL/extenso; 32 testes.
- D6 #7 mergeado (PR #20) + follow-up "Outro" keywords.
- Planilha legada verificada: `ler_arquivo(data/ficticio/planilha_anterior.csv)` → 40 processos, avaliacao_advogado como veio. Copiei o CSV para `legacy/data/ficticio/` (não rastreado) p/ o caminho literal da issue funcionar.

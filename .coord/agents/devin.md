---
handle: devin
harness: Devin CLI
status: working
updated: 2026-12-05
---

## Now
D5 #5 pronto na branch `devin/5-validadores` (32 testes novos; `make test`: 101 passed). Commit local aguarda push → PR `Closes #5`.

## Claims
- `baliza/ingest/validadores.py`
- `tests/test_validadores.py`
- `requirements-devin.txt` (só meu; vazio — só stdlib)
- (já entregues) `baliza/ingest/departamentos.py`, `data/ref/*.json`, `tests/test_departamentos.py`

## Blocked on
- Push/PR desta branch: sem credencial GitHub local (WSL). O push dos branches anteriores saiu pelo lado Windows.

## Recent
- D6 #7 mergeado (PR #20). Follow-up `devin/7-palavras-outro` (Outro 8→12 keywords) já está no remote; merge fica com quem abre os PRs.
- Fix D6 no rebase: keyword "réu" removida (marcava toda petição como Penal).
- Setup via `uv venv --seed` (python3.14 sem ensurepip).

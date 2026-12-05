---
handle: devin
harness: Devin CLI
status: working
updated: 2026-12-05
---

## Now
D6 #7 pronto na branch `devin/7-departamentos` (16 testes novos, `make test` verde: 24 passed). Aguardando push para abrir o PR.

## Claims
- `baliza/ingest/departamentos.py`
- `data/ref/tpu_ramos.json`, `data/ref/palavras_departamento.json`
- `tests/test_departamentos.py`
- `requirements-devin.txt` (só meu; não criado — nenhuma dependência nova foi preciso)

## Blocked on
- Push/PR: sem credencial GitHub nesta máquina (sem gh, sem SSH, sem PAT). Commit local pronto; aguardo token ou push do usuário.

## Recent
- D6 #7 implementado: cascata desportivo-J5 → segmento J → TPU (código/nome) → palavras-chave → nulo p/ C4.
- tpu_ramos.json com códigos oficiais do SGT (dpj.cnj.jus.br/sgt/api/v1.0/assuntos.csv): 22 raízes nível 1 + Família (5626) e Empresas (9616), nível 2 sob CIVIL.
- Setup com `uv` (`uv venv --seed .venv`), porque python3.14 do WSL não tem ensurepip; comandos manuais equivalentes ao `make setup`.

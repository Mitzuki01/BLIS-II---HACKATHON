PY ?= .venv/bin/python
.PHONY: setup dev test seed load mcp-inspect

setup:
	python3 -m venv .venv && .venv/bin/pip install -q -e '.[dev]' && ([ -f requirements-devin.txt ] && .venv/bin/pip install -q -r requirements-devin.txt || true)

dev:
	$(PY) -m uvicorn baliza.api:app --reload --port 8000

test:
	$(PY) -m pytest -q

seed:
	$(PY) -m scripts.seed.gerar

load:
	$(PY) -m baliza.graph.carga

mcp-inspect:
	npx @modelcontextprotocol/inspector

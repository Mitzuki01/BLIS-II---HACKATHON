"""Configuração por variáveis de ambiente (.env). Credenciais nunca no código."""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"


def env(nome: str, padrao: str | None = None) -> str | None:
    return os.environ.get(nome, padrao)


BACKEND = env("BALIZA_BACKEND", "memory")  # memory | neo4j
NEO4J_URI = env("NEO4J_URI")
NEO4J_USER = env("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = env("NEO4J_PASSWORD")
NEO4J_DATABASE = env("NEO4J_DATABASE", "neo4j")
# segredo do HMAC-SHA256 que pseudonimiza CPF nas chaves do grafo (LGPD art. 6º III, art. 46). Produção: Secrets Manager.
HMAC_KEY = env("BALIZA_HMAC_KEY") or "baliza-dev-hmac-troque-em-producao"

AWS_REGION = env("AWS_REGION", "us-east-1")
S3_BUCKET = env("BALIZA_S3_BUCKET")
BEDROCK_MODEL = env("BALIZA_BEDROCK_MODEL", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
CONFIANCA_MIN = float(env("BALIZA_CONFIANCA_MIN", "0.8"))

BASALTO_URL = env("BASALTO_URL")
BASALTO_TOKEN = env("BASALTO_TOKEN")
DATAJUD_KEY = env("DATAJUD_API_KEY")

# token do MCP → OAB do advogado (só demo; produção = OAuth 2.1)
MCP_TOKENS = dict(
    par.split(":", 1) for par in (env("BALIZA_MCP_TOKENS", "demo-ana:SP100001,demo-bruno:SP100002") or "").split(",") if ":" in par
)

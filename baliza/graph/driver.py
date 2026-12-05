"""Driver Neo4j singleton (Aura ou local) e aplicação do schema."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from baliza import config

SCHEMA = Path(__file__).with_name("schema.cypher")
_driver = None


def driver():
    global _driver
    if _driver is None:
        from neo4j import GraphDatabase

        if not config.NEO4J_URI:
            raise RuntimeError("NEO4J_URI não configurado (BALIZA_BACKEND=neo4j exige NEO4J_URI/NEO4J_PASSWORD).")
        _driver = GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD))
    return _driver


def fechar() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def _executar(cypher: str, params: dict):
    """Transação auto-commit numa sessão curta: 1 ida e volta ao servidor. `execute_query` abre BEGIN/RUN/COMMIT
    (2 idas e voltas, ~0,4 s no Aura a partir do Brasil); toda consulta daqui é uma instrução só e idempotente,
    então a auto-commit basta. Uma nova tentativa em falha transitória de conexão."""
    from neo4j.exceptions import ServiceUnavailable, SessionExpired

    for tentativa in (1, 2):
        try:
            with driver().session(database=config.NEO4J_DATABASE) as s:
                return list(s.run(cypher, params))
        except (ServiceUnavailable, SessionExpired):
            if tentativa == 2:
                raise
    return []  # pragma: no cover


def run(cypher: str, **params: Any) -> list[dict]:
    return [r.data() for r in _executar(cypher, params)]


def run_raw(cypher: str, **params: Any):
    """Devolve os Records crus (para Node/Relationship)."""
    return _executar(cypher, params)


def statements(texto: Optional[str] = None) -> list[str]:
    texto = texto if texto is not None else SCHEMA.read_text(encoding="utf-8")
    limpo = "\n".join(l for l in texto.splitlines() if not l.strip().startswith("//"))
    return [s.strip() for s in limpo.split(";") if s.strip()]


def aplicar_schema() -> int:
    sts = statements()
    for s in sts:
        run(s)
    return len(sts)

"""C2: grafo, rastreio entre carteiras e alertas Rec. CNJ 159 — backend memory sempre; Neo4j se houver local.

Neo4j de teste: NEO4J_TEST_URI (padrão bolt://localhost:7687) / NEO4J_TEST_PASSWORD (padrão baliza-local).
Nunca usa NEO4J_URI do .env (Aura): o teste APAGA o banco antes de carregar.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from baliza import config
from baliza.services import catalogo, seed

MINI = Path(__file__).parent / "fixtures" / "seed_mini"


@pytest.fixture(autouse=True)
def seed_mini(monkeypatch):
    monkeypatch.setenv("BALIZA_SEED_DIR", str(MINI))
    seed.carregar.cache_clear()
    yield
    seed.carregar.cache_clear()


@pytest.fixture
def memory(monkeypatch):
    monkeypatch.setattr(config, "BACKEND", "memory")


@pytest.fixture(scope="module")
def neo4j_local():
    uri = os.environ.get("NEO4J_TEST_URI", "bolt://localhost:7687")
    pwd = os.environ.get("NEO4J_TEST_PASSWORD", "baliza-local")
    try:
        from neo4j import GraphDatabase

        with GraphDatabase.driver(uri, auth=("neo4j", pwd)) as d:
            d.verify_connectivity()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Neo4j local indisponível ({e.__class__.__name__})")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "NEO4J_URI", uri)
    mp.setattr(config, "NEO4J_USER", "neo4j")
    mp.setattr(config, "NEO4J_PASSWORD", pwd)
    mp.setattr(config, "NEO4J_DATABASE", "neo4j")
    mp.setattr(config, "BACKEND", "neo4j")
    mp.setenv("BALIZA_SEED_DIR", str(MINI))
    seed.carregar.cache_clear()
    from baliza.graph import carga, driver

    driver.fechar()
    resumo = carga.carregar(limpar=True)
    carga.carregar()  # idempotente
    yield resumo
    driver.fechar()
    mp.undo()


def _verifica_rastreio(dados):
    alvo = next(r for r in dados if r["grupo"] == "11222333")
    assert {c["id"] for c in alvo["carteiras"]} == {"alfa-mini", "beta-mini"}
    assert alvo["multi_escritorio"] and len(alvo["escritorios"]) == 2
    assert len(alvo["processos"]) == 12  # 3 da Alfa + 9 da filial na Beta


def _verifica_alertas(dados):
    por = {}
    for a in dados:
        por.setdefault(a["regra"], []).append(a)
    a13 = por["rec159-A13"][0]
    assert "MG999001" in a13["titulo"] and len(a13["processos"]) == 9 and a13["gravidade"] == "alta"
    assert "item 13" in a13["descricao"] and "OAB/MG" in a13["descricao"]
    assert len(por["rec159-A6"][0]["processos"]) == 3
    assert len(por["rec159-A7"][0]["processos"]) == 9
    assert len(por["rec159-A16"][0]["processos"]) == 1


# ---------------------------------------------------------------- memory
def test_memory_rastreio_raiz_cnpj(memory):
    _verifica_rastreio(catalogo.rastrear_entidade("11.222.333").dados)


def test_memory_rastreio_oab_e_nome(memory):
    assert catalogo.rastrear_entidade("MG999001").dados[0]["tipo"] == "Advogado"
    assert catalogo.rastrear_entidade("fracionado").dados[0]["entidade"] == "J. R. Fracionado"


def test_memory_alertas(memory):
    _verifica_alertas(catalogo.alertas_litigancia().dados)
    assert catalogo.alertas_litigancia("alfa-mini").dados == []


def test_memory_grafo_e_foco(memory):
    g = catalogo.grafo().dados
    tipos = {n["tipo"] for n in g["nos"]}
    assert {"Carteira", "Escritorio", "Empresa", "GrupoEconomico", "Processo", "Tese", "Advogado", "Alerta"} <= tipos
    ids = {n["id"] for n in g["nos"]}
    assert all(a["origem"] in ids and a["destino"] in ids for a in g["arestas"])
    f = catalogo.grafo(foco="a:MG999001").dados
    assert len(f["nos"]) < len(g["nos"]) and any(n["id"] == "a:MG999001" for n in f["nos"])


# ---------------------------------------------------------------- neo4j
def test_neo4j_carga(neo4j_local):
    from baliza.graph.driver import run

    assert neo4j_local["processos"] == 15
    assert run("MATCH (p:Processo) RETURN count(p) AS n")[0]["n"] == 15
    assert run("MATCH (g:GrupoEconomico {raiz:'11222333'})<-[:DO_GRUPO]-(e) RETURN count(e) AS n")[0]["n"] == 2
    assert run("MATCH (:Advogado {interno:true})-[:ATUOU_EM]->(h:CasoHistorico) RETURN count(h) AS n")[0]["n"] == 2


def test_neo4j_rastreio(neo4j_local):
    _verifica_rastreio(catalogo.rastrear_entidade("11222333").dados)
    assert catalogo.rastrear_entidade("Fracionado").dados[0]["tipo"] == "Pessoa"
    assert catalogo.rastrear_entidade("MG999001").dados[0]["processos"]


def test_neo4j_alertas_gravados(neo4j_local):
    from baliza.graph.driver import run

    _verifica_alertas(catalogo.alertas_litigancia().dados)
    n = run("MATCH (:Alerta {regra:'rec159-A13'})-[:ENVOLVE]->(p:Processo) RETURN count(p) AS n")[0]["n"]
    assert n == 9


def test_neo4j_grafo(neo4j_local):
    g = catalogo.grafo().dados
    tipos = {n["tipo"] for n in g["nos"]}
    assert {"Carteira", "Escritorio", "Empresa", "GrupoEconomico", "Processo", "Tese", "Advogado", "Alerta"} <= tipos
    assert "Pessoa" not in tipos
    p = next(n for n in g["nos"] if n["tipo"] == "Processo")
    assert p["id"].startswith("p:") and "risco" in p["props"] and "valor_causa" in p["props"]
    f = catalogo.grafo(foco="MG999001").dados
    assert any(n["id"] == "a:MG999001" for n in f["nos"]) and len(f["nos"]) < len(g["nos"])
    c = catalogo.grafo(carteira="alfa-mini").dados
    assert not any(n["tipo"] == "Processo" and n["props"]["carteira"] == "beta-mini" for n in c["nos"])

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


# ---------------------------------------------------------------- correções da auditoria Neo4j (docs/ontologia.md §5)
CPF = "123.456.789-09"
CNJ_COMUM = "0001234-56.2024.8.26.0100"


def _carteiras_sinteticas():
    from baliza.contracts import Carteira, Pessoa, Processo

    def proc(cid, pid, risco, aval):
        return Processo(id=pid, carteira_id=cid, tese="T-AUD", tribunal="TJSP", comarca="São Paulo", valor_causa=1000.0,
                        risco_comprador=risco, avaliacao_advogado=aval, exito_baliza=50,
                        parte_contraria=Pessoa(nome="Fulano Auditoria", documento=CPF))
    return [Carteira(id=cid, nome=cid, processos=[proc(cid, "TMP-1", risco, aval), proc(cid, CNJ_COMUM, risco, aval)])
            for cid, risco, aval in (("aud-x", "alto", "provável"), ("aud-y", "baixo", "remota"))]


def test_chaves_processo_e_cpf(monkeypatch):
    from baliza.contracts import Pessoa
    from baliza.graph import chaves as K

    assert K.chave_processo(CNJ_COMUM, "x") == "00012345620248260100"
    assert K.chave_processo("TMP-1", "x") != K.chave_processo("TMP-1", "y") == "y:TMP-1"
    ch = K.chave_pessoa(Pessoa(nome="F", documento=CPF))
    assert ch.startswith("cpf:") and "12345678909" not in ch and ch == K.chave_cpf("12345678909")
    monkeypatch.setattr(config, "HMAC_KEY", "outro-segredo")
    assert K.chave_pessoa(Pessoa(nome="F", documento=CPF)) != ch  # HMAC: depende do segredo
    assert K.chave_pessoa(Pessoa(nome="E", documento="11.222.333/0001-81")) == "doc:11222333000181"  # CNPJ fica


def test_neo4j_paridade_alertas_memory(neo4j_local):
    from baliza.graph import memoria, queries

    for carteira in (None, "alfa-mini", "beta-mini"):
        neo = [(a.id, a.processos, a.entidades, a.titulo) for a in queries.alertas(carteira)]
        mem = [(a.id, a.processos, a.entidades, a.titulo) for a in memoria.alertas(carteira)]
        assert neo == mem, carteira


def test_neo4j_alerta_velho_apagado(neo4j_local):
    from baliza.graph import queries
    from baliza.graph.driver import run

    run("MERGE (a:Alerta {id: 'rec159-A6:todas:velho:x'}) SET a.escopo = 'todas'")
    queries.invalidar_alertas()
    ids = {a.id for a in queries.alertas()}
    assert run("MATCH (a:Alerta {id: 'rec159-A6:todas:velho:x'}) RETURN count(a) AS n")[0]["n"] == 0
    assert {r["id"] for r in run("MATCH (a:Alerta {escopo: 'todas'}) RETURN a.id AS id")} == ids


def test_neo4j_foco_parametrizado(neo4j_local):
    from baliza.graph.driver import run

    antes = run("MATCH (n) RETURN count(n) AS n")[0]["n"]
    for foco in ["x'}) DETACH DELETE s //", "p:`x`) MATCH (n) DETACH DELETE n //", "Carteira:x"]:
        catalogo.grafo(foco=foco)
    assert run("MATCH (n) RETURN count(n) AS n")[0]["n"] == antes


def test_neo4j_colisao_visao_por_carteira_e_cpf(neo4j_local):
    from baliza.graph import carga, queries
    from baliza.graph.driver import run

    try:
        for c in _carteiras_sinteticas():
            carga.carregar_carteira(c)
        # TMP-1 de carteiras diferentes: dois nós; o mesmo CNJ: um nó só, com a visão de cada carteira na aresta
        tmp = run("MATCH (p:Processo {id: 'TMP-1'})-[:NA_CARTEIRA]->(c) RETURN p.cnj AS k, c.id AS c ORDER BY k")
        assert tmp == [{"k": "aud-x:TMP-1", "c": "aud-x"}, {"k": "aud-y:TMP-1", "c": "aud-y"}]
        visoes = run("MATCH (p:Processo {cnj: $k})-[na:NA_CARTEIRA]->(c) RETURN c.id AS c, na.risco_comprador AS r, "
                     "na.avaliacao_advogado AS a, p.risco_comprador AS no_no ORDER BY c", k="00012345620248260100")
        assert visoes == [{"c": "aud-x", "r": "alto", "a": "provável", "no_no": None},
                          {"c": "aud-y", "r": "baixo", "a": "remota", "no_no": None}]
        for cid, risco in (("aud-x", "alto"), ("aud-y", "baixo")):
            g = queries.grafo(carteira=cid)
            ps = {n.id: n.props for n in g.nos if n.tipo == "Processo"}
            assert ps[f"p:{CNJ_COMUM}"]["risco"] == risco and ps[f"p:{CNJ_COMUM}"]["carteira"] == cid
            assert f"p:{cid}:TMP-1" in ps
        # CPF nunca em claro no grafo
        pes = run("MATCH (pe:Pessoa {nome: 'Fulano Auditoria'}) RETURN pe.chave AS ch, pe.documento AS d, "
                  "pe.documento_mascarado AS m")
        assert len(pes) == 1 and pes[0]["ch"].startswith("cpf:") and pes[0]["d"] is None
        assert pes[0]["m"] == "***.456.789-**"
        tudo = str(run("MATCH (n) RETURN properties(n) AS p")) + str(run("MATCH ()-[r]->() RETURN properties(r) AS p"))
        assert "12345678909" not in tudo and CPF not in tudo
        r = catalogo.rastrear_entidade(CPF).dados
        assert r and r[0]["tipo"] == "Pessoa" and {c["id"] for c in r[0]["carteiras"]} == {"aud-x", "aud-y"}
    finally:
        run("MATCH (c:Carteira) WHERE c.id IN ['aud-x', 'aud-y'] OPTIONAL MATCH (p:Processo)-[:NA_CARTEIRA]->(c) "
            "DETACH DELETE p, c")
        run("MATCH (n) WHERE (n:Pessoa AND n.nome = 'Fulano Auditoria') OR (n:Tese AND n.id = 'T-AUD') DETACH DELETE n")
        queries.invalidar_alertas()

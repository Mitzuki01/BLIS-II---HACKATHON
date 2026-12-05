"""Engenharia de contexto do MCP (baliza/mcp_contexto.py): toda tool devolve fontes conferíveis, natureza_dos_dados
(fictício × real) e listas com tamanho limitado. Chama as funções das tools direto, sobre a seed mini, sem rede."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from baliza import config
from baliza import mcp_contexto as cx
from baliza import mcp_server as m
from baliza.enriquecimento import basaltu, fundamentacao
from baliza.services import estado, matching, seed

MINI = Path(__file__).parent / "fixtures" / "seed_mini"
CNJ = "1000001-01.2024.8.26.0100"


@pytest.fixture(autouse=True)
def ambiente(monkeypatch):
    monkeypatch.setenv("BALIZA_SEED_DIR", str(MINI))
    monkeypatch.setenv("BALIZA_USAR_LLM", "0")
    monkeypatch.setattr(config, "BACKEND", "memory")
    seed.carregar.cache_clear()
    estado.resetar()
    matching.resetar()

    def sem_rede(*a, **k):
        raise basaltu.BasaltuErro("sem rede nos testes")

    monkeypatch.setattr(fundamentacao, "conferir", sem_rede)
    yield
    seed.carregar.cache_clear()
    estado.resetar()
    matching.resetar()


def _tese() -> str:
    from baliza.services import catalogo

    return catalogo._processos()[0].tese


CASOS = [
    ("listar_carteiras", lambda: {}),
    ("resumo_carteira", lambda: {"carteira": "alfa-mini"}),
    ("buscar_processos", lambda: {}),
    ("buscar_processos", lambda: {"risco": "alto"}),
    ("ver_processo", lambda: {"cnj": CNJ}),
    ("ver_processo", lambda: {"cnj": "0000000-00.0000.0.00.0000"}),
    ("explicar_risco", lambda: {"cnj": CNJ}),
    ("lacunas", lambda: {}),
    ("listar_teses", lambda: {}),
    ("processos_da_tese", lambda: {"tese": _tese()}),
    ("jurimetria_tese", lambda: {"tese": _tese()}),
    ("fundamentacao_tese", lambda: {"tese": "tese-que-nao-existe"}),
    ("conferir_citacoes", lambda: {"citacoes": ["Súmula 385 do STJ"]}),
    ("listar_departamentos", lambda: {}),
    ("meus_casos", lambda: {"oab": "SP100001"}),
    ("meus_casos", lambda: {"oab": "SP100001", "risco": "alto"}),
    ("perfil_advogado", lambda: {"oab": "SP100001"}),
    ("sugerir_advogados", lambda: {"cnj": CNJ}),
    ("aceitar_caso", lambda: {"cnj": CNJ, "oab": "SP100001"}),
    ("recusar_caso", lambda: {"cnj": CNJ, "oab": "SP100001", "motivo": "teste"}),
    ("rastrear_entidade", lambda: {"consulta": "Alfa"}),
    ("alertas_litigancia", lambda: {}),
    ("status_importacao", lambda: {"job_id": "job-inexistente"}),
]


def test_todas_as_tools_cobertas():
    nomes = {n for n, _ in CASOS} | {"importar_processo"}  # importar: coberto em test_api (precisa de conector)
    tools = {n for n in dir(m) if callable(getattr(m, n)) and getattr(getattr(m, n), "__module__", "") == m.__name__
             and not n.startswith("_") and n not in {"ontologia", "due_diligence_carteira", "triagem_do_dia",
                                                     "oab_do_token"}}
    assert tools <= nomes, tools - nomes
    assert len(nomes) == 21


@pytest.mark.parametrize("nome,args", CASOS, ids=[f"{n}-{i}" for i, (n, _) in enumerate(CASOS)])
def test_tool_tem_fontes_natureza_e_listas_limitadas(nome, args):
    env = json.loads(getattr(m, nome)(**args()))
    assert "dados" in env
    assert env["fontes"], f"{nome}: fontes vazias"
    assert all(f.get("ref") for f in env["fontes"])
    nat = env["natureza_dos_dados"]
    assert set(nat) == {"ficticio", "real"} and (nat["ficticio"] or nat["real"])
    if isinstance(env["dados"], list):
        assert len(env["dados"]) <= cx.MAX_LINHAS
    assert len(env["fontes"]) <= 2 * cx.MAX_LINHAS
    for f in env["fontes"]:
        assert len(f.get("trecho") or "") <= cx.MAX_TRECHO


def test_buscar_processos_linha_de_decisao_e_limite():
    env = json.loads(m.buscar_processos(limite=500))
    assert len(env["dados"]) <= cx.MAX_LINHAS
    assert env["totais"]["processos"] >= env["totais"]["mostrados"] == len(env["dados"])
    linha = env["dados"][0]
    for k in ("cnj", "tese", "departamento", "valor_causa", "risco_comprador", "exito_baliza",
              "avaliacao_advogado_anterior", "divergencia", "fonte"):
        assert k in linha
    assert "campos" not in linha and "andamento" not in linha
    assert env["como_aprofundar"]


def test_ver_processo_decisao_primeiro_e_campos_com_fonte():
    env = json.loads(m.ver_processo(CNJ))
    assert list(env["dados"])[0] == "decisao"
    for c in env["dados"]["campos_com_fonte"].values():
        assert c["fonte"] and "confianca" in c and "origem" in c
    docs = [f for f in env["fontes"] if f["ref"].startswith("doc-")]
    assert all(f["url"].startswith("/api/documentos/doc-") for f in docs)


def test_alertas_indicio_e_item_da_recomendacao():
    env = json.loads(m.alertas_litigancia())
    assert any("Recomendação CNJ 159/2024" in f["ref"] for f in env["fontes"])
    for a in env["dados"]:
        assert a["natureza"] == "indício, não prova"
        assert "item" in a["recomendacao"]
        assert len(a["amostra"]) <= cx.MAX_PROCESSOS_POR_ITEM


def test_url_doc():
    assert cx.url_doc("doc-ab12cd34#p3") == "/api/documentos/doc-ab12cd34#page=3"
    assert cx.url_doc("planilha#L2") is None

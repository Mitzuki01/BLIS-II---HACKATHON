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
    ("referencia", lambda: {"tema": "metodologia"}),
    ("referencia", lambda: {"tema": "inexistente"}),
]
RESOURCES = {"ontologia://schema", "baliza://glossario", "baliza://metodologia", "baliza://rec-cnj-159"}
PROMPTS = {"due_diligence_carteira", "triagem_do_dia", "parecer_risco_processo", "precificacao_carteira",
           "triagem_litigancia", "distribuir_casos"}


def test_todas_as_tools_cobertas():
    nomes = {n for n, _ in CASOS} | {"importar_processo"}  # importar: coberto em test_api (precisa de conector)
    tools = {n for n in dir(m) if callable(getattr(m, n)) and getattr(getattr(m, n), "__module__", "") == m.__name__
             and not n.startswith("_") and n not in PROMPTS | {"ontologia", "glossario", "metodologia", "rec_cnj_159",
                                                               "oab_do_token"}}
    assert tools <= nomes, tools - nomes
    assert len(nomes) == 22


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
    for a in env["dados"]["alertas"]:
        assert a["natureza"] == "indício, não prova"
        assert "item" in a["recomendacao"]
        assert len(a["amostra"]) <= cx.MAX_PROCESSOS_POR_ITEM


def test_url_doc():
    assert cx.url_doc("doc-ab12cd34#p3") == "/api/documentos/doc-ab12cd34#page=3"
    assert cx.url_doc("planilha#L2") is None


# ---------------------------------------------------------------- leitura jurídica (CPC 25) e referências
import asyncio  # noqa: E402

from baliza import mcp_juridico as jur  # noqa: E402
from baliza.contracts import LIMIAR_ALTO, LIMIAR_BAIXO, risco_por_exito  # noqa: E402


def test_resources_e_prompts_listados_e_nao_vazios():
    rs = asyncio.run(m.mcp.list_resources())
    assert RESOURCES <= {str(r.uri) for r in rs}
    for uri in RESOURCES - {"ontologia://schema"}:
        conteudo = asyncio.run(m.mcp.read_resource(uri))
        texto = "".join(str(getattr(c, "content", "") or getattr(c, "text", "")) for c in conteudo)
        assert len(texto) > 300, uri
    ps = asyncio.run(m.mcp.list_prompts())
    assert PROMPTS <= {p.name for p in ps}
    for p in ps:
        args = {a.name: "x" for a in (p.arguments or [])}
        r = asyncio.run(m.mcp.get_prompt(p.name, args))
        assert r.messages and len(r.messages[0].content.text) > 100, p.name


def test_instrucoes_protocolo_curto():
    assert len(m.INSTRUCOES.strip().splitlines()) <= 40
    for termo in ("CPC 25", "provável", "possível", "remota", "indício, não prova", "fictícios", "REVISÃO HUMANA",
                  "escritório anterior"):
        assert termo in m.INSTRUCOES, termo


@pytest.mark.parametrize("exito", [None, 0, 20, LIMIAR_ALTO - 1, LIMIAR_ALTO, 45, LIMIAR_BAIXO, LIMIAR_BAIXO + 1, 100])
def test_cpc25_consistente_com_a_regua_de_risco(exito):
    """Mesma régua do risco para o comprador: alto ↔ provável, médio ↔ possível, baixo ↔ remota."""
    esperado = {"alto": "provável", "medio": "possível", "baixo": "remota", "nao_estimavel": None}[risco_por_exito(exito)]
    assert jur.cpc25_por_exito(exito) == esperado


def test_cpc25_do_anterior_e_efeito():
    assert jur.cpc25_do_anterior("Possível") == "possível"
    assert jur.cpc25_do_anterior("PROVÁVEL") == "provável"
    assert jur.cpc25_do_anterior("70% de perda") == "provável"
    assert jur.cpc25_do_anterior(None) is None
    assert jur.EFEITO["provável"].startswith("provisionar")
    assert jur.EFEITO["possível"].startswith("divulgar em nota")
    assert jur.EFEITO["remota"].startswith("não provisionar")


def test_ver_processo_e_explicar_risco_trazem_leitura_juridica():
    for fn in (m.ver_processo, m.explicar_risco):
        env = json.loads(fn(CNJ))
        lj = env["dados"]["leitura_juridica"]
        sug = lj["classificacao_cpc25_sugerida"]
        assert sug in (None, "provável", "possível", "remota", jur.NAO_APLICA)
        if sug in jur.EFEITO:
            assert lj["efeito_contabil"] == jur.EFEITO[sug]
        assert "revisão humana" in lj["aviso"] and lj["revisao_humana"]
        assert env["fontes"] and env["natureza_dos_dados"]["ficticio"]


def test_resumo_carteira_exposicao_por_classificacao_soma_o_total():
    env = json.loads(m.resumo_carteira("alfa-mini"))
    exp = env["dados"]["exposicao_por_classificacao"]
    faixas = exp["por_classificacao_sugerida"]
    assert sum(f["processos"] for f in faixas.values()) == env["dados"]["processos"]
    assert round(sum(f["valor_causa"] for f in faixas.values()), 2) == round(env["dados"]["valor_causa_total"], 2)
    assert "não de provisão" in exp["leitura"]
    assert "cpc25_sugerida" in json.loads(m.buscar_processos())["dados"][0]


# ---------------------------------------------------------------- visualização e deep links
def _checa_viz(v):
    assert v["tipo"] in ("barras_empilhadas", "barras", "rosca")
    assert v["titulo"] and v["fonte"] and v["unidade"] in ("R$", "processos", "%")
    assert 0 < len(v["eixo_x"]) <= jur.MAX_CATEGORIAS
    for s in v["series"]:
        assert s["nome"] and len(s["valores"]) == len(v["eixo_x"])


def test_visualizacao_e_abrir_no_baliza():
    r = json.loads(m.resumo_carteira("alfa-mini"))["dados"]
    for v in r["visualizacao"]:
        _checa_viz(v)
    cpc = r["visualizacao"][0]
    faixas = r["exposicao_por_classificacao"]["por_classificacao_sugerida"]
    for f, val in zip(cpc["eixo_x"], cpc["series"][0]["valores"]):
        assert val == round(faixas.get(f, {}).get("valor_causa", 0))
    assert r["abrir_no_baliza"].startswith(("https://", "http://")) and r["abrir_no_baliza"].endswith("/app/mapa")
    j = json.loads(m.jurimetria_tese(_tese()))["dados"]
    if j.get("visualizacao"):
        _checa_viz(j["visualizacao"])
    assert f"/app/teses/{_tese()}" in j["abrir_no_baliza"]
    a = json.loads(m.alertas_litigancia())["dados"]
    if a["visualizacao"]:
        _checa_viz(a["visualizacao"])
    v = json.loads(m.ver_processo(CNJ))["dados"]
    assert "/app/carteira?p=" in v["abrir_no_baliza"]
    assert "visualizacao" in m.INSTRUCOES

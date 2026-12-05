"""C3: API REST + MCP (streamable HTTP) + upload com processamento ao vivo, sobre a seed mini. Sem AWS, sem rede."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from baliza import config
from baliza.services import estado, ingestao, matching, seed

MINI = Path(__file__).parent / "fixtures" / "seed_mini"
MCP_HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
TOOLS = {
    "listar_carteiras", "resumo_carteira", "buscar_processos", "ver_processo", "explicar_risco", "lacunas",
    "listar_teses", "processos_da_tese", "jurimetria_tese", "listar_departamentos", "meus_casos", "perfil_advogado",
    "sugerir_advogados", "aceitar_caso", "recusar_caso", "rastrear_entidade", "alertas_litigancia",
    "importar_processo", "status_importacao",
}


@pytest.fixture(autouse=True)
def ambiente(monkeypatch, tmp_path):
    monkeypatch.setenv("BALIZA_SEED_DIR", str(MINI))
    monkeypatch.setenv("BALIZA_USAR_LLM", "0")
    monkeypatch.setattr(config, "BACKEND", "memory")
    monkeypatch.setattr(config, "S3_BUCKET", None)
    monkeypatch.setattr(ingestao, "UPLOADS", tmp_path / "uploads")
    seed.carregar.cache_clear()
    estado.resetar()
    matching.resetar()
    yield
    seed.carregar.cache_clear()
    estado.resetar()
    matching.resetar()


@pytest.fixture(scope="module")
def client():
    from baliza.api import app

    # context manager: lifespan sobe o session_manager do MCP (só pode rodar 1x por processo → escopo de módulo)
    with TestClient(app) as c:
        yield c


def cnj_valido(n: str, ano: str, j: str, tr: str, origem: str) -> str:
    dd = 98 - int(f"{n}{ano}{j}{tr}{origem}00") % 97
    return f"{n}-{dd:02d}.{ano}.{j}.{tr}.{origem}"


def pdf_peticao(cnj: str) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    texto = (f"EXCELENTISSIMO SENHOR DOUTOR JUIZ DE DIREITO DA 2ª VARA CÍVEL DA COMARCA DE CAMPINAS\n\n"
             f"Processo nº {cnj}\n\n"
             "JOSÉ FICTÍCIO DA SILVA, CPF 123.456.789-09, vem propor AÇÃO DE INDENIZAÇÃO POR DANOS MORAIS\n"
             "em face de ALFA DISTRIBUIDORA S.A., pela negativação indevida do seu nome.\n\n"
             "Dá-se à causa o valor de R$ 15.000,00 (quinze mil reais).\n")
    page.insert_text((50, 72), texto, fontsize=10)
    dados = doc.tobytes()
    doc.close()
    return dados


def _mcp(client, metodo, params=None, k="demo-ana"):
    r = client.post(f"/mcp/?k={k}", headers=MCP_HEADERS,
                    json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- REST
def test_rest_basico(client):
    cs = client.get("/api/carteiras").json()["dados"]
    assert {c["id"] for c in cs} == {"alfa-mini", "beta-mini"}
    alto = client.get("/api/processos", params={"risco": "alto"}).json()["dados"]
    assert all(p["risco_comprador"] == "alto" for p in alto["processos"])
    assert client.get("/api/teses").json()["dados"]
    g = client.get("/api/grafo").json()["dados"]
    assert g["nos"] and g["arestas"]
    rast = client.get("/api/rastreio", params={"q": "Alfa"}).json()
    assert rast["dados"]
    assert isinstance(client.get("/api/alertas").json()["dados"], list)
    assert client.get("/api/carteiras/alfa-mini/resumo").json()["dados"]["processos"] == 3


def test_aceitar_normaliza_ids(client):
    p = client.get("/api/processos", params={"carteira": "alfa-mini"}).json()["dados"]["processos"][0]["id"]
    so_digitos = "".join(ch for ch in p if ch.isdigit())
    m = client.post(f"/api/processos/{so_digitos}/aceitar", params={"oab": "sp 100.001"}).json()["dados"]
    assert m["cnj"] == p and m["oab"] == "SP100001" and m["status"] == "aceito"
    casos = client.get("/api/advogados/sp100001/casos").json()["dados"]
    assert any(c["cnj"] == p and c["status"] == "aceito" for c in casos)


# ---------------------------------------------------------------- MCP
def test_mcp_tools_list_e_chamada(client):
    tools = {t["name"]: t for t in _mcp(client, "tools/list")["result"]["tools"]}
    assert TOOLS <= set(tools)
    assert all(t.get("description") for t in tools.values())
    res = _mcp(client, "tools/call", {"name": "meus_casos", "arguments": {}})["result"]
    assert not res.get("isError"), res
    env = json.loads(res["content"][0]["text"])
    assert isinstance(env["dados"], list) and env["dados"]  # matching gera sugestões para a Ana


@pytest.mark.parametrize("nome,args", [
    ("listar_carteiras", {}),
    ("resumo_carteira", {"carteira": "alfa-mini"}),
    ("buscar_processos", {"risco": "alto"}),
    ("ver_processo", {"cnj": "1000001-01.2024.8.26.0100"}),
    ("explicar_risco", {"cnj": "1000001-01.2024.8.26.0100"}),
    ("lacunas", {}),
    ("listar_teses", {}),
    ("listar_departamentos", {}),
    ("perfil_advogado", {}),
    ("sugerir_advogados", {"cnj": "1000001-01.2024.8.26.0100"}),
    ("rastrear_entidade", {"consulta": "Alfa"}),
    ("alertas_litigancia", {}),
    ("status_importacao", {"job_id": "job-inexistente"}),
])
def test_mcp_cada_tool(client, nome, args):
    res = _mcp(client, "tools/call", {"name": nome, "arguments": args})["result"]
    assert not res.get("isError"), res
    assert "dados" in json.loads(res["content"][0]["text"])


def test_mcp_importar_processo_sem_conector_nao_quebra(client, monkeypatch):
    from baliza.contracts import ProcessoBruto

    cnj = cnj_valido("0001234", "2023", "5", "15", "0001")
    monkeypatch.setattr(ingestao, "_buscar", lambda c, f: ProcessoBruto(
        cnj=cnj, fonte="datajud", classe="Ação Trabalhista - Rito Ordinário", valor_causa=30000.0,
        orgao_julgador="1ª Vara do Trabalho de Campinas"))
    res = _mcp(client, "tools/call", {"name": "importar_processo", "arguments": {"cnj": cnj}})["result"]
    env = json.loads(res["content"][0]["text"])
    assert env["dados"]["processo"]["carteira_id"] == "importados"
    assert env["dados"]["job"]["status"] == "concluido"
    cs = {c["id"] for c in client.get("/api/carteiras").json()["dados"]}
    assert "importados" in cs
    job = env["dados"]["job"]["job_id"]
    st = json.loads(_mcp(client, "tools/call", {"name": "status_importacao", "arguments": {"job_id": job}})
                    ["result"]["content"][0]["text"])
    assert st["dados"]["status"] == "concluido"


# ---------------------------------------------------------------- upload + SSE
def _esperar(client, job_id, limite=30.0):
    t0 = time.time()
    while time.time() - t0 < limite:
        st = client.get(f"/api/jobs/{job_id}").json()
        if st["status"] in ("concluido", "erro"):
            return st
        time.sleep(0.1)
    raise AssertionError(f"job {job_id} não terminou: {st}")


def test_upload_pdf_processa_e_entra_no_catalogo(client):
    cnj = cnj_valido("0009876", "2024", "8", "26", "0114")
    r = client.post("/api/carteiras", data={"nome": "Upload Teste", "perfil": "aquisicao"},
                    files={"file": (f"{cnj}.pdf", pdf_peticao(cnj), "application/pdf")})
    assert r.status_code == 202, r.text
    job, cart = r.json()["job_id"], r.json()["carteira"]
    st = _esperar(client, job)
    assert st["status"] == "concluido", st
    assert st["processos"] == 1

    # SSE: replay completo até o fim
    with client.stream("GET", f"/api/jobs/{job}/eventos") as resp:
        assert resp.status_code == 200
        corpo = "".join(resp.iter_text())
    etapas = [json.loads(l[5:])["etapa"] for l in corpo.splitlines() if l.startswith("data:")]
    assert etapas[0] == "recebimento" and etapas[-1] == "fim"
    assert "classificacao" in etapas and "estimativa" in etapas
    with client.stream("GET", f"/api/carteiras/{cart}/eventos") as resp:
        assert "fim" in "".join(resp.iter_text())

    cs = {c["id"]: c for c in client.get("/api/carteiras").json()["dados"]}
    assert cs[cart]["processos"] == 1
    p = client.get(f"/api/processos/{cnj}").json()["dados"]["processo"]
    assert p["carteira_id"] == cart and p["valor_causa"] == 15000.0
    assert client.get("/api/processos", params={"carteira": cart}).json()["dados"]["total"] == 1


def _pdf_paginas(paginas: list[str]) -> bytes:
    import fitz

    doc = fitz.open()
    for texto in paginas:
        doc.new_page().insert_text((50, 72), texto, fontsize=10)
    dados = doc.tobytes()
    doc.close()
    return dados


def _subir(client, nome, cnj, dados):
    r = client.post("/api/carteiras", data={"nome": nome}, files={"file": (f"{cnj}.pdf", dados, "application/pdf")})
    assert r.status_code == 202, r.text
    st = _esperar(client, r.json()["job_id"])
    assert st["status"] == "concluido", st
    return r.json()["carteira"]


def test_reenvio_mostra_versao_mais_recente_e_carteiras(client):
    cnj = cnj_valido("0007777", "2024", "8", "26", "0114")
    outro = cnj_valido("0007778", "2024", "8", "26", "0114")
    c1 = _subir(client, "Primeira", cnj, pdf_peticao(cnj))
    _subir(client, "Outro", outro, pdf_peticao(outro))
    antes_outro = client.get(f"/api/processos/{outro}").json()["dados"]["processo"]
    v2 = _pdf_paginas([
        f"Processo nº {cnj}\nJOSÉ FICTÍCIO DA SILVA em face de ALFA DISTRIBUIDORA S.A.\n"
        "Dá-se à causa o valor de R$ 21.000,00 (vinte e um mil reais).",
        "Fase: sentença de procedência publicada",
    ])
    c2 = _subir(client, "Reenvio", cnj, v2)
    assert c1 != c2

    d = client.get(f"/api/processos/{cnj}").json()
    p = d["dados"]["processo"]
    assert p["carteira_id"] == c2 and p["valor_causa"] == 21000.0
    assert p["fase"] == "sentença de procedência publicada"
    assert d["dados"]["carteiras"] == [c1, c2]
    assert any("mais recente" in a for a in d["avisos"])
    # busca sem carteira: uma linha por CNJ, a mais recente, com as carteiras onde aparece
    linhas = client.get("/api/processos", params={"texto": cnj}).json()["dados"]["processos"]
    assert len(linhas) == 1 and linhas[0]["carteira_id"] == c2 and linhas[0]["carteiras"] == [c1, c2]
    # filtrando pela carteira antiga, a cópia antiga segue lá
    velho = client.get("/api/processos", params={"carteira": c1}).json()["dados"]["processos"]
    assert velho[0]["valor_causa"] == 15000.0
    # só o processo afetado muda
    assert client.get(f"/api/processos/{outro}").json()["dados"]["processo"] == antes_outro


def test_avisos_de_conflito_aparecem_no_processo(client):
    cnj = cnj_valido("0008888", "2024", "8", "26", "0114")
    dados = _pdf_paginas([
        f"Processo nº {cnj}\nValor da causa: R$ 50.000,00",
        "JOSÉ FICTÍCIO DA SILVA em face de ALFA DISTRIBUIDORA S.A.",
        "Dá-se à causa o valor de R$ 5.000,00 (cinco mil reais).",
    ])
    _subir(client, "Ambíguo", cnj, dados)
    d = client.get(f"/api/processos/{cnj}").json()
    p = d["dados"]["processo"]
    av = [a for a in p["avisos"] if a.startswith("conflito capa × corpo")]
    assert av and "R$ 50.000,00" in av[0] and "R$ 5.000,00" in av[0] and "revisar" in av[0]
    assert av[0] in d["avisos"]
    assert p["campos"]["valor_causa"]["confianca"] < 0.8
    assert any(l.startswith("Valor da causa: conflito") for l in d["lacunas"])


def test_upload_rejeita_formato(client):
    r = client.post("/api/carteiras", data={"nome": "x"}, files={"file": ("a.txt", b"oi", "text/plain")})
    assert r.status_code == 415
    assert client.get("/api/jobs/nada").status_code == 404


# ---------------------------------------------------------------- documentos-fonte (Campo.fonte → PDF na página)
def test_documento_seed_abre_inline(client):
    import hashlib
    import re

    import pymupdf

    seed_json = Path(config.DADOS) / "seed" / "carteiras.json"
    proc = json.loads(seed_json.read_text(encoding="utf-8"))[0]["processos"][0]
    campo = next(c for c in proc["campos"].values() if re.match(r"^doc-\w+#p\d+$", c["fonte"] or ""))
    did, pag = campo["fonte"].split("#p")
    r = client.get(f"/api/documentos/{did}")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline")
    texto = " ".join(pymupdf.open(stream=r.content, filetype="pdf")[int(pag) - 1].get_text().split())
    assert " ".join(campo["trecho"].split()) in texto and "DADOS FICTÍCIOS" in texto

    # PDF enviado por upload: id = "doc-" + sha256(bytes)[:8]
    dados = pdf_peticao(cnj_valido("0004321", "2024", "8", "26", "0114"))
    destino = ingestao.UPLOADS / "job-x" / "peca.pdf"
    destino.parent.mkdir(parents=True)
    destino.write_bytes(dados)
    up = "doc-" + hashlib.sha256(dados).hexdigest()[:8]
    r = client.get(f"/api/documentos/{up}")
    assert r.status_code == 200 and r.content == dados

    assert client.get("/api/documentos/doc-00000000").status_code == 404


@pytest.mark.parametrize("caminho", ["..%2F..%2Fpyproject.toml", "..%2E", "..%2Fcarteiras.json", "%2Fetc%2Fpasswd",
                                     "doc%20x", "..%5Cx"])
def test_documento_rejeita_traversal(client, caminho):
    assert client.get(f"/api/documentos/{caminho}").status_code in (404, 422)


# ---------------------------------------------------------------- Neo4j (opcional)
@pytest.fixture
def neo4j_local(monkeypatch):
    uri = os.environ.get("NEO4J_TEST_URI", "bolt://localhost:7687")
    pwd = os.environ.get("NEO4J_TEST_PASSWORD", "baliza-local")
    try:
        from neo4j import GraphDatabase

        with GraphDatabase.driver(uri, auth=("neo4j", pwd)) as d:
            d.verify_connectivity()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Neo4j local indisponível ({e.__class__.__name__})")
    from baliza.graph import carga, driver

    monkeypatch.setattr(config, "NEO4J_URI", uri)
    monkeypatch.setattr(config, "NEO4J_USER", "neo4j")
    monkeypatch.setattr(config, "NEO4J_PASSWORD", pwd)
    monkeypatch.setattr(config, "NEO4J_DATABASE", "neo4j")
    monkeypatch.setattr(config, "BACKEND", "neo4j")
    driver.fechar()
    carga.carregar(limpar=True)
    yield driver
    driver.fechar()


def test_neo4j_upload_e_matching(client, neo4j_local):
    run = neo4j_local.run
    cnj = cnj_valido("0005555", "2024", "8", "26", "0114")
    r = client.post("/api/carteiras", data={"nome": "Neo Teste"},
                    files={"file": (f"{cnj}.pdf", pdf_peticao(cnj), "application/pdf")})
    job, cart = r.json()["job_id"], r.json()["carteira"]
    st = _esperar(client, job)
    assert st["status"] == "concluido" and st["neo4j"] and "erro" not in st["neo4j"], st
    n = run("MATCH (p:Processo {cnj:$c})-[:NA_CARTEIRA]->(:Carteira {id:$k}) RETURN count(p) AS n",
            c=cnj.replace("-", "").replace(".", ""), k=cart)[0]["n"]
    assert n == 1
    # leitura tabular segue funcionando com backend neo4j
    assert client.get("/api/processos", params={"risco": "alto"}).status_code == 200
    assert client.get("/api/rastreio", params={"q": "Alfa"}).json()["dados"]

    alvo = "1000001-01.2024.8.26.0100"
    client.post(f"/api/processos/{alvo}/aceitar", params={"oab": "SP/100001"})
    rel = run("MATCH (p:Processo {cnj:$c})-[r]->(:Advogado {oab:'SP100001'}) RETURN collect(type(r)) AS t",
              c="10000010120248260100")[0]["t"]
    assert "SUGERIDO_PARA" in rel and "ACEITO_POR" in rel


def test_planilha_com_proximo_prazo_filtra_e_soma(client):
    """Prazo vem da planilha (não é calculado): filtro prazo_de/prazo_ate, ordem pelo prazo e valor somado."""
    a = cnj_valido("0008801", "2024", "8", "26", "0114")
    b = cnj_valido("0008802", "2024", "8", "26", "0114")
    c = cnj_valido("0008803", "2024", "8", "26", "0114")
    csv_ = ("Número do processo;Valor da causa;Autor;Réu;Próximo prazo;Tipo de prazo\n"
            f"{a};R$ 10.000,00;José Silva;Alfa S.A.;20/01/2027;Contestação\n"
            f"{b};R$ 5.500,50;Maria Souza;Alfa S.A.;2027-01-05;Audiência\n"
            f"{c};R$ 99.000,00;João Lima;Alfa S.A.;15/03/2027;Réplica\n")
    r = client.post("/api/carteiras", data={"nome": "Prazos"},
                    files={"file": ("carteira.csv", csv_.encode(), "text/csv")})
    assert r.status_code == 202, r.text
    assert _esperar(client, r.json()["job_id"])["status"] == "concluido"
    cart = r.json()["carteira"]

    d = client.get("/api/processos", params={"carteira": cart, "prazo_de": "2027-01-01",
                                             "prazo_ate": "31/01/2027"}).json()["dados"]
    assert d["total"] == 2 and d["valor_total"] == pytest.approx(15500.50)
    assert [x["id"] for x in d["processos"]] == [b, a]  # ordenado pelo prazo
    assert d["processos"][0]["proximo_prazo"] == "2027-01-05" and d["processos"][0]["prazo_descricao"] == "Audiência"
    assert client.get("/api/processos", params={"prazo_ate": "xx"}).status_code == 422

    p = client.get(f"/api/processos/{a}").json()["dados"]["processo"]
    assert p["proximo_prazo"] == "2027-01-20" and p["campos"]["proximo_prazo"]["fonte"].startswith("planilha#L")

    res = _mcp(client, "tools/call", {"name": "buscar_processos",
                                      "arguments": {"carteira": cart, "prazo_ate": "2027-01-31"}})["result"]
    env = json.loads(res["content"][0]["text"])
    assert env["totais"]["processos"] == 2 and env["totais"]["valor_total"] == pytest.approx(15500.50)
    assert [x["cnj"] for x in env["dados"]] == [b, a] and env["dados"][0]["proximo_prazo"] == "2027-01-05"


def test_data_prazo_formatos():
    from datetime import date, datetime

    from baliza.ingest.connectors.arquivo import data_prazo

    assert data_prazo("12/01/2026") == date(2026, 1, 12)
    assert data_prazo("2026-01-12 00:00:00") == date(2026, 1, 12)
    assert data_prazo(datetime(2026, 1, 12)) == date(2026, 1, 12)
    assert data_prazo("46034") == date(2026, 1, 12)  # série do Excel
    assert data_prazo("sem prazo") is None

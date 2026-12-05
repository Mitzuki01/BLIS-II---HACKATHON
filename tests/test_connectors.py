"""D3 (#4): conectores de ingestão — datajud, basalto (mock), arquivo (csv/xlsx/zip/pdf).

Sem rede: o DataJud é testado com httpx.Client(transport=MockTransport); o Basalto
roda em modo fixture (BASALTO_URL vazio); arquivos vêm de tests/fixtures/connectors.
"""
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from baliza.ingest.connectors import arquivo, basalto, datajud

FIX = Path(__file__).resolve().parent / "fixtures" / "connectors"
LEGADO = Path(__file__).resolve().parents[1] / "data" / "ficticio" / "planilha_anterior.csv"

HIT = {
    "numeroProcesso": "27580182120228260100",
    "tribunal": "TJSP",
    "classe": {"codigo": 1116, "nome": "Procedimento Comum"},
    "assuntos": [{"codigo": 1156, "nome": "DIREITO DO CONSUMIDOR"}],
    "orgaoJulgador": {"nome": "2a Vara Civel do Foro Central", "codigoMunicipioIBGE": 3550308},
    "dataAjuizamento": "2022-03-14T00:00:00.000Z",
    "grau": "G1",
    "movimentos": [
        {"codigo": 51, "nome": "Conclusao", "dataHora": "2026-11-20T10:00:00.000Z"},
        {"codigo": 85, "nome": "Juntada", "dataHora": "2026-10-02T09:00:00.000Z"},
    ],
}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


# ---------------------------------------------------------------- datajud
def test_datajud_indice_tjsp_e_mapeamento():
    chamadas = {}

    def handler(req):
        chamadas["url"] = str(req.url)
        chamadas["auth"] = req.headers.get("authorization", "")
        chamadas["body"] = json.loads(req.content)
        return httpx.Response(200, json={"hits": {"hits": [{"_source": HIT}]}})

    pb = datajud.buscar_por_cnj("2758018-21.2022.8.26.0100", _client=_client(handler))
    assert "api_publica_tjsp/_search" in chamadas["url"]
    assert chamadas["auth"].startswith("APIKey")
    assert chamadas["body"]["query"]["match"]["numeroProcesso"] == "27580182120228260100"
    assert pb is not None and pb.fonte == "datajud"
    assert pb.cnj == "2758018-21.2022.8.26.0100"
    assert pb.tribunal == "TJSP" and pb.classe == "Procedimento Comum"
    assert pb.assuntos[0].codigo == 1156
    assert pb.orgao_julgador == "2a Vara Civel do Foro Central"
    assert pb.data_ajuizamento == "2022-03-14"
    assert len(pb.movimentos) == 2 and pb.movimentos[0].codigo == 51
    assert pb.partes == [] and pb.advogados == []   # DataJud não traz partes/advogados


@pytest.mark.parametrize("cnj,indice", [
    ("0001234-56.2025.5.02.0001", "api_publica_trt2"),
    ("0001234-56.2025.4.03.3900", "api_publica_trf3"),
    ("0001234-56.2025.8.26.0100", "api_publica_tjsp"),
    ("0001234-56.2025.8.13.0700", "api_publica_tjmg"),
    ("0001234-56.2025.3.00.0000", "api_publica_stj"),
])
def test_datajud_indices(cnj, indice):
    def handler(req):
        assert f"/{indice}/" in str(req.url)
        return httpx.Response(200, json={"hits": {"hits": []}})
    assert datajud.buscar_por_cnj(cnj, _client=_client(handler)) is None


def test_datajud_erro_http_e_rede_devolve_none():
    def r500(req):
        return httpx.Response(500, json={})
    assert datajud.buscar_por_cnj("2758018-21.2022.8.26.0100", _client=_client(r500)) is None

    def quebra(req):
        raise httpx.ConnectError("timeout")
    assert datajud.buscar_por_cnj("2758018-21.2022.8.26.0100", _client=_client(quebra)) is None


def test_datajud_cnj_invalido():
    assert datajud.buscar_por_cnj("123") is None
    assert datajud.buscar_por_cnj("") is None


# ---------------------------------------------------------------- basalto (mock)
def test_basalto_mock_buscar_por_cnj():
    cli = basalto.BasaltoClient(url="")
    assert cli.mock
    pb = cli.buscar_por_cnj("2758018-21.2022.8.26.0100")
    assert pb is not None and pb.fonte == "basalto"
    assert pb.cnj == "2758018-21.2022.8.26.0100"
    assert len(pb.partes) == 2 and pb.partes[0].polo == "ativo"
    assert pb.partes[1].tipo == "empresa"
    assert pb.advogados and pb.advogados[0].oab == "SP111222"
    assert pb.avaliacao_advogado == "possivel"
    assert pb.movimentos[0].nome == "Conclusao para decisao"


def test_basalto_mock_listar_carteira():
    cli = basalto.BasaltoClient(url="")  # força mock mesmo com BASALTO_URL no ambiente
    carteira = cli.listar_carteira()
    assert len(carteira) == 2
    assert all(p.fonte == "basalto" for p in carteira)
    assert carteira[1].valor_causa == 22000.0


def test_basalto_nao_achou():
    cli = basalto.BasaltoClient(url="")
    assert cli.buscar_por_cnj("0000000-00.0000.0.00.0000") is None
    assert cli.buscar_por_cnj("lixo") is None


# ---------------------------------------------------------------- arquivo · csv
def test_csv_sinonimos_semicolon():
    pbs = arquivo.ler_arquivo(FIX / "planilha_test.csv")
    assert len(pbs) == 2
    p = pbs[0]
    assert p.cnj == "2758018-21.2022.8.26.0100"
    assert p.fonte == "planilha"
    assert p.partes[0].nome == "Maria Souza Campos" and p.partes[0].polo == "ativo"
    assert p.partes[1].polo == "passivo" and p.partes[1].tipo == "empresa"
    assert p.orgao_julgador == "2a Vara Civel"
    assert p.assuntos[0].nome == "Inclusao indevida em cadastro"
    assert p.valor_causa == 15000.0          # "R$ 15,000.00" formato legado
    assert p.fase == "conhecimento"
    assert p.avaliacao_advogado == "possivel"  # como veio na planilha
    assert p.linha_planilha == 2
    assert p.extras.get("coluna estranha") == "nota livre"


def test_xlsx_sinonimos(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["CNJ", "Reclamante", "Avaliação", "Valor", "Vara"])
    ws.append(["0001234-56.2025.8.26.0100", "Ana Teste", "provavel", "R$ 1.250.000,00", "1a Vara"])
    ws.append(["0001234-56.2025.8.26.0200", "Loja Inventada LTDA", "remota", "800,50", "3a Vara"])
    f = tmp_path / "p.xlsx"
    wb.save(f)
    pbs = arquivo.ler_arquivo(f)
    assert len(pbs) == 2
    assert pbs[0].partes[0].nome == "Ana Teste"
    assert pbs[0].avaliacao_advogado == "provavel"
    assert pbs[0].valor_causa == 1250000.0
    assert pbs[1].valor_causa == 800.5
    assert pbs[1].partes[0].tipo == "empresa"


# ---------------------------------------------------------------- arquivo · zip e pdf
def test_zip_com_planilha_e_pdf(tmp_path):
    csv_txt = "Processo,Autor,Fase\n0001111-22.2024.8.26.0001,Beto Inventado,execucao\n"
    z = tmp_path / "pacote.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("carteira.csv", csv_txt)
        f.writestr("autos/0002222-33.2024.5.02.0001.pdf", b"%PDF-1.4 fake")
        f.writestr("autos/sem_numero.pdf", b"%PDF-1.4 fake")
    pbs = arquivo.ler_arquivo(z)
    plan = [p for p in pbs if p.fonte == "planilha"]
    pdfs = [p for p in pbs if p.fonte == "pdf"]
    assert len(plan) == 1 and plan[0].cnj == "0001111-22.2024.8.26.0001"
    assert len(pdfs) == 2
    por_nome = {p.documentos[0].nome: p for p in pdfs}
    assert por_nome["0002222-33.2024.5.02.0001.pdf"].cnj == "0002222-33.2024.5.02.0001"
    assert por_nome["sem_numero.pdf"].cnj is None
    assert all(p.documentos[0].mime == "application/pdf" for p in pdfs)


def test_pdf_avulso(tmp_path):
    f = tmp_path / "1004518-40.2024.8.26.0224.pdf"
    f.write_bytes(b"%PDF-1.4 fake")
    pbs = arquivo.ler_arquivo(f)
    assert len(pbs) == 1 and pbs[0].fonte == "pdf"
    assert pbs[0].cnj == "1004518-40.2024.8.26.0224"
    assert pbs[0].documentos[0].nome.endswith(".pdf")


# ---------------------------------------------------------------- "pronto quando" da issue
def test_planilha_legada():
    if not LEGADO.exists():
        pytest.skip("planilha legada fora do checkout")
    pbs = arquivo.ler_arquivo(LEGADO)
    assert len(pbs) in (39, 40)
    import csv as _csv
    with open(LEGADO, encoding="utf-8") as f:
        rows = list(_csv.reader(f))
    idx = rows[0].index("Prognostico")
    textos = {r[idx] for r in rows[1:] if len(r) > idx}
    assert all(p.avaliacao_advogado in textos for p in pbs if p.avaliacao_advogado)
    assert sum(1 for p in pbs if p.avaliacao_advogado) >= 35

"""C7 · Basaltu: cliente (SSE/JSON, cache, jobs), mapeamentos e integração com catálogo/MCP. Sem rede (httpx mockado)."""
from __future__ import annotations

import json

import httpx
import pytest

from baliza.contracts import Tese
from baliza.enriquecimento import basaltu, fundamentacao, jurimetria, processo


def _sse(dados: dict, is_error: bool = False) -> str:
    msg = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": json.dumps(dados)}],
                                                   "isError": is_error}}
    return f"event: message\ndata: {json.dumps(msg)}\n\n"


class Fake:
    """Substitui httpx.post: responde por nome de tool; conta as chamadas."""

    def __init__(self, respostas: dict, sse: bool = True):
        self.respostas, self.sse, self.chamadas = respostas, sse, []

    def __call__(self, url, headers=None, json=None, timeout=None):
        tool, args = json["params"]["name"], json["params"]["arguments"]
        self.chamadas.append((tool, args))
        r = self.respostas[tool]
        dados = r(args) if callable(r) else r
        if self.sse:
            return httpx.Response(200, text=_sse(dados))
        msg = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": __import__("json").dumps(dados)}]}}
        return httpx.Response(200, text=__import__("json").dumps(msg))


@pytest.fixture(autouse=True)
def cache_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(basaltu, "CACHE", tmp_path / "cache")
    return tmp_path


SENT = {"meta": {"unit": "sentença", "n": 100, "warnings": ["historical_rate_not_prediction"], "sources": ["CNJ"]},
        "finished": 100, "other": {"settlement": 5, "no_merits": 10},
        "merits": {"granted": {"p": 0.2626, "ci95": [0.2598, 0.2655], "n": 92462},
                   "partially_granted": {"p": 0.3667, "ci95": [0.3636, 0.3698], "n": 92462},
                   "denied": {"p": 0.3707, "ci95": [0.3676, 0.3738], "n": 92462}}}
DUR = {"meta": {"warnings": ["stale_copy"]}, "n": 117106, "censored": 65533, "months": {"median": 10, "p25": 4},
       "method": "kaplan-meier"}
RESOLVE = {"results": [{"code": 6226, "name": "Inclusão Indevida", "path": "CONSUMIDOR > ...", "cases": 264666},
                       {"code": 1, "name": "outro", "path": "x", "cases": 3}]}


def test_parse_sse_e_json():
    assert basaltu.parse_resposta(_sse({"a": 1}))["result"]["content"][0]["text"] == '{"a": 1}'
    assert basaltu.parse_resposta('{"jsonrpc":"2.0","id":1,"result":{}}')["result"] == {}
    with pytest.raises(basaltu.BasaltuErro):
        basaltu.parse_resposta("event: ping\n\n")


@pytest.mark.parametrize("sse", [True, False])
def test_chamar_devolve_json_do_texto(monkeypatch, sse):
    fake = Fake({"tjsp_code_resolve": RESOLVE}, sse=sse)
    monkeypatch.setattr(httpx, "post", fake)
    assert basaltu.chamar("tjsp_code_resolve", {"term": "x", "type": "subject"})["results"][0]["code"] == 6226


def test_chamar_erro(monkeypatch):
    monkeypatch.setattr(httpx, "post", Fake({"tjsp_case_get": {"error": "check digits 01 do not match"}}))
    with pytest.raises(basaltu.BasaltuErro):
        basaltu.chamar("tjsp_case_get", {"number": "x"})
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(500, text="boom"))
    with pytest.raises(basaltu.BasaltuErro):
        basaltu.chamar("tjsp_case_get", {"number": "y"})


def test_cache_em_disco(monkeypatch, cache_tmp):
    fake = Fake({"tjsp_code_resolve": RESOLVE})
    monkeypatch.setattr(httpx, "post", fake)
    a = basaltu.chamar("tjsp_code_resolve", {"term": "x"})
    b = basaltu.chamar("tjsp_code_resolve", {"term": "x"})
    assert a == b and len(fake.chamadas) == 1
    assert len(list((cache_tmp / "cache").glob("*.json"))) == 1


def test_computing_nao_vai_para_cache_e_job_e_aguardado(monkeypatch, cache_tmp):
    estado = {"n": 0, "job": 0}

    def sentenca(args):
        estado["n"] += 1
        return {"status": "computing", "job_id": "E1-abc-x", "retry_after_s": 1} if estado["n"] == 1 else SENT

    def job(args):
        estado["job"] += 1
        return {"state": "running"} if estado["job"] < 3 else {"state": "done"}

    fake = Fake({"tjsp_sentence_analyze": sentenca, "tjsp_job_get": job})
    monkeypatch.setattr(httpx, "post", fake)
    dormidas = []
    d = basaltu.chamar_analise("tjsp_sentence_analyze", {"subject": [1]}, dormir=dormidas.append)
    assert d["merits"]["granted"]["n"] == 92462
    assert estado == {"n": 2, "job": 3} and len(dormidas) == 2
    assert len(list((cache_tmp / "cache").glob("*.json"))) == 1  # só o resultado final


def test_aguardar_job_estoura_tempo(monkeypatch):
    monkeypatch.setattr(httpx, "post", Fake({"tjsp_job_get": {"state": "running"}}))
    st = basaltu.aguardar_job("E1-x", max_s=0, dormir=lambda s: None)
    assert st["state"] == "running"


def test_jurimetria_real_mapeia(monkeypatch):
    monkeypatch.setattr(httpx, "post", Fake({"tjsp_code_resolve": RESOLVE, "tjsp_sentence_analyze": SENT,
                                             "tjsp_duration_analyze": DUR}))
    t = Tese(id="negativacao", nome="Negativação indevida", area="Consumidor", tribunal="TJSP")
    j = jurimetria.jurimetria_real(t)
    assert (j["casos"], j["procedente"], j["parcial"], j["improcedente"], j["meses"]) == (92462, 26, 37, 37, 10)
    assert j["ic95"]["procedente"] == [26, 27]
    assert j["assunto_tpu"]["codigo"] == 6226 and j["fonte"] == "basaltu#tjsp_sentence_analyze"
    assert j["condenacao"] == "n/d" and "consultado_em" in j
    assert set(j["avisos"]) == {"historical_rate_not_prediction", "stale_copy"}
    # outro tribunal → None, sem chamada
    assert jurimetria.jurimetria_real(Tese(id="x", nome="x", area="Trabalhista", tribunal="TRT-2")) is None


def test_fundamentacao_e_conferir(monkeypatch):
    prec = {"resultados": [{"tribunal": "STJ", "tipo": "Súmula", "numero": "385", "titulo": "Súmula nº 385 do STJ",
                            "enunciado": "Da anotação irregular...", "link": "https://stj/385"}]}
    leg = {"resultados": [{"urn": "urn:lex:br:federal:lei:1990-09-11;8078", "norma": "Lei nº 8.078", "artigo": "43",
                           "rotulo": "Art. 43", "trecho": "**Art. 43.** O consumidor ...", "link": "https://normas"}]}
    conf = {"conferidas": [{"citacao": "Súmula 385 do STJ", "status": "confirmada", "link": "https://stj/385"},
                           {"citacao": "Súmula 9999 do STJ", "status": "nao_encontrada", "observacao": "não existe"}],
            "resumo": {"confirmada": 1, "nao_encontrada": 1}}
    monkeypatch.setattr(httpx, "post", Fake({"buscar_precedentes": prec, "buscar_legislacao": leg,
                                             "conferir_citacoes": conf}))
    f = fundamentacao.fundamentar_tese(Tese(id="negativacao", nome="Negativação indevida", area="Consumidor"))
    assert f["precedentes"][0]["id"] == "STJ-Súmula-385" and f["precedentes"][0]["link"] == "https://stj/385"
    assert f["normas"][0]["urn"].startswith("urn:lex") and "**" not in f["normas"][0]["trecho"]
    c = fundamentacao.conferir(["Súmula 385 do STJ", "Súmula 9999 do STJ"])
    assert [x["citacao"] for x in c["confirmadas"]] == ["Súmula 385 do STJ"]
    assert c["nao_confirmadas"][0]["status"] == "nao_encontrada"


def test_processo_por_cnj(monkeypatch):
    d = {"meta": {"sources": ["CNJ/DataJud"], "warnings": ["movements_unavailable"]},
         "number": "1005467-90.2024.8.26.0457", "link": "https://esaj",
         "instances": [{"number": "1005467-90.2024.8.26.0457", "instance": "G1", "class": {"code": 7},
                        "subjects": [{"code": 14926}], "district": "0457", "court": "3ª Vara de Pirassununga",
                        "filed": "2024-12-31", "movements": [{"date": "2025-01-02T10:00:00", "name": "Distribuído",
                                                              "code": 26}]}]}
    fake = Fake({"tjsp_case_get": d})
    monkeypatch.setattr(httpx, "post", fake)
    pb = processo.buscar_por_cnj("10054679020248260457")
    assert pb.fonte == "basalto" and pb.tribunal == "TJSP" and pb.cnj == "1005467-90.2024.8.26.0457"
    assert pb.assuntos[0].codigo == 14926 and pb.data_ajuizamento == "2024-12-31"
    assert pb.movimentos[0].data == "2025-01-02" and pb.extras["fonte_ref"] == "basaltu#tjsp_case_get"
    assert fake.chamadas[0][1]["number"] == "1005467-90.2024.8.26.0457"
    assert processo.buscar_por_cnj("0001234-56.2024.5.02.0001") is None  # não-TJSP


def test_ingestao_usa_conector_basaltu(monkeypatch):
    from baliza.services import ingestao

    monkeypatch.setattr(processo, "buscar_por_cnj", lambda c: "ok:" + c)
    assert ingestao._buscar("123", "basaltu") == "ok:123"
    assert ingestao._buscar("123", "basalto") == "ok:123"


def test_catalogo_inclui_enriquecimento(monkeypatch, tmp_path):
    from baliza.enriquecimento import enriquecer
    from baliza.services import catalogo

    arq = tmp_path / "enr.json"
    arq.write_text(json.dumps({"negativacao": {
        "jurimetria_real": {"casos": 10, "fonte": "basaltu#tjsp_sentence_analyze", "assunto_tpu": {"codigo": 6226}},
        "precedentes": [{"id": "STJ-Súmula-385", "link": "https://stj/385", "fonte": "basaltu#buscar_precedentes"}],
        "normas": [{"urn": "urn:x", "link": "https://normas", "fonte": "basaltu#buscar_legislacao"}]}}), encoding="utf-8")
    real = enriquecer.ler
    monkeypatch.setattr(enriquecer, "ler", lambda arquivo=arq: real(arquivo))
    e = catalogo.jurimetria_tese("negativacao")
    assert e.dados["jurimetria_real"]["casos"] == 10 and e.dados["precedentes"][0]["id"] == "STJ-Súmula-385"
    assert {f.ref for f in e.fontes} >= {"basaltu#tjsp_sentence_analyze", "basaltu#buscar_precedentes"}
    assert "jurimetria_real" not in catalogo.jurimetria_tese("equiparacao").dados

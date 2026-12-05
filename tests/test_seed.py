"""D1: seeds geradas em data/seed (issue #2)."""
import json
from collections import Counter
from pathlib import Path

import pytest

from baliza.contracts import Advogado, Carteira, Tese
from baliza.graph import chaves as K

SEED = Path(__file__).resolve().parents[1] / "data" / "seed"


@pytest.fixture(scope="module")
def dados():
    ler = lambda n: json.loads((SEED / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
    return ([Carteira(**x) for x in ler("carteiras")], [Tese(**x) for x in ler("teses")],
            [Advogado(**x) for x in ler("advogados")])


def test_contagens(dados):
    cs, ts, advs = dados
    assert len(cs) == 2 and len(ts) == 12 and len(advs) == 8
    assert sum(len(c.processos) for c in cs) == 168
    assert {c.id: len(c.processos) for c in cs} == {"alfa-2026-12": 128, "beta-2026-11": 40}


def test_raiz_cnpj_nas_duas_carteiras(dados):
    for c in dados[0]:
        assert any(K.raiz_cnpj(p.empresa.documento) == "11222333" for p in c.processos if p.empresa)
    beta = next(c for c in dados[0] if c.id == "beta-2026-11")
    assert sum(p.empresa.documento == "11222333000262" for p in beta.processos) == 10


def test_padroes_plantados(dados):
    ps = [p for c in dados[0] for p in c.processos]
    mg = [p for p in ps if p.advogado_adverso and p.advogado_adverso.oab == "MG999001"]
    assert len(mg) == 12 and len({p.tese for p in mg}) == 1 and len({p.resumo for p in mg}) == 1
    assert len({p.parte_contraria.nome for p in mg}) == 12
    jr = [p for p in ps if p.parte_contraria and p.parte_contraria.nome == "J. R. Fracionado"]
    assert len(jr) == 4 and len({p.tese for p in jr}) == 1


def test_sem_a13_acidental_na_alfa(dados):
    alfa = next(c for c in dados[0] if c.id == "alfa-2026-12")
    cont = Counter((p.advogado_adverso.oab, p.tese) for p in alfa.processos)
    assert max(cont.values()) < K.A7_MIN_PROCESSOS


def test_campos_com_proveniencia(dados):
    for c in dados[0]:
        for p in c.processos:
            assert 4 <= len(p.campos) <= 6
            for campo in p.campos.values():
                assert 0.55 <= campo.confianca <= 1.0 and campo.fonte and len((campo.trecho or "").split()) <= 25
    origens = {campo.origem for c in dados[0] for p in c.processos for campo in p.campos.values()}
    assert {"planilha", "regra", "texto", "ocr", "llm"} <= origens
    assert any(p.lacunas for c in dados[0] for p in c.processos)


def test_advogados_e_desportivo(dados):
    _, ts, advs = dados
    assert [a.oab for a in advs] == [f"SP10000{i}" for i in range(1, 9)]
    assert advs[0].nome == "Ana Lima" and advs[1].nome == "Bruno Sato"
    assert all(20 <= a.capacidade <= 40 and 30 <= len(a.historico) <= 60 for a in advs)
    atleta = next(t for t in ts if t.id == "rescisao-atleta")
    assert atleta.area == "Desportivo" and atleta.jurimetria
    assert any(c.tese == "rescisao-atleta" for a in advs for c in a.historico)

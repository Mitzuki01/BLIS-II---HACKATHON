"""C5: ganhabilidade ajustada por dificuldade e matching, sobre fixture sintética com habilidades plantadas."""
import random

import pytest

from baliza.contracts import Advogado, CasoHistorico, Processo
from baliza.services import matching


@pytest.fixture(autouse=True)
def _limpa():
    matching.resetar()
    yield
    matching.resetar()


def _casos(oab, tese, depto, n, skill, rng, esperado=None):
    out = []
    for i in range(n):
        e = esperado if esperado is not None else rng.randint(20, 80)
        p = max(0.0, min(1.0, e / 100 + skill))
        r = "ganho" if rng.random() < p else "perdido"
        out.append(CasoHistorico(cnj=f"{oab}-{tese}-{i}", tese=tese, departamento=depto,
                                 exito_esperado=e, resultado=r, encerrado_em="2024-01-01"))
    return out


@pytest.fixture
def advogados():
    rng = random.Random(42)
    ana = Advogado(oab="SP100001", nome="Ana Lima", departamentos=["Trabalhista"],
                   historico=_casos("A", "horas-extras", "Trabalhista", 40, +0.3, rng)
                   + _casos("A", "icms", "Tributário", 20, -0.3, rng))
    bruno = Advogado(oab="SP100002", nome="Bruno Sato", departamentos=["Consumidor"],
                     historico=_casos("B", "negativacao", "Consumidor", 40, +0.3, rng)
                     + _casos("B", "horas-extras", "Trabalhista", 20, -0.2, rng))
    medio = Advogado(oab="SP100003", nome="Carla Médio", departamentos=["Trabalhista", "Consumidor"],
                     historico=_casos("C", "horas-extras", "Trabalhista", 30, 0.0, rng)
                     + _casos("C", "negativacao", "Consumidor", 30, 0.0, rng))
    return [ana, bruno, medio]


def _proc(cnj, tese, depto):
    return Processo(id=cnj, carteira_id="X", tese=tese, departamento=depto, valor_causa=1000.0)


def test_habilidade_plantada(advogados):
    ana = advogados[0]
    assert matching.habilidade(ana, "horas-extras", "tese")[1] > 0.1
    assert matching.habilidade(ana, "icms", "tese")[1] < 0
    p = matching.perfil(ana)
    assert p.forcas[0].chave in ("horas-extras", "Trabalhista")
    assert any(f.chave == "Tributário" for f in p.fraquezas)


def test_vencer_dificil_vale_mais_que_vencer_facil():
    def adv(esp):
        return Advogado(oab="X", nome="X", historico=[
            CasoHistorico(cnj=str(i), tese="t", departamento="d", exito_esperado=esp,
                          resultado="ganho", encerrado_em="2024") for i in range(10)])
    dificil, facil = adv(20), adv(90)
    assert matching.ganhabilidade(dificil) > matching.ganhabilidade(facil)
    assert matching.habilidade(dificil, "t")[1] > matching.habilidade(facil, "t")[1]
    assert matching.taxa_bruta(dificil) == matching.taxa_bruta(facil) == 1.0


def test_encolhimento():
    sorte = Advogado(oab="S", nome="Sorte", historico=[
        CasoHistorico(cnj=str(i), tese="t", departamento="d", exito_esperado=50, resultado="ganho",
                      encerrado_em="2024") for i in range(2)])
    consistente = Advogado(oab="C", nome="Consistente", historico=[
        CasoHistorico(cnj=str(i), tese="t", departamento="d", exito_esperado=50,
                      resultado="ganho" if i % 4 else "perdido", encerrado_em="2024") for i in range(40)])
    assert matching.taxa_bruta(sorte) > matching.taxa_bruta(consistente)
    assert matching.habilidade(sorte, "t")[1] < matching.habilidade(consistente, "t")[1]


def test_sugerir_ranqueia(advogados):
    trab = matching.sugerir(_proc("P1", "horas-extras", "Trabalhista"), advogados, 3)
    assert trab[0].oab == "SP100001"
    assert "acima do esperado" in trab[0].motivo and "carga 0/30" in trab[0].motivo
    cons = matching.sugerir(_proc("P2", "negativacao", "Consumidor"), advogados, 3)
    assert cons[0].oab == "SP100002"
    # tese sem histórico cai para o departamento
    outra = matching.sugerir(_proc("P3", "tese-nova", "Trabalhista"), advogados, 3)
    assert outra[0].oab == "SP100001"
    assert all(m.status == "sugerido" for m in trab + cons + outra)
    assert len(matching.sugerir(_proc("P4", "x", "Penal"), advogados, 3)) == 3  # ninguém é excluído


def test_carga_penaliza(advogados):
    ana = advogados[0]
    ana.capacidade = 2
    base = matching.pontuar(_proc("P1", "horas-extras", "Trabalhista"), ana).score
    matching.aceitar("Q1", ana.oab)
    matching.aceitar("Q2", ana.oab)
    assert matching.pontuar(_proc("P1", "horas-extras", "Trabalhista"), ana).score < base


def test_aceitar_recusar_meus_casos(advogados):
    procs = [_proc("P1", "horas-extras", "Trabalhista"), _proc("P2", "negativacao", "Consumidor")]
    assert matching.gerar_sugestoes(procs, advogados, chave="X") == 2
    assert matching.gerar_sugestoes(procs, advogados, chave="X") == 0  # idempotente
    casos = matching.meus_casos("SP100001", procs)
    assert [c["status"] for c in casos] == ["sugerido"]
    assert casos[0]["processo"]["tese"] == "horas-extras"
    matching.aceitar("P1", "SP100001")
    casos = matching.meus_casos("SP100001", procs)
    assert casos[0]["status"] == "aceito"
    assert matching.perfil(advogados[0]).carga_atual == 1
    matching.recusar("P2", "SP100002", "conflito")
    assert matching.meus_casos("SP100002", procs)[0]["status"] == "recusado"

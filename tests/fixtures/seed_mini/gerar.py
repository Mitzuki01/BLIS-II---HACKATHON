"""Gera a seed mínima dos testes do grafo (C2). Rodar: PYTHONPATH=. python tests/fixtures/seed_mini/gerar.py"""
import json
from pathlib import Path

from baliza.contracts import (
    Advogado, AdvogadoBruto, Campo, Carteira, CasoHistorico, Escritorio, Pessoa, Processo, Tese, risco_por_exito,
)

AQUI = Path(__file__).parent
ALFA = Pessoa(nome="Alfa Distribuidora S.A.", documento="11222333000181", tipo="empresa")
FILIAL = Pessoa(nome="Alfa Distribuidora Filial Campinas", documento="11222333000262", tipo="empresa")
BETA = Pessoa(nome="Beta Varejo S.A.", documento="44555666000199", tipo="empresa")
REPETIDO = AdvogadoBruto(nome="Dr. Fictício Repetido", oab="MG999001", polo="ativo")
RESUMO_PADRAO = ("Autor alega inscrição indevida em cadastro de inadimplentes por dívida desconhecida "
                 "e pede danos morais de dez mil reais.")
seq = 0


def proc(carteira, tese, dep, empresa, autor, adv, valor, exito, resumo, comarca="São Paulo", tribunal="TJSP"):
    global seq
    seq += 1
    return Processo(
        id=f"{1000000 + seq:07d}-{seq % 100:02d}.2024.8.26.0100", carteira_id=carteira, tese=tese, departamento=dep,
        tribunal=tribunal, comarca=comarca, parte_contraria=autor, empresa=empresa, polo_empresa="Ré",
        advogado_adverso=adv, valor_causa=valor, exito_baliza=exito, risco_comprador=risco_por_exito(exito),
        resumo=resumo, avaliacao_advogado="Possível",
        campos={"valor_causa": Campo(valor=valor, confianca=1.0, origem="planilha", fonte=f"planilha#L{seq}")},
    )


ps_a = [proc("alfa-mini", "horas-extras-gerente", "Trabalhista", ALFA, Pessoa(nome=f"Empregado {i}"),
             AdvogadoBruto(nome="Dra. Local Um", oab="SP200001"), 50000 + 1000 * i, 40 + i,
             f"Ex-gerente {i} pede horas extras.") for i in range(3)]
ps_b = [proc("beta-mini", "negativacao-indevida", "Consumidor", FILIAL,
             Pessoa(nome=f"Autor Repetido {i}", documento=f"{90000000000 + i}"), REPETIDO, 10000, 30,
             RESUMO_PADRAO, comarca="Campinas") for i in range(9)]
fracionado = Pessoa(nome="J. R. Fracionado", documento="12345678901")
ps_b += [proc("beta-mini", "negativacao-indevida", "Consumidor", BETA, fracionado,
              AdvogadoBruto(nome="Dr. Local Dois", oab="SP200002"), v, 50, f"Fracionamento parte {i}.")
         for i, v in enumerate([11000, 12000, 500000])]

carteiras = [
    Carteira(id="alfa-mini", nome="Carteira Alfa (mini)", escritorio_origem=Escritorio(nome="Moura & Teles Advogados"),
             empresa_alvo=ALFA, processos=ps_a),
    Carteira(id="beta-mini", nome="Carteira Beta Varejo (mini)",
             escritorio_origem=Escritorio(nome="Prado Rocha Sociedade de Advogados"), empresa_alvo=BETA, processos=ps_b),
]
teses = [Tese(id="horas-extras-gerente", nome="Horas extras de gerente", area="Trabalhista"),
         Tese(id="negativacao-indevida", nome="Negativação indevida", area="Consumidor")]
advs = [
    Advogado(oab="SP100001", nome="Ana Lima", departamentos=["Trabalhista"], capacidade=30, historico=[
        CasoHistorico(cnj="5000001-01.2022.5.02.0001", tese="horas-extras-gerente", departamento="Trabalhista",
                      exito_esperado=40, resultado="ganho", encerrado_em="2023-05-01")]),
    Advogado(oab="SP100002", nome="Bruno Sato", departamentos=["Consumidor"], capacidade=25, historico=[
        CasoHistorico(cnj="5000002-02.2022.8.26.0100", tese="negativacao-indevida", departamento="Consumidor",
                      exito_esperado=55, resultado="perdido", encerrado_em="2023-08-01")]),
]
for nome, objs in [("carteiras", carteiras), ("teses", teses), ("advogados", advs)]:
    (AQUI / f"{nome}.json").write_text(json.dumps([o.model_dump() for o in objs], ensure_ascii=False, indent=1),
                                       encoding="utf-8")

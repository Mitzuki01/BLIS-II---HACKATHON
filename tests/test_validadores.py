"""D5 (#5): validadores determinísticos — CNJ (mod 97 oficial, Res. 65/2008),
CPF, CNPJ (numérico e alfanumérico jul/2026), OAB, valor BRL e valor por extenso.

Ajuste do Claude na issue: os CNJs de docs/ux/baliza-ux.json são ilustrativos e
NÃO passam no mod 97 oficial — testa-se só normalizar/formatar/partes neles.
CNJs válidos nos testes são gerados com DD = 98 - (int(N+A+J+TR+O+'00') % 97).
"""
import json
import re
from pathlib import Path

import pytest

from baliza.ingest import validadores as v

UX = Path(__file__).resolve().parents[1] / "docs" / "ux" / "baliza-ux.json"


# ---------------------------------------------------------------- helpers
def dv_oficial(n: str, a: str, j: str, tr: str, o: str) -> str:
    return f"{98 - int(f'{n}{a}{j}{tr}{o}00') % 97:02d}"


def cnj_oficial(n: str, a: str = "2025", j: str = "8", tr: str = "26", o: str = "0100") -> str:
    return f"{n}-{dv_oficial(n, a, j, tr, o)}.{a}.{j}.{tr}.{o}"


def cpf_dv(base9: str) -> str:
    d = base9
    for k in (9, 10):
        soma = sum(int(d[i]) * (k + 1 - i) for i in range(k))
        d += str((soma * 10 % 11) % 10)
    return d


def cnpj_dv(base12: str) -> str:
    vals = [ord(c) - 48 for c in base12.upper()]
    d = base12.upper()
    for k in (12, 13):
        pesos = list(range(k - 7, 1, -1)) + list(range(9, 1, -1))
        r = sum(val * p for val, p in zip(vals, pesos)) % 11
        digito = "0" if r < 2 else str(11 - r)
        vals.append(ord(digito) - 48)
        d += digito
    return d


# ---------------------------------------------------------------- CNJ
def test_cnj_oficial_valido():
    for n in ("0001234", "1004518", "9876543"):
        cnj = cnj_oficial(n)
        assert v.cnj_valido(cnj), cnj
        assert v.cnj_valido(cnj.replace("-", "").replace(".", "")), cnj


def test_cnj_digito_trocado_invalido():
    cnj = cnj_oficial("0001234")
    trocado = "0001235" + cnj[7:]          # troca dígito do sequencial
    dv_trocado = cnj[:7] + ("00" if cnj[7:9] != "00" else "01") + cnj[9:]  # troca DV
    assert not v.cnj_valido(trocado)
    assert not v.cnj_valido(dv_trocado)


def test_cnjs_do_ux_normalizam_mas_nao_exigem_mod97():
    """CNJs do protótipo são ilustrativos: normalização/formatação funcionam;
    validade mod 97 não é exigida (ajuste do Claude na issue)."""
    txt = json.dumps(json.loads(UX.read_text(encoding="utf-8")))
    cnjs = sorted(set(re.findall(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}", txt)))
    assert len(cnjs) >= 5
    for cnj in cnjs:
        d = v.cnj_normalizar(cnj)
        assert d and len(d) == 20
        assert v.cnj_formatar(d) == cnj
        p = v.cnj_partes(cnj)
        assert f"{p['sequencial']}-{p['dv']}.{p['ano']}.{p['segmento']}.{p['tribunal']}.{p['origem']}" == cnj


def test_cnj_normalizar_e_formatar():
    d = v.cnj_normalizar("proc. 1004518-40.2024.8.26.0224 / TJSP")
    assert d == "10045184020248260224"
    assert v.cnj_formatar(d) == "1004518-40.2024.8.26.0224"
    assert v.cnj_normalizar("123") is None
    assert v.cnj_normalizar("") is None


def test_cnj_partes():
    p = v.cnj_partes("0001234-56.2025.5.02.0001")
    assert p == {"sequencial": "0001234", "dv": "56", "ano": "2025",
                 "segmento": "5", "tribunal": "02", "origem": "0001"}
    assert v.cnj_partes("lixo") == {}


def test_regex_cnj():
    assert v.REGEX_CNJ.search("autos 0001234-56.2025.5.02.0001 juntados")
    assert v.REGEX_CNJ.search("00012345620255020001")
    assert not v.REGEX_CNJ.search("12345")


def test_cnj_variante_legado_nao_passa_no_oficial():
    """dv_cnj do legado (sem ×100) não deve validar no mod 97 oficial —
    a tolerância à variante é do regras.cnj_valido, não deste módulo."""
    n, a, j, tr, o = "1234567", "2024", "8", "26", "0100"
    dv_legado = 98 - int(n + a + j + tr + o) % 97
    cnj_legado = f"{n}-{dv_legado:02d}.{a}.{j}.{tr}.{o}"
    oficial = cnj_oficial(n, a, j, tr, o)
    if cnj_legado != oficial:  # quando os DVs divergem, o legado é inválido
        assert not v.cnj_valido(cnj_legado)


# ---------------------------------------------------------------- CPF
def test_cpf_valido():
    for base in ("529982247", "123456789", "987654321"):
        cpf = cpf_dv(base)
        assert v.cpf_valido(cpf), cpf
        assert v.cpf_valido(f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"), cpf


def test_cpf_invalido():
    assert not v.cpf_valido("52998224700")
    assert not v.cpf_valido("11111111111")
    assert not v.cpf_valido("123")
    assert not v.cpf_valido("")


# ---------------------------------------------------------------- CNPJ
def test_cnpj_numerico_valido():
    for base in ("112223330001", "340283160001"):
        cnpj = cnpj_dv(base)
        assert v.cnpj_valido(cnpj), cnpj
        assert v.cnpj_valido(f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"), cnpj


def test_cnpj_alfanumerico_valido():
    """CNPJ alfanumérico (jul/2026): letras valem ord(c)-48."""
    cnpj = cnpj_dv("12ABC3450001")
    assert v.cnpj_valido(cnpj), cnpj
    assert v.cnpj_valido(f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}")


def test_cnpj_invalido():
    assert not v.cnpj_valido("11222333000100")
    assert not v.cnpj_valido("11111111111111")
    assert not v.cnpj_valido("12.ABC.345/0001-00")
    assert not v.cnpj_valido("")


def test_cnpj_raiz():
    assert v.cnpj_raiz("12.345.678/0001-95") == "12345678"
    assert v.cnpj_raiz("12ABC345000177") == "12ABC345"


# ---------------------------------------------------------------- OAB
@pytest.mark.parametrize("entrada,esperado", [
    ("OAB/SP 123.456", "SP123456"),
    ("OAB/SP 123.456-A", "SP123456A"),
    ("123.456/RJ", "RJ123456"),
    ("OAB-MG-987.654-E", "MG987654E"),
    ("oab pr nº 45.678 b", "PR45678B"),
])
def test_oab_formatos(entrada, esperado):
    assert v.oab_normalizar(entrada) == esperado


def test_oab_invalida():
    assert v.oab_normalizar("sem número aqui") is None
    assert v.oab_normalizar("") is None


# ---------------------------------------------------------------- valores
@pytest.mark.parametrize("entrada,esperado", [
    ("R$ 1.250.000,00", 1250000.0),
    ("R$ 45.000,00", 45000.0),
    ("1.234,56", 1234.56),
    ("15,000.00", 15000.0),   # formato dos autos legados
    ("45000", 45000.0),
])
def test_valor_brl(entrada, esperado):
    assert v.valor_brl(entrada) == pytest.approx(esperado)


def test_valor_brl_lixo():
    assert v.valor_brl("reais") is None
    assert v.valor_brl("") is None


# ---------------------------------------------------------------- extenso
@pytest.mark.parametrize("entrada,esperado", [
    ("quarenta e cinco mil reais", 45000.0),
    ("um milhão e duzentos mil reais", 1200000.0),
    ("dois milhões, quinhentos e cinquenta mil reais", 2550000.0),
    ("mil e quinhentos reais e cinquenta centavos", 1500.50),
    ("meio milhão de reais", 500000.0),
    ("trezentos e quarenta e dois reais", 342.0),
])
def test_extenso(entrada, esperado):
    assert v.extenso_para_numero(entrada) == pytest.approx(esperado)


def test_extenso_lixo():
    assert v.extenso_para_numero("banana madura") is None
    assert v.extenso_para_numero("") is None

"""D6: classificação de departamento por regras (issue #7).

Cobertura: CNJ segmento J (Trabalhista/Eleitoral/Militar), o desportivo-trabalhista
(atleta+clube com J=5), TPU por código e por nome, palavras-chave com confiança
proporcional e trecho, e o caso sem sinal que vai para a IA (C4).
"""
import pytest

from baliza.contracts import Assunto, DEPARTAMENTOS
from baliza.ingest.departamentos import classificar_departamento

CNJ_TRABALHO = "0001234-56.2025.5.02.0001"   # J=5 → Justiça do Trabalho
CNJ_ELEITORAL = "0002222-33.2024.6.15.0001"  # J=6 → Justiça Eleitoral
CNJ_MILITAR_U = "0003333-44.2023.7.00.0000"  # J=7 → Militar (União)
CNJ_MILITAR_E = "0004444-55.2023.9.21.0001"  # J=9 → Militar estadual
CNJ_FEDERAL = "0005555-66.2025.4.01.3900"    # J=4 → sem regra por segmento


def test_cnj_j5_trabalhista():
    c = classificar_departamento(CNJ_TRABALHO, [], "pedido de indenização por dano moral")
    assert c.valor == "Trabalhista"
    assert c.confianca == pytest.approx(0.95)
    assert c.origem == "regra"
    assert c.fonte == "cnj#segmento"


def test_cnj_j6_eleitoral():
    c = classificar_departamento(CNJ_ELEITORAL, [], None)
    assert c.valor == "Eleitoral"
    assert c.confianca == pytest.approx(0.95)


def test_cnj_j7_e_j9_militar():
    for cnj in (CNJ_MILITAR_U, CNJ_MILITAR_E):
        c = classificar_departamento(cnj, [], None)
        assert c.valor == "Militar"
        assert c.confianca == pytest.approx(0.95)


def test_cnj_sem_mascara_20_digitos():
    c = classificar_departamento("00022223320246150001", [], None)
    assert c.valor == "Eleitoral"


def test_desportivo_trabalhista_atleta_clube():
    """Processo na JT (J=5) de atleta contra clube → Desportivo, não Trabalhista."""
    c = classificar_departamento(
        CNJ_TRABALHO, [],
        "o atleta ajuizou reclamação contra o clube pedindo verbas rescisórias "
        "e cláusula compensatória desportiva nos termos da Lei Pelé",
    )
    assert c.valor == "Desportivo"
    assert c.confianca == pytest.approx(0.85)
    assert c.origem == "regra"


def test_exemplo_da_issue():
    c = classificar_departamento(
        "0001234-56.2025.5.02.0001", [],
        "atleta ajuizou ação; o clube recorreu; Lei Pelé aplicável",
    )
    assert c.valor == "Desportivo"


def test_j5_so_atleta_sem_clube_permanece_trabalhista():
    """Regra especial exige atleta E clube; só um deles não vira Desportivo."""
    c = classificar_departamento(CNJ_TRABALHO, [], "o atleta pede horas extras")
    assert c.valor == "Trabalhista"


def test_tpu_por_codigo_nivel1():
    c = classificar_departamento(
        None, [Assunto(nome="DIREITO DO CONSUMIDOR", codigo=1156)], None,
    )
    assert c.valor == "Consumidor"
    assert c.confianca == pytest.approx(0.9)
    assert c.fonte == "assunto#tpu:1156"


def test_tpu_por_codigo_nivel2_familia():
    """Família (5626) é nível 2 sob DIREITO CIVIL, mas departamento próprio."""
    c = classificar_departamento(None, [Assunto(nome="Família", codigo=5626)], None)
    assert c.valor == "Família"
    assert c.confianca == pytest.approx(0.9)


def test_tpu_por_nome_normalizado():
    c = classificar_departamento(
        CNJ_FEDERAL, [Assunto(nome="direito tributário")], None,
    )
    assert c.valor == "Tributário"
    assert c.fonte == "assunto#nome"


def test_tpu_por_nome_contido():
    c = classificar_departamento(
        None, [Assunto(nome="Direito Ambiental — licenciamento")], None,
    )
    assert c.valor == "Ambiental"


def test_palavras_chave_penal_conf_plena():
    texto = ("homicídio qualificado; denuncia oferecida; dosimetria da pena; "
             "tipo penal tipificado; pena privativa de liberdade")
    c = classificar_departamento(None, [], texto)
    assert c.valor == "Penal"
    assert c.confianca == pytest.approx(0.85)
    assert c.fonte == "texto#palavras-chave"
    assert len(c.trecho.split()) <= 25
    assert "homicídio" in c.trecho or "denuncia" in c.trecho


def test_palavras_chave_empate_derruba_confianca():
    """Acertos divididos entre dois departamentos → confiança < 0,8."""
    c = classificar_departamento(
        None, [], "licenciamento ambiental do clube do atleta",
    )
    assert c.valor in ("Ambiental", "Desportivo")
    assert 0.5 <= c.confianca < 0.8


def test_desportivo_fora_da_jt_por_palavras_chave():
    c = classificar_departamento(
        CNJ_FEDERAL, [],
        "transferência de atleta com direito de imagem e CNRD; STJD julgou",
    )
    assert c.valor == "Desportivo"
    assert c.confianca >= 0.8


def test_sem_sinal_vai_para_ia():
    c = classificar_departamento(None, [], "petição genérica sem termos úteis")
    assert c.valor is None
    assert c.confianca == 0.0
    assert c.origem == "regra"


def test_classe_como_fonte_quando_sem_texto():
    c = classificar_departamento(None, [], None, classe="Execução fiscal — dívida ativa")
    assert c.valor == "Tributário"


def test_desportivo_via_nome_de_assunto():
    c = classificar_departamento(
        None, [Assunto(nome="Direito do Esporte")], None,
    )
    assert c.valor == "Desportivo"


def test_valor_sempre_em_departamentos():
    amostras = [
        classificar_departamento(CNJ_TRABALHO, [], "atleta do clube"),
        classificar_departamento(None, [Assunto(nome="DIREITO CIVIL", codigo=899)], None),
        classificar_departamento(None, [], "inss aposentadoria bpc"),
    ]
    for c in amostras:
        assert c.valor in DEPARTAMENTOS

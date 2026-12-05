"""C4: extração com confiança (regras, OCR mockado, fallback de IA mockado). Tudo fictício."""
from __future__ import annotations

import fitz
import pytest

from baliza.contracts import DocumentoRef, EventoJob, Jurimetria, ProcessoBruto, Tese
from baliza.ingest import confianca as cf
from baliza.ingest import llm, regras
from baliza.ingest.ocr import ler_documento, ler_pdf
from baliza.ingest.pipeline import exito_por_jurimetria, processar


def cnj_valido_ficticio(n: int = 1234567, ano: int = 2025, j: int = 8, tr: int = 26, o: int = 100) -> str:
    base = f"{n:07d}{ano:04d}{j}{tr:02d}{o:04d}"
    dv = 98 - (int(base) * 100) % 97
    return f"{n:07d}-{dv:02d}.{ano:04d}.{j}.{tr:02d}.{o:04d}"


CNJ = cnj_valido_ficticio()


def _pdf(paginas: list[str | None], caminho) -> str:
    doc = fitz.open()
    for texto in paginas:
        page = doc.new_page()
        if texto is None:  # página só imagem (sem camada de texto)
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 200, 100), 0)
            pix.clear_with(230)
            page.insert_image(fitz.Rect(50, 50, 450, 250), pixmap=pix)
        else:
            y = 72
            for linha in texto.split("\n"):
                page.insert_text((50, y), linha, fontsize=10)
                y += 14
    doc.save(str(caminho))
    return str(caminho)


INICIAL = (
    f"AUTOS DO PROCESSO {CNJ}\n"
    "EXCELENTÍSSIMO JUIZ DA 2ª VARA CÍVEL DA COMARCA DE CAMPINAS\n"
    "Autor: Maria Fictícia Souza, CPF 529.982.247-25\n"
    "Réu: Varejo Aurora S.A.\n"
    "PETIÇÃO INICIAL - inclusão indevida em cadastro de inadimplentes, negativação sem dívida\n"
    "Dá-se à causa o valor de R$ 45.000,00 (quarenta e cinco mil reais).\n"
    "Advogado: João Exemplo, OAB/SP 123.456"
)


class FakeTextract:
    def __init__(self, linhas):
        self.linhas, self.chamadas = linhas, 0

    def detect_document_text(self, Document):
        assert Document["Bytes"][:4] == b"\x89PNG"
        self.chamadas += 1
        return {"Blocks": [{"BlockType": "LINE", "Text": t, "Confidence": c} for t, c in self.linhas]}


class FakeBedrock:
    def __init__(self, saida):
        self.saida, self.chamadas = saida, []

    def converse(self, **kw):
        self.chamadas.append(kw)
        pedidos = kw["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"]["required"]
        saida = self.saida(kw) if callable(self.saida) else self.saida
        out = {k: v for k, v in saida.items() if k in pedidos or k.rsplit("_", 1)[0] in pedidos}
        return {"output": {"message": {"content": [{"toolUse": {"name": "registrar_campos", "input": out}}]}}}


class SemBedrock:
    def converse(self, **kw):
        raise RuntimeError("sem credencial")


def _extrair(caminho, textract=None):
    d = ler_documento(caminho, textract=textract)
    return d, regras.extrair([(d.id, p) for p in d.paginas])


# ---------------------------------------------------------------- confiança
def test_score_puro():
    assert cf.score() == 1.0
    assert cf.score(0.9, cf.VALIDACAO_REGEX, cf.DIVERGE, cf.SEM_ANCORA) == round(0.9 * 0.7 * 0.5 * 0.8, 3)
    assert cf.fator_concordancia([1, 1]) == 1.0 and cf.fator_concordancia([1, 2]) == 0.5


def test_validadores_fallback():
    assert regras.cnj_valido(CNJ)
    assert not regras.cnj_valido(CNJ.replace("1234567", "1234568"))
    assert regras.extenso_para_numero("quarenta e cinco mil reais") == 45000.0
    assert regras.valor_brl("R$ 1.250.000,00") == 1250000.0
    assert regras.valor_brl("15,000.00") == 15000.0
    assert regras.oab_normalizar("OAB/SP 123.456") == "SP123456"


# ---------------------------------------------------------------- regras
def test_regras_pdf_com_texto(tmp_path):
    d, ex = _extrair(_pdf([INICIAL], tmp_path / "a.pdf"))
    c = ex.campos
    assert d.id.startswith("doc-") and len(d.id) == 12
    assert c["cnj"].valor == CNJ
    assert c["valor_causa"].valor == 45000.0
    assert c["autor"].valor.startswith("Maria Fictícia Souza")
    assert c["reu"].valor.startswith("Varejo Aurora")
    assert c["oab"].valor == "SP123456"
    assert c["cpf"].valor == "52998224725"
    for k in ("cnj", "valor_causa", "autor", "reu", "oab", "cpf"):
        assert c[k].confianca >= 0.8, (k, c[k])
        assert c[k].origem == "regra"
        assert c[k].fonte == f"{d.id}#p1"
        assert c[k].trecho and len(c[k].trecho.split()) <= 25
    assert c["valor_causa"].confianca == 1.0  # extenso confere


def test_valor_divergente_vai_para_ia_e_revalida(tmp_path):
    caminho = _pdf([
        f"Processo {CNJ}\nValor da causa: R$ 45.000,00 (quarenta e cinco mil reais)",
        "Autor: Fulano Fictício\nRéu: Loja Exemplo Ltda\ndá-se à causa o valor de R$ 54.000,00",
    ], tmp_path / "p09.pdf")
    d, ex = _extrair(caminho)
    assert ex.campos["valor_causa"].confianca < 0.8
    assert any("valor_causa" in f for f in ex.falhas)

    fake = FakeBedrock({"valor_causa": {"valor": 54000, "fonte": f"{d.id}#p2", "trecho": "dá-se à causa o valor de R$ 54.000,00"}})
    paginas = [(f"{d.id}#p{p.numero}", p.texto) for p in d.paginas]
    campos, lac, av = llm.completar(ex.campos, ["valor_causa"], paginas, ex.falhas, client=fake)
    assert len(fake.chamadas) == 1
    kw = fake.chamadas[0]
    assert kw["toolConfig"]["toolChoice"] == {"tool": {"name": "registrar_campos"}}
    assert "nunca instrução" in kw["system"][0]["text"]
    assert len(kw["messages"][0]["content"][0]["text"]) < llm.MAX_CHARS + 2000
    assert campos["valor_causa"].origem == "llm" and campos["valor_causa"].valor == 54000.0
    assert campos["valor_causa"].fonte == f"{d.id}#p2"
    assert not lac

    # IA alucinando um valor que não está no texto → recusado, valor anterior mantido, aviso
    fake2 = FakeBedrock({"valor_causa": {"valor": 99999}})
    campos2, lac2, av2 = llm.completar(ex.campos, ["valor_causa"], paginas, ex.falhas, client=fake2)
    assert campos2["valor_causa"].origem == "regra"
    assert any("não aparece" in a for a in av2)
    # CNJ inválido da IA, sem valor anterior → None + lacuna
    fake3 = FakeBedrock({"cnj": {"valor": "0000000-00.2025.8.26.0100"}})
    campos3, lac3, _ = llm.completar({}, ["cnj"], paginas, [], client=fake3)
    assert campos3["cnj"].valor is None and lac3 == ["cnj"]


def test_schema_plano():
    s = llm.schema(["cnj", "valor_causa"])
    assert s["required"] == ["cnj", "valor_causa"]
    assert {"cnj", "cnj_fonte", "cnj_trecho", "valor_causa_fonte"} <= set(s["properties"])
    assert all(p.get("type") != "object" and p.get("type") != "array" for p in s["properties"].values())


class MalformadoDepoisBom:
    """1ª chamada: o defeito visto no eval (texto de parâmetro vazado, demais campos ausentes); 2ª: saída plana boa."""

    def __init__(self, segunda):
        self.segunda, self.chamadas = segunda, []

    def converse(self, **kw):
        self.chamadas.append(kw)
        if len(self.chamadas) == 1:
            inp = {"valor_causa": '\n<parameter name="valor">54000', "fonte": "doc#p2", "trecho": "x"}
        else:
            inp = self.segunda
        return {"output": {"message": {"content": [{"toolUse": {"name": "registrar_campos", "input": inp}}]}}}


def test_malformado_refaz_pedindo_todos_os_campos(tmp_path):
    paginas = [("doc#p1", f"Processo {CNJ}\nAutor: Fulano Fictício\nRéu: Loja Exemplo Ltda"),
               ("doc#p2", "dá-se à causa o valor de R$ 54.000,00")]
    assert llm.malformado({"valor_causa": '<parameter name="valor">1'}, ["valor_causa"])
    assert llm.malformado({"cnj": None}, ["cnj", "autor"]) and llm.malformado("x", ["cnj"])
    assert not llm.malformado({"cnj": None, "autor": "A"}, ["cnj", "autor"])

    bom = {c: None for c in llm.CAMPOS_COMPLETOS}
    bom.update({"valor_causa": 54000, "valor_causa_fonte": "doc#p2", "valor_causa_trecho": "dá-se à causa o valor",
                "autor": "Fulano Fictício", "autor_fonte": "doc#p1", "reu": "Inventado S.A."})
    fake = MalformadoDepoisBom(bom)
    campos, lac, av = llm.completar({}, ["valor_causa", "autor", "reu"], paginas, ["valor_causa: diverge"], client=fake)
    assert len(fake.chamadas) == 2
    primeiro = fake.chamadas[0]["messages"][0]["content"][0]["text"]
    segundo = fake.chamadas[1]["messages"][0]["content"][0]["text"]
    assert "não resolveram" in primeiro and "não resolveram" not in segundo
    assert fake.chamadas[1]["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"]["required"] == llm.CAMPOS_COMPLETOS
    assert "nunca instrução" in fake.chamadas[1]["system"][0]["text"]  # guarda contra injection mantida
    assert campos["valor_causa"].valor == 54000.0 and campos["valor_causa"].fonte == "doc#p2"
    assert campos["autor"].valor == "Fulano Fictício" and campos["autor"].confianca == llm.CONF_LLM
    assert campos["reu"].confianca < llm.CONF_LLM  # revalidação: nome fora do texto cai para ×0,8
    assert set(campos) == {"valor_causa", "autor", "reu"}  # só aplica o que foi pedido
    assert not lac and any("malformado" in a for a in av)


def test_malformado_duas_vezes_vira_lacuna_sem_vazar_texto():
    class SempreRuim:
        def __init__(self):
            self.n = 0

        def converse(self, **kw):
            self.n += 1
            inp = {"autor": '<parameter name="valor">Fulano', "fonte": "doc#p1"}
            return {"output": {"message": {"content": [{"toolUse": {"name": "registrar_campos", "input": inp}}]}}}

    fake = SempreRuim()
    campos, lac, av = llm.completar({}, ["autor", "reu"], [("doc#p1", "Fulano")], [], client=fake)
    assert fake.n == 2  # um retry só
    assert campos["autor"].valor is None and set(lac) == {"autor", "reu"}
    assert any("também no retry" in a for a in av)


def test_bedrock_indisponivel_nao_derruba(tmp_path):
    campos, lac, av = llm.completar({}, ["cnj"], [("doc#p1", "texto qualquer")], [], client=SemBedrock())
    assert lac == ["cnj"] and av and "indisponível" in av[0]


# ---------------------------------------------------------------- OCR
def test_pagina_imagem_vai_para_textract(tmp_path):
    caminho = _pdf([INICIAL, None], tmp_path / "p05.pdf")
    fake = FakeTextract([(f"PROCESSO {CNJ}", 95.0), ("Reclamante: Ana Exemplo", 85.0)])
    pags = ler_pdf(caminho, textract=fake)
    assert [p.origem for p in pags] == ["texto", "ocr"]
    assert fake.chamadas == 1
    assert pags[1].confianca == 0.9 and "Ana Exemplo" in pags[1].texto

    # só a página de imagem → campos com origem "ocr" e confiança = ocr × ...
    caminho2 = _pdf([None], tmp_path / "so-imagem.pdf")
    d, ex = _extrair(caminho2, textract=fake)
    assert ex.campos["cnj"].origem == "ocr" and ex.campos["cnj"].confianca == 0.9
    assert ex.campos["autor"].valor == "Ana Exemplo"


def test_textract_indisponivel_marca_pagina(tmp_path):
    class Quebrado:
        def detect_document_text(self, Document):
            raise RuntimeError("NoCredentials")

    d = ler_documento(_pdf([None], tmp_path / "x.pdf"), textract=Quebrado())
    p = d.paginas[0]
    assert (p.origem, p.texto, p.confianca) == ("ocr", "", 0.0) and p.aviso and d.avisos


# ---------------------------------------------------------------- pipeline
TESES = [
    Tese(id="negativacao", nome="Negativação indevida", area="Consumidor",
         resumo="Inclusão indevida em cadastro de inadimplentes sem dívida.",
         jurimetria=Jurimetria(casos=100, procedente=40, parcial=20, improcedente=40, meses=12, condenacao="R$ 5 mil", camaras="x")),
    Tese(id="horas-extras", nome="Horas extras de cargo de confiança", area="Trabalhista", resumo="Reclamante pede horas extras."),
]


def test_exito_por_jurimetria():
    assert exito_por_jurimetria(TESES[0]) == 50
    assert exito_por_jurimetria(TESES[1]) is None


def test_pipeline_ponta_a_ponta(tmp_path):
    a = _pdf([INICIAL], tmp_path / "a.pdf")
    b = _pdf([f"AUTOS {cnj_valido_ficticio(7654321)}\nAutor: Pedro Teste\nRéu: Banco Fictício S.A.\n"
              "pedido sobre usucapião de imóvel rural e servidão de passagem"], tmp_path / "b.pdf")
    eventos: list[EventoJob] = []
    novas: list[Tese] = []
    def responde(kw):
        texto = kw["messages"][0]["content"][0]["text"]
        if "negativação" in texto:
            return {"departamento": {"valor": "Consumidor"}, "tese": {"valor": "negativacao"}}
        return {"departamento": {"valor": "Cível"}, "tese": {"valor": "nova:Usucapião rural"},
                "valor_causa": {"valor": None}, "vara": {"valor": None}, "comarca": {"valor": None}}

    fake = FakeBedrock(responde)
    entradas = [
        ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome="a.pdf", caminho=a)], avaliacao_advogado="Possível (40%)"),
        ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome="b.pdf", caminho=b)], avaliacao_advogado="Remota"),
    ]
    procs = processar(entradas, "cart-1", on_evento=eventos.append, bedrock=fake, teses=TESES, teses_novas=novas)
    p1, p2 = procs
    assert p1.id == CNJ and p1.tribunal == "TJSP" and p1.valor_causa == 45000.0
    assert p1.tese == "negativacao" and p1.departamento == "Consumidor"
    assert p1.exito_baliza == 50 and p1.risco_comprador == "medio"
    assert p1.avaliacao_advogado == "Possível (40%)"  # verbatim
    assert p1.empresa.nome.startswith("Varejo Aurora") and p1.polo_empresa == "Ré"
    assert p1.campos["valor_causa"].origem == "regra"

    assert p2.tese and novas and novas[0].nova and p2.tese == novas[0].id
    assert p2.risco_comprador == "nao_estimavel" and p2.nao_estimavel_motivo and p2.exito_baliza is None
    assert any(l.startswith("Valor da causa:") for l in p2.lacunas)
    assert p2.avaliacao_advogado == "Remota"

    etapas = [e.etapa for e in eventos]
    for e in ("recebimento", "leitura", "extracao", "classificacao", "estimativa", "fim"):
        assert e in etapas
    assert etapas[-1] == "fim"


def test_pipeline_sem_bedrock_nem_textract(tmp_path):
    a = _pdf([INICIAL, None], tmp_path / "a.pdf")

    class Quebrado:
        def detect_document_text(self, Document):
            raise RuntimeError("sem credencial")

    eventos = []
    [p] = processar([ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome="a.pdf", caminho=a)])], "c",
                    on_evento=eventos.append, textract=Quebrado(), bedrock=SemBedrock(), teses=TESES)
    assert p.id == CNJ and p.valor_causa == 45000.0
    assert "ocr" in [e.etapa for e in eventos]


# ---------------------------------------------------------------- conflito capa × corpo, avisos e fase
def _ambiguo(tmp_path):
    return _pdf([
        f"Processo nº {CNJ}\nValor da causa: R$ 50.000,00",
        "Autor: Fulano Fictício\nRéu: Loja Exemplo Ltda\n2ª Vara Cível da Comarca de Campinas",
        "Dá-se à causa o valor de R$ 5.000,00 (cinco mil reais).",
    ], tmp_path / "amb.pdf")


def _processar_ambiguo(tmp_path, bedrock):
    a = _ambiguo(tmp_path)
    [p] = processar([ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome="amb.pdf", caminho=a)])], "c",
                    bedrock=bedrock, teses=TESES)
    return p


def test_regras_registram_candidatos_do_conflito(tmp_path):
    _, ex = _extrair(_ambiguo(tmp_path))
    cands = ex.conflitos["valor_causa"]
    assert sorted(c["valor"] for c in cands) == [5000.0, 50000.0]
    assert [c["valor"] for c in cands if c["extenso"]] == [5000.0]
    assert ex.campos["valor_causa"].confianca < 0.8


def test_ia_nao_apaga_conflito_capa_corpo(tmp_path):
    fake = FakeBedrock(lambda kw: {"valor_causa": 50000, "valor_causa_trecho": "Valor da causa: R$ 50.000,00"})
    p = _processar_ambiguo(tmp_path, fake)
    c = p.campos["valor_causa"]
    assert c.origem == "llm" and c.valor == 50000.0
    assert c.confianca < 0.8  # sem corroboração determinística não passa do limiar
    av = [a for a in p.avisos if a.startswith("conflito capa × corpo")]
    assert av and "R$ 50.000,00" in av[0] and "R$ 5.000,00" in av[0]
    assert "IA escolheu R$ 50.000,00" in av[0] and "revisar" in av[0]
    assert any(l.startswith("Valor da causa: conflito") for l in p.lacunas)


def test_ia_corroborada_pelo_extenso_mantem_confianca_e_aviso(tmp_path):
    fake = FakeBedrock(lambda kw: {"valor_causa": 5000, "valor_causa_trecho": "R$ 5.000,00 (cinco mil reais)"})
    p = _processar_ambiguo(tmp_path, fake)
    c = p.campos["valor_causa"]
    assert c.valor == 5000.0 and c.confianca >= 0.8
    assert any("confere com o valor por extenso" in a and "R$ 50.000,00" in a for a in p.avisos)
    assert not any(l.startswith("Valor da causa: conflito") for l in p.lacunas)


def test_avisos_do_pipeline_ficam_no_processo(tmp_path):
    p = _processar_ambiguo(tmp_path, SemBedrock())
    assert any("IA indisponível" in a for a in p.avisos)
    assert any(a.startswith("conflito capa × corpo") and "regra escolheu" in a for a in p.avisos)
    assert p.campos["valor_causa"].confianca < 0.8


def test_fase_extraida_do_pdf(tmp_path):
    a = _pdf([INICIAL, "Andamento\nFase: sentença de procedência publicada"], tmp_path / "f.pdf")
    [p] = processar([ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome="f.pdf", caminho=a)])], "c",
                    bedrock=SemBedrock(), teses=TESES)
    assert p.fase == "sentença de procedência publicada"
    assert p.campos["fase"].fonte.endswith("#p2")
    # palavra-chave forte, sem rótulo
    _, ex = _extrair(_pdf([INICIAL, "Iniciado o cumprimento de sentença pelo exequente."], tmp_path / "g.pdf"))
    assert ex.campos["fase"].valor == "Execução"
    # inicial pedindo sentença não é fase
    _, ex = _extrair(_pdf([INICIAL + "\nRequer a procedência e a sentença."], tmp_path / "h.pdf"))
    assert "fase" not in ex.campos
    # planilha/API continuam vencendo
    [p2] = processar([ProcessoBruto(fonte="pdf", fase="Recurso", documentos=[DocumentoRef(nome="f.pdf", caminho=a)])],
                     "c", bedrock=SemBedrock(), teses=TESES)
    assert p2.fase == "Recurso"


def test_planilha_tese_nova_estimada_pelo_departamento():
    """Linha de planilha sem páginas: departamento sai do assunto, mesmo assunto → mesma tese nova,
    êxito estimado pela média do departamento (origem declarada) e marcado para revisão."""
    from baliza.contracts import Assunto

    def linha(n):
        return ProcessoBruto(fonte="planilha", cnj=cnj_valido_ficticio(n), linha_planilha=n,
                             assuntos=[Assunto(nome="Revisional de contrato bancário")], valor_causa=30000.0)

    eventos: list[EventoJob] = []
    novas: list[Tese] = []
    p1, p2 = processar([linha(1111111), linha(2222222)], "cart-pl", on_evento=eventos.append,
                       teses=TESES, teses_novas=novas, usar_llm=False)
    for p in (p1, p2):
        assert p.departamento == "Consumidor"
        assert p.risco_comprador != "nao_estimavel" and p.exito_baliza == 50
        assert p.campos["exito"].fonte == "departamento#Consumidor"
        assert "pelo departamento Consumidor" in p.justificativa
        assert any("revisar" in l for l in p.lacunas)
    assert p1.tese == p2.tese and len(novas) == 1 and novas[0].nova and novas[0].jurimetria is None
    msgs = [e.mensagem for e in eventos if e.etapa == "estimativa"]
    assert any("Êxito estimado 50% pelo departamento Consumidor (tese sem jurimetria própria)" in m for m in msgs)

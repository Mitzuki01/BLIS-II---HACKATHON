"""Gera o conjunto ouro do eval (H4): 20 PDFs sintéticos de petições iniciais + gabarito JSON.

Dificuldades: 8 fáceis (âncoras claras), 6 médios (sem âncora padrão), 4 difíceis (ruído e
ambiguidade), 2 escaneados (página como imagem com ruído → OCR pelo Textract).
Tudo fictício: nomes, CNPJs e números de processo são inventados (CNJ com dígito verificador válido).

Uso: PYTHONPATH=. python scripts/eval/gerar_ouro.py  →  data/eval/ouro/*.pdf + data/eval/ouro/gabarito.json
"""
from __future__ import annotations

import io
import json
import random
from pathlib import Path

import fitz  # PyMuPDF

from baliza.ingest import regras

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "data" / "eval" / "ouro"
rnd = random.Random(16)


# ---------------------------------------------------------------- CNJ (Res. CNJ 65/2008, mod 97)
def cnj(n: int, ano: int, j: str, tr: str, orig: str) -> str:
    base = f"{n:07d}{ano}{j}{tr}{orig}"
    dv = 98 - (int(base) * 100) % 97
    d = f"{n:07d}{dv:02d}{ano}{j}{tr}{orig}"
    assert regras.cnj_valido(d), d
    return regras.cnj_formatar(d)


def brl(v: float) -> str:
    s = f"{v:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- corpos por tese
FATOS = {
    "negativacao": ("Consumidor", "AÇÃO DECLARATÓRIA DE INEXISTÊNCIA DE DÉBITO C/C INDENIZAÇÃO POR DANOS MORAIS",
        "O autor teve seu nome inscrito nos cadastros de inadimplentes (SPC e Serasa) por débito que jamais contraiu, "
        "referente a contrato que desconhece. A negativação indevida impediu a aprovação de crédito no comércio local. "
        "Trata-se de relação de consumo (CDC, art. 14), com responsabilidade objetiva do fornecedor e dano moral in re ipsa."),
    "tarifa-cadastro": ("Consumidor", "AÇÃO REVISIONAL DE CONTRATO C/C REPETIÇÃO DE INDÉBITO",
        "No contrato de financiamento de veículo foi cobrada tarifa de cadastro e tarifa de avaliação do bem, sem "
        "prestação de serviço correspondente. Pede-se a restituição em dobro dos valores (CDC, art. 42, parágrafo único) "
        "e a revisão das cláusulas abusivas, à luz dos Temas 618 e 958 do STJ."),
    "atraso-entrega": ("Consumidor", "AÇÃO DE OBRIGAÇÃO DE FAZER C/C INDENIZAÇÃO",
        "O consumidor adquiriu produto pela loja virtual da ré com prazo de entrega de 10 dias úteis. Passados 60 dias, "
        "o produto não foi entregue, nem houve estorno no cartão de crédito. Pede-se a entrega ou a restituição do valor "
        "pago, além de dano moral pelo atraso na entrega."),
    "cobranca-cancelamento": ("Consumidor", "AÇÃO DE REPETIÇÃO DE INDÉBITO C/C DANOS MORAIS",
        "A autora solicitou o cancelamento do plano de telefonia e internet, com protocolo registrado, mas a ré seguiu "
        "emitindo faturas e efetuou cobrança após o cancelamento por quatro meses, com débito automático em conta."),
    "vicio-produto": ("Consumidor", "AÇÃO DE RESTITUIÇÃO DE VALORES POR VÍCIO DO PRODUTO",
        "O refrigerador adquirido apresentou defeito no compressor dentro do prazo de garantia. Encaminhado à assistência "
        "técnica, o vício do produto não foi sanado em 30 dias (CDC, art. 18), o que autoriza a substituição ou a "
        "restituição imediata da quantia paga."),
    "horas-extras-confianca": ("Trabalhista", "RECLAMAÇÃO TRABALHISTA",
        "O reclamante foi contratado como gerente de loja, mas não detinha poderes de gestão: não admitia, não demitia e "
        "cumpria jornada controlada das 8h às 20h. Não se enquadra no art. 62, II, da CLT, sendo devidas as horas extras "
        "além da 8ª diária e 44ª semanal, com reflexos em DSR, férias, 13º salário e FGTS."),
    "equiparacao": ("Trabalhista", "RECLAMAÇÃO TRABALHISTA",
        "A reclamante exercia as mesmas funções do paradigma, com idêntica produtividade e perfeição técnica, no mesmo "
        "estabelecimento, recebendo salário 30% inferior. Requer a equiparação salarial (CLT, art. 461) e as diferenças "
        "salariais com reflexos em verbas rescisórias e FGTS."),
    "insalubridade": ("Trabalhista", "RECLAMAÇÃO TRABALHISTA",
        "O reclamante trabalhou exposto a agentes químicos (hidrocarbonetos e óleos minerais) sem fornecimento regular de "
        "EPI, nos termos do Anexo 13 da NR-15. Requer o adicional de insalubridade em grau máximo e reflexos, mediante "
        "perícia técnica."),
    "icms-pis-cofins": ("Tributário", "MANDADO DE SEGURANÇA",
        "A impetrante, sujeita ao regime não cumulativo, recolhe PIS e Cofins com o ICMS destacado nas notas fiscais "
        "incluído na base de cálculo. O STF, no Tema 69 (RE 574.706), fixou que o ICMS não compõe a base do PIS e da "
        "Cofins. Requer a exclusão e a compensação do indébito tributário dos últimos cinco anos."),
    "iss-software": ("Tributário", "AÇÃO ANULATÓRIA DE DÉBITO FISCAL",
        "O Município lavrou auto de infração exigindo ISS sobre licença de uso de software padronizado. A autora sustenta "
        "a incidência exclusiva do ISS e a impossibilidade de bitributação com o ICMS cobrado pela Fazenda estadual, nos "
        "termos das ADIs 1.945 e 5.659."),
}

PESSOAS = ["Maria Aparecida dos Santos", "João Carlos Ferreira", "Ana Paula Ribeiro Lima", "Carlos Eduardo Nogueira",
           "Fernanda Souza Matos", "Ricardo Alves Pereira", "Juliana Costa Barbosa", "Paulo Henrique Moreira",
           "Luciana Martins Rocha", "Roberto Carlos Teixeira", "Patrícia Gomes Araújo", "Marcos Vinícius Lopes",
           "Sandra Regina Cardoso", "Eduardo Lima Fontes", "Tatiane Oliveira Prado", "Gustavo Henrique Dias",
           "Camila Rezende Torres", "André Luiz Siqueira", "Beatriz Fonseca Melo", "Rafael Antunes Brito"]
EMPRESAS = {
    "Consumidor": ["Banco Meridional S.A.", "Loja Rápida Comércio Eletrônico Ltda.", "Telefonia Horizonte S.A.",
                   "Financeira Atlântica de Crédito S.A.", "Eletro Lar Magazine Ltda."],
    "Trabalhista": ["Supermercados Bom Preço Ltda.", "Indústria Metalúrgica Vale Verde Ltda.",
                    "Transportes Rodoviários Sul Ltda.", "Distribuidora Aurora de Alimentos S.A."],
}
ADVS = ["Helena Duarte Campos", "Sérgio Bastos Leal", "Mônica Freitas Vieira", "Otávio Rangel Pires", "Lívia Prates Moura"]


def caso(i: int, tese: str, dif: str) -> dict:
    dep, classe, fatos = FATOS[tese]
    autor = PESSOAS[i % len(PESSOAS)]
    uf = rnd.choice(["SP", "SP", "SP", "RJ", "MG"])
    oab_num = rnd.randint(100000, 499999)
    valor = round(rnd.choice([12_000, 18_500, 25_000, 38_740.55, 45_000, 62_300.10, 87_500, 120_000, 254_900.37]) +
                  rnd.choice([0, 0, 0.5, 0.75]), 2)
    if dep == "Trabalhista":
        tr = {"SP": "02", "RJ": "01", "MG": "03"}[uf]
        numero = cnj(rnd.randint(1000, 1999999), 2025, "5", tr, f"{rnd.randint(1, 90):04d}")
        reu = rnd.choice(EMPRESAS["Trabalhista"])
        vara = f"{rnd.randint(1, 89)}ª Vara do Trabalho"
        cidade = {"SP": "São Paulo", "RJ": "Rio de Janeiro", "MG": "Belo Horizonte"}[uf]
    elif dep == "Tributário":
        if tese == "icms-pis-cofins":
            numero = cnj(rnd.randint(1000, 9999999), 2025, "4", "03", "6100")
            reu = "União (Fazenda Nacional)"
            vara = f"{rnd.randint(1, 26)}ª Vara Federal Cível"
            cidade = "São Paulo"
            uf = "SP"
        else:
            numero = cnj(rnd.randint(1000, 9999999), 2025, "8", "26", "0053")
            reu = "Município de São Paulo"
            vara = f"{rnd.randint(1, 15)}ª Vara da Fazenda Pública"
            cidade = "São Paulo"
            uf = "SP"
        autor = rnd.choice(["Software Norte Sistemas Ltda.", "Indústria Têxtil Paraíso S.A.", "Comercial Guará Ltda."])
    else:
        tj = {"SP": ("26", "0100", "São Paulo"), "RJ": ("19", "0001", "Rio de Janeiro"), "MG": ("13", "0024", "Belo Horizonte")}[uf]
        numero = cnj(rnd.randint(1000, 9999999), 2025, "8", tj[0], tj[1])
        reu = rnd.choice(EMPRESAS["Consumidor"])
        vara = f"{rnd.randint(1, 45)}ª Vara Cível"
        cidade = tj[2]
    return {"i": i, "dif": dif, "tese": tese, "departamento": dep, "classe": classe, "fatos": fatos, "autor": autor,
            "reu": reu, "uf": uf, "oab": f"{uf}{oab_num}", "oab_num": oab_num, "valor": valor, "cnj": numero,
            "vara": vara, "cidade": cidade, "adv": rnd.choice(ADVS)}


# ---------------------------------------------------------------- redação por dificuldade
def _polos(c):
    if c["departamento"] == "Trabalhista":
        return "RECLAMANTE", "RECLAMADA"
    if c["classe"] == "MANDADO DE SEGURANÇA":
        return "IMPETRANTE", "IMPETRADO"
    return "AUTOR", "RÉU"


def texto_facil(c) -> list[str]:
    pa, pp = _polos(c)
    juizo = f"EXCELENTÍSSIMO SENHOR DOUTOR JUIZ DE DIREITO DA {c['vara'].upper()} DA COMARCA DE {c['cidade'].upper()}/{c['uf']}"
    if c["departamento"] == "Trabalhista":
        juizo = f"EXCELENTÍSSIMO SENHOR DOUTOR JUIZ DA {c['vara'].upper()} DE {c['cidade'].upper()}/{c['uf']}"
    p1 = (f"{juizo}\n\nProcesso nº {c['cnj']}\n\n{c['classe']}\n\n"
          f"{pa}: {c['autor']}, inscrito(a) no cadastro competente, residente em {c['cidade']}/{c['uf']}\n"
          f"{pp}: {c['reu']}, pessoa jurídica de direito privado\n\n"
          f"I. DOS FATOS\n\n{c['fatos']}\n")
    p2 = (f"II. DOS PEDIDOS\n\nAnte o exposto, requer a citação da parte contrária e a total procedência dos pedidos, "
          f"com a condenação nas custas e honorários de sucumbência.\n\n"
          f"Valor da causa: R$ {brl(c['valor'])}\n\nNestes termos, pede deferimento.\n\n"
          f"{c['cidade']}, 14 de março de 2025.\n\n{c['adv']}\nOAB/{c['uf']} {c['oab_num']}\n")
    return [p1, p2]


def texto_medio(c) -> list[str]:
    estilo = c["i"] % 3
    oab_txt = [f"OAB-{c['uf']} n.º {c['oab_num'] // 1000}.{c['oab_num'] % 1000:03d}",
               f"OAB {c['oab_num']} {c['uf']}",
               f"inscrita na Ordem dos Advogados do Brasil, Seção {c['uf']}, sob o n.º {c['oab_num']}"][estilo]
    valor_txt = [f"Para os fins do art. 291 do CPC, atribui-se à demanda o montante de R$ {brl(c['valor'])}.",
                 f"O proveito econômico perseguido corresponde a R$ {brl(c['valor'])}, quantia que se indica como valor da demanda para efeitos fiscais.",
                 f"Estima-se o benefício econômico pretendido em R$ {brl(c['valor'])}, o qual se indica para fins de alçada."][estilo]
    p1 = (f"AO JUÍZO DA {c['vara'].upper()} - {c['cidade'].upper()}\n\n"
          f"Autos n. {c['cnj']}\n\n"
          f"{c['autor'].upper()}, brasileiro(a), portador(a) de documento de identidade, domiciliado(a) em {c['cidade']}, "
          f"por sua advogada que esta subscreve, vem, respeitosamente, propor a presente {c['classe'].lower()} contra "
          f"{c['reu'].upper()}, com sede na capital, pelas razões de fato e de direito a seguir expostas.\n\n"
          f"{c['fatos']}\n")
    p2 = (f"Requer a procedência integral, com inversão do ônus da prova e condenação em honorários.\n\n{valor_txt}\n\n"
          f"Termos em que pede deferimento.\n\n{c['adv']}, {oab_txt}\n")
    return [p1, p2]


EXT = {12000.0: "doze mil reais", 25000.0: "vinte e cinco mil reais", 45000.0: "quarenta e cinco mil reais",
       87500.0: "oitenta e sete mil e quinhentos reais", 120000.0: "cento e vinte mil reais"}


def texto_dificil(c) -> list[str]:
    d = c["cnj"].replace("-", "- ", 1)  # ruído de digitação: espaço quebra o padrão
    errado = "0" + c["cnj"][1:7] + "-99" + c["cnj"][10:]  # protocolo administrativo com DV inválido
    outra_vara = f"{int(c['vara'].split('ª')[0]) + 7}ª {c['vara'].split('ª ', 1)[1]}"
    pa, pp = _polos(c)
    p1 = (f"EXMO. SR. DR. JUIZ DA {c['vara'].upper()} DE {c['cidade'].upper()}\n\n"
          f"Distribuição por dependência - processo {d}\n(protocolo administrativo anterior: {errado})\n\n"
          f"{c['autor']}, já qualificado(a) nos autos, em litígio com {c['reu']}, vem expor e requerer.\n\n"
          f"Esclarece que tramitou perante a {outra_vara} ação cautelar preparatória, extinta sem julgamento de mérito, "
          f"razão pela qual a presente é dirigida a este Juízo.\n\n{c['fatos']}\n\n"
          f"A título de danos morais pleiteia R$ {brl(round(c['valor'] / 3, 2))}, e a título de danos materiais o restante.\n")
    ext = EXT.get(c["valor"], "trinta mil reais")
    errado_ext = "dez mil reais" if ext != "dez mil reais" else "onze mil reais"
    p2 = (f"Dá-se à causa o valor de R$ {brl(c['valor'])} ({errado_ext}).\n\n"
          f"{pa} ................ {c['autor']}\n{pp} ................ {c['reu']}\n\n"
          f"P. deferimento.\n{c['adv']} - OAB/{c['uf']} {c['oab_num']}\n")
    return [p1, p2]


# ---------------------------------------------------------------- PDF
def pdf_texto(paginas: list[str]) -> bytes:
    doc = fitz.open()
    for t in paginas:
        pg = doc.new_page(width=595, height=842)
        pg.insert_textbox(fitz.Rect(60, 60, 535, 790), t, fontsize=10.5, fontname="helv", lineheight=1.35)
    return doc.tobytes()


def pdf_escaneado(paginas: list[str], semente: int) -> bytes:
    from PIL import Image, ImageFilter

    r = random.Random(semente)
    origem = fitz.open(stream=pdf_texto(paginas), filetype="pdf")
    out = fitz.open()
    for pg in origem:
        pix = pg.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
        img = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        img = img.rotate(r.uniform(-0.8, 0.8), fillcolor=255, resample=Image.BICUBIC)
        px = img.load()
        for _ in range(img.width * img.height // 160):  # sal e pimenta leve
            x, y = r.randrange(img.width), r.randrange(img.height)
            px[x, y] = r.choice([0, 90, 200])
        img = img.filter(ImageFilter.GaussianBlur(0.5))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=70)
        np = out.new_page(width=595, height=842)
        np.insert_image(np.rect, stream=buf.getvalue())
    return out.tobytes()


PLANO = (
    [("facil", t) for t in ["negativacao", "tarifa-cadastro", "horas-extras-confianca", "icms-pis-cofins",
                            "atraso-entrega", "equiparacao", "vicio-produto", "insalubridade"]]
    + [("medio", t) for t in ["negativacao", "cobranca-cancelamento", "horas-extras-confianca", "iss-software",
                              "tarifa-cadastro", "insalubridade"]]
    + [("dificil", t) for t in ["negativacao", "equiparacao", "atraso-entrega", "vicio-produto"]]
    + [("escaneado", t) for t in ["cobranca-cancelamento", "horas-extras-confianca"]]
)


def main() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    gabarito = []
    for i, (dif, tese) in enumerate(PLANO, start=1):
        c = caso(i, tese, dif)
        if dif == "dificil":
            c["valor"] = rnd.choice([12000.0, 25000.0, 45000.0, 87500.0, 120000.0])
        paginas = {"facil": texto_facil, "medio": texto_medio, "dificil": texto_dificil, "escaneado": texto_facil}[dif](c)
        dados = pdf_escaneado(paginas, i) if dif == "escaneado" else pdf_texto(paginas)
        nome = f"ouro-{i:02d}-{dif}.pdf"
        (SAIDA / nome).write_bytes(dados)
        gabarito.append({
            "arquivo": nome, "dificuldade": dif, "cnj": c["cnj"], "valor_causa": c["valor"], "autor": c["autor"],
            "reu": c["reu"], "oab": c["oab"], "vara": c["vara"], "departamento": c["departamento"], "tese": tese,
        })
    (SAIDA / "gabarito.json").write_text(json.dumps(gabarito, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(gabarito)} PDFs em {SAIDA}")


if __name__ == "__main__":
    main()

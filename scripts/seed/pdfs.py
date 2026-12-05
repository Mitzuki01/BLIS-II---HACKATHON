"""PDFs sintéticos das fontes citadas na seed: data/seed/docs/<doc-id>.pdf.

    python -m scripts.seed.pdfs

Para cada `doc-xxxxxxxx#pN` citado em `campos[].fonte` de data/seed/carteiras.json, gera um PDF pequeno
cuja página N contém, literalmente, o `trecho` do campo. As demais páginas trazem enchimento plausível
(cabeçalho da peça com o CNJ, partes, fatos, valor da causa). Toda página leva o carimbo
"DOCUMENTO SINTÉTICO · DADOS FICTÍCIOS". Determinístico: mesma seed → mesmos bytes.
Só gera documentos efetivamente citados (rastreabilidade: dá pra abrir a fonte na página certa).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parents[2]
SEED = RAIZ / "data" / "seed" / "carteiras.json"
SAIDA = RAIZ / "data" / "seed" / "docs"

CARIMBO = "DOCUMENTO SINTÉTICO · DADOS FICTÍCIOS"
FONTE_DOC = re.compile(r"^(doc-[\w.-]+)#p(\d+)$")
A4 = pymupdf.paper_rect("a4")
MARGEM = 64
DATA_FIXA = "D:20261201000000Z"


def doc_id(pid: str, sufixo: str) -> str:  # igual a scripts/seed/gerar.py
    return "doc-" + hashlib.sha1(f"{pid}:{sufixo}".encode()).hexdigest()[:8]


def brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _nome(p: dict | None, padrao: str) -> str:
    return (p or {}).get("nome") or padrao


def _paginas(proc: dict, tipo: str) -> list[tuple[str, list[str]]]:
    """Enchimento por página: (título, parágrafos). Peça fictícia, linguagem plausível."""
    cnj = proc["id"]
    autor = _nome(proc.get("parte_contraria"), "Parte autora")
    empresa = _nome(proc.get("empresa"), "Empresa ré")
    adv = proc.get("advogado_adverso") or {}
    vara = " · ".join(x for x in (proc.get("vara"), proc.get("comarca"), proc.get("tribunal")) if x)
    valor = brl(proc.get("valor_causa") or 0)
    resumo = proc.get("resumo") or ""
    if tipo == "contestacao":
        andamentos = "; ".join(f"{a['data']} {a['evento']}" for a in proc.get("andamento") or [])
        return [
            ("CONTESTAÇÃO", [
                f"Excelentíssimo(a) Senhor(a) Juiz(a) de Direito da {vara or 'Vara competente'}.",
                f"Processo nº {cnj}",
                f"{empresa}, já qualificada, nos autos da ação movida por {autor}, vem apresentar CONTESTAÇÃO "
                "pelas razões de fato e de direito a seguir expostas.",
                f"Histórico processual: {andamentos or 'sem andamentos registrados'}.",
            ]),
            ("PRELIMINARES", [
                "Preliminarmente, a ré impugna a gratuidade de justiça requerida e o valor atribuído à causa.",
                "Requer ainda a juntada dos documentos que acompanham esta peça.",
            ]),
            ("DO MÉRITO", [
                f"A pretensão autoral não merece acolhida. Em síntese, alega a parte autora: {resumo}",
                "Os fatos narrados não encontram amparo na documentação contratual juntada aos autos.",
            ]),
            ("DOS PEDIDOS", [
                "Ante o exposto, requer a total improcedência dos pedidos, com a condenação da parte autora "
                "nos ônus da sucumbência.",
                "Termos em que pede deferimento.",
            ]),
        ]
    return [
        ("PETIÇÃO INICIAL", [
            f"Excelentíssimo(a) Senhor(a) Juiz(a) de Direito da {vara or 'Vara competente'}.",
            f"Processo nº {cnj}",
            f"Autor(a): {autor}. Ré: {empresa} (CNPJ {(proc.get('empresa') or {}).get('documento') or 'não informado'}).",
            f"Advogado(a): {adv.get('nome', 'não informado')} · OAB {adv.get('oab', '—')}.",
            f"Valor da causa: {valor}. Distribuição: {proc.get('distribuicao') or '—'}.",
        ]),
        ("DOS FATOS", [
            f"{resumo}",
            "A parte autora buscou solução administrativa, sem êxito, conforme protocolos anexos.",
        ]),
        ("DO DIREITO", [
            "Aplica-se ao caso o Código de Defesa do Consumidor e a jurisprudência dominante do tribunal.",
            "A conduta da ré caracteriza falha na prestação do serviço e enseja reparação.",
        ]),
        ("DOS PEDIDOS", [
            "Requer a citação da ré, a procedência dos pedidos e a condenação nas verbas de sucumbência.",
            f"Dá-se à causa o valor de {valor}.",
        ]),
    ]


def _escrever(pagina: pymupdf.Page, y: float, texto: str, tam: float = 10.5, fonte: str = "helv",
              cor=(0.1, 0.1, 0.12)) -> float:
    caixa = pymupdf.Rect(MARGEM, y, A4.width - MARGEM, A4.height - MARGEM)
    sobra = pagina.insert_textbox(caixa, texto, fontsize=tam, fontname=fonte, color=cor, lineheight=1.35)
    usado = (caixa.height - sobra) if sobra >= 0 else caixa.height
    return y + usado + tam * 0.9


def gerar_pdf(proc: dict, tipo: str, citados: dict[int, list[str]]) -> bytes:
    enchimento = _paginas(proc, tipo)
    n = max([len(enchimento), *citados])
    doc = pymupdf.open()
    for i in range(1, n + 1):
        pg = doc.new_page(width=A4.width, height=A4.height)
        # carimbo
        pg.draw_rect(pymupdf.Rect(0, 0, A4.width, 30), color=None, fill=(0.23, 0.12, 0.24))
        pg.insert_text((MARGEM, 19), CARIMBO, fontsize=9, fontname="hebo", color=(0.96, 0.94, 0.9))
        pg.insert_text((A4.width - MARGEM - 60, 19), f"pág. {i}/{n}", fontsize=9, fontname="helv",
                       color=(0.96, 0.94, 0.9))
        titulo, pars = enchimento[i - 1] if i <= len(enchimento) else ("DOCUMENTOS ANEXOS", [
            "Seguem anexos os documentos que instruem a peça, numerados em ordem cronológica."])
        y = 64
        y = _escrever(pg, y, titulo, tam=14, fonte="hebo", cor=(0.23, 0.12, 0.24))
        y = _escrever(pg, y, f"Processo nº {proc['id']}", tam=9, fonte="cour", cor=(0.35, 0.1, 0.24))
        for t in pars:
            y = _escrever(pg, y, t)
        for t in citados.get(i, []):
            y = _escrever(pg, y + 4, t)  # trecho citado, literal
        pg.insert_text((MARGEM, A4.height - 30), f"{CARIMBO} · {proc['id']}", fontsize=7.5, fontname="helv",
                       color=(0.5, 0.5, 0.5))
    doc.set_metadata({"title": f"{tipo} · {proc['id']}", "author": "Baliza (seed sintética)",
                      "creator": "scripts/seed/pdfs.py", "producer": "pymupdf", "creationDate": DATA_FIXA,
                      "modDate": DATA_FIXA, "subject": CARIMBO})
    dados = doc.tobytes(garbage=4, deflate=True, no_new_id=True)
    doc.close()
    return dados


def main() -> None:
    carteiras = json.loads(SEED.read_text(encoding="utf-8"))
    SAIDA.mkdir(parents=True, exist_ok=True)
    gerados = 0
    total = 0
    validos: set[str] = set()
    for cart in carteiras:
        for proc in cart.get("processos", []):
            citados: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
            for campo in (proc.get("campos") or {}).values():
                m = FONTE_DOC.match(campo.get("fonte") or "")
                if not m:
                    continue
                trecho = campo.get("trecho") or ""
                lista = citados[m.group(1)][int(m.group(2))]
                if trecho and trecho not in lista:
                    lista.append(trecho)
            for did, paginas in sorted(citados.items()):
                tipo = "contestacao" if did == doc_id(proc["id"], "contestacao") else "inicial"
                dados = gerar_pdf(proc, tipo, paginas)
                (SAIDA / f"{did}.pdf").write_bytes(dados)
                validos.add(f"{did}.pdf")
                gerados += 1
                total += len(dados)
    for velho in SAIDA.glob("*.pdf"):
        if velho.name not in validos:
            velho.unlink()
    print(f"{gerados} PDFs em {SAIDA.relative_to(RAIZ)} · {total / 1024:.0f} KiB")


if __name__ == "__main__":
    main()

"""D3 (#4): conector de arquivo (planilha xlsx/csv, zip, pdf) → list[ProcessoBruto].

Só dados brutos, como vieram: sem estimativa nem classificação.

- xlsx/csv: colunas mapeadas por sinônimos (sem diferenciar maiúsculas/acentos);
  coluna desconhecida vai para extras com o nome normalizado. linha_planilha guardada.
- zip: descompacta em diretório temporário; planilhas viram processos e cada PDF
  vira ProcessoBruto(fonte="pdf", documentos=[DocumentoRef]), com o CNJ tirado do
  nome do arquivo quando houver.
- pdf: devolve DocumentoRef — a leitura e o OCR ficam no pipeline (C4).
"""
from __future__ import annotations

import csv
import logging
import re
import tempfile
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from baliza.contracts import AdvogadoBruto, Assunto, DocumentoRef, ParteBruta, ProcessoBruto
from baliza.ingest import regras

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- sinônimos
SINONIMOS: dict[str, set[str]] = {
    "cnj": {"processo", "numero", "numero do processo", "n do processo", "nº do processo", "no do processo", "n. do processo", "nr do processo", "num do processo", "n processo judicial", "numero processo", "n processo",
            "no processo", "processo n", "cnj", "processo judicial"},
    "valor_causa": {"valor da causa", "valor", "valor causa", "valor_da_causa", "valor em risco"},
    "avaliacao_advogado": {"prognostico", "avaliacao", "avaliacao do advogado", "avaliacao advogado",
                          "risco", "probabilidade", "prognostico do anterior"},
    "fase": {"fase", "fase processual", "situacao", "status", "etapa"},
    "orgao_julgador": {"vara", "orgao", "orgao julgador", "juizo", "vara/juizo", "juizo/vara"},
    "autor": {"autor", "autora", "parte contraria", "reclamante", "requerente", "exequente",
              "impetrante", "polo ativo"},
    "reu": {"reu", "re", "reclamado", "reclamada", "executado", "executada", "requerido",
            "requerida", "impetrado", "polo passivo", "parte adversa"},
    "assunto": {"assunto", "assuntos", "tema", "materia", "objeto", "tese", "teses", "tese juridica"},
    "tribunal": {"tribunal", "justica", "tj"},
    "comarca": {"comarca", "foro", "cidade"},
    "data_ajuizamento": {"data de ajuizamento", "ajuizamento", "distribuicao", "data distribuicao",
                          "data de distribuicao", "data ajuizamento"},
    "classe": {"classe", "classe processual", "tipo de acao", "acao"},
    "advogado": {"advogado", "advogado responsavel", "responsavel", "advogada"},
    "empresa": {"empresa", "cliente", "polo da empresa", "polo passivo empresa"},
    "proximo_prazo": {"proximo prazo", "prazo", "data limite", "vencimento", "data do prazo", "audiencia",
                      "data da audiencia", "data do vencimento"},
    "prazo_descricao": {"tipo de prazo", "descricao do prazo", "providencia", "ato", "tipo do prazo"},
}


def _norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")
    return " ".join(s.lower().split())


_SINONIMO_NORM: dict[str, str] = {}
for _campo, _nomes in SINONIMOS.items():
    for _n in _nomes:
        _SINONIMO_NORM[_norm(_n)] = _campo


def _colunas(header: list[str]) -> dict[int, str]:
    """índice da coluna → campo, pelo sinônimo; desconhecida → 'extras:<nome>'."""
    mapa = {}
    for i, h in enumerate(header):
        n = _norm(h)
        if not n:
            continue
        mapa[i] = _SINONIMO_NORM.get(n, f"extras:{n}")
    return mapa


def _eh_empresa(nome: str) -> bool:
    return bool(re.search(r"\b(s\.?/?a\.?|ltda|s/a|eireli|me\b|epp\b|sa\b|holding|banco|seguradora)\b",
                          _norm(nome)))


def _tipo_pessoa(nome: str) -> str:
    return "empresa" if _eh_empresa(nome) else "pessoa"


def _doc_pessoa(nome: str) -> Optional[str]:
    return None  # planilha do legado não traz documento da parte


def data_prazo(v) -> Optional[date]:
    """dd/mm/aaaa, aaaa-mm-dd (com ou sem hora), datetime/date do openpyxl ou número de série do Excel."""
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", s)
    try:
        if m:
            d, mes, a = (int(x) for x in m.groups())
            return date(a + 2000 if a < 100 else a, mes, d)
        m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
        if m:
            return date(*(int(x) for x in m.groups()))
        if re.fullmatch(r"\d{4,5}(\.0+)?", s):  # série do Excel (dias desde 30/12/1899)
            n = int(float(s))
            if 20000 < n < 80000:
                return date(1899, 12, 30) + timedelta(days=n)
    except ValueError:
        return None
    return None


def _linha_para_bruto(mapa: dict[int, str], linha: list, n_linha: int, fonte: str = "planilha") -> Optional[ProcessoBruto]:
    campos: dict[str, str] = {}
    extras: dict[str, str] = {}
    for i, campo in mapa.items():
        v = linha[i].strip() if i < len(linha) and isinstance(linha[i], str) else linha[i] if i < len(linha) else None
        if v is None or v == "":
            continue
        v = str(v).strip()
        if campo.startswith("extras:"):
            extras[campo[7:]] = v
        else:
            campos[campo] = v
    if not campos:
        return None

    partes, advogados, assuntos = [], [], []
    if autor := campos.get("autor"):
        partes.append(ParteBruta(nome=autor, polo="ativo", tipo=_tipo_pessoa(autor), documento=_doc_pessoa(autor)))
    if reu := campos.get("reu"):
        partes.append(ParteBruta(nome=reu, polo="passivo", tipo=_tipo_pessoa(reu), documento=_doc_pessoa(reu)))
    if adv := campos.get("advogado"):
        advogados.append(AdvogadoBruto(nome=adv))
    if ass := campos.get("assunto"):
        assuntos.append(Assunto(nome=ass))

    valor = regras.valor_brl(campos["valor_causa"]) if campos.get("valor_causa") else None
    cnj = campos.get("cnj")
    pb = ProcessoBruto(
        cnj=cnj.strip() if cnj else None,
        fonte=fonte,
        tribunal=campos.get("tribunal"),
        classe=campos.get("classe"),
        assuntos=assuntos,
        orgao_julgador=campos.get("orgao_julgador"),
        comarca=campos.get("comarca"),
        data_ajuizamento=campos.get("data_ajuizamento"),
        valor_causa=valor,
        fase=campos.get("fase"),
        partes=partes,
        advogados=advogados,
        avaliacao_advogado=campos.get("avaliacao_advogado"),  # como veio
        linha_planilha=n_linha,
        proximo_prazo=data_prazo(campos.get("proximo_prazo")),
        prazo_descricao=campos.get("prazo_descricao"),
        extras=extras,
    )
    return pb


# ---------------------------------------------------------------- planilhas
def _ler_csv(caminho: Path) -> list[list[str]]:
    texto = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texto = caminho.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if texto is None:
        return []
    cab = texto.splitlines()[0] if texto.splitlines() else ""
    delim = ";" if cab.count(";") > cab.count(",") else ","
    return list(csv.reader(texto.splitlines(), delimiter=delim))


def _ler_xlsx(caminho: Path) -> list[list[str]]:
    from openpyxl import load_workbook
    wb = load_workbook(caminho, read_only=True, data_only=True)
    ws = wb.active
    linhas = [[("" if c is None else str(c)) for c in row] for row in ws.iter_rows(values_only=True)]
    wb.close()
    return linhas


def _ler_planilha(linhas: list[list[str]], n_inicial: int = 1) -> list[ProcessoBruto]:
    # acha a linha de cabeçalho: a primeira que mapear ≥ 2 colunas conhecidas
    cab_i = 0
    for i, linha in enumerate(linhas[:15]):
        conhecidas = sum(1 for c in linha if _norm(c) in _SINONIMO_NORM)
        if conhecidas >= 2:
            cab_i = i
            break
    mapa = _colunas(linhas[cab_i])
    out = []
    for n, linha in enumerate(linhas[cab_i + 1:], start=cab_i + 1 + n_inicial):
        pb = _linha_para_bruto(mapa, linha, n)
        if pb:
            out.append(pb)
    return out


# ---------------------------------------------------------------- pdf e zip
_RE_CNJ_NOME = re.compile(r"(\d{7})-?(\d{2})\.?(\d{4})\.?(\d)\.?(\d{2})\.?(\d{4})")


def _cnj_do_nome(nome: str) -> Optional[str]:
    m = _RE_CNJ_NOME.search(nome)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}.{m.group(3)}.{m.group(4)}.{m.group(5)}.{m.group(6)}"


def _pdf_para_bruto(caminho: Path) -> ProcessoBruto:
    return ProcessoBruto(
        cnj=_cnj_do_nome(caminho.name),
        fonte="pdf",
        documentos=[DocumentoRef(nome=caminho.name, caminho=str(caminho), mime="application/pdf")],
    )


def _ler_zip(caminho: Path) -> list[ProcessoBruto]:
    tmp = Path(tempfile.mkdtemp(prefix="baliza-zip-"))
    out: list[ProcessoBruto] = []
    with zipfile.ZipFile(caminho) as z:
        z.extractall(tmp)
    for p in sorted(tmp.rglob("*")):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        if ext in (".csv", ".xlsx"):
            linhas = _ler_csv(p) if ext == ".csv" else _ler_xlsx(p)
            out.extend(_ler_planilha(linhas))
        elif ext == ".pdf":
            out.append(_pdf_para_bruto(p))
    return out


# ---------------------------------------------------------------- API
def ler_arquivo(caminho) -> list[ProcessoBruto]:
    """Lê um arquivo de entrada (xlsx, csv, zip ou pdf) → list[ProcessoBruto]."""
    p = Path(caminho)
    ext = p.suffix.lower()
    if ext == ".csv":
        return _ler_planilha(_ler_csv(p))
    if ext == ".xlsx":
        return _ler_planilha(_ler_xlsx(p))
    if ext == ".zip":
        return _ler_zip(p)
    if ext == ".pdf":
        return [_pdf_para_bruto(p)]
    raise ValueError(f"formato não suportado: {p.name!r}")

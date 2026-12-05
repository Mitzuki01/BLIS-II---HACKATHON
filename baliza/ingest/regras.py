"""Extração por regex + âncoras. Cada resultado sai como Campo com confiança, origem, fonte e trecho.

Validadores: usa `baliza.ingest.validadores` (D4) quando existir; senão, fallbacks internos mínimos.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable, Optional

from baliza.contracts import Campo
from baliza.ingest import confianca as cf
from baliza.ingest.ocr import Pagina

CAMPOS_REGRA = ["cnj", "valor_causa", "autor", "reu", "cpf", "cnpj", "oab", "vara", "comarca"]


# ---------------------------------------------------------------- validadores (D4 com fallback)
def _cnj_valido_local(s: str) -> bool:
    d = re.sub(r"\D", "", s or "")
    if len(d) != 20:
        return False
    n, dv, a, j, tr, o = d[:7], d[7:9], d[9:13], d[13], d[14:16], d[16:]
    return int(n + a + j + tr + o + dv) % 97 == 1


def _cnj_formatar_local(d: str) -> str:
    d = re.sub(r"\D", "", d)
    return f"{d[:7]}-{d[7:9]}.{d[9:13]}.{d[13]}.{d[14:16]}.{d[16:]}"


def _cpf_valido_local(s: str) -> bool:
    d = re.sub(r"\D", "", s or "")
    if len(d) != 11 or d == d[0] * 11:
        return False
    for k in (9, 10):
        soma = sum(int(d[i]) * (k + 1 - i) for i in range(k))
        if (soma * 10 % 11) % 10 != int(d[k]):
            return False
    return True


def _cnpj_valido_local(s: str) -> bool:
    c = re.sub(r"[^0-9A-Za-z]", "", s or "").upper()
    if len(c) != 14 or not c[-2:].isdigit() or c == c[0] * 14:
        return False
    vals = [ord(x) - 48 for x in c]
    for k in (12, 13):
        pesos = list(range(k - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum(v * p for v, p in zip(vals[:k], pesos))
        r = soma % 11
        if (0 if r < 2 else 11 - r) != vals[k]:
            return False
    return True


def _oab_normalizar_local(s: str) -> Optional[str]:
    s = re.sub(r"(?i)\boab\b", " ", s or "")
    m = re.search(r"([A-Za-z]{2})\D{0,6}?([\d.]{2,9})\s*-?\s*([ABEabe])?\b", s or "")
    if not m:
        m2 = re.search(r"([\d.]{2,9})\s*-?\s*([ABEabe])?\s*/\s*(?:OAB\s*/?\s*)?([A-Za-z]{2})", s or "")
        if not m2:
            return None
        uf, num, suf = m2.group(3), m2.group(1), m2.group(2)
    else:
        uf, num, suf = m.group(1), m.group(2), m.group(3)
    num = num.replace(".", "")
    if not num.isdigit():
        return None
    return f"{uf.upper()}{num}{(suf or '').upper()}"


_UNID = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
    "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14,
    "catorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19,
    "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70,
    "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200,
    "trezentos": 300, "trezentas": 300, "quatrocentos": 400, "quatrocentas": 400, "quinhentos": 500,
    "quinhentas": 500, "seiscentos": 600, "seiscentas": 600, "setecentos": 700, "setecentas": 700,
    "oitocentos": 800, "oitocentas": 800, "novecentos": 900, "novecentas": 900,
}


def _inteiro_extenso(palavras: list[str]) -> Optional[int]:
    total, atual, achou = 0, 0, False
    for w in palavras:
        if w in _UNID:
            atual += _UNID[w]
            achou = True
        elif w in ("milhao", "milhoes"):
            total += (atual or 1) * 1_000_000
            atual, achou = 0, True
        elif w in ("bilhao", "bilhoes"):
            total += (atual or 1) * 1_000_000_000
            atual, achou = 0, True
        elif w == "mil":
            total += (atual or 1) * 1000
            atual, achou = 0, True
        elif w in ("e", "de"):
            continue
        else:
            return None
    return total + atual if achou else None


def _extenso_local(s: str) -> Optional[float]:
    t = re.sub(r"[^a-z ]", " ", sem_acento(s or "").lower())
    partes = re.split(r"\breais\b|\breal\b", t, maxsplit=1)
    inteiro = _inteiro_extenso(partes[0].split())
    if inteiro is None:
        return None
    cent = 0
    if len(partes) > 1 and "centavo" in partes[1]:
        cent = _inteiro_extenso(partes[1].replace("centavos", " ").replace("centavo", " ").split()) or 0
    return float(inteiro) + cent / 100.0


def _validador(nome: str, fallback: Callable) -> Callable:
    try:  # D4 (Devin) quando já estiver na main
        from baliza.ingest import validadores  # type: ignore

        f = getattr(validadores, nome, None)
        if callable(f):
            def seguro(*a, _f=f, **k):
                try:
                    return _f(*a, **k)
                except Exception:
                    return fallback(*a, **k)
            return seguro
    except Exception:
        pass
    return fallback


def _cnj_valido_legado(s: str) -> bool:
    """Variante do gerador legado (legacy/pipeline/gerar_ficticio.py): DV = 98 - (NAJTRO mod 97), sem o ×100."""
    d = re.sub(r"\D", "", s or "")
    if len(d) != 20:
        return False
    return 98 - int(d[:7] + d[9:]) % 97 == int(d[7:9])


def cnj_valido(s: str) -> bool:
    # aceita o padrão da Res. CNJ 65/2008 e a variante dos autos fictícios legados
    return bool(_validador("cnj_valido", _cnj_valido_local)(s)) or _cnj_valido_local(s) or _cnj_valido_legado(s)


def cnj_formatar(s: str) -> str:
    return _validador("cnj_formatar", _cnj_formatar_local)(re.sub(r"\D", "", s))


def cpf_valido(s: str) -> bool:
    return bool(_validador("cpf_valido", _cpf_valido_local)(s))


def cnpj_valido(s: str) -> bool:
    return bool(_validador("cnpj_valido", _cnpj_valido_local)(s))


def oab_normalizar(s: str) -> Optional[str]:
    return _validador("oab_normalizar", _oab_normalizar_local)(s)


def extenso_para_numero(s: str) -> Optional[float]:
    v = _validador("extenso_para_numero", _extenso_local)(s)
    return v if v is not None else _extenso_local(s)


def valor_brl(s: str) -> Optional[float]:
    """Aceita "1.250.000,00" (BR) e "15,000.00" (formato dos autos legados)."""
    t = re.sub(r"[^\d.,]", "", s or "").strip(".,")
    if not t or not re.search(r"\d", t):
        return None
    m = re.search(r"[.,](\d{1,2})$", t)
    if m:
        inteiro, dec = t[: m.start()], m.group(1)
    else:
        inteiro, dec = t, "0"
    inteiro = re.sub(r"[.,]", "", inteiro) or "0"
    try:
        return float(f"{int(inteiro)}.{dec}")
    except ValueError:
        return None


# ---------------------------------------------------------------- texto
def sem_acento(s: str) -> str:
    """Remove acentos preservando o comprimento (índices batem com o original)."""
    out = []
    for c in s:
        lc = c.lower()
        d = unicodedata.normalize("NFKD", lc)
        out.append(d[0] if d and len(lc) == 1 else c)
    return "".join(out)


def trecho(texto: str, ini: int, fim: int, max_palavras: int = 25) -> str:
    antes = texto[:ini].split()[-6:]
    meio = texto[ini:fim].split()
    depois = texto[fim:].split()
    sobra = max(0, max_palavras - len(antes) - len(meio))
    palavras = (antes + meio + depois[:sobra])[:max_palavras]
    return " ".join(palavras)


@dataclass
class Achado:
    valor: object
    pagina: Pagina
    doc: str
    ini: int
    fim: int
    validacao: float
    ancora: bool

    def campo(self, concordancia: float = 1.0) -> Campo:
        p = self.pagina
        conf = cf.score(p.confianca, self.validacao, concordancia, cf.fator_ancora(self.ancora))
        return Campo(
            valor=self.valor, confianca=conf, origem="ocr" if p.origem == "ocr" else "regra",
            fonte=f"{self.doc}#p{p.numero}", trecho=trecho(p.texto, self.ini, self.fim),
        )


@dataclass
class Extracao:
    campos: dict[str, Campo] = field(default_factory=dict)
    falhas: list[str] = field(default_factory=list)  # motivos legíveis: "valor_causa: fontes divergem"
    paginas_relevantes: dict[str, list[str]] = field(default_factory=dict)  # campo → ["doc#p2", ...]
    # campo → candidatos distintos quando as fontes do documento divergem:
    # [{"valor", "fonte", "extenso": bool (extenso confere com o numeral)}]
    conflitos: dict[str, list[dict]] = field(default_factory=dict)


# ---------------------------------------------------------------- regexes
RE_CNJ = re.compile(r"(?<!\d)(\d{7})-?(\d{2})\.?(\d{4})\.?(\d)\.?(\d{2})\.?(\d{4})(?!\d)")
ANCORA_CNJ = re.compile(r"(processo|autos|n[º°o.]|cnj)[^\n]{0,30}$")
RE_VALOR = re.compile(r"[Rr]\$\s*([\d][\d.,]*\d|\d)")
ANCORA_VALOR = re.compile(
    r"valor\s+da\s+causa|d[a]-se\s+(?:a|ao?)\s+(?:presente\s+)?(?:causa|acao|demanda)\s+o\s+valor"
    r"|atribui-se\s+(?:a|ao?)\s+(?:presente\s+)?(?:causa|acao|demanda)"
)
RE_EXTENSO = re.compile(r"^\s*\(([^)]{3,160})\)")
RE_AUTOR = re.compile(r"(?:^|\n)\s*(autora?|requerentes?|reclamantes?|exequentes?|impetrantes?)\s*:\s*([^\n]{2,120})")
RE_REU = re.compile(r"(?:^|\n)\s*(reu|re|requerid[oa]s?|reclamad[oa]s?|executad[oa]s?|impetrad[oa])\s*:\s*([^\n]{2,120})")
RE_EM_FACE = re.compile(r"em\s+face\s+de\s+([^\n,;]{2,100})")
RE_CPF = re.compile(r"(?<![\d.])(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11})(?![\d-])")
RE_CNPJ = re.compile(r"(?<![\w.])([0-9a-z]{2}\.[0-9a-z]{3}\.[0-9a-z]{3}/[0-9a-z]{4}-\d{2})(?![\d])")
RE_OAB = re.compile(r"oab\s*[/\-:]?\s*([a-z]{2})\s*(?:n[º°o.]*\s*)?([\d.]{2,9}(?:\s*-?\s*[abe]\b)?)"
                    r"|([\d.]{2,9})\s*/\s*oab\s*[/\-]?\s*([a-z]{2})\b"
                    r"|oab\s*(?:n[º°o.]*\s*)?([\d.]{2,9})\s*/\s*([a-z]{2})\b")
RE_VARA = re.compile(r"(\d{1,3}\s*[ªaº°o]?\s*vara\b[^\n,;]{0,80}|vara\s+(?:unica|civel|criminal|do\s+trabalho|federal)[^\n,;]{0,60})")
RE_COMARCA = re.compile(r"comarca\s+de\s+([^\n,;/]{2,60})|foro\s+(?:regional\s+)?(?:de|do|da)?\s*([^\n,;/]{2,50})")

_NOME_FIM = re.compile(r"\s*(,|\bcpf\b|\bcnpj\b|\binscrit|\bportador|\bpor seu|\bvem\b|\bja qualificad|\bqualificad|\(|$)")


def _limpa_nome(orig: str, norm: str) -> str:
    m = _NOME_FIM.search(norm)
    nome = orig[: m.start()] if m else orig
    return nome.strip(" .:-\t")


def _iter_paginas(paginas: list[tuple[str, Pagina]]):
    for doc, p in paginas:
        if p.texto:
            yield doc, p, sem_acento(p.texto)


# ---------------------------------------------------------------- extratores
def _cnj(paginas) -> tuple[list[Achado], list[str]]:
    achados, invalidos = [], []
    for doc, p, n in _iter_paginas(paginas):
        for m in RE_CNJ.finditer(n):
            dig = "".join(m.groups())
            if not cnj_valido(dig):
                invalidos.append(dig)
                continue
            anc = bool(ANCORA_CNJ.search(n[max(0, m.start() - 40): m.start()]))
            achados.append(Achado(cnj_formatar(dig), p, doc, m.start(), m.end(), cf.VALIDACAO_CHECKSUM, anc))
    return achados, invalidos


def _valores(paginas) -> tuple[list[Achado], list[str]]:
    """Valores ancorados ou acompanhados de extenso. Extenso que bate = checksum."""
    achados, notas = [], []
    for doc, p, n in _iter_paginas(paginas):
        ancoras = [a.end() for a in ANCORA_VALOR.finditer(n)]
        for m in RE_VALOR.finditer(n):
            v = valor_brl(m.group(1))
            if v is None:
                continue
            anc = any(0 <= m.start() - a <= 60 for a in ancoras)
            ext = RE_EXTENSO.match(n[m.end():])
            validacao = cf.VALIDACAO_FORMATO
            fim = m.end()
            if ext:
                v_ext = extenso_para_numero(ext.group(1))
                if v_ext is not None:
                    fim = m.end() + ext.end()
                    if abs(v_ext - v) < 0.01:
                        validacao = cf.VALIDACAO_CHECKSUM
                    else:
                        validacao = cf.VALIDACAO_REGEX
                        notas.append(f"valor_causa: extenso ({v_ext:,.2f}) diverge do numeral ({v:,.2f})")
            if anc or ext:
                achados.append(Achado(v, p, doc, m.start(), fim, validacao, anc))
    return achados, notas


def _nome_por_ancora(regex, paginas, grupo_nome: int = 2) -> list[Achado]:
    out = []
    for doc, p, n in _iter_paginas(paginas):
        for m in regex.finditer(n):
            ini, fim = m.span(grupo_nome)
            nome = _limpa_nome(p.texto[ini:fim], n[ini:fim])
            if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", nome)) >= 3:
                out.append(Achado(nome, p, doc, ini, ini + len(nome), cf.VALIDACAO_FORMATO, True))
    return out


def _docs(regex, validar, paginas, normalizar=lambda s: s) -> list[Achado]:
    out = []
    for doc, p, n in _iter_paginas(paginas):
        for m in regex.finditer(n):
            bruto = p.texto[m.start(1): m.end(1)]
            if validar(bruto):
                out.append(Achado(normalizar(bruto), p, doc, m.start(1), m.end(1), cf.VALIDACAO_CHECKSUM, True))
    return out


def _oab(paginas) -> list[Achado]:
    out = []
    for doc, p, n in _iter_paginas(paginas):
        for m in RE_OAB.finditer(n):
            if m.group(1):
                uf, num = m.group(1), m.group(2)
            elif m.group(3):
                num, uf = m.group(3), m.group(4)
            else:
                num, uf = m.group(5), m.group(6)
            oab = oab_normalizar(f"OAB/{uf.upper()} {num.upper()}")
            if oab:
                out.append(Achado(oab, p, doc, m.start(), m.end(), cf.VALIDACAO_FORMATO, True))
    return out


def _simples(regex, paginas, montar) -> list[Achado]:
    out = []
    for doc, p, n in _iter_paginas(paginas):
        for m in regex.finditer(n):
            r = montar(m, p.texto, n)
            if r:
                valor, ini, fim = r
                out.append(Achado(valor, p, doc, ini, fim, cf.VALIDACAO_FORMATO, True))
    return out


def _vara(m, orig, norm):
    ini, fim = m.span(1)
    return orig[ini:fim].strip(" .:-"), ini, fim


def _comarca(m, orig, norm):
    g = 1 if m.group(1) else 2
    ini, fim = m.span(g)
    v = orig[ini:fim].strip(" .:-")
    return (v, ini, fim) if len(v) >= 2 else None


def _melhor(achados: list[Achado], chave=lambda a: a.valor) -> tuple[Optional[Achado], float]:
    """Escolhe o achado (prefere âncora e validação) e calcula concordância entre os valores."""
    if not achados:
        return None, 1.0
    conc = cf.fator_concordancia([chave(a) for a in achados])
    melhor = max(achados, key=lambda a: (a.ancora, a.validacao, a.pagina.confianca, -a.pagina.numero))
    return melhor, conc


# ---------------------------------------------------------------- entrada
def extrair(paginas: list[tuple[str, Pagina]]) -> Extracao:
    """`paginas`: [(doc_id, Pagina), ...] de todos os documentos de um processo."""
    ex = Extracao()

    def registra(nome: str, achados: list[Achado], chave=lambda a: a.valor, motivo_div: str = "fontes divergem"):
        a, conc = _melhor(achados, chave)
        if a is None:
            ex.falhas.append(f"{nome}: não encontrado")
            return
        ex.campos[nome] = a.campo(conc)
        ex.paginas_relevantes[nome] = sorted({f"{x.doc}#p{x.pagina.numero}" for x in achados})
        if conc < 1.0:
            vals = sorted({str(chave(x)) for x in achados})
            ex.falhas.append(f"{nome}: {motivo_div} ({' vs '.join(vals)})")
            vistos: dict = {}
            for x in sorted(achados, key=lambda x: (x.doc, x.pagina.numero, x.ini)):
                c = vistos.setdefault(chave(x), {"valor": x.valor, "fonte": f"{x.doc}#p{x.pagina.numero}",
                                                 "extenso": False})
                c["extenso"] = c["extenso"] or x.validacao == cf.VALIDACAO_CHECKSUM
            ex.conflitos[nome] = list(vistos.values())

    cnjs, invalidos = _cnj(paginas)
    registra("cnj", cnjs)
    if invalidos and "cnj" not in ex.campos:
        ex.falhas.append(f"cnj: {len(invalidos)} número(s) com dígito verificador inválido")

    valores, notas = _valores(paginas)
    registra("valor_causa", valores, motivo_div="valores diferentes no documento")
    ex.falhas.extend(notas)

    autores = _nome_por_ancora(RE_AUTOR, paginas)
    reus = _nome_por_ancora(RE_REU, paginas) or _nome_por_ancora(RE_EM_FACE, paginas, 1)
    norm = lambda a: sem_acento(str(a.valor)).lower()  # noqa: E731
    registra("autor", autores, chave=norm)
    registra("reu", reus, chave=norm)

    # cpf/cnpj: vários distintos é normal (uma parte de cada lado) → sem penalidade de concordância
    for k, achs in (
        ("cpf", _docs(RE_CPF, cpf_valido, paginas, lambda s: re.sub(r"\D", "", s))),
        ("cnpj", _docs(RE_CNPJ, cnpj_valido, paginas, lambda s: re.sub(r"[^0-9A-Za-z]", "", s).upper())),
    ):
        a, _ = _melhor(achs)
        if a:
            ex.campos[k] = a.campo(1.0)

    oabs = _oab(paginas)
    a, _ = _melhor(oabs)
    if a:  # várias OABs (uma por polo) é normal
        ex.campos["oab"] = a.campo(1.0)
        ex.campos["oab"].valor = sorted({x.valor for x in oabs}) if len({x.valor for x in oabs}) > 1 else a.valor
    else:
        ex.falhas.append("oab: não encontrado")

    registra("vara", _simples(RE_VARA, paginas, _vara), chave=norm)
    registra("comarca", _simples(RE_COMARCA, paginas, _comarca), chave=norm)

    f = fase(paginas)
    if f:
        ex.campos["fase"] = f.campo(1.0)
    return ex


# ---------------------------------------------------------------- fase processual
RE_FASE = re.compile(r"(?:^|\n)\s*(?:fase|situacao)(?:\s+(?:processual|do\s+processo))?\s*:\s*([^\n]{2,80})")
# palavras-chave fortes (não basta "sentença" solta: a inicial sempre pede uma). Ordem = prioridade.
FASE_CHAVES = [
    ("Arquivado", re.compile(r"autos\s+arquivados|arquivado\s+definitivamente|arquivamento\s+definitivo|baixa\s+definitiva")),
    ("Execução", re.compile(r"cumprimento\s+de\s+sentenca|fase\s+de\s+execucao|execucao\s+de\s+sentenca")),
    ("Recurso", re.compile(r"recurso\s+de\s+apelacao|apelacao\s+interposta|recurso\s+interposto|recurso\s+inominado"
                           r"|agravo\s+de\s+instrumento")),
    ("Sentença", re.compile(r"sentenca\s+(?:de\s+\w+\s+)?(?:publicada|proferida)|julgo\s+(?:parcialmente\s+)?"
                            r"(?:procedente|improcedente)")),
]


def fase(paginas: list[tuple[str, Pagina]]) -> Optional[Achado]:
    """"Fase:"/"Situação:" explícito (a última ocorrência vence: andamentos vêm depois da capa); senão a
    palavra-chave mais avançada (arquivado > execução > recurso > sentença)."""
    explicitos: list[Achado] = []
    chaves: list[tuple[int, Achado]] = []
    for doc, p, n in _iter_paginas(paginas):
        for m in RE_FASE.finditer(n):
            ini, fim = m.span(1)
            v = p.texto[ini:fim].strip(" .:-;")
            if len(v) >= 2:
                explicitos.append(Achado(v, p, doc, ini, fim, cf.VALIDACAO_FORMATO, True))
        for prio, (nome, rx) in enumerate(FASE_CHAVES):
            m = rx.search(n)
            if m:
                chaves.append((prio, Achado(nome, p, doc, m.start(), m.end(), cf.VALIDACAO_REGEX, False)))
    if explicitos:
        return explicitos[-1]
    if chaves:
        return min(chaves, key=lambda x: x[0])[1]
    return None

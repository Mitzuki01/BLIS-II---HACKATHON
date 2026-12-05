"""D5 (#5): validadores determinísticos usados pela extração com confiança. Só stdlib.

CNJ: mod 97 oficial da Res. CNJ 65/2008 — DD = 98 - (int(N+A+J+TR+O+"00") % 97),
ou seja, int(N+A+J+TR+O+DD) % 97 == 1. (O dv_cnj de legacy/pipeline/gerar_ficticio.py:13
omite o "00" e gera DV fora do padrão; quem aceita as duas variantes é regras.cnj_valido.)

CNPJ: aceita o alfanumérico de jul/2026 — cada caractere vale ord(c)-48.
"""
from __future__ import annotations

import re
from typing import Optional

# ---------------------------------------------------------------- CNJ
# Com máscara (NNNNNNN-DD.AAAA.J.TR.OOOO, separadores opcionais) ou 20 dígitos corridos.
REGEX_CNJ: re.Pattern = re.compile(
    r"(?<!\d)(\d{7})-?(\d{2})\.?(\d{4})\.?(\d)\.?(\d{2})\.?(\d{4})(?!\d)"
)


def cnj_normalizar(s: str) -> Optional[str]:
    """Devolve os 20 dígitos do CNJ (N+DV+A+J+TR+O) ou None."""
    d = re.sub(r"\D", "", s or "")
    return d if len(d) == 20 else None


def cnj_valido(s: str) -> bool:
    """mod 97 oficial (Res. CNJ 65/2008): int(N+A+J+TR+O+DD) % 97 == 1."""
    d = cnj_normalizar(s)
    if not d:
        return False
    n, dv, a, j, tr, o = d[:7], d[7:9], d[9:13], d[13], d[14:16], d[16:]
    return int(n + a + j + tr + o + dv) % 97 == 1


def cnj_formatar(digitos20: str) -> str:
    """20 dígitos → NNNNNNN-DD.AAAA.J.TR.OOOO."""
    d = re.sub(r"\D", "", digitos20 or "")
    if len(d) != 20:
        raise ValueError(f"cnj_formatar espera 20 dígitos, veio {digitos20!r}")
    return f"{d[:7]}-{d[7:9]}.{d[9:13]}.{d[13]}.{d[14:16]}.{d[16:]}"


def cnj_partes(s: str) -> dict:
    """{sequencial, dv, ano, segmento, tribunal, origem} — strings; {} se não der p/ normalizar."""
    d = cnj_normalizar(s)
    if not d:
        return {}
    return {
        "sequencial": d[:7],
        "dv": d[7:9],
        "ano": d[9:13],
        "segmento": d[13],
        "tribunal": d[14:16],
        "origem": d[16:],
    }


def dv_cnj_oficial(n: str, aaaa: str, j: str, tr: str, oooo: str) -> int:
    """DD oficial: 98 - (int(N+A+J+TR+O+'00') % 97)."""
    return 98 - int(f"{n}{aaaa}{j}{tr}{oooo}00") % 97


# ---------------------------------------------------------------- CPF
def cpf_valido(s: str) -> bool:
    d = re.sub(r"\D", "", s or "")
    if len(d) != 11 or d == d[0] * 11:
        return False
    for k in (9, 10):
        soma = sum(int(d[i]) * (k + 1 - i) for i in range(k))
        if (soma * 10 % 11) % 10 != int(d[k]):
            return False
    return True


# ---------------------------------------------------------------- CNPJ
def _cnpj_limpo(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", s or "").upper()


def cnpj_valido(s: str) -> bool:
    """CNPJ numérico ou alfanumérico (jul/2026): cada caractere vale ord(c)-48."""
    c = _cnpj_limpo(s)
    if len(c) != 14 or not c[-2:].isdigit() or c == c[0] * 14:
        return False
    vals = [ord(x) - 48 for x in c]
    for k in (12, 13):
        pesos = list(range(k - 7, 1, -1)) + list(range(9, 1, -1))
        r = sum(v * p for v, p in zip(vals[:k], pesos)) % 11
        if (0 if r < 2 else 11 - r) != vals[k]:
            return False
    return True


def cnpj_raiz(s: str) -> str:
    """8 primeiros caracteres do CNPJ limpo (sem pontuação)."""
    return _cnpj_limpo(s)[:8]


# ---------------------------------------------------------------- OAB
_RE_OAB = re.compile(
    r"(?:\boab\b[\s/\-:]*)?"                        # prefixo OAB opcional
    r"([A-Za-z]{2})\s*[\s/\-]?\s*(?:n[º°o.]*\s*)?"  # UF antes do número
    r"([\d.]{2,9})"                                # número
    r"\s*-?\s*([ABEabe])?\b"                       # sufixo A/B/E opcional
    r"|([\d.]{2,9})\s*/\s*(?:oab\s*[/\-]?\s*)?([A-Za-z]{2})\s*-?\s*([ABEabe])?\b",  # número/UF
    re.IGNORECASE,
)


def oab_normalizar(s: str) -> Optional[str]:
    """'OAB/SP 123.456' → 'SP123456'; '123.456/RJ-A' → 'RJ123456A'. None se não der."""
    m = _RE_OAB.search(s or "")
    if not m:
        return None
    if m.group(2):  # UF antes
        uf, num, suf = m.group(1), m.group(2), m.group(3)
    else:
        num, uf, suf = m.group(4), m.group(5), m.group(6)
    num = num.replace(".", "")
    if not num.isdigit():
        return None
    return f"{uf.upper()}{num}{(suf or '').upper()}"


# ---------------------------------------------------------------- valores
def valor_brl(s: str) -> Optional[float]:
    """'R$ 1.250.000,00' → 1250000.0 · aceita '15,000.00' (formato dos autos legados)."""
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


_UNID = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4,
    "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11,
    "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14, "quinze": 15,
    "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20,
    "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70,
    "oitenta": 80, "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200,
    "duzentas": 200, "trezentos": 300, "trezentas": 300, "quatrocentos": 400,
    "quatrocentas": 400, "quinhentos": 500, "quinhentas": 500, "seiscentos": 600,
    "seiscentas": 600, "setecentos": 700, "setecentas": 700, "oitocentos": 800,
    "oitocentas": 800, "novecentos": 900, "novecentas": 900,
}
_MULT = {"mil": 1_000, "milhao": 1_000_000, "milhoes": 1_000_000,
         "bilhao": 1_000_000_000, "bilhoes": 1_000_000_000}


def _sem_acento(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _inteiro_extenso(palavras: list[str]) -> Optional[float]:
    total, atual, achou = 0.0, 0.0, False
    for w in palavras:
        if w in _UNID:
            atual += _UNID[w]
            achou = True
        elif w in ("meio", "meia"):
            atual = 0.5 if atual == 0 else atual + 0.5
            achou = True
        elif w in _MULT:
            total += (atual or 1) * _MULT[w]
            atual, achou = 0.0, True
        elif w in ("e", "de", "do", "da", "dos", "das"):
            continue
        else:
            return None
    return total + atual if achou else None


def extenso_para_numero(s: str) -> Optional[float]:
    """'quarenta e cinco mil reais' → 45000.0 · 'meio milhão' → 500000.0 · até bilhões."""
    t = re.sub(r"[^a-z ]", " ", _sem_acento(s or "").lower())
    partes = re.split(r"\breais\b|\breal\b", t, maxsplit=1)
    inteiro = _inteiro_extenso(partes[0].split())
    if inteiro is None:
        return None
    cent = 0.0
    if len(partes) > 1 and "centavo" in partes[1]:
        cent = _inteiro_extenso(
            partes[1].replace("centavos", " ").replace("centavo", " ").split()
        ) or 0
    return inteiro + cent / 100.0

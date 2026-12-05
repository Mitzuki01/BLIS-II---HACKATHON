"""D6: classificação de departamento por regras — CNJ segmento J, TPU, palavras-chave.

Cascata (doc da issue #7), primeiro resultado com confiança >= 0,8 ou o melhor:

1. Desportivo-trabalhista: segmento J = 5 E "atleta" E "clube" no texto → Desportivo (0,85).
   Atleta profissional é desportivo-trabalhista; o escritório trata como Desportivo.
2. Segmento J do CNJ: 5 → Trabalhista, 6 → Eleitoral, 7/9 → Militar (0,95).
3. Assunto TPU, por código ou por nome normalizado → departamento (0,9).
4. Palavras-chave no texto: confiança = 0,5 + 0,35 * (acertos do melhor / total) ∈ [0,5; 0,85],
   com trecho de até 25 palavras em volta do primeiro acerto.
5. Nada → Campo(valor=None, confianca=0), que o C4 manda para a IA.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from baliza.contracts import Assunto, Campo, DEPARTAMENTOS

_REF = Path(__file__).resolve().parents[2] / "data" / "ref"

_CONF_CNJ = 0.95
_CONF_TPU = 0.9
_CONF_KW_MIN = 0.5
_CONF_KW_SPAN = 0.35  # 0,5 + 0,35 * proporção → [0,5; 0,85]
_CONF_DESPORTIVO_J5 = 0.85

# Segmento J do CNJ → departamento (5 Justiça do Trabalho; 6 Eleitoral; 7 e 9 Militares)
_SEGMENTO_J = {"5": "Trabalhista", "6": "Eleitoral", "7": "Militar", "9": "Militar"}

_CNJ_MASCARA = re.compile(r"^\d{7}-?\d{2}\.?\d{4}\.?(\d)\.?\d{2}\.?\d{4}$")
_CNJ_20 = re.compile(r"^\d{20}$")


def _carregar_ref(nome: str) -> dict:
    with open(_REF / nome, encoding="utf-8") as f:
        return json.load(f)


def _norm(s: str) -> str:
    """Minúsculas, sem acento; todo whitespace vira ' '. Preserva o comprimento do
    original (NFD sem marcas), para que posições de acerto mapeiem ao texto cru."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return "".join(c if not c.isspace() else " " for c in s.lower())


_TPU = _carregar_ref("tpu_ramos.json")
_POR_CODIGO: dict[str, str] = _TPU["por_codigo"]
_POR_NOME: dict[str, str] = {_norm(k): v for k, v in _TPU["por_nome"].items()}

_KWS: dict[str, list[tuple[str, re.Pattern]]] = {}
for _dep, _lista in _carregar_ref("palavras_departamento.json")["palavras"].items():
    if _dep not in DEPARTAMENTOS:
        raise ValueError(f"palavras_departamento.json: departamento desconhecido {_dep!r}")
    _KWS[_dep] = [
        (_norm(k), re.compile(r"(?<!\w)" + re.escape(_norm(k)) + r"(?!\w)"))
        for k in _lista
    ]

_KW_ATLETA = re.compile(r"(?<!\w)atleta(?!\w)")
_KW_CLUBE = re.compile(r"(?<!\w)clube(?!\w)")


def _segmento_j(cnj: str | None) -> str | None:
    if not cnj:
        return None
    cnj = cnj.strip()
    m = _CNJ_MASCARA.match(cnj)
    if m:
        return m.group(1)
    if _CNJ_20.match(cnj):
        return cnj[13]
    return None


def _trecho(texto: str, pos_norm: int, max_palavras: int = 25) -> str:
    """Até `max_palavras` palavras do texto original em volta da posição no texto normalizado."""
    palavras = texto.split()
    i = len(texto[:pos_norm].split())  # índice da palavra que contém o acerto
    ini = max(0, i - (max_palavras // 2))
    return " ".join(palavras[ini : ini + max_palavras])


def _por_palavras_chave(texto: str) -> Campo | None:
    norm = _norm(texto)
    acertos: dict[str, int] = {}
    primeira_pos: dict[str, int] = {}
    for dep, kws in _KWS.items():
        for kw, pat in kws:
            m = pat.search(norm)
            if m:
                acertos[dep] = acertos.get(dep, 0) + 1
                if dep not in primeira_pos:
                    primeira_pos[dep] = m.start()
    if not acertos:
        return None
    melhor = max(acertos, key=lambda d: (acertos[d], -list(_KWS).index(d)))
    total = sum(acertos.values())
    conf = round(_CONF_KW_MIN + _CONF_KW_SPAN * acertos[melhor] / total, 2)
    return Campo(
        valor=melhor,
        confianca=min(conf, _CONF_KW_MIN + _CONF_KW_SPAN),
        origem="regra",
        fonte="texto#palavras-chave",
        trecho=_trecho(texto, primeira_pos[melhor]),
    )


def _por_assunto(assuntos: list[Assunto]) -> Campo | None:
    for a in assuntos:
        if a.codigo is not None and str(a.codigo) in _POR_CODIGO:
            return Campo(
                valor=_POR_CODIGO[str(a.codigo)],
                confianca=_CONF_TPU,
                origem="regra",
                fonte=f"assunto#tpu:{a.codigo}",
                trecho=a.nome[:160] if a.nome else None,
            )
    for a in assuntos:
        if not a.nome:
            continue
        nome = " ".join(_norm(a.nome).split())
        dep = _POR_NOME.get(nome) or next(
            (v for k, v in _POR_NOME.items() if k in nome and len(k) >= 8), None
        )
        if dep:
            return Campo(
                valor=dep,
                confianca=_CONF_TPU,
                origem="regra",
                fonte="assunto#nome",
                trecho=a.nome[:160],
            )
    return None


def classificar_departamento(
    cnj: str | None,
    assuntos: list[Assunto],
    texto: str | None,
    classe: str | None = None,
) -> Campo:
    """Departamento do processo por regras, com confiança e proveniência."""
    j = _segmento_j(cnj)
    texto_norm = _norm(texto) if texto else ""

    # 1 · desportivo-trabalhista: J=5 + "atleta" + "clube" → Desportivo antes da regra do J
    if j == "5" and _KW_ATLETA.search(texto_norm) and _KW_CLUBE.search(texto_norm):
        return Campo(
            valor="Desportivo",
            confianca=_CONF_DESPORTIVO_J5,
            origem="regra",
            fonte="cnj#segmento",
            trecho=_trecho(texto, _KW_ATLETA.search(texto_norm).start()),
        )

    # 2 · segmento J do CNJ
    if j in _SEGMENTO_J:
        return Campo(
            valor=_SEGMENTO_J[j],
            confianca=_CONF_CNJ,
            origem="regra",
            fonte="cnj#segmento",
        )

    # 3 · assunto TPU por código ou por nome
    campo = _por_assunto(assuntos)
    if campo:
        return campo

    # 4 · palavras-chave no texto (ou na classe, quando não houver texto)
    fonte_txt = texto if texto else classe
    if fonte_txt:
        campo = _por_palavras_chave(fonte_txt)
        if campo:
            return campo

    # 5 · nada → o C4 manda para a IA
    return Campo(valor=None, confianca=0.0, origem="regra")

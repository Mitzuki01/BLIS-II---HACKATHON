"""Score de confiança por campo: ocr × validação × concordância × âncora. Funções puras."""
from __future__ import annotations

# validação: dígito verificador confere / formato reconhecido e interpretável / só casou no regex
VALIDACAO_CHECKSUM = 1.0
VALIDACAO_FORMATO = 0.85
VALIDACAO_REGEX = 0.7

CONCORDA = 1.0
DIVERGE = 0.5

COM_ANCORA = 1.0
SEM_ANCORA = 0.8


def fator_validacao(checksum: bool | None = None, formato: bool = False) -> float:
    """checksum=True → 1.0; checksum=False → 0 (valor inválido); formato ok → 0.85; senão 0.7."""
    if checksum is True:
        return VALIDACAO_CHECKSUM
    if checksum is False:
        return 0.0
    return VALIDACAO_FORMATO if formato else VALIDACAO_REGEX


def fator_concordancia(valores: list) -> float:
    """1.0 se todas as fontes dizem o mesmo; 0.5 se divergem."""
    distintos = {v for v in valores if v is not None}
    return CONCORDA if len(distintos) <= 1 else DIVERGE


def fator_ancora(tem_ancora: bool) -> float:
    return COM_ANCORA if tem_ancora else SEM_ANCORA


def score(ocr: float = 1.0, validacao: float = 1.0, concordancia: float = 1.0, ancora: float = 1.0) -> float:
    s = max(0.0, min(1.0, ocr)) * validacao * concordancia * ancora
    return round(max(0.0, min(1.0, s)), 3)

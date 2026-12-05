"""D3 (#4): conector DataJud (API pública do CNJ) → ProcessoBruto.

Índice derivado do próprio CNJ: segmento J + tribunal TR.
Ex.: 8.26 → api_publica_tjsp · 5.02 → api_publica_trt2 · 4.03 → api_publica_trf3.

POST https://api-publica.datajud.cnj.jus.br/<indice>/_search
Header: Authorization: APIKey $DATAJUD_API_KEY
Corpo: {"query": {"match": {"numeroProcesso": "<20 dígitos>"}}}

O DataJud não traz partes nem advogados: as listas ficam vazias.
Erro de rede/HTTP/parse → log + None.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

from baliza.contracts import Assunto, Movimento, ProcessoBruto

log = logging.getLogger(__name__)

_BASE = "https://api-publica.datajud.cnj.jus.br"
_TIMEOUT = 15.0

# (segmento J, tribunal TR) → índice DataJud. TJs por nome de unidade da federação.
_TJ = {
    "01": "tjac", "02": "tjal", "03": "tjap", "04": "tjam", "05": "tjba",
    "06": "tjce", "07": "tjdft", "08": "tjes", "09": "tjgo", "10": "tjma",
    "11": "tjmt", "12": "tjms", "13": "tjmg", "14": "tjpa", "15": "tjpb",
    "16": "tjpr", "17": "tjpe", "18": "tjpi", "19": "tjrj", "20": "tjrn",
    "21": "tjrs", "22": "tjro", "23": "tjrr", "24": "tjsc", "25": "tjse",
    "26": "tjsp", "27": "tjto",
}
_JME = {"13": "tjmmg", "21": "tjmrs", "26": "tjmsp"}  # Justiça Militar estadual


def _indice(j: str, tr: str) -> Optional[str]:
    """Índice DataJud a partir do segmento J e do tribunal TR do CNJ."""
    if j == "8" and tr in _TJ:
        return f"api_publica_{_TJ[tr]}"
    if j == "5" and 1 <= int(tr) <= 24:
        return f"api_publica_trt{int(tr)}"
    if j == "4" and 1 <= int(tr) <= 6:
        return f"api_publica_trf{int(tr)}"
    if j == "6":
        return "api_publica_tse" if tr == "00" else f"api_publica_tre{tr}"
    if j == "7":
        return "api_publica_stm" if tr == "00" else "api_publica_jmu"
    if j == "9" and tr in _JME:
        return f"api_publica_{_JME[tr]}"
    if j == "3":
        return "api_publica_stj"
    return None


def _mascara(d: str) -> str:
    return f"{d[:7]}-{d[7:9]}.{d[9:13]}.{d[13]}.{d[14:16]}.{d[16:]}"


def _para_bruto(hit: dict) -> ProcessoBruto:
    src = hit.get("_source") or hit
    digits = "".join(c for c in str(src.get("numeroProcesso") or "") if c.isdigit())
    classe = src.get("classe") or {}
    orgao = src.get("orgaoJulgador") or {}
    movs = [
        Movimento(
            data=str(m.get("dataHora") or "")[:10],
            nome=m.get("nome") or "",
            codigo=m.get("codigo"),
        )
        for m in (src.get("movimentos") or [])
        if isinstance(m, dict)
    ]
    extras = {k: src[k] for k in ("grau", "nivelSigilo", "sistema", "formato") if src.get(k) is not None}
    return ProcessoBruto(
        cnj=_mascara(digits) if len(digits) == 20 else src.get("numeroProcesso"),
        fonte="datajud",
        tribunal=src.get("tribunal"),
        classe=classe.get("nome"),
        assuntos=[
            Assunto(nome=a.get("nome") or "", codigo=a.get("codigo"))
            for a in (src.get("assuntos") or [])
            if isinstance(a, dict)
        ],
        orgao_julgador=orgao.get("nome"),
        data_ajuizamento=str(src.get("dataAjuizamento") or "")[:10] or None,
        movimentos=movs,
        partes=[],      # DataJud não traz partes
        advogados=[],   # nem advogados
        extras=extras,
    )


def buscar_por_cnj(cnj: str, *, _client=None) -> Optional[ProcessoBruto]:
    """Processo do DataJud pelo CNJ (com ou sem máscara). None se não achar ou se der erro."""
    digits = "".join(c for c in (cnj or "") if c.isdigit())
    if len(digits) != 20:
        log.warning("datajud: cnj inválido %r", cnj)
        return None
    indice = _indice(digits[13], digits[14:16])
    if not indice:
        log.warning("datajud: sem índice para J=%s TR=%s (%s)", digits[13], digits[14:16], cnj)
        return None
    key = os.getenv("DATAJUD_API_KEY", "")
    try:
        http = _client or httpx.Client(timeout=_TIMEOUT)
        try:
            r = http.post(
                f"{_BASE}/{indice}/_search",
                headers={"Authorization": f"APIKey {key}", "Content-Type": "application/json"},
                json={"query": {"match": {"numeroProcesso": digits}}},
            )
            r.raise_for_status()
            hits = (r.json().get("hits") or {}).get("hits") or []
        finally:
            if _client is None:
                http.close()
    except Exception as e:  # rede, HTTP != 2xx, JSON quebrado
        log.warning("datajud: erro ao buscar %s em %s: %s", cnj, indice, e)
        return None
    if not hits:
        log.info("datajud: %s não encontrado em %s", cnj, indice)
        return None
    try:
        return _para_bruto(hits[0])
    except Exception as e:
        log.warning("datajud: erro ao mapear resposta de %s: %s", cnj, e)
        return None

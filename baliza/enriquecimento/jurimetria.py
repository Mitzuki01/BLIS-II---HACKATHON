"""Jurimetria real do TJSP por tese (Basaltu): assunto TPU → sentenças (tjsp_sentence_analyze) + tempo até a sentença
(tjsp_duration_analyze). Saída no formato do contrato Jurimetria + campos extras (ic95, n, fonte, consultado_em).

tjsp_appeal_analyze exige uma câmara específica (chamber), então não entra aqui: `camaras` fica "n/d".
Condenação mediana não existe no Basaltu: `condenacao` = "n/d". Frequência histórica não é probabilidade do caso.
"""
from __future__ import annotations

import unicodedata
from typing import Optional

from baliza.contracts import Tese
from baliza.enriquecimento import basaltu

PERIODO = {"from": "2021-01", "to": "2024-12"}

# termos de busca no TPU por tese (o nome da tese nem sempre é o nome do assunto TPU); fallback: tese.nome
TERMOS_TPU: dict[str, list[str]] = {
    "tarifa-cadastro": ["Tarifas"],
    "negativacao": ["Inclusão Indevida em Cadastro de Inadimplentes"],
    "atraso-entrega": ["Atraso na entrega"],
    "vicio-produto": ["Vício", "Vício do produto"],
    "cobranca-cancelamento": ["Cobrança indevida"],
    "iss-software": ["ISS"],
    "credito-icms-uso": ["ICMS"],
}


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def resolver_assunto(tese: Tese) -> Optional[dict]:
    """Código TPU do assunto da tese: entre os resultados, o de mais casos (regra da skill tjsp-jurimetrics)."""
    for termo in TERMOS_TPU.get(tese.id, []) + [tese.nome]:
        try:
            r = basaltu.chamar("tjsp_code_resolve", {"term": _sem_acento(termo)[:100], "type": "subject"})
        except basaltu.BasaltuErro:
            continue
        res = [x for x in r.get("results") or [] if x.get("cases")]
        if res:
            top = max(res, key=lambda x: x["cases"])
            return {"codigo": top["code"], "nome": top.get("name"), "caminho": top.get("path"),
                    "casos_tpu": top["cases"], "termo": termo}
    return None


def _pct(x: Optional[float]) -> int:
    return round(100 * (x or 0))


def mapear(assunto: dict, sentenca: dict, duracao: Optional[dict]) -> dict:
    """Converte as respostas do Basaltu no formato Jurimetria (+ extras)."""
    m = sentenca.get("merits") or {}
    g, pg, d = m.get("granted") or {}, m.get("partially_granted") or {}, m.get("denied") or {}
    n = g.get("n") or pg.get("n") or d.get("n") or 0
    meses = ((duracao or {}).get("months") or {}).get("median")
    return {
        "casos": int(n),
        "procedente": _pct(g.get("p")),
        "parcial": _pct(pg.get("p")),
        "improcedente": _pct(d.get("p")),
        "meses": int(meses) if meses is not None else None,
        "condenacao": "n/d",
        "camaras": "n/d",
        "ic95": {k: [_pct(v.get("ci95", [0, 0])[0]), _pct(v.get("ci95", [0, 0])[1])]
                 for k, v in (("procedente", g), ("parcial", pg), ("improcedente", d)) if v.get("ci95")},
        "sentencas_total": sentenca.get("finished"),
        "acordos": (sentenca.get("other") or {}).get("settlement"),
        "sem_merito": (sentenca.get("other") or {}).get("no_merits"),
        "duracao": {k: (duracao or {}).get(k) for k in ("n", "censored", "months", "method")} if duracao else None,
        "assunto_tpu": assunto,
        "periodo": PERIODO,
        "unidade": (sentenca.get("meta") or {}).get("unit"),
        "avisos": sorted(set((sentenca.get("meta") or {}).get("warnings", []) + ((duracao or {}).get("meta") or {}).get("warnings", []))),
        "fontes_basaltu": (sentenca.get("meta") or {}).get("sources", []),
        "fonte": "basaltu#tjsp_sentence_analyze",
        "fonte_meses": "basaltu#tjsp_duration_analyze" if meses is not None else None,
        "consultado_em": basaltu.agora(),
    }


def jurimetria_real(tese: Tese, tribunal: str = "TJSP", max_s: float = 60) -> Optional[dict]:
    """Jurimetria real (TJSP) de uma tese, ou None (outro tribunal, assunto não resolvido ou servidor fora)."""
    if (tese.tribunal or tribunal or "").upper() != "TJSP":
        return None
    assunto = resolver_assunto(tese)
    if not assunto:
        return None
    filtros = {"subject": [assunto["codigo"]], "period": PERIODO}
    try:
        sent = basaltu.chamar_analise("tjsp_sentence_analyze", filtros, max_s=max_s)
    except basaltu.BasaltuErro:
        sent = None
    if not sent or not sent.get("merits"):
        return None
    try:
        dur = basaltu.chamar_analise("tjsp_duration_analyze", filtros, max_s=max_s)
    except basaltu.BasaltuErro:
        dur = None
    return mapear(assunto, sent, dur)

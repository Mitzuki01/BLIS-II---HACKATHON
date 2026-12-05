"""Fundamentação por tese (precedentes e normas do acervo do Basaltu) e conferência de citações (anti-alucinação)."""
from __future__ import annotations

import re
from typing import Optional

from baliza.contracts import Tese
from baliza.enriquecimento import basaltu

# consulta por tese (termos que o acervo usa); fallback: tese.nome
CONSULTAS: dict[str, str] = {
    "tarifa-cadastro": "tarifa de cadastro",
    "negativacao": "inscrição indevida cadastro inadimplentes",
    "atraso-entrega": "atraso entrega",
    "vicio-produto": "vício do produto",
    "cobranca-cancelamento": "cobrança indevida",
    "iss-software": "ISS software",
    "credito-icms-uso": "crédito ICMS uso e consumo",
    "horas-extras-confianca": "cargo de confiança horas extras",
    "equiparacao": "equiparação salarial",
    "insalubridade": "adicional de insalubridade",
    "icms-pis-cofins": "ICMS base de cálculo PIS Cofins",
}


def _limpa(s: Optional[str], n: int = 400) -> Optional[str]:
    if not s:
        return s
    s = re.sub(r"\*+|\s+\.\.\.\s*|^\s*\.\.\.", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:n]


def precedentes(consulta: str, limite: int = 3) -> list[dict]:
    r = basaltu.chamar("buscar_precedentes", {"consulta": consulta, "limite": limite, "resumido": True})
    out = []
    for x in (r.get("resultados") or [])[:limite]:
        out.append({
            "id": f"{x.get('tribunal')}-{x.get('tipo')}-{x.get('numero')}".replace(" ", "_"),
            "titulo": x.get("titulo"), "tribunal": x.get("tribunal"), "tipo": x.get("tipo"),
            "numero": x.get("numero"), "trecho": _limpa(x.get("enunciado")), "link": x.get("link"),
            "situacao": x.get("situacao"), "data": x.get("data"), "fonte": "basaltu#buscar_precedentes",
        })
    return out


def normas(consulta: str, limite: int = 3) -> list[dict]:
    r = basaltu.chamar("buscar_legislacao", {"consulta": consulta, "limite": limite})
    out = []
    for x in (r.get("resultados") or [])[:limite]:
        out.append({
            "urn": x.get("urn"), "norma": x.get("norma"), "artigo": x.get("artigo"), "rotulo": x.get("rotulo"),
            "trecho": _limpa(x.get("trecho")), "link": x.get("link"),
            "correspondencia": x.get("correspondencia", "total"), "fonte": "basaltu#buscar_legislacao",
        })
    return out


def fundamentar_tese(tese: Tese, limite: int = 3) -> dict:
    consulta = CONSULTAS.get(tese.id, tese.nome)
    out: dict = {"consulta": consulta, "precedentes": [], "normas": [], "erros": []}
    for chave, fn in (("precedentes", precedentes), ("normas", normas)):
        try:
            out[chave] = fn(consulta, limite)
        except basaltu.BasaltuErro as e:
            out["erros"].append(f"{chave}: {e}")
    out["consultado_em"] = basaltu.agora()
    return out


def conferir(citacoes: list[str]) -> dict:
    """Confere citações literais (súmulas, temas, artigos) contra o acervo do Basaltu."""
    citacoes = [c for c in (citacoes or []) if c and c.strip()]
    if not citacoes:
        return {"confirmadas": [], "nao_confirmadas": [], "itens": [], "resumo": {}}
    r = basaltu.chamar("conferir_citacoes", {"citacoes": citacoes})
    itens = r.get("conferidas") or []
    conf = [i for i in itens if i.get("status") == "confirmada"]
    nao = [i for i in itens if i.get("status") != "confirmada"]
    return {
        "confirmadas": [{"citacao": i.get("citacao"), "identificado": i.get("identificado"), "link": i.get("link"),
                         "texto": _limpa(i.get("texto"))} for i in conf],
        "nao_confirmadas": [{"citacao": i.get("citacao"), "status": i.get("status"),
                             "observacao": i.get("observacao")} for i in nao],
        "itens": itens, "resumo": r.get("resumo") or {}, "significado": r.get("significado") or {},
        "fonte": "basaltu#conferir_citacoes",
    }

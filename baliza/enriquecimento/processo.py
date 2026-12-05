"""Conector Basaltu: processo do TJSP por CNJ (tjsp_case_get, cópia do DataJud) → ProcessoBruto.

caso_buscar não filtra por número (só tribunal/ano/grau/classe), então não serve de fallback por CNJ;
processos de outros tribunais devolvem None (use fonte=datajud).
"""
from __future__ import annotations

import re
from typing import Optional

from baliza.contracts import Assunto, Movimento, ProcessoBruto
from baliza.enriquecimento import basaltu

_CNJ = re.compile(r"(\d{7})\D?(\d{2})\D?(\d{4})\D?(\d)\D?(\d{2})\D?(\d{4})")


def mascara(cnj: str) -> Optional[str]:
    m = _CNJ.search(cnj or "")
    return "{}-{}.{}.{}.{}.{}".format(*m.groups()) if m else None


def _movimentos(inst: dict) -> list[Movimento]:
    out = []
    for m in inst.get("movements") or inst.get("movimentos") or []:
        data = str(m.get("date") or m.get("data") or "")[:10]
        nome = m.get("name") or m.get("nome") or m.get("description") or ""
        if data and nome:
            cod = m.get("code") or m.get("codigo")
            out.append(Movimento(data=data, nome=nome, codigo=cod if isinstance(cod, int) else None))
    return out


def mapear(d: dict) -> Optional[ProcessoBruto]:
    insts = d.get("instances") or []
    if not insts:
        return None
    g1 = next((i for i in insts if i.get("instance") == "G1"), insts[0])
    assuntos, vistos = [], set()
    for i in insts:
        for s in i.get("subjects") or []:
            if s.get("code") not in vistos:
                vistos.add(s.get("code"))
                assuntos.append(Assunto(nome=s.get("name") or f"TPU {s.get('code')}", codigo=s.get("code")))
    classe = g1.get("class") or {}
    movs = [m for i in insts for m in _movimentos(i)]
    return ProcessoBruto(
        cnj=d.get("number") or g1.get("number"), fonte="basalto", tribunal="TJSP",
        classe=classe.get("name") or (f"TPU {classe['code']}" if classe.get("code") else None),
        assuntos=assuntos, orgao_julgador=g1.get("court"), comarca=g1.get("district_name") or g1.get("district"),
        data_ajuizamento=g1.get("filed"), fase=g1.get("stage") or g1.get("status"),
        valor_causa=g1.get("claim_value") or g1.get("value"),
        movimentos=sorted(movs, key=lambda m: m.data),
        extras={"link": d.get("link"), "instancias": [i.get("instance") for i in insts],
                "fontes_basaltu": (d.get("meta") or {}).get("sources", []),
                "avisos_basaltu": (d.get("meta") or {}).get("warnings", []),
                "fonte_ref": "basaltu#tjsp_case_get"},
    )


def buscar_por_cnj(cnj: str) -> Optional[ProcessoBruto]:
    num = mascara(cnj)
    if not num or ".8.26." not in num:  # só TJSP (J=8, TR=26)
        return None
    try:
        d = basaltu.chamar("tjsp_case_get", {"number": num, "movement_limit": 50})
    except basaltu.BasaltuErro:
        return None
    return mapear(d)

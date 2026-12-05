"""Enriquece as teses TJSP do catálogo com dados reais do Basaltu.

    python -m baliza.enriquecimento.enriquecer [tese-id ...]
    python -m baliza.enriquecimento.enriquecer --grafo     # só regrava no Neo4j o JSON já salvo (sem Basaltu)

Grava data/seed/enriquecimento_basaltu.json = {tese_id: {jurimetria_real, precedentes, normas, ...}}, lido por
services/catalogo (jurimetria_tese, explicar_risco). Com BALIZA_BACKEND=neo4j também grava (:Precedente)/(:Norma)
-[:FUNDAMENTA]->(:Tese).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

from baliza import config
from baliza.contracts import Tese
from baliza.enriquecimento import fundamentacao, jurimetria

ARQUIVO = config.DADOS / "seed" / "enriquecimento_basaltu.json"


def ler(arquivo: Path = ARQUIVO) -> dict:
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def enriquecer_tese(t: Tese) -> dict:
    f = fundamentacao.fundamentar_tese(t)
    return {"tese": t.nome, "tribunal": t.tribunal, "jurimetria_real": jurimetria.jurimetria_real(t),
            "precedentes": f["precedentes"], "normas": f["normas"], "consulta": f["consulta"],
            "erros": f["erros"], "consultado_em": f["consultado_em"]}


CYPHER = """
MATCH (t:Tese {id: $tese})
UNWIND $precedentes AS p
MERGE (x:Precedente {id: p.id})
  SET x.titulo = p.titulo, x.tribunal = p.tribunal, x.tipo = p.tipo, x.numero = p.numero,
      x.trecho = p.trecho, x.link = p.link, x.fonte = p.fonte
MERGE (x)-[:FUNDAMENTA]->(t)
"""
CYPHER_NORMAS = """
MATCH (t:Tese {id: $tese})
UNWIND $normas AS n
MERGE (x:Norma {urn: n.urn})
  SET x.norma = n.norma, x.link = n.link, x.fonte = n.fonte
MERGE (x)-[r:FUNDAMENTA]->(t)
  SET r.artigos = CASE WHEN n.rotulo IS NULL OR n.rotulo IN coalesce(r.artigos, []) THEN coalesce(r.artigos, [])
                       ELSE coalesce(r.artigos, []) + n.rotulo END
"""


def gravar_grafo(resultado: dict) -> int:
    from baliza.graph import driver

    n = 0
    for tid, e in resultado.items():
        if e.get("precedentes"):
            driver.run(CYPHER, tese=tid, precedentes=e["precedentes"])
            n += len(e["precedentes"])
        normas = [x for x in e.get("normas") or [] if x.get("urn")]
        if normas:
            driver.run(CYPHER_NORMAS, tese=tid, normas=normas)
            n += len(normas)
    return n


def main(ids: Optional[list[str]] = None) -> dict:
    from baliza.services import seed

    teses = [t for t in seed.carregar()[1] if (t.tribunal or "").upper() == "TJSP" and (not ids or t.id in ids)]
    resultado = ler()
    for t in teses:
        print(f"· {t.id} ({t.nome})", flush=True)
        resultado[t.id] = enriquecer_tese(t)
        j = resultado[t.id]["jurimetria_real"]
        if j:
            print(f"   n={j['casos']} procedente={j['procedente']}% parcial={j['parcial']}% "
                  f"improcedente={j['improcedente']}% meses={j['meses']} TPU={j['assunto_tpu']['codigo']}", flush=True)
        print(f"   precedentes={len(resultado[t.id]['precedentes'])} normas={len(resultado[t.id]['normas'])}", flush=True)
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {ARQUIVO}")
    if config.BACKEND == "neo4j":
        try:
            print(f"→ Neo4j: {gravar_grafo(resultado)} fundamento(s)")
        except Exception as e:  # grafo é opcional
            print(f"Neo4j indisponível: {type(e).__name__}: {e}")
    return resultado


if __name__ == "__main__":
    if "--grafo" in sys.argv:
        print(f"→ Neo4j: {gravar_grafo(ler())} fundamento(s) (cache {ARQUIVO.name})")
    else:
        main(sys.argv[1:] or None)

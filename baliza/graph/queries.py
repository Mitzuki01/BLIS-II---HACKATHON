"""Consultas Neo4j (Aura Free: Cypher puro, sem GDS). Mesma saída de baliza.graph.memoria."""
from __future__ import annotations

import re
from typing import Optional

from baliza.contracts import Alerta, ArestaGrafo, Grafo, NoGrafo
from baliza.graph import chaves as K
from baliza.graph import textos
from baliza.graph.driver import run, run_raw

ROTULOS = ["Carteira", "Escritorio", "Empresa", "GrupoEconomico", "Processo", "Tese", "Departamento", "Advogado",
           "Alerta"]
CHAVE = {"Carteira": "id", "Escritorio": "nome", "Empresa": "cnpj", "GrupoEconomico": "raiz", "Processo": "id",
         "Tese": "id", "Departamento": "nome", "Advogado": "oab", "Alerta": "id", "Pessoa": "chave"}
_PREF_TIPO = {v: k for k, v in K.PREFIXO.items()}

# nó visível no grafo 3D: rótulos do front, advogado só o adverso, alerta só do escopo pedido
_VISIVEL = ("(({v}:Carteira OR {v}:Escritorio OR {v}:Empresa OR {v}:GrupoEconomico OR {v}:Processo OR {v}:Tese "
            "OR {v}:Departamento) OR ({v}:Advogado AND NOT coalesce({v}.interno, false)) "
            "OR ({v}:Alerta AND {v}.escopo = $escopo))")


def _tipo(labels) -> str:
    return next((l for l in ROTULOS + ["Pessoa"] if l in labels), next(iter(labels), "No"))


def _no(n) -> NoGrafo:
    tipo = _tipo(n.labels)
    d = dict(n)
    chave = str(d.get(CHAVE.get(tipo, "id")) or n.element_id)
    rot = d.get("nome") or d.get("titulo") or (f"Grupo {d['raiz']}" if tipo == "GrupoEconomico" else chave)
    if tipo == "Processo":
        props = {"risco": d.get("risco_comprador"), "valor_causa": d.get("valor_causa"), "exito": d.get("exito_baliza"),
                 "diverge": d.get("diverge"), "tese": d.get("tese"), "departamento": d.get("departamento"),
                 "comarca": d.get("comarca"), "carteira": d.get("carteira_id")}
    else:
        props = {k: v for k, v in d.items() if k not in ("nome_norm", "descricao")}
    return NoGrafo(id=K.gid(tipo, chave), tipo=tipo, rotulo=str(rot), props=props)


def _montar(nos) -> Grafo:
    por_eid = {n.element_id: _no(n) for n in nos if n is not None}
    rels = run("MATCH (a)-[r]->(b) WHERE elementId(a) IN $ids AND elementId(b) IN $ids "
               "RETURN elementId(a) AS a, elementId(b) AS b, type(r) AS t, properties(r) AS p", ids=list(por_eid))
    return Grafo(nos=list(por_eid.values()),
                 arestas=[ArestaGrafo(origem=por_eid[r["a"]].id, destino=por_eid[r["b"]].id, tipo=r["t"], props=r["p"])
                          for r in rels])


_ALERTAS_EM: dict[str, float] = {}


def grafo(carteira: Optional[str] = None, foco: Optional[str] = None, limite: int = 600) -> Grafo:
    escopo = carteira or "todas"
    import time as _t
    if _t.time() - _ALERTAS_EM.get(escopo, 0) > 120:  # recalcula alertas no máx. a cada 2 min por escopo
        alertas(carteira)  # garante os nós Alerta do escopo
        _ALERTAS_EM[escopo] = _t.time()
    if foco:
        tipo, chave = None, foco
        if ":" in foco and foco.split(":", 1)[0] in _PREF_TIPO:
            tipo, chave = _PREF_TIPO[foco.split(":", 1)[0]], foco.split(":", 1)[1]
        recs = run_raw(f"""
            MATCH (s) WHERE ($tipo IS NULL OR $tipo IN labels(s)) AND (
              (s:Processo AND (s.id = $foco OR s.cnj = $d)) OR (s:Carteira AND s.id = $foco)
              OR (s:Tese AND s.id = $foco) OR (s:Advogado AND s.oab = $oab) OR (s:GrupoEconomico AND s.raiz = $foco)
              OR (s:Alerta AND s.id = $foco) OR (s:Empresa AND s.cnpj = $oab)
              OR ((s:Empresa OR s:Escritorio OR s:Advogado OR s:Pessoa OR s:Departamento OR s:Tese OR s:Carteira)
                  AND toLower(s.nome) CONTAINS toLower($foco)))
            WITH s LIMIT 25
            MATCH path = (s)-[*0..2]-(n)
            WHERE all(x IN nodes(path)[1..] WHERE {_VISIVEL.format(v='x')})
              AND ($carteira IS NULL OR NOT n:Processo OR n.carteira_id = $carteira)
            WITH collect(DISTINCT s) + collect(DISTINCT n) AS ns
            UNWIND ns AS n WITH DISTINCT n LIMIT $limite
            RETURN collect(n) AS ns""",
                       foco=chave, tipo=tipo, d=K.digitos(chave), oab=K.alnum(chave), carteira=carteira,
                       escopo=escopo, limite=limite)
    else:
        recs = run_raw(f"""
            MATCH (p:Processo) WHERE $carteira IS NULL OR p.carteira_id = $carteira
            WITH p ORDER BY p.valor_causa DESC LIMIT $limite
            OPTIONAL MATCH (p)--(n) WHERE {_VISIVEL.format(v='n')}
            WITH collect(DISTINCT p) + collect(DISTINCT n) AS ns
            OPTIONAL MATCH (c:Carteira) WHERE $carteira IS NULL OR c.id = $carteira
            WITH ns, collect(DISTINCT c) AS cs
            WITH ns + cs AS ns
            UNWIND ns AS x
            OPTIONAL MATCH (x)-->(y) WHERE (x:Carteira AND (y:Escritorio OR y:Empresa))
              OR (x:Empresa AND y:GrupoEconomico) OR (x:Tese AND y:Departamento)
            WITH collect(DISTINCT x) + collect(DISTINCT y) AS ns
            UNWIND ns AS n WITH DISTINCT n
            RETURN collect(n) AS ns""", carteira=carteira, limite=limite, escopo=escopo)
    return _montar(recs[0]["ns"] if recs else [])


# ---------------------------------------------------------------- rastreio
_EXPANDE = """
UNWIND $ids AS i MATCH (n) WHERE elementId(n) = i
OPTIONAL MATCH (n)-[:PARTE_EM|REPRESENTA]->(p:Processo)-[:NA_CARTEIRA]->(c:Carteira)
OPTIONAL MATCH (c)-[:ORIGINOU_DE]->(esc:Escritorio)
WITH n, collect(DISTINCT p.id) AS ps,
     collect(DISTINCT CASE WHEN c IS NULL THEN null ELSE {id: c.id, nome: c.nome, escritorio: esc.nome} END) AS cs1
OPTIONAL MATCH (c2:Carteira)-[:ALVO]->(n)
OPTIONAL MATCH (c2)-[:ORIGINOU_DE]->(esc2:Escritorio)
WITH n, ps, cs1, collect(DISTINCT CASE WHEN c2 IS NULL THEN null
                                   ELSE {id: c2.id, nome: c2.nome, escritorio: esc2.nome} END) AS cs2
WITH n, ps, cs1 + cs2 AS cs
OPTIONAL MATCH (n)-[:DO_GRUPO]->(g:GrupoEconomico)
RETURN labels(n) AS labels, n.nome AS nome, n.oab AS oab, n.chave AS chave, n.cnpj AS cnpj, g.raiz AS grupo,
       ps, cs
"""


def _lucene(q: str) -> str:
    termos = [re.sub(r'([+\-&|!(){}\[\]^"~*?:\\/])', r"\\\1", t) for t in q.lower().split() if t]
    return " AND ".join(termos)


def rastrear_entidade(consulta: str) -> list[dict]:
    d, an = K.digitos(consulta), K.alnum(consulta)
    if len(d) >= 8 and len(d) != 11:
        ids = run("MATCH (:GrupoEconomico {raiz: $raiz})<-[:DO_GRUPO]-(e:Empresa) RETURN elementId(e) AS i", raiz=an[:8])
    elif len(d) == 11:
        ids = run("MATCH (pe:Pessoa {chave: $ch}) RETURN elementId(pe) AS i", ch="doc:" + d)
    elif re.fullmatch(r"[A-Z]{2}\d{3,}", an):
        ids = run("MATCH (a:Advogado {oab: $oab}) RETURN elementId(a) AS i", oab=an)
    else:
        ids = []
        if _lucene(consulta):
            ids = run("CALL db.index.fulltext.queryNodes('nomes', $q) YIELD node, score "
                      "RETURN elementId(node) AS i ORDER BY score DESC LIMIT 50", q=_lucene(consulta))
        if not ids:
            ids = run("MATCH (n) WHERE (n:Pessoa OR n:Empresa OR n:Advogado) AND n.nome_norm CONTAINS $q "
                      "RETURN elementId(n) AS i LIMIT 50", q=K.norm(consulta))
    if not ids:
        return []
    grupos: dict[tuple, dict] = {}
    for r in run(_EXPANDE, ids=[x["i"] for x in ids]):
        tipo = _tipo(r["labels"])
        if tipo == "Empresa":
            chave, ent = (tipo, r["grupo"] or r["cnpj"]), r["nome"]
        elif tipo == "Advogado":
            chave, ent = (tipo, r["oab"]), f"{r['nome']} (OAB {r['oab']})"
        else:
            chave, ent = (tipo, r["chave"]), r["nome"]
        g = grupos.setdefault(chave, {"tipo": tipo, "entidade": set(), "grupo": r["grupo"] if tipo == "Empresa" else None,
                                      "carteiras": {}, "processos": set()})
        g["entidade"].add(ent)
        g["processos"].update(r["ps"])
        for c in r["cs"]:
            g["carteiras"][c["id"]] = c
    return textos.formatar_rastreio(grupos.values())


# ---------------------------------------------------------------- alertas Rec. CNJ 159/2024 (Anexo A)
_FILTRO = "($carteira IS NULL OR p.carteira_id = $carteira)"

Q_A6 = f"""
MATCH (pe:Pessoa)-[:PARTE_EM {{polo: 'ativo'}}]->(p:Processo)-[:SOBRE_TESE]->(t:Tese)
WHERE {_FILTRO} AND NOT coalesce(pe.ente_publico, false)
WITH pe, t, collect(DISTINCT p.id) AS ps WHERE size(ps) >= $min
RETURN pe.chave AS chave, pe.nome AS nome, t.id AS tese, ps
"""
Q_A7 = f"""
MATCH (a:Advogado)-[:REPRESENTA]->(p:Processo) WHERE p.resumo_hash IS NOT NULL AND {_FILTRO}
OPTIONAL MATCH (pe:Pessoa)-[:PARTE_EM {{polo: 'ativo'}}]->(p) WHERE NOT coalesce(pe.ente_publico, false)
WITH a, p.resumo_hash AS h, collect(DISTINCT p.id) AS ps, count(DISTINCT pe) AS autores, collect(p.resumo)[0] AS resumo
WHERE size(ps) >= $min AND autores >= $min
RETURN a.oab AS oab, h, ps, autores, resumo
"""
Q_A13 = f"""
MATCH (a:Advogado)-[:REPRESENTA]->(p:Processo)-[:SOBRE_TESE]->(t:Tese)
WHERE NOT coalesce(a.interno, false) AND {_FILTRO}
OPTIONAL MATCH (pe:Pessoa)-[:PARTE_EM {{polo: 'ativo'}}]->(p) WHERE NOT coalesce(pe.ente_publico, false)
WITH a, t, collect(DISTINCT p.id) AS ps, count(DISTINCT pe) AS autores,
     collect(DISTINCT p.comarca) AS comarcas, collect(DISTINCT p.tribunal) AS tribunais
WHERE autores >= $min
RETURN a.oab AS oab, a.nome AS nome, t.id AS tese, ps, autores, comarcas, tribunais
"""
Q_A16 = f"""
MATCH (p:Processo)-[:SOBRE_TESE]->(t:Tese) WHERE p.valor_causa IS NOT NULL AND {_FILTRO}
WITH t, collect(p) AS ps, avg(p.valor_causa) AS m, stDevP(p.valor_causa) AS s
WHERE size(ps) >= $min AND s > 0
UNWIND ps AS p
WITH t, m, s, p WHERE p.valor_causa > m + 2 * s
RETURN t.id AS tese, m, s, collect([p.id, p.valor_causa]) AS fora
"""
Q_GRAVA = """
UNWIND $rows AS r
MERGE (al:Alerta {id: r.id})
SET al.regra = r.regra, al.titulo = r.titulo, al.descricao = r.descricao, al.gravidade = r.gravidade,
    al.escopo = r.escopo, al.processos = r.processos, al.entidades = r.entidades
"""
Q_ENVOLVE_P = """
UNWIND $rows AS r MATCH (al:Alerta {id: r.id}) UNWIND r.cnjs AS c MATCH (p:Processo {cnj: c})
MERGE (al)-[:ENVOLVE]->(p)
"""
Q_ENVOLVE_E = """
UNWIND $rows AS r MATCH (al:Alerta {id: r.id}) UNWIND r.ents AS e
MATCH (n) WHERE (e.tipo = 'Advogado' AND n:Advogado AND n.oab = e.k) OR (e.tipo = 'Pessoa' AND n:Pessoa AND n.chave = e.k)
  OR (e.tipo = 'Tese' AND n:Tese AND n.id = e.k)
MERGE (al)-[:ENVOLVE]->(n)
"""


def alertas(carteira: Optional[str] = None, gravar: bool = True) -> list[Alerta]:
    escopo = carteira or "todas"
    out: list[Alerta] = []
    for r in run(Q_A6, carteira=carteira, min=K.A6_MIN_PROCESSOS):
        out.append(textos.a6(escopo, r["chave"], r["nome"], r["tese"], r["ps"]))
    for r in run(Q_A7, carteira=carteira, min=K.A7_MIN_PROCESSOS):
        out.append(textos.a7(escopo, r["h"], r["oab"], r["resumo"], r["autores"], r["ps"]))
    for r in run(Q_A13, carteira=carteira, min=K.A13_MIN_AUTORES):
        out.append(textos.a13(escopo, r["oab"], r["nome"], r["tese"], r["autores"], sorted(r["comarcas"]),
                              sorted(r["tribunais"]), r["ps"]))
    for r in run(Q_A16, carteira=carteira, min=K.A16_MIN_AMOSTRA):
        out.append(textos.a16(escopo, r["tese"], r["m"], r["s"], [(a, b) for a, b in r["fora"]]))
    out = textos.ordenar(out)
    if gravar and out:
        rows = []
        for a in out:
            ents = [{"tipo": _PREF_TIPO.get(e.split(":", 1)[0]), "k": e.split(":", 1)[1]} for e in a.entidades]
            rows.append({**a.model_dump(), "escopo": escopo, "cnjs": [K.cnj20(p) for p in a.processos], "ents": ents})
        run(Q_GRAVA, rows=rows)
        run(Q_ENVOLVE_P, rows=rows)
        run(Q_ENVOLVE_E, rows=rows)
    return out

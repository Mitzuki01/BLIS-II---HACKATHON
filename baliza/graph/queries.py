"""Consultas Neo4j (Aura Free: Cypher puro, sem GDS). Mesma saída de baliza.graph.memoria."""
from __future__ import annotations

import re
import time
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


# hubs: não servem de passagem no 2º salto do foco (um processo → sua carteira → todos os processos dela)
_HUB = "(m:Carteira OR m:Departamento)"


def _no(n: dict, visao: Optional[dict] = None) -> NoGrafo:
    """n = {e: elementId, l: labels, p: propriedades projetadas no servidor}."""
    tipo = _tipo(n["l"])
    d = n["p"]
    chave = str(d.get(CHAVE.get(tipo, "id")) or n["e"])
    rot = d.get("nome") or d.get("titulo") or (f"Grupo {d['raiz']}" if tipo == "GrupoEconomico" else chave)
    if tipo == "Processo":
        v = visao or {}  # visão da carteira (aresta NA_CARTEIRA); o nó só guarda fatos do processo
        if not K.cnj_valido(d.get("id")):
            chave = str(d.get("cnj") or chave)  # sem CNJ: '<carteira>:TMP-n', o mesmo id do backend memory
        props = {"risco": v.get("risco_comprador"), "valor_causa": d.get("valor_causa"), "exito": v.get("exito_baliza"),
                 "diverge": v.get("diverge"), "tese": d.get("tese"), "departamento": d.get("departamento"),
                 "comarca": d.get("comarca"), "carteira": v.get("carteira_id")}
    else:
        props = {k: v for k, v in d.items() if k not in ("nome_norm", "descricao")}
    return NoGrafo(id=K.gid(tipo, chave), tipo=tipo, rotulo=str(rot), props=props)


# fim comum das consultas do grafo: arestas entre os nós escolhidos e a visão de carteira dos processos, na MESMA
# ida e volta (antes: 2ª consulta `MATCH (a)-[r]->(b) WHERE elementId(a) IN $ids`, que varria todo o grafo).
_ARESTAS_E_VISOES = """
WITH [x IN ns WHERE x IS NOT NULL] AS ns
CALL (ns) {
  UNWIND ns AS a
  MATCH (a)-[r]->(b) WHERE b IN ns
  RETURN collect({a: elementId(a), b: elementId(b), t: type(r),
                  p: CASE type(r) WHEN 'NA_CARTEIRA' THEN {} ELSE properties(r) END}) AS rels
}
CALL (ns) {
  UNWIND ns AS p
  MATCH (p:Processo)-[na:NA_CARTEIRA]->(c:Carteira) WHERE $carteira IS NULL OR c.id = $carteira
  WITH p, na ORDER BY c.id
  RETURN collect({p: elementId(p), v: properties(na)}) AS visoes
}
// projeção no servidor: o Processo leva resumo, campos e andamento (JSON); o grafo 3D não usa nada disso
RETURN [n IN ns | {e: elementId(n), l: labels(n),
                   p: CASE WHEN n:Processo THEN n {.id, .cnj, .valor_causa, .tese, .departamento, .comarca}
                           ELSE properties(n) END}] AS ns, rels, visoes
"""


def _montar(rec) -> Grafo:
    if not rec:
        return Grafo()
    visao: dict[str, dict] = {}
    for x in rec["visoes"]:
        visao.setdefault(x["p"], x["v"])  # processo em 2 carteiras sem filtro: a 1ª por id de carteira
    por_eid = {n["e"]: _no(n, visao.get(n["e"])) for n in rec["ns"]}
    return Grafo(nos=list(por_eid.values()),
                 arestas=[ArestaGrafo(origem=por_eid[r["a"]].id, destino=por_eid[r["b"]].id, tipo=r["t"], props=r["p"])
                          for r in rec["rels"]])


_ALERTAS_EM: dict[str, float] = {}
ALERTAS_TTL = 120.0  # s: o grafo recalcula os nós Alerta no máx. a cada 2 min por escopo (ou ao carregar carteira)


def invalidar_alertas() -> None:
    _ALERTAS_EM.clear()


_EM_CARTEIRA = "EXISTS { (n)-[:NA_CARTEIRA]->(:Carteira {id: $carteira}) }"

Q_GRAFO = """
MATCH (c0:Carteira) WHERE $carteira IS NULL OR c0.id = $carteira
MATCH (p:Processo)-[:NA_CARTEIRA]->(c0)
WITH DISTINCT p ORDER BY coalesce(p.valor_causa, 0) DESC LIMIT $limite
OPTIONAL MATCH (p)--(n) WHERE __VIS_N__
WITH collect(DISTINCT p) + collect(DISTINCT n) AS ns
OPTIONAL MATCH (c:Carteira) WHERE $carteira IS NULL OR c.id = $carteira
WITH ns, collect(DISTINCT c) AS cs
UNWIND ns + cs AS x
OPTIONAL MATCH (x)-[:ORIGINOU_DE|ALVO|DO_GRUPO|DO_DEPARTAMENTO]->(y)
  WHERE (x:Carteira AND (y:Escritorio OR y:Empresa)) OR (x:Empresa AND y:GrupoEconomico) OR (x:Tese AND y:Departamento)
WITH collect(DISTINCT x) + collect(DISTINCT y) AS ns
UNWIND ns AS n WITH DISTINCT n
WITH collect(n) AS ns
""".replace("__VIS_N__", _VISIVEL.format(v="n")) + _ARESTAS_E_VISOES

Q_FOCO = """
MATCH (s) WHERE ($tipo IS NULL OR $tipo IN labels(s)) AND (
  (s:Processo AND (s.id = $foco OR s.cnj = $d OR s.cnj = $foco)) OR (s:Carteira AND s.id = $foco)
  OR (s:Tese AND s.id = $foco) OR (s:Advogado AND s.oab = $oab) OR (s:GrupoEconomico AND s.raiz = $foco)
  OR (s:Alerta AND s.id = $foco) OR (s:Empresa AND s.cnpj = $oab)
  OR ((s:Empresa OR s:Escritorio OR s:Advogado OR s:Pessoa OR s:Departamento OR s:Tese OR s:Carteira)
      AND toLower(s.nome) CONTAINS toLower($foco)))
WITH s LIMIT 25
CALL (s) {
  MATCH (s)--(n) WHERE __VIS_N__
  RETURN n
  UNION
  MATCH (s)--(m)--(n) WHERE __VIS_M__ AND NOT __HUB__ AND __VIS_N__
  RETURN n
}
WITH s, n WHERE $carteira IS NULL OR NOT n:Processo OR __EM_CARTEIRA__
WITH collect(DISTINCT s) + collect(DISTINCT n) AS ns
UNWIND ns AS n WITH DISTINCT n LIMIT $limite
WITH collect(n) AS ns
""".replace("__VIS_N__", _VISIVEL.format(v="n")).replace("__VIS_M__", _VISIVEL.format(v="m")).replace(
    "__HUB__", _HUB).replace("__EM_CARTEIRA__", _EM_CARTEIRA) + _ARESTAS_E_VISOES


def grafo(carteira: Optional[str] = None, foco: Optional[str] = None, limite: int = 600) -> Grafo:
    escopo = carteira or "todas"
    if time.time() - _ALERTAS_EM.get(escopo, 0) > ALERTAS_TTL:
        alertas(carteira)  # garante os nós Alerta do escopo (e apaga os que deixaram de valer)
        _ALERTAS_EM[escopo] = time.time()
    if foco:
        tipo, chave = None, foco
        if ":" in foco and foco.split(":", 1)[0] in _PREF_TIPO:
            tipo, chave = _PREF_TIPO[foco.split(":", 1)[0]], foco.split(":", 1)[1]
        recs = run_raw(Q_FOCO, foco=chave, tipo=tipo, d=K.digitos(chave), oab=K.alnum(chave), carteira=carteira,
                       escopo=escopo, limite=limite)
    else:
        recs = run_raw(Q_GRAFO, carteira=carteira, limite=limite, escopo=escopo)
    return _montar(recs[0] if recs else None)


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
        ids = run("MATCH (pe:Pessoa {chave: $ch}) RETURN elementId(pe) AS i", ch=K.chave_cpf(d))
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
# filtro de carteira pela aresta (a carteira não é mais propriedade do nó Processo)
_FILTRO = "($carteira IS NULL OR EXISTS { (p)-[:NA_CARTEIRA]->(:Carteira {id: $carteira}) })"

# as 4 regras numa consulta só (1 ida e volta em vez de 4)
Q_ALERTAS = """
CALL () {
  MATCH (pe:Pessoa)-[:PARTE_EM {polo: 'ativo'}]->(p:Processo)-[:SOBRE_TESE]->(t:Tese)
  WHERE __F__ AND NOT coalesce(pe.ente_publico, false)
  WITH pe, t, collect(DISTINCT p.id) AS ps WHERE size(ps) >= $a6
  RETURN 'A6' AS regra, {chave: pe.chave, nome: pe.nome, tese: t.id, ps: ps} AS d
  UNION ALL
  MATCH (a:Advogado)-[:REPRESENTA]->(p:Processo) WHERE p.resumo_hash IS NOT NULL AND __F__
  OPTIONAL MATCH (pe:Pessoa)-[:PARTE_EM {polo: 'ativo'}]->(p) WHERE NOT coalesce(pe.ente_publico, false)
  WITH a, p.resumo_hash AS h, collect(DISTINCT p.id) AS ps, count(DISTINCT pe) AS autores,
       collect(p.resumo)[0] AS resumo
  WHERE size(ps) >= $a7 AND autores >= $a7
  RETURN 'A7' AS regra, {oab: a.oab, h: h, ps: ps, autores: autores, resumo: resumo} AS d
  UNION ALL
  MATCH (a:Advogado)-[:REPRESENTA]->(p:Processo)-[:SOBRE_TESE]->(t:Tese)
  WHERE NOT coalesce(a.interno, false) AND __F__
  OPTIONAL MATCH (pe:Pessoa)-[:PARTE_EM {polo: 'ativo'}]->(p) WHERE NOT coalesce(pe.ente_publico, false)
  WITH a, t, collect(DISTINCT p.id) AS ps, count(DISTINCT pe) AS autores,
       collect(DISTINCT p.comarca) AS comarcas, collect(DISTINCT p.tribunal) AS tribunais
  WHERE autores >= $a13
  RETURN 'A13' AS regra, {oab: a.oab, nome: a.nome, tese: t.id, ps: ps, autores: autores, comarcas: comarcas,
                          tribunais: tribunais} AS d
  UNION ALL
  MATCH (p:Processo)-[:SOBRE_TESE]->(t:Tese) WHERE p.valor_causa IS NOT NULL AND __F__
  WITH t, collect(DISTINCT p) AS ps
  WITH t, ps, reduce(s = 0.0, x IN ps | s + x.valor_causa) / size(ps) AS m
  WITH t, ps, m, sqrt(reduce(s = 0.0, x IN ps | s + (x.valor_causa - m) ^ 2) / size(ps)) AS s
  WHERE size(ps) >= $a16 AND s > 0
  WITH t, m, s, [x IN ps WHERE x.valor_causa > m + 2 * s | [x.id, x.valor_causa]] AS fora
  WHERE size(fora) > 0
  RETURN 'A16' AS regra, {tese: t.id, m: m, s: s, fora: fora} AS d
  UNION ALL
  // o que já está gravado no escopo: se for igual ao calculado, não há escrita (nem a ida e volta dela)
  MATCH (al:Alerta {escopo: $escopo})
  RETURN 'GRAVADO' AS regra, {id: al.id, titulo: al.titulo, processos: al.processos} AS d
}
RETURN regra, d
""".replace("__F__", _FILTRO)

# grava os alertas do escopo numa transação: apaga os que deixaram de valer, recria as arestas ENVOLVE (idempotente)
# e liga as entidades por rótulo + chave (índice), sem `MATCH (n) WHERE ... OR ...` (varredura de todos os nós).
Q_GRAVA = """
OPTIONAL MATCH (velho:Alerta {escopo: $escopo}) WHERE NOT velho.id IN $ids
DETACH DELETE velho
WITH count(*) AS _
UNWIND $rows AS r
MERGE (al:Alerta {id: r.id})
SET al.regra = r.regra, al.titulo = r.titulo, al.descricao = r.descricao, al.gravidade = r.gravidade,
    al.escopo = r.escopo, al.processos = r.processos, al.entidades = r.entidades
WITH al, r
CALL (al) { MATCH (al)-[e:ENVOLVE]->() DELETE e }
CALL (al, r) { UNWIND r.cnjs AS c MATCH (p:Processo) WHERE p.cnj = c OR p.id = c MERGE (al)-[:ENVOLVE]->(p) }
CALL (al, r) { UNWIND r.advogados AS k MATCH (n:Advogado {oab: k}) MERGE (al)-[:ENVOLVE]->(n) }
CALL (al, r) { UNWIND r.pessoas AS k MATCH (n:Pessoa {chave: k}) MERGE (al)-[:ENVOLVE]->(n) }
CALL (al, r) { UNWIND r.teses AS k MATCH (n:Tese {id: k}) MERGE (al)-[:ENVOLVE]->(n) }
"""


def _gravar(escopo: str, carteira: Optional[str], out: list[Alerta], gravados: set) -> None:
    if gravados == {(a.id, a.titulo, tuple(a.processos)) for a in out}:
        return  # o grafo já tem exatamente estes alertas: nada a escrever
    rows = []
    for a in out:
        ents: dict[str, list[str]] = {"Advogado": [], "Pessoa": [], "Tese": []}
        for e in a.entidades:
            tipo = _PREF_TIPO.get(e.split(":", 1)[0])
            if tipo in ents:
                ents[tipo].append(e.split(":", 1)[1])
        cnjs = [K.chave_processo(p, carteira) if carteira else (K.cnj20(p) if K.cnj_valido(p) else p)
                for p in a.processos]
        rows.append({**a.model_dump(), "escopo": escopo, "cnjs": cnjs, "advogados": ents["Advogado"],
                     "pessoas": ents["Pessoa"], "teses": ents["Tese"]})
    run(Q_GRAVA, rows=rows, ids=[r["id"] for r in rows], escopo=escopo)


def alertas(carteira: Optional[str] = None, gravar: bool = True) -> list[Alerta]:
    escopo = carteira or "todas"
    out: list[Alerta] = []
    gravados: set = set()
    for x in run(Q_ALERTAS, carteira=carteira, escopo=escopo, a6=K.A6_MIN_PROCESSOS, a7=K.A7_MIN_PROCESSOS,
                 a13=K.A13_MIN_AUTORES, a16=K.A16_MIN_AMOSTRA):
        r = x["d"]
        if x["regra"] == "GRAVADO":
            gravados.add((r["id"], r["titulo"], tuple(r["processos"] or [])))
        elif x["regra"] == "A6":
            out.append(textos.a6(escopo, r["chave"], r["nome"], r["tese"], r["ps"]))
        elif x["regra"] == "A7":
            out.append(textos.a7(escopo, r["h"], r["oab"], r["resumo"], r["autores"], r["ps"]))
        elif x["regra"] == "A13":
            out.append(textos.a13(escopo, r["oab"], r["nome"], r["tese"], r["autores"], sorted(r["comarcas"]),
                                  sorted(r["tribunais"]), r["ps"]))
        else:
            out.append(textos.a16(escopo, r["tese"], r["m"], r["s"], [(a, b) for a, b in r["fora"]]))
    out = textos.ordenar(out)
    if gravar:
        _gravar(escopo, carteira, out, gravados)
    return out

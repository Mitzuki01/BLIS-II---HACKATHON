"""Carga da seed no Neo4j (idempotente, MERGE por chave normalizada). Rodar: python -m baliza.graph.carga"""
from __future__ import annotations

import json
from typing import Optional

from baliza.contracts import Carteira, Pessoa, Tese
from baliza.graph import chaves as K
from baliza.graph.driver import aplicar_schema, run
from baliza.services import seed

LOTE = 500


def _lotes(rows: list[dict]):
    for i in range(0, len(rows), LOTE):
        yield rows[i:i + LOTE]


def _empresa_row(e: Optional[Pessoa]) -> Optional[dict]:
    if not e:
        return None
    return {"cnpj": K.chave_empresa(e), "nome": e.nome, "nome_norm": K.norm(e.nome), "documento": e.documento,
            "raiz": K.raiz_cnpj(e.documento)}


Q_CARTEIRAS = """
UNWIND $rows AS r
MERGE (c:Carteira {id: r.id})
SET c.nome = r.nome, c.perfil = r.perfil, c.recebida_em = r.recebida_em, c.data_corte = r.data_corte,
    c.metodo_versao = r.metodo_versao
FOREACH (_ IN CASE WHEN r.escritorio IS NULL THEN [] ELSE [1] END |
  MERGE (esc:Escritorio {nome: r.escritorio}) SET esc.cnpj = coalesce(r.escritorio_cnpj, esc.cnpj)
  MERGE (c)-[:ORIGINOU_DE]->(esc))
FOREACH (e IN CASE WHEN r.alvo IS NULL THEN [] ELSE [r.alvo] END |
  MERGE (emp:Empresa {cnpj: e.cnpj}) SET emp.nome = e.nome, emp.nome_norm = e.nome_norm, emp.documento = e.documento
  MERGE (c)-[:ALVO]->(emp)
  FOREACH (raiz IN CASE WHEN e.raiz IS NULL THEN [] ELSE [e.raiz] END |
    MERGE (g:GrupoEconomico {raiz: raiz}) MERGE (emp)-[:DO_GRUPO]->(g)))
"""

Q_TESES = """
UNWIND $rows AS r
MERGE (t:Tese {id: r.id})
SET t.nome = r.nome, t.area = r.area, t.tribunal = r.tribunal, t.resumo = r.resumo, t.nova = r.nova
MERGE (d:Departamento {nome: r.area})
MERGE (t)-[:DO_DEPARTAMENTO]->(d)
"""

# Visão de cada carteira (opinião do advogado anterior, estimativa Baliza): vai na aresta NA_CARTEIRA, porque o mesmo
# CNJ pode estar em duas carteiras (comprador × vendedor) e no nó seria sobrescrita pela última carga.
VISAO_CARTEIRA = ("carteira_id", "avaliacao_advogado", "exito_baliza", "risco_comprador", "diverge",
                  "sentido_divergencia", "nao_estimavel_motivo", "justificativa", "lacunas")

Q_PROCESSOS = """
UNWIND $rows AS r
MATCH (c:Carteira {id: r.carteira_id})
MERGE (p:Processo {cnj: r.cnj})
SET p += r.props
REMOVE p.carteira_id, p.avaliacao_advogado, p.exito_baliza, p.risco_comprador, p.diverge, p.sentido_divergencia,
       p.nao_estimavel_motivo, p.justificativa, p.lacunas
MERGE (p)-[na:NA_CARTEIRA]->(c)
SET na = r.visao
FOREACH (tid IN CASE WHEN r.tese IS NULL THEN [] ELSE [r.tese] END |
  MERGE (t:Tese {id: tid}) ON CREATE SET t.nome = tid, t.nova = true
  MERGE (p)-[:SOBRE_TESE]->(t))
FOREACH (dep IN CASE WHEN r.departamento IS NULL THEN [] ELSE [r.departamento] END |
  MERGE (d:Departamento {nome: dep})
  MERGE (p)-[:DO_DEPARTAMENTO]->(d))
FOREACH (pc IN CASE WHEN r.parte IS NULL THEN [] ELSE [r.parte] END |
  MERGE (pe:Pessoa {chave: pc.chave}) SET pe.nome = pc.nome, pe.nome_norm = pc.nome_norm, pe.documento = pc.documento,
    pe.documento_mascarado = pc.documento_mascarado, pe.tipo = pc.tipo, pe.ente_publico = pc.ente_publico
  MERGE (pe)-[pr:PARTE_EM]->(p) SET pr.polo = pc.polo)
FOREACH (e IN CASE WHEN r.empresa IS NULL THEN [] ELSE [r.empresa] END |
  MERGE (emp:Empresa {cnpj: e.cnpj}) SET emp.nome = e.nome, emp.nome_norm = e.nome_norm, emp.documento = e.documento
  MERGE (emp)-[er:PARTE_EM]->(p) SET er.polo = r.polo_empresa
  FOREACH (raiz IN CASE WHEN e.raiz IS NULL THEN [] ELSE [e.raiz] END |
    MERGE (g:GrupoEconomico {raiz: raiz}) MERGE (emp)-[:DO_GRUPO]->(g)))
FOREACH (a IN CASE WHEN r.adverso IS NULL THEN [] ELSE [r.adverso] END |
  MERGE (adv:Advogado {oab: a.oab}) SET adv.nome = a.nome, adv.nome_norm = a.nome_norm,
    adv.interno = coalesce(adv.interno, false)
  MERGE (adv)-[ar:REPRESENTA]->(p) SET ar.polo = a.polo)
FOREACH (cm IN CASE WHEN r.comarca IS NULL THEN [] ELSE [r.comarca] END |
  MERGE (co:Comarca {chave: cm.chave}) SET co.nome = cm.nome
  MERGE (p)-[:TRAMITA_EM]->(co)
  FOREACH (sig IN CASE WHEN r.tribunal IS NULL THEN [] ELSE [r.tribunal] END |
    MERGE (tr:Tribunal {sigla: sig}) MERGE (co)-[:DO_TRIBUNAL]->(tr)))
"""

Q_ADVOGADOS = """
UNWIND $rows AS r
MERGE (a:Advogado {oab: r.oab})
SET a.nome = r.nome, a.nome_norm = r.nome_norm, a.escritorio = r.escritorio, a.departamentos = r.departamentos,
    a.capacidade = r.capacidade, a.interno = true
WITH a, r
UNWIND r.historico AS h
MERGE (ch:CasoHistorico {id: r.oab + '|' + h.cnj})
SET ch.cnj = h.cnj, ch.tese = h.tese, ch.departamento = h.departamento, ch.tribunal = h.tribunal
MERGE (a)-[at:ATUOU_EM]->(ch)
SET at.resultado = h.resultado, at.exito_esperado = h.exito_esperado, at.encerrado_em = h.encerrado_em
"""


def _linhas_processos(cs: list[Carteira]) -> list[dict]:
    rows = []
    for c in cs:
        for p in c.processos:
            polo_emp, polo_parte = K.polos(p)
            props = {
                "id": p.id, "tese": p.tese, "departamento": p.departamento, "area": p.area,
                "tribunal": p.tribunal, "comarca": p.comarca, "vara": p.vara, "polo_empresa": p.polo_empresa,
                "distribuicao": p.distribuicao, "fase": p.fase, "valor_causa": p.valor_causa, "resumo": p.resumo,
                "proximo_prazo": p.proximo_prazo.isoformat() if p.proximo_prazo else None,
                "prazo_descricao": p.prazo_descricao,
                "resumo_hash": K.hash_resumo(p.resumo), "documentos": p.documentos,
                "campos": json.dumps({k: v.model_dump() for k, v in p.campos.items()}, ensure_ascii=False),
                "andamento": json.dumps([a.model_dump() for a in p.andamento], ensure_ascii=False),
            }
            visao = {"carteira_id": c.id, "avaliacao_advogado": p.avaliacao_advogado, "exito_baliza": p.exito_baliza,
                     "risco_comprador": p.risco_comprador, "diverge": p.diverge,
                     "sentido_divergencia": p.sentido_divergencia, "nao_estimavel_motivo": p.nao_estimavel_motivo,
                     "justificativa": p.justificativa, "lacunas": p.lacunas}
            parte = None
            if p.parte_contraria:
                pc = p.parte_contraria
                cpf = K.eh_cpf(pc.documento)  # CPF nunca em claro no grafo: chave HMAC + máscara para exibição
                parte = {"chave": K.chave_pessoa(pc), "nome": pc.nome, "nome_norm": K.norm(pc.nome),
                         "documento": None if cpf else pc.documento,
                         "documento_mascarado": K.mascara_cpf(pc.documento) if cpf else None,
                         "tipo": pc.tipo, "polo": polo_parte,
                         "ente_publico": K.ente_publico(pc.nome)}
            adv = None
            if p.advogado_adverso:
                a = p.advogado_adverso
                adv = {"oab": K.chave_advogado(a), "nome": a.nome, "nome_norm": K.norm(a.nome), "polo": a.polo or polo_parte}
            rows.append({
                "cnj": K.chave_processo(p.id, c.id), "carteira_id": c.id, "props": props, "visao": visao,
                "tese": p.tese,
                "departamento": p.departamento or p.area, "parte": parte,
                "empresa": _empresa_row(p.empresa or c.empresa_alvo), "polo_empresa": polo_emp, "adverso": adv,
                "comarca": {"chave": f"{p.tribunal or '?'}|{K.norm(p.comarca)}", "nome": p.comarca} if p.comarca else None,
                "tribunal": p.tribunal,
            })
    return rows


def _linha_carteira(c: Carteira) -> dict:
    return {
        "id": c.id, "nome": c.nome, "perfil": c.perfil, "recebida_em": c.recebida_em, "data_corte": c.data_corte,
        "metodo_versao": c.metodo_versao, "escritorio": c.escritorio_origem.nome if c.escritorio_origem else None,
        "escritorio_cnpj": c.escritorio_origem.cnpj if c.escritorio_origem else None, "alvo": _empresa_row(c.empresa_alvo),
    }


def _linhas_teses(teses: list[Tese]) -> list[dict]:
    return [{"id": t.id, "nome": t.nome, "area": t.area, "tribunal": t.tribunal, "resumo": t.resumo, "nova": t.nova}
            for t in teses]


def carregar_carteira(carteira: Carteira, teses_novas: Optional[list[Tese]] = None) -> dict:
    """Carga incremental de UMA carteira (upload/importação ao vivo). Idempotente (MERGE); não aplica schema."""
    run(Q_CARTEIRAS, rows=[_linha_carteira(carteira)])
    if teses_novas:
        run(Q_TESES, rows=_linhas_teses(teses_novas))
    linhas = _linhas_processos([carteira])
    for lote in _lotes(linhas):
        run(Q_PROCESSOS, rows=lote)
    _invalidar_alertas()
    return {"carteira": carteira.id, "processos": len(linhas), "teses_novas": len(teses_novas or [])}


def _invalidar_alertas() -> None:
    """Carteira nova muda os alertas: o próximo grafo/alertas recalcula (e apaga os que deixaram de valer)."""
    from baliza.graph import queries

    queries.invalidar_alertas()


def carregar(limpar: bool = False) -> dict:
    cs, teses, advs = seed.carregar()
    if limpar:
        run("MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 2000 ROWS")
    aplicar_schema()
    run(Q_CARTEIRAS, rows=[_linha_carteira(c) for c in cs])
    run(Q_TESES, rows=_linhas_teses(teses))
    linhas = _linhas_processos(cs)
    for lote in _lotes(linhas):
        run(Q_PROCESSOS, rows=lote)
    run(Q_ADVOGADOS, rows=[{
        "oab": K.alnum(a.oab), "nome": a.nome, "nome_norm": K.norm(a.nome), "escritorio": a.escritorio,
        "departamentos": a.departamentos, "capacidade": a.capacidade,
        "historico": [h.model_dump() for h in a.historico],
    } for a in advs])
    return {"carteiras": len(cs), "teses": len(teses), "processos": len(linhas), "advogados": len(advs),
            "historico": sum(len(a.historico) for a in advs)}


if __name__ == "__main__":
    import sys

    print(carregar(limpar="--limpar" in sys.argv))

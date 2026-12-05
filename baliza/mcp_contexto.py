"""Engenharia de contexto do MCP: transforma o Envelope dos serviços numa resposta enxuta, orientada à decisão.

Cada resposta de tool do MCP sai com:
- dados: só o que pesa na decisão (listas com no máximo MAX_LINHAS linhas ranqueadas, trechos com até MAX_TRECHO chars);
- totais: o tamanho real do universo filtrado (a lista pode estar cortada);
- fontes: SEMPRE preenchidas e conferíveis (doc-…#pN + URL da página, linha da planilha, consulta do grafo com o
  padrão Cypher, ferramenta do Basaltu + link, Recomendação CNJ 159/2024 com o item);
- natureza_dos_dados: {"ficticio": [...], "real": [...]} para o modelo nunca apresentar dado de demonstração como real;
- como_aprofundar: qual tool chamar em seguida;
- avisos, lacunas, atualizado_em (do Envelope).

Não altera os serviços: lê o Envelope e os objetos de domínio (baliza.services.catalogo) e só reorganiza.
"""
from __future__ import annotations

import json
import re
from typing import Any, Iterable, Optional

from baliza import config
from baliza.contracts import Envelope, Processo

MAX_LINHAS = 20
MAX_TRECHO = 200
MAX_PROCESSOS_POR_ITEM = 3

REC159 = "Recomendação CNJ 159/2024, Anexo A"
REC159_ITENS = {
    "rec159-A6": ("item 6", "fracionamento de pretensões: mesmo autor, mesma tese"),
    "rec159-A7": ("item 7", "petições padronizadas: texto idêntico em ações de autores diferentes"),
    "rec159-A13": ("item 13", "concentração de ações em um mesmo patrono"),
    "rec159-A16": ("item 16", "valor da causa desproporcional"),
}
# Consulta do grafo por regra (baliza/graph/queries.py) e o padrão Cypher resumido, para o usuário conferir.
CYPHER_ALERTA = {
    "rec159-A6": ("Q_A6", "(Pessoa)-[:PARTE_EM {polo:'ativo'}]->(Processo)-[:SOBRE_TESE]->(Tese), "
                          "mesma pessoa com >= N processos na mesma tese"),
    "rec159-A7": ("Q_A7", "(Advogado)-[:REPRESENTA]->(Processo), mesmo resumo_hash em >= N processos de >= N autores"),
    "rec159-A13": ("Q_A13", "(Advogado externo)-[:REPRESENTA]->(Processo)-[:SOBRE_TESE]->(Tese), "
                            ">= N autores distintos por advogado e tese"),
    "rec159-A16": ("Q_A16", "(Processo)-[:SOBRE_TESE]->(Tese), valor_causa > média + 2σ da tese"),
}
CYPHER_RASTREIO = ("(:GrupoEconomico {raiz})<-[:DO_GRUPO]-(Empresa) | (Pessoa {chave}) | (Advogado {oab}) | "
                   "fulltext 'nomes'; depois (n)-[:PARTE_EM|REPRESENTA]->(Processo)-[:NA_CARTEIRA]->(Carteira)"
                   "-[:ORIGINOU_DE]->(Escritorio) e (Carteira)-[:ALVO]->(n)")

FICT_CARTEIRAS = "carteiras, processos, partes, escritórios e valores da causa (seed de demonstração, fictícios)"
FICT_ADVOGADOS = "advogados internos, histórico de casos e matching (seed de demonstração, fictícios)"
FICT_JURIMETRIA = "jurimetria e julgados da tese no Baliza (ilustrativos, fictícios)"
FICT_ESTIMATIVA = "êxito e risco para o comprador (estimativa do protótipo sobre dados fictícios)"
ORIGEM = {"planilha": "planilha do vendedor", "regra": "regra de extração", "llm": "IA", "ocr": "OCR",
          "texto": "texto do PDF", "api": "API pública"}
REAL_BASALTU_JURI = "jurimetria_real: sentenças do TJSP por assunto TPU (Basaltu, base CNJ/Painel de Estatística)"
REAL_BASALTU_FUND = "precedentes (súmulas, temas) e legislação com link oficial (acervo do Basaltu)"
REAL_REC159 = "texto da Recomendação CNJ 159/2024 (norma real); a aplicação aos processos é sobre dados fictícios"
REAL_IMPORTADOS = "processos da carteira 'importados' (DataJud/CNJ ou Basaltu/TJSP: dados públicos reais)"


# ---------------------------------------------------------------- utilitários
def corta(s: Any, n: int = MAX_TRECHO) -> Any:
    if not isinstance(s, str) or len(s) <= n:
        return s
    return s[: n - 1].rstrip() + "…"


def natureza(ficticio: Iterable[str] = (), real: Iterable[str] = ()) -> dict:
    return {"ficticio": list(dict.fromkeys(ficticio)), "real": list(dict.fromkeys(real))}


def fonte(ref: str, descricao: Optional[str] = None, url: Optional[str] = None, trecho: Optional[str] = None) -> dict:
    d = {"ref": ref}
    if descricao:
        d["descricao"] = descricao
    if url:
        d["url"] = url
    if trecho:
        d["trecho"] = corta(trecho)
    return d


def _dedup(fs: Iterable[dict]) -> list[dict]:
    vistos, out = set(), []
    for f in fs:
        k = (f.get("ref"), f.get("descricao"))
        if k not in vistos:
            vistos.add(k)
            out.append(f)
    return out


def url_doc(ref: str) -> Optional[str]:
    """doc-ab12cd34#p3 → /api/documentos/doc-ab12cd34#page=3 (página do PDF dos autos)."""
    m = re.fullmatch(r"(doc-[\w-]+)(?:#p(\d+))?", ref or "")
    if not m:
        return None
    return f"/api/documentos/{m.group(1)}" + (f"#page={m.group(2)}" if m.group(2) else "")


def origem(o: Optional[str]) -> Optional[str]:
    return ORIGEM.get(o or "", o)


def fonte_de_campo(nome: str, c, carteira: Optional[str] = None) -> dict:
    ref = c.fonte or ""
    if ref.startswith("planilha"):
        linha = ref.split("#L")[-1] if "#L" in ref else "?"
        desc = f"{nome}: linha {linha} da planilha da carteira {carteira or ''}".strip()
        url = f"/api/processos?carteira={carteira}" if carteira else None
        ref = f"planilha:{carteira}#L{linha}" if carteira else ref
    else:
        desc, url = f"{nome}: {origem(c.origem)}, confiança {round(c.confianca * 100)}%", url_doc(ref)
    return fonte(ref, desc, url, c.trecho)


def processos_idx() -> dict[str, Processo]:
    from baliza.services import catalogo as svc

    return {p.id: p for p in svc._processos()}


def eh_real(p: Optional[Processo]) -> bool:
    return bool(p and p.carteira_id == "importados")


def natureza_processos(ps: Iterable[Optional[Processo]], extra_fict: Iterable[str] = (), extra_real: Iterable[str] = ()) -> dict:
    ps = [p for p in ps if p]
    fict, real = list(extra_fict), list(extra_real)
    if any(not eh_real(p) for p in ps) or not ps:
        fict = [FICT_CARTEIRAS, FICT_ESTIMATIVA] + fict
    if any(eh_real(p) for p in ps):
        real = [REAL_IMPORTADOS] + real
    return natureza(fict, real)


def fonte_principal(p: Processo) -> dict:
    """A melhor prova conferível do processo: valor da causa na petição > outro campo de documento > planilha."""
    campos = p.campos or {}
    ordem = sorted(campos.items(), key=lambda kv: (kv[0] != "valor_causa", not (kv[1].fonte or "").startswith("doc-")))
    for nome, c in ordem:
        if c.fonte:
            return fonte_de_campo(nome, c, p.carteira_id)
    return fonte(f"baliza:processo/{p.id}", f"ficha do processo na carteira {p.carteira_id} (sem documento extraído)",
                 f"/api/processos/{p.id}")


def fonte_curta(p: Processo) -> dict:
    """Para listas: só a referência e a URL da prova principal (o trecho fica em ver_processo)."""
    f = fonte_principal(p)
    return {k: f[k] for k in ("ref", "url") if f.get(k)} | {"processo": p.id}


def fontes_processo(p: Processo) -> list[dict]:
    return [fonte_de_campo(n, c, p.carteira_id) for n, c in (p.campos or {}).items() if c.fonte] or [fonte_principal(p)]


def linha(p: Processo, **extra) -> dict:
    """Linha de decisão de um processo (com a classificação CPC 25 sugerida; régua em baliza.mcp_juridico)."""
    from baliza import mcp_juridico as jur

    f = fonte_principal(p)
    d = {
        "cnj": p.id, "carteira": p.carteira_id, "tese": p.tese, "departamento": p.departamento,
        "valor_causa": p.valor_causa, "risco_comprador": p.risco_comprador, "exito_baliza": p.exito_baliza,
        "avaliacao_advogado_anterior": p.avaliacao_advogado,
        "cpc25_sugerida": jur.classificacao(p),
        "divergencia": p.sentido_divergencia if p.diverge else None,
        "fonte": f["ref"],
    }
    if p.proximo_prazo:  # como veio da fonte (planilha); o Baliza não calcula prazo processual
        d["proximo_prazo"] = p.proximo_prazo.isoformat()
        d["prazo_descricao"] = p.prazo_descricao
        if "proximo_prazo" in p.campos:
            d["fonte_prazo"] = p.campos["proximo_prazo"].fonte
    if p.risco_comprador == "nao_estimavel":
        d["motivo_nao_estimavel"] = p.nao_estimavel_motivo
    d.update(extra)
    return d


_ORDEM_RISCO = {"alto": 0, "medio": 1, "nao_estimavel": 2, "baixo": 3}


def ranqueia(ps: list[Processo]) -> list[Processo]:
    """Ordem de decisão: risco alto primeiro, divergência 'mais risco' antes, maior valor da causa antes."""
    return sorted(ps, key=lambda p: (_ORDEM_RISCO.get(p.risco_comprador, 9),
                                     p.sentido_divergencia != "mais risco", -(p.valor_causa or 0)))


def totais(ps: list[Processo], mostrados: int) -> dict:
    por_risco: dict[str, int] = {}
    for p in ps:
        por_risco[p.risco_comprador] = por_risco.get(p.risco_comprador, 0) + 1
    total = sum(p.valor_causa or 0 for p in ps)
    out = {"processos": len(ps), "mostrados": mostrados, "valor_causa_total": total, "valor_total": total,
           "por_risco": por_risco, "divergem": sum(1 for p in ps if p.diverge)}
    prazos = sorted(p.proximo_prazo for p in ps if p.proximo_prazo)
    if prazos:
        out["com_prazo"] = len(prazos)
        out["prazo_mais_proximo"] = prazos[0].isoformat()
    return out


def backend_grafo() -> str:
    return "Neo4j" if config.BACKEND == "neo4j" else "grafo em memória (mesmas consultas do Neo4j)"


# ---------------------------------------------------------------- saída
def responder(env: Envelope, dados: Any = "__env__", *, fontes: Iterable[dict] = (), natureza_dos_dados: dict,
              como_aprofundar: Optional[str] = None, totais_: Optional[dict] = None, avisos: Iterable[str] = ()) -> str:
    fs = [fonte(f.ref, trecho=f.trecho, url=url_doc(f.ref)) for f in env.fontes] + list(fontes)
    fs = _dedup(fs)
    if not fs:  # nunca sai sem fonte: no mínimo, a rota REST que reproduz a consulta
        fs = [fonte("baliza:api", "mesma consulta disponível na API REST do Baliza")]
    out = {"dados": env.dados if dados == "__env__" else dados}
    if totais_ is not None:
        out["totais"] = totais_
    out["fontes"] = fs[:MAX_LINHAS * 2]
    out["natureza_dos_dados"] = natureza_dos_dados
    if como_aprofundar:
        out["como_aprofundar"] = como_aprofundar
    out["avisos"] = list(dict.fromkeys(list(env.avisos) + list(avisos)))
    out["lacunas"] = env.lacunas[:MAX_LINHAS]
    out["atualizado_em"] = env.atualizado_em
    return json.dumps(out, ensure_ascii=False, default=str)

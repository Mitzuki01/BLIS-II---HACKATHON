"""Camada de serviços: o que a plataforma faz. API REST e MCP chamam SÓ estas funções.

Toda função devolve um Envelope (docs/06): {dados, fontes, avisos, lacunas, atualizado_em}.

Backends (decisão C3): carteiras, processos, teses, departamentos e lacunas são lidos SEMPRE do modelo em
memória = seed + carteiras adicionadas em runtime (services/estado, alimentado por upload e importar_processo),
inclusive com BALIZA_BACKEND=neo4j. Com neo4j, o grafo (grafo 3D, rastreio entre carteiras, alertas Rec. CNJ 159)
vem do Neo4j via graph/queries, e o matching é espelhado lá (SUGERIDO_PARA/ACEITO_POR). Toda carteira nova é
gravada nos dois lugares (services/ingestao → graph/carga.carregar_carteira), então as leituras ficam coerentes
sem reescrever as consultas tabulares em Cypher.
"""
from __future__ import annotations

import re
from datetime import date
from collections import Counter, defaultdict
from typing import Optional

from baliza.contracts import (
    ArestaGrafo, Envelope, FonteRef, Grafo, Match, NoGrafo, Processo, Tese,
)
from baliza.services import matching, seed

AVISO_FICTICIO = "Dados fictícios. Valor da causa é referência, não perda esperada nem provisão."

def _dados():
    return seed.carregar()


def _processos(carteira: Optional[str] = None) -> list[Processo]:
    cs, _, _ = _dados()
    return [p for c in cs if carteira in (None, c.id) for p in c.processos]


def _teses() -> dict[str, Tese]:
    return {t.id: t for t in _dados()[1]}


def _env(dados, **kw) -> Envelope:
    kw.setdefault("avisos", [AVISO_FICTICIO])
    return Envelope(dados=dados, **kw)


def _digitos(s: str) -> str:
    return re.sub(r"\D", "", s or "")


# ---------------------------------------------------------------- carteiras
def listar_carteiras() -> Envelope:
    cs, _, _ = _dados()
    return _env([
        {"id": c.id, "nome": c.nome, "perfil": c.perfil, "processos": len(c.processos),
         "empresa_alvo": c.empresa_alvo.nome if c.empresa_alvo else None,
         "escritorio_origem": c.escritorio_origem.nome if c.escritorio_origem else None}
        for c in cs
    ])


def resumo_carteira(carteira: str) -> Envelope:
    ps = _processos(carteira)
    if not ps:
        return _env(None, avisos=[f"Carteira {carteira} não encontrada."])
    por_risco = defaultdict(lambda: {"processos": 0, "valor_causa": 0.0})
    for p in ps:
        por_risco[p.risco_comprador]["processos"] += 1
        por_risco[p.risco_comprador]["valor_causa"] += p.valor_causa or 0
    total = sum(p.valor_causa or 0 for p in ps)
    div = [p for p in ps if p.diverge]
    return _env({
        "carteira": carteira,
        "processos": len(ps),
        "valor_causa_total": total,
        "por_departamento": Counter(p.departamento or "Não classificado" for p in ps),
        "por_tese": Counter(p.tese or "sem tese" for p in ps),
        "risco": por_risco,
        "divergencias": len(div),
        "divergencias_mais_risco": sum(1 for p in div if p.sentido_divergencia == "mais risco"),
        "sem_estimativa": sum(1 for p in ps if p.risco_comprador == "nao_estimavel"),
        "sem_avaliacao_advogado": sum(1 for p in ps if not p.avaliacao_advogado),
        "pct_valor_risco_alto": round(100 * por_risco["alto"]["valor_causa"] / total) if total else 0,
        "pct_processos_divergem": round(100 * len(div) / len(ps)),
    })


# ---------------------------------------------------------------- processos
def _versoes(ps: list[Processo]) -> dict[str, list[Processo]]:
    """CNJ (dígitos) → cópias nas carteiras, da mais antiga para a mais recente. Ids sem CNJ (TMP-n) não se
    agrupam entre carteiras."""
    from baliza.services import estado

    grupos: dict[str, list[Processo]] = defaultdict(list)
    for p in ps:
        d = _digitos(p.id)
        grupos[d if len(d) == 20 else f"{p.carteira_id}/{p.id}"].append(p)
    for d, lst in grupos.items():
        ult = estado.carteira_mais_recente(d) if len(lst) > 1 else None
        if ult:  # runtime posterior vence a seed e cópias anteriores
            lst.sort(key=lambda p: p.carteira_id == ult)
    return grupos


def buscar_processos(
    carteira: Optional[str] = None, risco: Optional[str] = None, departamento: Optional[str] = None,
    tese: Optional[str] = None, texto: Optional[str] = None, divergencia: Optional[bool] = None,
    valor_min: Optional[float] = None, limite: int = 50,
    prazo_de: "date | str | None" = None, prazo_ate: "date | str | None" = None,
) -> Envelope:
    """prazo_de/prazo_ate filtram pelo próximo prazo que veio da fonte (planilha); o Baliza não calcula prazo."""
    ps = _processos(carteira)
    carteiras_de: dict[int, list[str]] = {}
    if carteira is None:  # mesmo CNJ em várias carteiras (reenvio): fica a versão mais recente
        ps = []
        for lst in _versoes(_processos()).values():
            ps.append(lst[-1])
            carteiras_de[id(lst[-1])] = [p.carteira_id for p in lst]
    if risco:
        ps = [p for p in ps if p.risco_comprador == risco]
    if departamento:
        ps = [p for p in ps if (p.departamento or "").lower() == departamento.lower()]
    if tese:
        ps = [p for p in ps if p.tese == tese]
    if divergencia is not None:
        ps = [p for p in ps if p.diverge == divergencia]
    if valor_min is not None:
        ps = [p for p in ps if (p.valor_causa or 0) >= valor_min]
    if texto:
        t = texto.lower()
        ps = [p for p in ps if t in " ".join(filter(None, [
            p.id, p.comarca, p.tese, p.resumo, p.parte_contraria.nome if p.parte_contraria else None])).lower()]
    de, ate = _data(prazo_de), _data(prazo_ate)
    if de or ate:
        ps = [p for p in ps if p.proximo_prazo and (not de or p.proximo_prazo >= de)
              and (not ate or p.proximo_prazo <= ate)]
        ps.sort(key=lambda p: (p.proximo_prazo, -(p.valor_causa or 0)))
    else:
        ps.sort(key=lambda p: (-(p.valor_causa or 0)))
    linhas = [p.model_dump(mode="json", include={"id", "carteira_id", "tese", "departamento", "comarca", "valor_causa",
                                                 "avaliacao_advogado", "exito_baliza", "risco_comprador", "diverge",
                                                 "sentido_divergencia", "fase", "proximo_prazo", "prazo_descricao"})
              | {"carteiras": carteiras_de.get(id(p), [p.carteira_id])} for p in ps[:limite]]
    return _env({"total": len(ps), "valor_total": sum(p.valor_causa or 0 for p in ps), "processos": linhas})


def _data(v: "date | str | None") -> Optional[date]:
    if v is None or v == "" or isinstance(v, date):
        return v or None
    from baliza.ingest.connectors.arquivo import data_prazo

    d = data_prazo(v)
    if d is None:
        raise ValueError(f"data inválida: {v!r} (use aaaa-mm-dd ou dd/mm/aaaa)")
    return d


def ver_processo(cnj: str) -> Envelope:
    alvo = _digitos(cnj)
    copias = [p for p in _processos() if _digitos(p.id) == alvo]
    if copias:
        lst = _versoes(copias)[alvo] if len(alvo) == 20 else copias
        p = lst[-1]  # versão mais recente
        fontes = [FonteRef(ref=c.fonte, trecho=c.trecho) for c in p.campos.values() if c.fonte]
        tese = _teses().get(p.tese or "")
        avisos = [AVISO_FICTICIO] + p.avisos
        if len(lst) > 1:
            avisos.append(f"CNJ presente em {len(lst)} carteiras; mostrando a versão mais recente ({p.carteira_id}).")
        return _env({"processo": p.model_dump(), "tese": tese.model_dump() if tese else None,
                     "carteiras": [x.carteira_id for x in lst]},
                    fontes=fontes, lacunas=p.lacunas, avisos=avisos)
    return _env(None, avisos=[f"Processo {cnj} não está em nenhuma carteira carregada."])


def _basaltu(tese_id: Optional[str]) -> tuple[dict, list[FonteRef]]:
    """Enriquecimento real do Basaltu (data/seed/enriquecimento_basaltu.json, gerado por baliza.enriquecimento)."""
    if not tese_id:
        return {}, []
    from baliza.enriquecimento.enriquecer import ler

    e = ler().get(tese_id) or {}
    if not e:
        return {}, []
    dados = {k: e.get(k) for k in ("jurimetria_real", "precedentes", "normas")}
    fontes = []
    if e.get("jurimetria_real"):
        j = e["jurimetria_real"]
        fontes.append(FonteRef(ref=j.get("fonte") or "basaltu#tjsp_sentence_analyze",
                               trecho=f"TJSP, assunto TPU {j.get('assunto_tpu', {}).get('codigo')}, n={j.get('casos')}"))
    fontes += [FonteRef(ref=x.get("fonte") or "basaltu#buscar_precedentes", trecho=x.get("link"))
               for x in e.get("precedentes") or []]
    fontes += [FonteRef(ref=x.get("fonte") or "basaltu#buscar_legislacao", trecho=x.get("link"))
               for x in e.get("normas") or []]
    return dados, fontes


def explicar_risco(cnj: str) -> Envelope:
    e = ver_processo(cnj)
    if not e.dados:
        return e
    p, t = e.dados["processo"], e.dados["tese"] or {}
    e.dados = {
        "processo": p["id"], "exito_baliza": p["exito_baliza"], "risco_comprador": p["risco_comprador"],
        "avaliacao_recebida": p["avaliacao_advogado"], "diverge": p["diverge"],
        "sentido_divergencia": p["sentido_divergencia"], "nao_estimavel_motivo": p["nao_estimavel_motivo"],
        "justificativa": p["justificativa"], "a_favor": t.get("pro", []), "contra": t.get("contra", []),
        "o_que_falta": t.get("falta", []), "jurimetria": t.get("jurimetria"), "julgados": t.get("julgados", []),
    }
    extra, fontes = _basaltu(t.get("id"))
    if extra:
        e.dados.update(extra)
        e.fontes.extend(fontes)
    if p["diverge"]:
        e.avisos.append("Divergência é pauta de revisão, não prova de erro do advogado anterior.")
    return e


# ---------------------------------------------------------------- teses e departamentos
def listar_teses(carteira: Optional[str] = None) -> Envelope:
    ps, teses = _processos(carteira), _teses()
    grupos: dict[str, list[Processo]] = defaultdict(list)
    for p in ps:
        grupos[p.tese or "sem-tese"].append(p)
    out = []
    for tid, lst in sorted(grupos.items(), key=lambda kv: -len(kv[1])):
        t = teses.get(tid)
        out.append({
            "id": tid, "nome": t.nome if t else tid, "departamento": t.area if t else None,
            "processos": len(lst), "valor_causa": sum(p.valor_causa or 0 for p in lst),
            "risco": Counter(p.risco_comprador for p in lst),
            "exito_medio": round(sum(p.exito_baliza for p in lst if p.exito_baliza is not None)
                                 / max(1, sum(1 for p in lst if p.exito_baliza is not None))),
            "jurimetria": t.jurimetria.model_dump() if t and t.jurimetria else None,
            "nova": t.nova if t else True,
        })
    return _env(out)


def processos_da_tese(tese: str, carteira: Optional[str] = None) -> Envelope:
    return buscar_processos(carteira=carteira, tese=tese, limite=500)


def jurimetria_tese(tese: str) -> Envelope:
    t = _teses().get(tese)
    if not t:
        return _env(None, avisos=[f"Tese {tese} não encontrada."])
    dados, (extra, fontes) = t.model_dump(), _basaltu(t.id)
    avisos = [AVISO_FICTICIO, "Frequência histórica da tese; não é a estimativa de um processo específico."]
    if extra:
        dados.update(extra)
        avisos.append("Jurimetria do TJSP, precedentes e leis vêm do Basaltu (dados reais); a jurimetria do Baliza "
                      "é fictícia.")
    return _env(dados, fontes=fontes, avisos=avisos)


def listar_departamentos(carteira: Optional[str] = None) -> Envelope:
    ps = _processos(carteira)
    c = Counter(p.departamento or "Não classificado" for p in ps)
    return _env([{"departamento": k, "processos": v} for k, v in c.most_common()])


def lacunas(carteira: Optional[str] = None) -> Envelope:
    out = []
    for p in _processos(carteira):
        for l in p.lacunas:
            out.append({"processo": p.id, "lacuna": l})
        if p.risco_comprador == "nao_estimavel":
            out.append({"processo": p.id, "lacuna": f"Não estimável: {p.nao_estimavel_motivo or 'motivo não informado'}"})
        if not p.avaliacao_advogado and not any(l.startswith("Sem avaliação") for l in p.lacunas):
            out.append({"processo": p.id, "lacuna": "Sem avaliação do escritório anterior"})
    return _env(out)


# ---------------------------------------------------------------- advogados e matching (C5)
AVISO_MATCHING = "Habilidade = resultado acima do esperado, ajustado pela dificuldade do caso. Sugestão não é aceite."


def _oab(oab: str) -> str:
    return matching.norm_oab(oab)


def perfil_advogado(oab: str) -> Envelope:
    advs = {a.oab: a for a in _dados()[2]}
    a = advs.get(_oab(oab))
    if not a:
        return _env(None, avisos=[f"Advogado {oab} não encontrado."])
    p = matching.perfil(a).model_dump()
    p["departamentos"] = a.departamentos
    p["taxa_bruta"] = round(matching.taxa_bruta(a), 4)
    p["capacidade"] = a.capacidade
    return _env(p, avisos=[AVISO_FICTICIO, AVISO_MATCHING])


def sugerir_advogados(cnj: str, limite: int = 3) -> Envelope:
    alvo = _digitos(cnj)
    p = next((x for x in _processos() if _digitos(x.id) == alvo), None)
    if not p:
        return _env([], avisos=[f"Processo {cnj} não está em nenhuma carteira carregada."])
    advs = _dados()[2]
    if not advs:
        return _env([], avisos=["Nenhum advogado interno cadastrado."])
    nomes = {t.id: t.nome for t in _dados()[1]}
    ms = matching.sugerir(p, advs, limite, nomes)
    return _env([m.model_dump() for m in ms], avisos=[AVISO_FICTICIO, AVISO_MATCHING])


def meus_casos(oab: str) -> Envelope:
    matching.gerar_sugestoes_carteira()
    return _env(matching.meus_casos(_oab(oab), _processos()))


def aceitar_caso(cnj: str, oab: str) -> Envelope:
    return _env(matching.aceitar(cnj, _oab(oab)).model_dump())


def recusar_caso(cnj: str, oab: str, motivo: str = "") -> Envelope:
    return _env(matching.recusar(cnj, _oab(oab), motivo).model_dump())


# ---------------------------------------------------------------- grafo, rastreio, alertas (C2 substitui)
def grafo(carteira: Optional[str] = None, foco: Optional[str] = None, limite: int = 600) -> Envelope:
    from baliza import config
    from baliza.graph import memoria, queries

    g = (queries if config.BACKEND == "neo4j" else memoria).grafo(carteira, foco, limite)
    return _env(g.model_dump())


def rastrear_entidade(consulta: str) -> Envelope:
    from baliza import config
    from baliza.graph import memoria, queries

    achados = (queries.rastrear_entidade if config.BACKEND == "neo4j" else memoria.rastrear)(consulta)
    avisos = [AVISO_FICTICIO] + [a["destaque"] for a in achados if a.get("destaque")]
    if not achados:
        avisos.append(f"Nada encontrado para '{consulta}' (raiz de CNPJ, CPF, OAB ou nome).")
    return _env(achados, avisos=avisos)


def alertas_litigancia(carteira: Optional[str] = None) -> Envelope:
    from baliza import config
    from baliza.graph import memoria, queries

    als = (queries if config.BACKEND == "neo4j" else memoria).alertas(carteira)
    return _env([a.model_dump() for a in als],
                fontes=[FonteRef(ref="Recomendação CNJ 159/2024, Anexo A (itens 6, 7, 13 e 16)")],
                avisos=[AVISO_FICTICIO, "Alertas são indícios para revisão, não prova de litigância abusiva."])


# ---------------------------------------------------------------- ingestão ao vivo (upload, importação, jobs)
def status_importacao(job_id: str) -> Envelope:
    from baliza.services import estado

    j = estado.job(job_id)
    if not j:
        return _env(None, avisos=[f"Job {job_id} não encontrado."])
    return _env(j.resumo(), avisos=[j.erro] if j.erro else [AVISO_FICTICIO])


def importar_processo(cnj: str, fonte: str = "datajud") -> Envelope:
    from baliza.services import ingestao

    j, p = ingestao.importar_processo(cnj, fonte)
    if p is None:
        return _env({"job": j.resumo()}, avisos=[f"Não foi possível importar {cnj}: {j.erro}"])
    resumo = p.model_dump(include={"id", "carteira_id", "tese", "departamento", "tribunal", "comarca", "valor_causa",
                                   "exito_baliza", "risco_comprador", "nao_estimavel_motivo", "lacunas"})
    fontes = [FonteRef(ref=c.fonte, trecho=c.trecho) for c in p.campos.values() if c.fonte]
    return _env({"processo": resumo, "job": j.resumo()}, fontes=fontes, lacunas=p.lacunas,
                avisos=[f"Processo adicionado à carteira '{ingestao.CARTEIRA_IMPORTADOS}'.",
                        "Valor da causa é referência, não perda esperada nem provisão."])

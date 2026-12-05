"""Servidor MCP do Baliza: o advogado faz pelo chat de IA tudo o que faz na plataforma.

Cada tool chama a MESMA função de baliza.services.catalogo que a rota REST correspondente e passa o Envelope pela
camada de contexto (baliza.mcp_contexto): resposta enxuta e orientada à decisão, com `fontes` conferíveis,
`natureza_dos_dados` (fictício × real), `totais` e `como_aprofundar`.
Identidade: token na URL (/mcp?k=TOKEN) ou header X-Baliza-Token → OAB (BALIZA_MCP_TOKENS). Só demo; produção = OAuth 2.1.
"""
from __future__ import annotations

import contextvars
import json
from typing import Optional

from mcp.server.mcpserver import MCPServer

from baliza import config
from baliza import mcp_contexto as cx
from baliza import mcp_juridico as jur
from baliza.contracts import DEPARTAMENTOS, Envelope
from baliza.services import catalogo as svc

OAB_ATUAL: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("oab_atual", default=None)

INSTRUCOES = jur.INSTRUCOES

mcp = MCPServer(name="baliza", title="Baliza · carteiras de processos", instructions=INSTRUCOES, version="0.4.0")


def _eu(oab: Optional[str]) -> str:
    o = oab or OAB_ATUAL.get()
    if not o:
        raise ValueError("Advogado não identificado: informe a OAB (ex.: SP100001) ou conecte com o token pessoal (?k=...).")
    from baliza.services.matching import norm_oab

    return norm_oab(o)


def _limite(n: Optional[int]) -> int:
    return max(1, min(int(n or cx.MAX_LINHAS), cx.MAX_LINHAS))


def _lista_processos(env: Envelope, limite: int, como: str, filtro: str, por_prazo: bool = False) -> str:
    """buscar_processos/processos_da_tese: linhas de decisão ranqueadas + totais + fonte principal de cada uma."""
    if not env.dados:
        return cx.responder(env, natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS]),
                            fontes=[cx.fonte("GET /api/processos", filtro)])
    idx = cx.processos_idx()
    ps = [idx[x["id"]] for x in env.dados["processos"] if x["id"] in idx]
    top = (ps if por_prazo else cx.ranqueia(ps))[:limite]  # filtro por prazo: já vem ordenado pelo prazo
    fontes = [cx.fonte("GET /api/processos", f"filtro: {filtro}")] + [cx.fonte_curta(p) for p in top]
    return cx.responder(env, [cx.linha(p) for p in top], totais_=cx.totais(ps, len(top)), fontes=fontes,
                        natureza_dos_dados=cx.natureza_processos(top), como_aprofundar=como)


# ---------------------------------------------------------------- carteiras
@mcp.tool()
def listar_carteiras() -> str:
    """Lista as carteiras: id, nome, empresa-alvo, escritório de origem e nº de processos. Use quando o
    usuário não indicar a carteira ou para obter o id."""
    env = svc.listar_carteiras()
    fontes = [cx.fonte(f"carteira:{c['id']}", f"planilha enviada por {c.get('escritorio_origem') or 'escritório não informado'}",
                       f"/api/carteiras/{c['id']}/resumo") for c in env.dados or []]
    real = [cx.REAL_IMPORTADOS] if any(c["id"] == "importados" for c in env.dados or []) else []
    return cx.responder(env, fontes=fontes, natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS], real),
                        como_aprofundar="resumo_carteira(carteira=id) para os números; buscar_processos(carteira=id, "
                                        "risco='alto') para os casos que pesam.")


@mcp.tool()
def resumo_carteira(carteira: str) -> str:
    """Números de uma carteira (id): total de processos, valor da causa por risco para o comprador,
    exposição por classificação CPC 25 sugerida (provável/possível/remota) e divergências com o escritório anterior que
    mudam o efeito contábil, departamentos, teses e os 5 processos que mais pesam. Use para "como está a carteira X?" e
    "quanto provisionar?" (valor da causa é teto de referência, não provisão)."""
    env = svc.resumo_carteira(carteira)
    if not env.dados:
        return cx.responder(env, natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS]),
                            como_aprofundar="listar_carteiras() para ver os ids válidos.")
    idx = cx.processos_idx()
    ps = [p for p in idx.values() if p.carteira_id == carteira]
    top = cx.ranqueia(ps)[:5]
    d = dict(env.dados)
    d["por_tese"] = dict(sorted(d["por_tese"].items(), key=lambda kv: -kv[1])[:10])
    d["exposicao_por_classificacao"] = jur.exposicao_por_classificacao(ps)
    d["processos_que_mais_pesam"] = [cx.linha(p) for p in top]
    d["visualizacao"] = [jur.viz_exposicao_cpc25(ps, carteira), jur.viz_risco(env.dados["risco"], carteira)]
    d["abrir_no_baliza"] = jur.abrir_no_baliza("/app/mapa")
    fontes = [cx.fonte(f"GET /api/carteiras/{carteira}/resumo", f"agregação de {len(ps)} processos da carteira")] + \
        [cx.fonte_curta(p) for p in top]
    return cx.responder(env, d, fontes=fontes, natureza_dos_dados=cx.natureza_processos(ps),
                        como_aprofundar=f"buscar_processos(carteira='{carteira}', risco='alto' | divergencia=true); "
                                        f"alertas_litigancia(carteira='{carteira}'); lacunas(carteira='{carteira}').")


# ---------------------------------------------------------------- processos
@mcp.tool()
def buscar_processos(
    carteira: Optional[str] = None, risco: Optional[str] = None, departamento: Optional[str] = None,
    tese: Optional[str] = None, texto: Optional[str] = None, divergencia: Optional[bool] = None,
    valor_min: Optional[float] = None, limite: int = 10,
    prazo_de: Optional[str] = None, prazo_ate: Optional[str] = None,
) -> str:
    """Filtra processos e devolve linhas ordenadas por risco e valor da causa: CNJ, tese, departamento,
    valor da causa, risco, êxito, avaliação do escritório anterior, divergência, próximo prazo e fonte. limite: padrão
    10, máximo 20; `totais` cobre todos os filtrados (valor_total = soma do valor da causa).
    prazo_de/prazo_ate (aaaa-mm-dd): só processos com próximo prazo no intervalo, ordenados pelo prazo. Os prazos vêm
    da planilha/fonte; o Baliza não calcula prazo processual (não há data de intimação) — sem prazo na fonte, o
    processo não entra no filtro.
    risco: alto|medio|baixo|nao_estimavel. departamento: Trabalhista, Consumidor, Tributário, Desportivo… tese: id
    (listar_teses). texto: CNJ, comarca, tese, resumo ou parte contrária. divergencia=true: só os que divergem do
    advogado anterior. valor_min: em reais."""
    filtro = ", ".join(f"{k}={v}" for k, v in dict(carteira=carteira, risco=risco, departamento=departamento, tese=tese,
                                                    texto=texto, divergencia=divergencia, valor_min=valor_min,
                                                    prazo_de=prazo_de, prazo_ate=prazo_ate).items()
                       if v is not None) or "sem filtro"
    try:
        env = svc.buscar_processos(carteira, risco, departamento, tese, texto, divergencia, valor_min, 10_000,
                                   prazo_de=prazo_de, prazo_ate=prazo_ate)
    except ValueError as e:
        return json.dumps({"erro": str(e)}, ensure_ascii=False)
    return _lista_processos(env, _limite(limite), "ver_processo(cnj) para a ficha com prova de cada campo; "
                                                  "explicar_risco(cnj) para o porquê do risco.", filtro,
                            por_prazo=bool(prazo_de or prazo_ate))


@mcp.tool()
def ver_processo(cnj: str) -> str:
    """Ficha de um processo (CNJ com ou sem máscara): decisão (risco, êxito, avaliação do advogado
    anterior, divergência, valor da causa), identificação e partes, campos extraídos com fonte (página do documento ou
    linha da planilha), confiança e origem, tese, andamentos e lacunas. Use para mostrar um processo ou provar de onde
    veio um dado."""
    env = svc.ver_processo(cnj)
    if not env.dados:
        return cx.responder(env, natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS]),
                            fontes=[cx.fonte("GET /api/processos", f"busca por {cnj}")],
                            como_aprofundar="buscar_processos(texto=parte do número) ou importar_processo(cnj).")
    p = env.dados["processo"]
    t = env.dados["tese"] or {}
    proc = cx.processos_idx().get(p["id"])
    dados = {
        "decisao": {k: p[k] for k in ("id", "risco_comprador", "exito_baliza", "avaliacao_advogado", "diverge",
                                      "sentido_divergencia", "valor_causa", "nao_estimavel_motivo")} |
                   {"justificativa": cx.corta(p["justificativa"], 400)},
        "leitura_juridica": jur.leitura_juridica(proc) if proc else None,
        "identificacao": {k: p[k] for k in ("carteira_id", "tese", "departamento", "tribunal", "comarca", "vara",
                                            "fase", "distribuicao", "polo_empresa")} |
                         {"empresa": p["empresa"], "parte_contraria": p["parte_contraria"],
                          "advogado_adverso": p["advogado_adverso"], "resumo": p["resumo"]},
        "campos_com_fonte": {n: {"valor": c["valor"], "confianca": round((c["confianca"] or 0) * 100),
                                 "origem": cx.origem(c["origem"]), "fonte": c["fonte"], "url": cx.url_doc(c["fonte"] or ""),
                                 "trecho": cx.corta(c["trecho"])}
                             for n, c in sorted(p["campos"].items(), key=lambda kv: -(kv[1]["confianca"] or 0))},
        "documentos": p["documentos"],
        "andamento": p["andamento"][-8:],
        "tese": {"id": t.get("id"), "nome": t.get("nome"), "a_favor": t.get("pro", []), "contra": t.get("contra", []),
                 "o_que_falta": t.get("falta", [])} if t else None,
        "lacunas": p["lacunas"],
        "abrir_no_baliza": jur.abrir_no_baliza(f"/app/carteira?p={p['id']}"),
    }
    fontes = cx.fontes_processo(proc) if proc else []
    return cx.responder(env, dados, fontes=fontes, natureza_dos_dados=cx.natureza_processos([proc]),
                        como_aprofundar="explicar_risco(cnj) para jurimetria e pontos a favor/contra; "
                                        "sugerir_advogados(cnj) para quem deve cuidar.")


@mcp.tool()
def explicar_risco(cnj: str) -> str:
    """Por que um processo (CNJ) tem esse risco e êxito: justificativa, classificação CPC 25 sugerida e
    efeito contábil (provisão/nota/nada) ao lado da avaliação do escritório anterior, pontos a favor e contra, o que
    falta, avaliação do escritório anterior, jurimetria da tese (fictícia) e, quando houver, jurimetria real do TJSP,
    precedentes e leis com link (Basaltu). Separe o real do fictício (natureza_dos_dados)."""
    env = svc.explicar_risco(cnj)
    if not env.dados:
        return cx.responder(env, natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS]),
                            fontes=[cx.fonte("GET /api/processos", f"busca por {cnj}")])
    d = dict(env.dados)
    proc = cx.processos_idx().get(d["processo"])
    d["justificativa"] = cx.corta(d.get("justificativa"), 400)
    if proc:
        d["leitura_juridica"] = jur.leitura_juridica(proc)
    d["julgados_ilustrativos"] = [{**j, "texto": cx.corta(j["texto"])} for j in d.pop("julgados", [])[:3]]
    if d.get("jurimetria"):
        d["jurimetria_ficticia"] = d.pop("jurimetria")
    else:
        d.pop("jurimetria", None)
    real = []
    if d.get("jurimetria_real"):
        j = d["jurimetria_real"]
        d["jurimetria_real"] = {k: j.get(k) for k in ("casos", "procedente", "parcial", "improcedente", "ic95",
                                                      "periodo", "assunto_tpu", "fonte")}
        real.append(cx.REAL_BASALTU_JURI)
    for k in ("precedentes", "normas"):
        if d.get(k):
            d[k] = [{"titulo": x.get("titulo"), "trecho": cx.corta(x.get("trecho")), "link": x.get("link")}
                    for x in d[k][:3]]
            real.append(cx.REAL_BASALTU_FUND)
        else:
            d.pop(k, None)
    fontes = cx.fontes_processo(proc) if proc else []
    nat = cx.natureza_processos([proc], [cx.FICT_JURIMETRIA], real)
    return cx.responder(env, d, fontes=fontes, natureza_dos_dados=nat,
                        como_aprofundar="fundamentacao_tese(tese) para base legal real; conferir_citacoes([...]) "
                                        "antes de citar súmula/artigo; ver_processo(cnj) para a prova de cada campo.")


@mcp.tool()
def lacunas(carteira: Optional[str] = None) -> str:
    """Pendências de dados por tipo, com contagem, e até 20 processos com lacuna (maior valor da causa
    primeiro): não estimáveis com motivo, sem avaliação do escritório anterior, documentos ausentes ou ilegíveis. Use
    para "o que falta?" e "o que pedir ao vendedor?"."""
    env = svc.lacunas(carteira)
    itens = env.dados or []
    por_tipo: dict[str, int] = {}
    for x in itens:
        tipo = x["lacuna"].split(":")[0]
        por_tipo[tipo] = por_tipo.get(tipo, 0) + 1
    idx = cx.processos_idx()
    por_proc: dict[str, list[str]] = {}
    for x in itens:
        por_proc.setdefault(x["processo"], []).append(cx.corta(x["lacuna"], 120))
    ps = sorted((idx[c] for c in por_proc if c in idx), key=lambda p: -(p.valor_causa or 0))[: cx.MAX_LINHAS]
    linhas = [{"cnj": p.id, "valor_causa": p.valor_causa, "risco_comprador": p.risco_comprador,
               "lacunas": por_proc[p.id], "fonte": cx.fonte_principal(p)["ref"]} for p in ps]
    fontes = [cx.fonte("GET /api/lacunas", f"carteira={carteira or 'todas'}; cada linha traz a fonte do processo")]
    return cx.responder(env, {"por_tipo": dict(sorted(por_tipo.items(), key=lambda kv: -kv[1])), "processos": linhas},
                        totais_={"lacunas": len(itens), "processos_com_lacuna": len(por_proc), "mostrados": len(linhas)},
                        fontes=fontes, natureza_dos_dados=cx.natureza_processos(ps),
                        como_aprofundar="ver_processo(cnj) para ver quais campos ficaram sem fonte.")


# ---------------------------------------------------------------- teses e departamentos
@mcp.tool()
def listar_teses(carteira: Optional[str] = None) -> str:
    """Teses (as com mais processos primeiro, até 20): id, nome, departamento, nº de processos, valor da
    causa, distribuição de risco, êxito médio, se é nova e se há jurimetria real do TJSP. Use também para obter o id
    de uma tese."""
    from baliza.enriquecimento.enriquecer import ler

    env = svc.listar_teses(carteira)
    real_ids = {k for k, v in ler().items() if v.get("jurimetria_real")}
    linhas = [{k: t[k] for k in ("id", "nome", "departamento", "processos", "valor_causa", "risco", "exito_medio", "nova")}
              | {"jurimetria_real_tjsp": t["id"] in real_ids} for t in (env.dados or [])[: cx.MAX_LINHAS]]
    fontes = [cx.fonte("GET /api/teses", f"agregação por Processo.tese (carteira={carteira or 'todas'})")] + \
        [cx.fonte("basaltu#tjsp_sentence_analyze", f"jurimetria real da tese {t}") for t in sorted(real_ids)
         if any(x["id"] == t for x in linhas)]
    nat = cx.natureza([cx.FICT_CARTEIRAS, cx.FICT_ESTIMATIVA], [cx.REAL_BASALTU_JURI] if real_ids else [])
    return cx.responder(env, linhas, totais_={"teses": len(env.dados or []), "mostradas": len(linhas)}, fontes=fontes,
                        natureza_dos_dados=nat,
                        como_aprofundar="processos_da_tese(tese) para os casos; jurimetria_tese(tese) e "
                                        "fundamentacao_tese(tese) para como os tribunais decidem.")


@mcp.tool()
def processos_da_tese(tese: str, carteira: Optional[str] = None, limite: int = 10) -> str:
    """Processos de uma tese (id de listar_teses), no formato de buscar_processos. limite: padrão 10,
    máximo 20."""
    env = svc.processos_da_tese(tese, carteira)
    return _lista_processos(env, _limite(limite), "ver_processo(cnj); jurimetria_tese(tese).",
                            f"tese={tese}" + (f", carteira={carteira}" if carteira else ""))


@mcp.tool()
def jurimetria_tese(tese: str) -> str:
    """Como os tribunais decidem uma tese (id): jurimetria do Baliza (fictícia) e, quando houver,
    jurimetria real do TJSP (sentenças por assunto TPU, nº de casos e IC 95%), precedentes e leis com link (Basaltu).
    Diga qual número é real e qual é fictício."""
    env = svc.jurimetria_tese(tese)
    if not env.dados:
        return cx.responder(env, natureza_dos_dados=cx.natureza([cx.FICT_JURIMETRIA]),
                            fontes=[cx.fonte("GET /api/teses", "ids válidos")],
                            como_aprofundar="listar_teses() para os ids.")
    d = env.dados
    out = {"tese": {"id": d["id"], "nome": d["nome"], "departamento": d.get("area"), "tribunal": d.get("tribunal")},
           "jurimetria_ficticia": d.get("jurimetria"),
           "julgados_ilustrativos": [{**j, "texto": cx.corta(j["texto"])} for j in d.get("julgados", [])[:3]]}
    real = []
    if d.get("jurimetria_real"):
        j = d["jurimetria_real"]
        out["jurimetria_real"] = {k: j.get(k) for k in ("casos", "procedente", "parcial", "improcedente", "ic95",
                                                        "acordos", "sem_merito", "periodo", "assunto_tpu", "fonte")}
        real.append(cx.REAL_BASALTU_JURI)
    for k in ("precedentes", "normas"):
        if d.get(k):
            out[k] = [{"titulo": x.get("titulo"), "trecho": cx.corta(x.get("trecho")), "link": x.get("link")}
                      for x in d[k][:3]]
            real.append(cx.REAL_BASALTU_FUND)
    fontes = [cx.fonte(f"GET /api/teses/{tese}", "jurimetria e julgados ilustrativos do Baliza (fictícios)")]
    if d.get("jurimetria_real"):
        tpu = (d["jurimetria_real"].get("assunto_tpu") or {})
        fontes.append(cx.fonte("basaltu#tjsp_sentence_analyze",
                               f"TJSP, assunto TPU {tpu.get('codigo')} ({tpu.get('nome')}), "
                               f"n={d['jurimetria_real'].get('casos')}, base CNJ/Painel de Estatística",
                               "https://www.cnj.jus.br/sgt/consulta_publica_assuntos.php"))
    colunas = [(f"Baliza (fictícia, n={out['jurimetria_ficticia'].get('casos')})", out["jurimetria_ficticia"])] \
        if out.get("jurimetria_ficticia") else []
    if out.get("jurimetria_real"):
        colunas.append((f"TJSP real (n={out['jurimetria_real'].get('casos')})", out["jurimetria_real"]))
    if colunas:
        out["visualizacao"] = jur.grafico(
            "barras_empilhadas", f"Resultado das sentenças · {d['nome']}", [c[0] for c in colunas],
            [{"nome": r, "valores": [c[1].get(r) for c in colunas]} for r in ("procedente", "parcial", "improcedente")],
            "%", f"GET /api/teses/{tese}" + ("; basaltu#tjsp_sentence_analyze" if out.get("jurimetria_real") else ""))
    out["abrir_no_baliza"] = jur.abrir_no_baliza(f"/app/teses/{tese}")
    return cx.responder(env, out, fontes=fontes, natureza_dos_dados=cx.natureza([cx.FICT_JURIMETRIA], real),
                        como_aprofundar="fundamentacao_tese(tese) para súmulas/leis; conferir_citacoes([...]).")


@mcp.tool()
def fundamentacao_tese(tese: str) -> str:
    """Base legal real de uma tese (id): até 3 precedentes (súmulas, temas repetitivos, repercussão
    geral) e 3 dispositivos de lei do acervo do Basaltu, com trecho e link oficial; para teses do TJSP, também a
    jurimetria real. Cite só o que vier aqui, com o link."""
    from baliza.enriquecimento import basaltu, enriquecer

    nat_real = cx.natureza([], [cx.REAL_BASALTU_FUND, cx.REAL_BASALTU_JURI])
    t = next((x for x in svc._dados()[1] if x.id == tese), None)
    if not t:
        return cx.responder(Envelope(avisos=[f"Tese {tese} não encontrada."]), natureza_dos_dados=nat_real,
                            fontes=[cx.fonte("GET /api/teses", "ids válidos")], como_aprofundar="listar_teses().")
    salvo = enriquecer.ler().get(tese)
    try:
        dados = salvo or enriquecer.enriquecer_tese(t)
    except basaltu.BasaltuErro as e:
        return cx.responder(Envelope(avisos=[f"Basaltu indisponível: {e}"]), natureza_dos_dados=nat_real,
                            fontes=[cx.fonte("basaltu", "serviço indisponível no momento")])
    fontes = [cx.fonte(x.get("fonte") or "basaltu", x.get("titulo"), x.get("link"))
              for x in dados.get("precedentes", []) + dados.get("normas", [])]
    out = {k: dados.get(k) for k in ("tese", "tribunal", "consultado_em")}
    for k in ("precedentes", "normas"):
        out[k] = [{"titulo": x.get("titulo"), "tribunal": x.get("tribunal"), "trecho": cx.corta(x.get("trecho"), 300),
                   "link": x.get("link")} for x in (dados.get(k) or [])[:3]]
    if dados.get("jurimetria_real"):
        j = dados["jurimetria_real"]
        out["jurimetria_real"] = {k: j.get(k) for k in ("casos", "procedente", "parcial", "improcedente", "ic95",
                                                        "periodo", "assunto_tpu", "fonte")}
        fontes.append(cx.fonte(j.get("fonte") or "basaltu#tjsp_sentence_analyze", "jurimetria real TJSP"))
    return cx.responder(Envelope(avisos=["Fonte: Basaltu. Frequência histórica não é a probabilidade deste caso."]),
                        out, fontes=fontes, natureza_dos_dados=nat_real,
                        como_aprofundar="conferir_citacoes([...]) para validar outra citação antes de usá-la.")


@mcp.tool()
def conferir_citacoes(citacoes: list[str]) -> str:
    """Confere citações literais (ex.: "Súmula 385 do STJ", "art. 43 do CDC", "Tema 922 do STJ") no
    acervo do Basaltu. Devolve as confirmadas (texto oficial e link) e as não confirmadas. Chame antes de apresentar
    qualquer súmula, tema ou artigo; descarte ou marque como não verificado o que não for confirmado."""
    from baliza.enriquecimento import basaltu, fundamentacao

    nat = cx.natureza([], [cx.REAL_BASALTU_FUND])
    try:
        r = fundamentacao.conferir(citacoes)
    except basaltu.BasaltuErro as e:
        return cx.responder(Envelope(avisos=[f"Basaltu indisponível; citações NÃO verificadas: {e}"]),
                            natureza_dos_dados=nat, fontes=[cx.fonte("basaltu#conferir_citacoes", "indisponível")])
    r.pop("itens", None)
    for x in r.get("confirmadas", []):
        for k in ("texto", "trecho"):
            if k in x:
                x[k] = cx.corta(x[k], 300)
    avisos = [f"Não confirmada(s): {', '.join(x['citacao'] for x in r['nao_confirmadas'])}. Não cite."] \
        if r["nao_confirmadas"] else []
    fontes = [cx.fonte("basaltu#conferir_citacoes", x.get("citacao"), x.get("link")) for x in r["confirmadas"]] or \
        [cx.fonte("basaltu#conferir_citacoes", f"consultadas: {', '.join(citacoes)[:200]}")]
    return cx.responder(Envelope(dados=r, avisos=avisos), fontes=fontes, natureza_dos_dados=nat)


@mcp.tool()
def listar_departamentos(carteira: Optional[str] = None) -> str:
    """Nº de processos por departamento (Trabalhista, Consumidor, Tributário, Desportivo…)."""
    env = svc.listar_departamentos(carteira)
    return cx.responder(env, fontes=[cx.fonte("GET /api/departamentos",
                                              "departamento de cada processo; a fonte de cada um está em ver_processo")],
                        natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS]),
                        como_aprofundar="buscar_processos(departamento=...) para os casos.")


# ---------------------------------------------------------------- advogados e matching
@mcp.tool()
def meus_casos(oab: Optional[str] = None, risco: Optional[str] = None, status: Optional[str] = None,
               limite: int = 10) -> str:
    """Casos do advogado conectado (ou da OAB informada) no matching: aceitos primeiro, depois sugeridos por
    risco e score, com motivo, tese, valor da causa, risco e fonte. Filtros: risco (alto|medio|baixo|nao_estimavel) e
    status (sugerido|aceito|recusado). limite: padrão 10, máximo 20. Sugestão não é aceite."""
    eu = _eu(oab)
    env = svc.meus_casos(eu)
    idx = cx.processos_idx()
    itens = [m for m in env.dados or []
             if (not status or m["status"] == status)
             and (not risco or (m.get("processo") or {}).get("risco_comprador") == risco)]
    ordem = {"aceito": 0, "sugerido": 1, "recusado": 2}
    itens.sort(key=lambda m: (ordem.get(m["status"], 9),
                              cx._ORDEM_RISCO.get((m.get("processo") or {}).get("risco_comprador"), 9), -m["score"]))
    top = itens[: _limite(limite)]
    linhas, procs = [], []
    for m in top:
        p = idx.get(m["cnj"])
        procs.append(p)
        base = cx.linha(p) if p else {"cnj": m["cnj"]}
        linhas.append({"status": m["status"], "score": round(m["score"], 2), "motivo_match": m["motivo"], **base})
    por_status: dict[str, int] = {}
    for m in itens:
        por_status[m["status"]] = por_status.get(m["status"], 0) + 1
    fontes = [cx.fonte(f"GET /api/advogados/{eu}/casos",
                       "matching: resultado no histórico de casos encerrados, ajustado pela dificuldade, "
                       "descontada a carga")] + \
        [cx.fonte_curta(p) for p in procs if p]
    return cx.responder(env, linhas, totais_={"casos": len(env.dados or []), "apos_filtro": len(itens),
                                              "mostrados": len(linhas), "por_status": por_status},
                        fontes=fontes, natureza_dos_dados=cx.natureza_processos(procs, [cx.FICT_ADVOGADOS]),
                        como_aprofundar="explicar_risco(cnj) antes de decidir; aceitar_caso(cnj) / recusar_caso(cnj, "
                                        "motivo) só após confirmação do usuário.")


@mcp.tool()
def perfil_advogado(oab: Optional[str] = None) -> str:
    """Desempenho de um advogado interno pela OAB (padrão: o conectado): resultado acima ou abaixo do
    esperado, ajustado pela dificuldade dos casos; pontos fortes e fracos por tese e departamento; carga atual."""
    eu = _eu(oab)
    env = svc.perfil_advogado(eu)
    n = (env.dados or {}).get("casos")
    return cx.responder(env, fontes=[cx.fonte(f"GET /api/advogados/{eu}",
                                              f"histórico de {n} casos encerrados do advogado; habilidade = "
                                              "resultado acima do êxito esperado no início do caso")],
                        natureza_dos_dados=cx.natureza([cx.FICT_ADVOGADOS]),
                        como_aprofundar="meus_casos() para os casos sugeridos.")


@mcp.tool()
def sugerir_advogados(cnj: str, limite: int = 3) -> str:
    """Ranqueia advogados internos para um processo (CNJ), com score e motivo (resultado acima do
    esperado na tese ou no departamento, descontada a carga). Só sugere; não atribui."""
    env = svc.sugerir_advogados(cnj, min(limite, 10))
    p = next((x for x in cx.processos_idx().values() if svc._digitos(x.id) == svc._digitos(cnj)), None)
    fontes = [cx.fonte(f"GET /api/processos/{cnj}/sugestoes",
                       "matching sobre o histórico de casos encerrados de cada advogado interno")]
    if p:
        fontes.append(cx.fonte_principal(p))
    return cx.responder(env, fontes=fontes, natureza_dos_dados=cx.natureza_processos([p], [cx.FICT_ADVOGADOS]),
                        como_aprofundar="perfil_advogado(oab) para ver o desempenho do sugerido.")


@mcp.tool()
def aceitar_caso(cnj: str, oab: Optional[str] = None) -> str:
    """Aceita um processo (CNJ) para o advogado conectado. Altera dados: confirme com o usuário antes."""
    eu = _eu(oab)
    env = svc.aceitar_caso(cnj, eu)
    return cx.responder(env, fontes=[cx.fonte(f"POST /api/processos/{cnj}/aceitar",
                                              f"aceite registrado para a OAB {eu}")],
                        natureza_dos_dados=cx.natureza([cx.FICT_ADVOGADOS]), como_aprofundar="meus_casos().")


@mcp.tool()
def recusar_caso(cnj: str, motivo: str = "", oab: Optional[str] = None) -> str:
    """Recusa um processo (CNJ) sugerido ao advogado conectado, com motivo. Altera dados: confirme com o
    usuário antes."""
    eu = _eu(oab)
    env = svc.recusar_caso(cnj, eu, motivo)
    return cx.responder(env, fontes=[cx.fonte(f"POST /api/processos/{cnj}/recusar",
                                              f"recusa registrada para a OAB {eu}")],
                        natureza_dos_dados=cx.natureza([cx.FICT_ADVOGADOS]), como_aprofundar="meus_casos().")


# ---------------------------------------------------------------- grafo: rastreio e fraude
@mcp.tool()
def rastrear_entidade(consulta: str) -> str:
    """Procura uma empresa, pessoa ou advogado (nome, CNPJ, CPF ou OAB) em todas as carteiras: mesmo
    grupo econômico (raiz do CNPJ), mesma parte, mesmo advogado adverso. Devolve, por entidade, carteiras e escritórios
    de origem, nº de processos e valor da causa por carteira e os 3 processos de maior risco com fonte. Use para "essa
    empresa aparece em outras carteiras?"."""
    env = svc.rastrear_entidade(consulta)
    idx = cx.processos_idx()
    linhas, procs = [], []
    for r in (env.dados or [])[:10]:
        por_carteira = []
        for c in r["carteiras"]:
            ps = cx.ranqueia([idx[x] for x in r["processos"] if x in idx and idx[x].carteira_id == c["id"]])
            por_carteira.append({
                **c, "processos": len(ps), "valor_causa_total": sum(p.valor_causa or 0 for p in ps),
                "amostra_maior_risco": [{"cnj": p.id, "empresa": p.empresa.nome if p.empresa else None,
                                         "cnpj": p.empresa.documento if p.empresa else None,
                                         "risco_comprador": p.risco_comprador, "valor_causa": p.valor_causa,
                                         "fonte": cx.fonte_principal(p)["ref"]} for p in ps[:3]]})
            procs += ps[:3]
        linhas.append({"tipo": r["tipo"], "entidade": r["entidade"], "grupo_cnpj_raiz": r.get("grupo"),
                       "multi_escritorio": r["multi_escritorio"], "destaque": r.get("destaque"),
                       "processos": len(r["processos"]), "carteiras": por_carteira})
    fontes = [cx.fonte(f"{cx.backend_grafo()}: rastreio de entidade", cx.CYPHER_RASTREIO, f"/api/rastreio?q={consulta}")] + [cx.fonte_curta(p) for p in procs]
    return cx.responder(env, linhas, totais_={"entidades": len(env.dados or []), "mostradas": len(linhas)},
                        fontes=fontes, natureza_dos_dados=cx.natureza_processos(procs),
                        como_aprofundar="ver_processo(cnj) de um processo da amostra para a prova (petição/planilha); "
                                        "alertas_litigancia() se a entidade for advogado adverso.")


@mcp.tool()
def alertas_litigancia(carteira: Optional[str] = None) -> str:
    """Indícios de litigância abusiva pela Recomendação CNJ 159/2024, Anexo A: item 6 (fracionamento),
    7 (petições padronizadas), 13 (concentração em um patrono), 16 (valor da causa atípico). Cada alerta traz o item,
    a descrição, o nº de processos e até 3 processos de amostra com fonte. Apresente sempre como indício, não prova."""
    env = svc.alertas_litigancia(carteira)
    idx = cx.processos_idx()
    linhas, procs, fontes = [], [], []
    for a in (env.dados or [])[: cx.MAX_LINHAS]:
        item, nome_item = cx.REC159_ITENS.get(a["regra"], ("?", ""))
        q = cx.CYPHER_ALERTA.get(a["regra"])
        ps = [idx[c] for c in a["processos"] if c in idx]
        top = cx.ranqueia(ps)[: cx.MAX_PROCESSOS_POR_ITEM]
        procs += top
        linhas.append({"recomendacao": f"{cx.REC159}, {item} ({nome_item})",
                       "gravidade": a["gravidade"], "titulo": a["titulo"], "descricao": cx.corta(a["descricao"].split("): ", 1)[-1], 350),
                       "processos": len(a["processos"]),
                       "amostra": [f"{p.id} ({cx.fonte_principal(p)['ref']})" for p in top],
                       "natureza": "indício, não prova"})
        fontes.append(cx.fonte(f"{cx.REC159}, {item}", f"{nome_item} (texto oficial em atos.cnj.jus.br)"))
        if q:
            fontes.append(cx.fonte(f"{cx.backend_grafo()}: consulta do {item}", q[1], "/api/alertas"))
    nat = cx.natureza_processos(procs, [], [cx.REAL_REC159])
    por_item: dict[str, set] = {}
    for a in env.dados or []:
        por_item.setdefault(cx.REC159_ITENS.get(a["regra"], ("?", ""))[0], set()).update(a["processos"])
    itens = sorted(por_item, key=lambda k: int(k.split()[-1]) if k.split()[-1].isdigit() else 99)
    dados = {"alertas": linhas,
             "visualizacao": jur.grafico("barras", "Processos com indício por item do Anexo A da Rec. CNJ 159/2024"
                                         + (f" · {carteira}" if carteira else ""), itens,
                                         [{"nome": "processos (indício, não prova)",
                                           "valores": [len(por_item[k]) for k in itens]}], "processos",
                                         f"GET /api/alertas{'?carteira=' + carteira if carteira else ''}; "
                                         f"{cx.REC159}. Dados fictícios.") if itens else None,
             "abrir_no_baliza": jur.abrir_no_baliza("/app/mapa")}
    return cx.responder(env, dados, totais_={"alertas": len(env.dados or []), "mostrados": len(linhas)},
                        fontes=fontes, natureza_dos_dados=nat,
                        avisos=["Indício, não prova: cada alerta é pauta de revisão humana."],
                        como_aprofundar="rastrear_entidade(OAB ou nome) para ver o advogado/autor em todas as "
                                        "carteiras; ver_processo(cnj) para a prova.")


# ---------------------------------------------------------------- ingestão ao vivo
@mcp.tool()
def importar_processo(cnj: str, fonte: str = "datajud") -> str:
    """Importa um processo pelo CNJ de fonte pública (fonte: datajud = API pública do CNJ; basaltu =
    TJSP via Basaltu), extrai e classifica os dados, estima o risco e o põe na carteira 'importados'. Devolve a ficha
    resumida e o job_id."""
    env = svc.importar_processo(cnj, fonte)
    origem = {"datajud": ("datajud#api_publica", "https://api-publica.datajud.cnj.jus.br/"),
              "basaltu": ("basaltu#tjsp", None)}.get(fonte, (fonte, None))
    return cx.responder(env, fontes=[cx.fonte(origem[0], f"processo {cnj} consultado na fonte pública", origem[1])],
                        natureza_dos_dados=cx.natureza([cx.FICT_ESTIMATIVA], [cx.REAL_IMPORTADOS]),
                        como_aprofundar="status_importacao(job_id); ver_processo(cnj) depois de concluído.")


@mcp.tool()
def status_importacao(job_id: str) -> str:
    """Situação de um processamento (upload de carteira ou importar_processo) pelo job_id: na_fila,
    rodando, concluido ou erro; progresso e nº de processos."""
    env = svc.status_importacao(job_id)
    return cx.responder(env, fontes=[cx.fonte(f"GET /api/jobs/{job_id}", "estado do processamento")],
                        natureza_dos_dados=cx.natureza([cx.FICT_CARTEIRAS], [cx.REAL_IMPORTADOS]),
                        como_aprofundar="ver_processo(cnj) ou resumo_carteira(carteira) quando concluido.")


# ---------------------------------------------------------------- referência, resources e prompts
@mcp.tool()
def referencia(tema: str = "metodologia") -> str:
    """Texto de referência do Baliza para fundamentar a decisão: 'glossario' (CPC 25 remota/possível/provável,
    provisão × passivo contingente, êxito × avaliação do escritório anterior, divergência, lacuna), 'metodologia' (como
    êxito, risco e classificação CPC 25 sugerida são calculados, limiares e limitações) ou 'rec-cnj-159' (itens 6, 7, 13
    e 16 do Anexo A e o que o Baliza verifica). Leia antes de classificar, provisionar ou falar em litigância abusiva."""
    t = (tema or "").strip().lower().replace("_", "-")
    t = {"rec159": "rec-cnj-159", "rec-159": "rec-cnj-159", "glossário": "glossario"}.get(t, t)
    nat = cx.natureza([cx.FICT_JURIMETRIA] if t == "metodologia" else [],
                      ["texto normativo resumido (CPC 25, Rec. CNJ 159/2024) e regras do código do Baliza"])
    if t not in jur.REFERENCIAS:
        return cx.responder(Envelope(avisos=[f"Tema '{tema}' não existe. Use: {', '.join(jur.REFERENCIAS)}."]),
                            natureza_dos_dados=nat, fontes=[cx.fonte("baliza://metodologia", "lista de temas")])
    fontes = {"glossario": [cx.fonte("CPC 25 (IAS 37)", "Pronunciamento Técnico CPC 25", "https://www.cpc.org.br")],
              "metodologia": [cx.fonte("baliza/ingest/pipeline.py#exito_por_jurimetria", "cálculo do êxito"),
                              cx.fonte("baliza/contracts.py#risco_por_exito", "régua 35/55"),
                              cx.fonte("baliza/mcp_juridico.py#cpc25_por_exito", "classificação CPC 25 sugerida")],
              "rec-cnj-159": [cx.fonte(cx.REC159, "texto oficial", "https://atos.cnj.jus.br/atos/detalhar/5822"),
                              cx.fonte("baliza/graph/chaves.py", "limiares A6/A7/A13/A16 do Baliza")]}[t]
    return cx.responder(Envelope(), jur.REFERENCIAS[t], fontes=[cx.fonte(f"baliza://{t}", "resource MCP")] + fontes,
                        natureza_dos_dados=nat)


@mcp.resource("ontologia://schema")
def ontologia() -> str:
    """Ontologia do Baliza (nós e arestas do grafo Neo4j)."""
    return (config.RAIZ / "baliza" / "graph" / "schema.cypher").read_text(encoding="utf-8") + \
        "\n// Departamentos: " + ", ".join(DEPARTAMENTOS)


@mcp.resource("baliza://glossario", mime_type="text/markdown")
def glossario() -> str:
    """Glossário: CPC 25 (remota/possível/provável), provisão × passivo contingente, tese, jurimetria, êxito estimado,
    avaliação do escritório anterior, divergência, lacuna."""
    return jur.GLOSSARIO


@mcp.resource("baliza://metodologia", mime_type="text/markdown")
def metodologia() -> str:
    """Como êxito, risco e classificação CPC 25 sugerida são calculados; limiares, origem/confiança e limitações."""
    return jur.METODOLOGIA


@mcp.resource("baliza://rec-cnj-159", mime_type="text/markdown")
def rec_cnj_159() -> str:
    """Recomendação CNJ 159/2024, Anexo A: itens 6, 7, 13 e 16 e o que o Baliza verifica em cada um."""
    return jur.REC159_TEXTO


_FECHO = ("Cite a fonte de cada número (doc-…#pN, planilha:…#L…, item da Rec. CNJ 159); diga o que é fictício "
          "(natureza_dos_dados); não invente número; termine com o que exige revisão humana.")


@mcp.prompt()
def due_diligence_carteira(carteira: str) -> str:
    """Due diligence de contencioso de uma carteira: exposição CPC 25, divergências, indícios, lacunas, recomendação."""
    return (f"Due diligence da carteira {carteira}, para quem compra a empresa ou assume a carteira. Siga: "
            f"1) resumo_carteira('{carteira}'): processos, exposição (valor da causa) por classificação CPC 25 sugerida "
            "e divergências com o escritório anterior que mudam o efeito contábil; "
            f"2) buscar_processos(carteira='{carteira}', risco='alto') e (divergencia=true): os casos que pesam; "
            "3) ver_processo nos 3 maiores para provar valor e partes; "
            f"4) alertas_litigancia('{carteira}'); 5) lacunas('{carteira}'). "
            "Entregue: frase-título com números; o que pesa no negócio (fato com fonte → consequência: provisão, nota, "
            "preço, escrow ou indenização, como recomendação a validar); processos a revisar (CNJ, sugerida × "
            "anterior, fonte); indícios Rec. 159; lacunas a pedir ao vendedor. Mostre em gráfico as duas "
            "`visualizacao` de resumo_carteira (exposição por classificação CPC 25, sugerida × anterior; processos por "
            "risco), com os dados exatos e a fonte. " + _FECHO)


@mcp.prompt()
def parecer_risco_processo(cnj: str) -> str:
    """Parecer de risco de um processo (CNJ): fatos com fonte, jurimetria, prós e contras, CPC 25 sugerida × anterior."""
    return (f"Parecer de risco do processo {cnj}. Use ver_processo('{cnj}') e explicar_risco('{cnj}'); se citar "
            "súmula/lei, conferir_citacoes antes. Estrutura: 1) Fatos (partes, valor da causa, fase, comarca) cada um "
            "com a fonte do campo e a confiança; 2) Jurimetria da tese: êxito estimado e de onde vem (fictícia × real "
            "TJSP); 3) Pontos a favor e contra da empresa; 4) Classificação CPC 25: sugerida pelo Baliza × avaliação do "
            "escritório anterior, efeito contábil de cada uma e se a diferença muda provisão; 5) O que falta para "
            "decidir (lacunas, documentos). Lembre: êxito é da tese, não do caso. " + _FECHO)


@mcp.prompt()
def precificacao_carteira(carteira: str) -> str:
    """Insumos de preço: exposição por faixa CPC 25, divergências que mudam provisão, itens para escrow/indenização."""
    return (f"Insumos de precificação da carteira {carteira}. Use resumo_carteira('{carteira}'), "
            f"buscar_processos(carteira='{carteira}', divergencia=true), alertas_litigancia('{carteira}') e "
            f"lacunas('{carteira}'). Entregue: 1) tabela de exposição (valor da causa) por classificação sugerida "
            "provável/possível/remota/não estimável, deixando claro que é teto e não provisão; 2) divergências que "
            "mudam o efeito contábil (anterior → sugerida), com CNJ e fonte dos maiores; 3) itens candidatos a escrow, "
            "holdback ou cláusula de indenização (prováveis e divergências 'mais risco', indícios Rec. 159, não "
            "estimáveis de valor alto), como recomendação a validar. Não proponha percentual de provisão, de escrow nem "
            "preço: isso não vem do Baliza. Mostre em gráfico a `visualizacao` de exposição por classificação CPC 25 "
            "(sugerida × anterior) e a de processos por risco, com os dados exatos e a fonte. " + _FECHO)


@mcp.prompt()
def triagem_litigancia(carteira: str) -> str:
    """Triagem de indícios de litigância abusiva (Rec. CNJ 159/2024, Anexo A) numa carteira."""
    return (f"Triagem de litigância abusiva na carteira {carteira}. Leia referencia('rec-cnj-159'); depois "
            f"alertas_litigancia('{carteira}'); para cada alerta, rastrear_entidade do advogado/autor e ver_processo de "
            "1 processo da amostra. Entregue por item do Anexo A (6, 7, 13, 16): o padrão, nº de processos, amostra "
            "com CNJ e fonte, o limiar usado pelo Baliza, e o efeito possível na negociação (revisar reserva e "
            "estratégia, pedir medidas ao juízo, escrow). Sempre 'indício, não prova'. " + _FECHO)


@mcp.prompt()
def distribuir_casos(oab: str) -> str:
    """Distribuição de casos a um advogado interno (OAB): sugestões, risco e desempenho, sem aceitar sozinho."""
    return (f"Distribuição de casos para a OAB {oab}. Use perfil_advogado('{oab}') e meus_casos(oab='{oab}'). Para "
            "cada sugerido, de risco alto primeiro: CNJ, tese, valor da causa, classificação CPC 25 sugerida × anterior "
            "(explicar_risco), motivo do match e carga. Recomende aceitar ou recusar com o porquê; só chame "
            "aceitar_caso/recusar_caso depois de confirmação explícita do usuário. " + _FECHO)


@mcp.prompt()
def triagem_do_dia() -> str:
    """Triagem dos meus casos (advogado conectado)."""
    return ("Use meus_casos e perfil_advogado. Para cada caso sugerido, de risco alto primeiro, traga em 3 linhas: "
            "CNJ, classificação CPC 25 sugerida × avaliação do escritório anterior (explicar_risco), motivo do match, "
            "fonte. Pergunte se devo aceitar; não aceite sem confirmação. " + _FECHO)


def oab_do_token(token: Optional[str]) -> Optional[str]:
    return config.MCP_TOKENS.get(token or "")

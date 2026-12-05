"""Ganhabilidade ponderada por dificuldade + matching advogado↔caso (C5).

Ideia: taxa de vitória bruta engana. Quem só pega caso fácil ganha muito sem ser bom; quem pega
caso difícil perde mais e parece pior. Medimos então o RESÍDUO de cada caso:

    resultado  = ganho 1 · parcial 0,5 · perdido 0
    esperado   = exito_esperado / 100        (chance de êxito no início do caso)
    dificuldade = 1 − esperado
    resíduo    = resultado − esperado

Vencer um caso difícil (esperado 0,2) rende +0,8; vencer um fácil (esperado 0,9) rende só +0,1.
Perder o difícil custa pouco (−0,2); perder o fácil custa caro (−0,9). É a mesma lógica dos modelos
de comparação pareada (Bradley-Terry / Elo): o adversário aqui é a dificuldade do caso. Inspirado em
Mojon, Mahari & Lera, "Lawyer skill", Nature Computational Science (2025), que estima a habilidade do
advogado pelo desempenho acima do esperado dado o caso.

    habilidade(adv, chave) = Σ resíduo / (n + k),  k = 5

O "+k" é um encolhimento bayesiano para 0 (prior "advogado médio"): com 2 casos ganhos a nota fica
pequena; com 40 casos consistentes ela se aproxima da média real. A ganhabilidade global ainda pondera
cada caso pela dificuldade, para que casos difíceis pesem mais:

    ganhabilidade = Σ dificuldade·resíduo / (Σ dificuldade + k)

Matching ≠ aceite: sugerir nunca marca "aceito"; só aceitar_caso faz isso.
Estado em memória (fonte da verdade para a API); se BALIZA_BACKEND=neo4j, espelha no grafo conforme
graph/schema.cypher: (Processo {cnj: 20 dígitos})-[:SUGERIDO_PARA {score, motivo, status}]->(Advogado {oab})
e, no aceite, também (Processo)-[:ACEITO_POR {em}]->(Advogado). Falha do grafo só gera log.
"""
from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Iterable, Optional

from baliza import config
from baliza.contracts import (
    Advogado, CasoHistorico, ForcaFraqueza, Match, PerfilAdvogado, Processo,
)

log = logging.getLogger(__name__)

K = 5  # encolhimento bayesiano
N_MIN = 3  # mínimo de casos para usar a chave (tese) em vez do departamento
PESO_GLOBAL = 0.1
PESO_CARGA = 0.3
BONUS_DEPARTAMENTO = 0.05
VALOR_RESULTADO = {"ganho": 1.0, "parcial": 0.5, "perdido": 0.0}


# ---------------------------------------------------------------- habilidade
def _residuo(c: CasoHistorico) -> tuple[float, float]:
    esperado = max(0.0, min(1.0, c.exito_esperado / 100))
    return VALOR_RESULTADO[c.resultado] - esperado, 1 - esperado


def _stats(casos: Iterable[CasoHistorico]) -> tuple[int, float, float]:
    """(n, habilidade encolhida, taxa_bruta)."""
    casos = list(casos)
    n = len(casos)
    if not n:
        return 0, 0.0, 0.0
    soma = sum(_residuo(c)[0] for c in casos)
    taxa = sum(VALOR_RESULTADO[c.resultado] for c in casos) / n
    return n, soma / (n + K), taxa


def habilidade(adv: Advogado, chave: str, tipo: str = "tese") -> tuple[int, float, float]:
    attr = "tese" if tipo == "tese" else "departamento"
    return _stats(c for c in adv.historico if getattr(c, attr) == chave)


def ganhabilidade(adv: Advogado) -> float:
    num = den = 0.0
    for c in adv.historico:
        r, d = _residuo(c)
        num += d * r
        den += d
    return num / (den + K) if adv.historico else 0.0


def taxa_bruta(adv: Advogado) -> float:
    return _stats(adv.historico)[2]


def todas_habilidades(adv: Advogado) -> list[ForcaFraqueza]:
    grupos: dict[tuple[str, str], list[CasoHistorico]] = defaultdict(list)
    for c in adv.historico:
        grupos[("tese", c.tese)].append(c)
        grupos[("departamento", c.departamento)].append(c)
    out = []
    for (tipo, chave), cs in grupos.items():
        n, h, t = _stats(cs)
        out.append(ForcaFraqueza(chave=chave, tipo=tipo, n=n, habilidade=round(h, 4), taxa_bruta=round(t, 4)))
    return out


# ---------------------------------------------------------------- estado (matches)
_MATCHES: dict[tuple[str, str], Match] = {}
_CARTEIRAS_GERADAS: set[str] = set()


def resetar() -> None:
    _MATCHES.clear()
    _CARTEIRAS_GERADAS.clear()


def carga(oab: str) -> int:
    return sum(1 for (_, o), m in _MATCHES.items() if o == oab and m.status == "aceito")


def norm_oab(oab: Optional[str]) -> str:
    """'sp 100.001', 'SP/100001' → 'SP100001' (mesma chave do grafo: alfanumérico, maiúsculo)."""
    return re.sub(r"[^0-9A-Za-z]", "", oab or "").upper()


def cnj20(cnj: str) -> str:
    d = re.sub(r"\D", "", cnj or "")
    return d if len(d) == 20 else (cnj or "").strip()


def _grafo(cypher: str, **params) -> None:
    """Espelha no Neo4j se configurado; nunca derruba o fluxo em memória."""
    if config.BACKEND != "neo4j":
        return
    try:
        from baliza.graph.driver import run

        run(cypher, **params)
    except Exception as e:  # pragma: no cover
        log.warning("matching: falha ao espelhar no grafo: %s", e)


Q_MATCH = """
MATCH (p:Processo {cnj: $cnj})
MERGE (a:Advogado {oab: $oab})
MERGE (p)-[s:SUGERIDO_PARA]->(a)
SET s.score = $score, s.motivo = $motivo, s.status = $status
WITH p, a
OPTIONAL MATCH (p)-[ac:ACEITO_POR]->(a)
FOREACH (_ IN CASE WHEN $status <> 'aceito' AND ac IS NOT NULL THEN [1] ELSE [] END | DELETE ac)
FOREACH (_ IN CASE WHEN $status = 'aceito' THEN [1] ELSE [] END |
  MERGE (p)-[x:ACEITO_POR]->(a) ON CREATE SET x.em = datetime())
"""


def _gravar(m: Match) -> Match:
    _MATCHES[(m.cnj, m.oab)] = m
    _grafo(Q_MATCH, cnj=cnj20(m.cnj), oab=norm_oab(m.oab), score=m.score, motivo=m.motivo, status=m.status)
    return m


# ---------------------------------------------------------------- perfil
def perfil(adv: Advogado) -> PerfilAdvogado:
    hs = [h for h in todas_habilidades(adv) if h.n >= N_MIN]
    forcas = sorted((h for h in hs if h.habilidade > 0), key=lambda h: -h.habilidade)[:3]
    fraquezas = sorted((h for h in hs if h.habilidade < 0), key=lambda h: h.habilidade)[:3]
    return PerfilAdvogado(
        oab=adv.oab, nome=adv.nome, ganhabilidade=round(ganhabilidade(adv), 4), casos=len(adv.historico),
        forcas=forcas, fraquezas=fraquezas, carga_atual=carga(adv.oab),
    )


# ---------------------------------------------------------------- matching
def _pts(h: float) -> str:
    v = round(h * 100)
    return f"{abs(v)} p.p. {'acima' if v >= 0 else 'abaixo'} do esperado"


def pontuar(processo: Processo, adv: Advogado, nomes_tese: Optional[dict[str, str]] = None) -> Match:
    depto = processo.departamento or processo.area
    n, h, _ = habilidade(adv, processo.tese, "tese") if processo.tese else (0, 0.0, 0.0)
    if n >= N_MIN:
        rotulo = (nomes_tese or {}).get(processo.tese, processo.tese)
    else:
        n, h, _ = habilidade(adv, depto, "departamento") if depto else (0, 0.0, 0.0)
        rotulo = depto or "área não classificada"
    g = ganhabilidade(adv)
    cg = carga(adv.oab)
    cap = max(1, adv.capacidade)
    score = h + PESO_GLOBAL * g - PESO_CARGA * (cg / cap)
    no_depto = bool(depto and depto in adv.departamentos)
    if no_depto:
        score += BONUS_DEPARTAMENTO
    partes = [f"Resultado {_pts(h)} em {rotulo} ({n} casos)" if n else f"Sem histórico em {rotulo}"]
    if not no_depto and depto:
        partes.append(f"fora do departamento {depto}")
    partes.append(f"carga {cg}/{cap}")
    return Match(cnj=processo.id, oab=adv.oab, score=round(score, 4), motivo="; ".join(partes))


def sugerir(processo: Processo, advogados: list[Advogado], limite: int = 3,
            nomes_tese: Optional[dict[str, str]] = None) -> list[Match]:
    """Ranqueia advogados para o processo. Não grava nada nem muda status."""
    ms = [pontuar(processo, a, nomes_tese) for a in advogados]
    ms.sort(key=lambda m: -m.score)
    # se já houver decisão gravada para o par, reflete o status
    for m in ms:
        atual = _MATCHES.get((m.cnj, m.oab))
        if atual:
            m.status = atual.status
    return ms[:limite]


def gerar_sugestoes(processos: list[Processo], advogados: list[Advogado], chave: str = "*",
                    nomes_tese: Optional[dict[str, str]] = None) -> int:
    """Top-1 por processo gravado como 'sugerido' (não sobrescreve aceito/recusado). Idempotente por chave."""
    if chave in _CARTEIRAS_GERADAS or not advogados:
        return 0
    _CARTEIRAS_GERADAS.add(chave)
    k = 0
    for p in processos:
        top = sugerir(p, advogados, 1, nomes_tese)
        if top and (top[0].cnj, top[0].oab) not in _MATCHES:
            _gravar(top[0])
            k += 1
    return k


def resolver_cnj(cnj: str) -> str:
    """Acha o id mascarado do processo pelos dígitos (aceita CNJ com ou sem máscara)."""
    alvo = cnj20(cnj)
    for (c, _) in _MATCHES:
        if cnj20(c) == alvo:
            return c
    try:
        from baliza.services import seed

        for c in seed.carregar()[0]:
            for p in c.processos:
                if cnj20(p.id) == alvo:
                    return p.id
    except Exception:  # pragma: no cover
        pass
    return cnj


def aceitar(cnj: str, oab: str) -> Match:
    cnj, oab = resolver_cnj(cnj), norm_oab(oab)
    m = _MATCHES.get((cnj, oab)) or Match(cnj=cnj, oab=oab, score=0, motivo="aceite direto")
    m.status = "aceito"
    return _gravar(m)


def recusar(cnj: str, oab: str, motivo: str = "") -> Match:
    cnj, oab = resolver_cnj(cnj), norm_oab(oab)
    m = _MATCHES.get((cnj, oab)) or Match(cnj=cnj, oab=oab, score=0, motivo=motivo or "recusa direta")
    m.status = "recusado"
    if motivo:
        m.motivo = f"{m.motivo} · recusa: {motivo}"
    return _gravar(m)


def matches_de(oab: str) -> list[Match]:
    oab = norm_oab(oab)
    return [m for (_, o), m in _MATCHES.items() if o == oab]


def meus_casos(oab: str, processos: list[Processo]) -> list[dict]:
    idx = {p.id: p for p in processos}
    out = []
    for m in matches_de(oab):
        p = idx.get(m.cnj)
        d = m.model_dump()
        d["processo"] = p.model_dump(include={"id", "tese", "departamento", "valor_causa", "risco_comprador"}) if p else None
        out.append(d)
    ordem = {"aceito": 0, "sugerido": 1, "recusado": 2}
    out.sort(key=lambda d: (ordem[d["status"]], -d["score"]))
    return out


def gerar_sugestoes_carteira(carteira_id: Optional[str] = None) -> int:
    """Gera top-1 'sugerido' por processo da carteira (ou de todas) a partir da seed."""
    from baliza.services import seed

    cs, teses, advs = seed.carregar()
    nomes = {t.id: t.nome for t in teses}
    total = 0
    for c in cs:
        if carteira_id in (None, c.id):
            total += gerar_sugestoes(c.processos, advs, chave=c.id, nomes_tese=nomes)
    return total

"""Cascata de departamento (D6 → IA) e de tese (palavras-chave do catálogo → IA → tese nova)."""
from __future__ import annotations

import re
from typing import Any, Optional

from baliza import config
from baliza.contracts import DEPARTAMENTOS, Campo, ProcessoBruto, Tese
from baliza.ingest import llm, regras

STOP = set(
    "a o e de da do das dos em no na nos nas um uma para por com sem que se ao aos as os sua seu suas seus "
    "pelo pela pelos pelas mais menos entre sobre como quando onde cliente empresa autor autora reu parte "
    "processo acao pedido pedidos conforme tese alega alegacao contra favor defesa precedente".split()
)

# fallback mínimo quando o D6 (baliza/ingest/departamentos.py) ainda não existe
_PALAVRAS_DEP = {
    "Trabalhista": ["reclamante", "reclamada", "clt", "horas extras", "verbas rescisorias", "fgts", "empregado", "empregador", "insalubridade", "equiparacao"],
    "Desportivo": ["atleta", "clube", "cbf", "lei pele", "9.615", "14.597", "stjd", "fifa", "cnrd"],
    "Consumidor": ["consumidor", "cdc", "fornecedor", "produto", "negativacao", "inadimplentes", "tarifa", "entrega", "cartao", "estorno"],
    "Tributário": ["icms", "iss", "pis", "cofins", "tributo", "fisco", "fazenda", "credito tributario", "execucao fiscal"],
    "Previdenciário": ["inss", "aposentadoria", "beneficio previdenciario", "auxilio-doenca"],
    "Penal": ["denuncia", "crime", "penal", "reu preso", "ministerio publico"],
    "Família": ["alimentos", "guarda", "divorcio", "uniao estavel"],
    "Ambiental": ["ambiental", "ibama", "dano ambiental"],
    "Administrativo": ["licitacao", "servidor publico", "improbidade"],
    "Empresarial": ["recuperacao judicial", "falencia", "societario", "dissolucao de sociedade"],
}


def _dep_fallback(cnj: Optional[str], assuntos, texto: Optional[str], classe: Optional[str] = None) -> Campo:
    d = re.sub(r"\D", "", cnj or "")
    t = regras.sem_acento(" ".join([texto or "", classe or "", " ".join(a.nome for a in assuntos)])).lower()
    if len(d) == 20:
        j = d[13]
        if j == "5":
            if "atleta" in t and "clube" in t:
                return Campo(valor="Desportivo", confianca=0.85, origem="regra", fonte="cnj#segmento+texto")
            return Campo(valor="Trabalhista", confianca=0.95, origem="regra", fonte="cnj#segmento")
        if j == "6":
            return Campo(valor="Eleitoral", confianca=0.95, origem="regra", fonte="cnj#segmento")
        if j in ("7", "9"):
            return Campo(valor="Militar", confianca=0.95, origem="regra", fonte="cnj#segmento")
    acertos = {dep: sum(t.count(p) for p in ps) for dep, ps in _PALAVRAS_DEP.items()}
    total = sum(acertos.values())
    if not total:
        return Campo(valor=None, confianca=0.0, origem="regra")
    dep, n = max(acertos.items(), key=lambda x: x[1])
    conf = round(min(0.85, max(0.5, n / total * 0.85)), 3)
    return Campo(valor=dep, confianca=conf, origem="regra", fonte="texto#palavras-chave")


def classificar_departamento(cnj, assuntos, texto, classe=None) -> Campo:
    try:
        from baliza.ingest.departamentos import classificar_departamento as d6  # type: ignore

        c = d6(cnj, assuntos, texto, classe)
        if isinstance(c, Campo):
            return c
    except Exception:
        pass
    return _dep_fallback(cnj, assuntos, texto, classe)


# ---------------------------------------------------------------- tese
def _tokens(s: str) -> set[str]:
    t = re.findall(r"[a-z]{4,}", regras.sem_acento(s or "").lower())
    return {w[:6] for w in t if w not in STOP}  # prefixo de 6 = stemming grosseiro


def slug(s: str) -> str:
    t = re.sub(r"[^a-z0-9]+", "-", regras.sem_acento(s or "").lower()).strip("-")
    return "-".join(t.split("-")[:6]) or "tese-nova"


def _catalogo() -> list[Tese]:
    try:
        from baliza.services import seed

        return seed.carregar()[1]
    except Exception:
        return []


def pontuar_teses(texto: str, teses: list[Tese], departamento: Optional[str] = None) -> list[tuple[float, Tese]]:
    tt = _tokens(texto)
    out = []
    for t in teses:
        nome = _tokens(t.nome)
        resto = _tokens(" ".join([t.resumo or ""] + t.pro + t.contra)) - nome
        if not nome:
            continue
        frac_nome = len(nome & tt) / len(nome)
        n_resto = len(resto & tt)
        s = 0.6 * frac_nome + 0.4 * min(n_resto, 8) / 8
        if departamento and t.area == departamento:
            s += 0.1
        elif departamento and t.area != departamento:
            s -= 0.2
        out.append((round(s, 3), t))
    return sorted(out, key=lambda x: -x[0])


_NUMERICO = re.compile(r"^[\d\s.,/:%R$-]*$")


def texto_classificacao(pb: ProcessoBruto) -> str:
    """Texto para a cascata de classificação quando o processo não tem páginas (linha de planilha/API):
    assuntos, classe, fase e as colunas textuais extras. Só o que veio no próprio registro."""
    partes = [a.nome for a in pb.assuntos if a.nome]
    partes += [x for x in (pb.classe, pb.fase) if x]
    for k, v in (pb.extras or {}).items():
        if isinstance(v, str) and v.strip() and not _NUMERICO.match(v.strip()):
            partes.append(f"{k}: {v.strip()}")
    return "\n".join(partes)


def _assunto_texto(pb: ProcessoBruto, texto: str) -> str:
    if pb.assuntos:
        return pb.assuntos[0].nome
    m = re.search(r"dos\s+fatos\s*:\s*([^\n]{3,80})", regras.sem_acento(texto or "").lower())
    if m:
        return (texto or "")[m.start(1): m.end(1)]
    return pb.classe or "tese nova"


def classificar(
    processo_bruto: ProcessoBruto,
    texto: str,
    client: Any = None,
    teses: list[Tese] | None = None,
    usar_llm: bool = True,
) -> tuple[Campo, Campo]:
    """Devolve (Campo departamento, Campo tese). Campo tese.valor = Tese.id; se não casar com o catálogo,
    valor = slug de uma tese nova e o trecho começa com "nova:" (o pipeline cria a Tese(nova=True))."""
    pb = processo_bruto
    teses = _catalogo() if teses is None else teses
    if not (texto or "").strip():  # linha de planilha: classifica pelo que veio no registro
        texto = texto_classificacao(pb)
    dep = classificar_departamento(pb.cnj, pb.assuntos, texto, pb.classe)
    precisa_dep = dep.valor is None or dep.confianca < config.CONFIANCA_MIN

    ranking = pontuar_teses(" ".join([texto or "", " ".join(a.nome for a in pb.assuntos)]), teses, dep.valor)
    melhor = ranking[0] if ranking else None
    margem = melhor[0] - ranking[1][0] if len(ranking) > 1 else (melhor[0] if melhor else 0)
    tese: Optional[Campo] = None
    if melhor and melhor[0] >= 0.3:
        conf = round(min(0.92, 0.45 + melhor[0] * 0.5 + min(margem, 0.3)), 3)
        tese = Campo(valor=melhor[1].id, confianca=conf, origem="regra", fonte="catalogo#palavras-chave",
                     trecho=f"tese '{melhor[1].nome}' (score {melhor[0]})")
    precisa_tese = tese is None or tese.confianca < config.CONFIANCA_MIN

    if usar_llm and (precisa_dep or precisa_tese) and (texto or "").strip():
        pedidos = (["departamento"] if precisa_dep else []) + (["tese"] if precisa_tese else [])
        cands = [t for _, t in ranking[:8]] or teses[:8]
        catalogo = "\n".join(f"- {t.id}: {t.nome} ({t.area}) — {t.resumo or ''}" for t in cands)
        ctx = (f"Classifique o processo. Departamentos válidos: {', '.join(DEPARTAMENTOS)}.\n"
               f"Catálogo de teses (use o id; se nenhuma servir, responda 'nova:<nome curto>'):\n{catalogo}")
        saida, aviso = llm.chamar(pedidos, llm.recortar([("autos", texto)]), ctx, client)
        if saida:
            if precisa_dep:
                v = (saida.get("departamento") or {}).get("valor") if isinstance(saida.get("departamento"), dict) else saida.get("departamento")
                if v in DEPARTAMENTOS:
                    dep = Campo(valor=v, confianca=0.8, origem="llm", fonte="autos",
                                trecho=(saida.get("departamento") or {}).get("trecho") if isinstance(saida.get("departamento"), dict) else None)
            if precisa_tese:
                v = (saida.get("tese") or {}).get("valor") if isinstance(saida.get("tese"), dict) else saida.get("tese")
                ids = {t.id for t in teses}
                if isinstance(v, str) and v in ids:
                    tese = Campo(valor=v, confianca=0.8, origem="llm", fonte="catalogo")
                elif isinstance(v, str) and v.startswith("nova:") and len(v) > 6:
                    tese = Campo(valor=slug(v[5:]), confianca=0.6, origem="llm", fonte="autos", trecho="nova: " + v[5:].strip()[:120])

    if tese is None:
        nome = _assunto_texto(pb, texto)
        tese = Campo(valor=slug(nome), confianca=0.5, origem="regra", fonte="autos", trecho="nova: " + nome.strip()[:120])
    elif pb.assuntos and tese.valor not in {t.id for t in teses}:
        # tese nova com assunto informado: o slug vem do assunto normalizado, para que processos com o
        # mesmo assunto caiam na MESMA tese nova (e não uma por processo, como o nome livre da IA faria)
        nome = pb.assuntos[0].nome.strip()
        tese = tese.model_copy(update={"valor": slug(nome), "trecho": "nova: " + nome[:120]})
    return dep, tese

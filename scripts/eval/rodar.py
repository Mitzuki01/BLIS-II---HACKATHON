"""Eval da extração (H4): regras vs regras+IA vs só IA, contra Bedrock e Textract reais.

Cenários
  A  só regras            processar(usar_llm=False)
  B  regras + IA < limiar processar(usar_llm=True), padrão do pipeline (BALIZA_CONFIANCA_MIN)
  C  só IA                todos os campos pedidos a llm.completar e llm.chamar (mesmos validadores)
  D  B + retry            igual a B, repetindo (até 3x) a chamada cujo tool use volta malformado
  B-<modelo>              cenário B só nos 10 médios/difíceis, trocando o modelo Bedrock

Métricas por campo: acurácia (match normalizado; vazio conta como erro), cobertura (preenchido),
erro confiante (preenchido, errado e confiança ≥ 0.8). Por cenário: chamadas à IA, tokens, custo e latência.

Uso: PYTHONPATH=. python scripts/eval/rodar.py  →  data/eval/resultados.json
     PYTHONPATH=. python scripts/eval/rodar.py --pos-correcao  →  só os cenários B (Haiku), gravados com sufixo
     "_pos_correcao" ao lado dos anteriores no mesmo JSON (re-medição após a correção do tool use em llm.py)
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3

from baliza import config
from baliza.contracts import DEPARTAMENTOS, DocumentoRef, ProcessoBruto
from baliza.ingest import classificacao, llm, pipeline, regras
from baliza.ingest.ocr import ler_documento

RAIZ = Path(__file__).resolve().parents[2]
OURO = RAIZ / "data" / "eval" / "ouro"
SAIDA = RAIZ / "data" / "eval" / "resultados.json"
CAMPOS = ["cnj", "valor_causa", "autor", "reu", "oab", "vara", "departamento", "tese"]
CONF_ALTA = 0.8

HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
SONNET_45 = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
# Sonnet 5.5 (us.anthropic.claude-sonnet-5-5) aparece no list_inference_profiles, mas a role do workshop recebe
# AccessDeniedException no InvokeModel: ficou fora do eval.
# US$ por milhão de tokens (entrada, saída), preço on-demand público do Bedrock.
PRECO = {HAIKU: (1.0, 5.0), SONNET_45: (3.0, 15.0)}
PRECO_TEXTRACT_PAGINA = 0.0015  # DetectDocumentText


# ---------------------------------------------------------------- clientes medidos
def malformado(kw: dict, resp: dict) -> bool:
    """Tool use quebrado: campo pedido ausente, ou texto de parâmetro vazado ("<parameter name=...") no lugar do objeto.
    Visto com o Haiku 4.5 no schema aninhado {campo: {valor, fonte, trecho}} de llm.py."""
    try:
        req = kw["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"].get("required", [])
    except (KeyError, IndexError):
        return False
    for item in resp.get("output", {}).get("message", {}).get("content", []):
        if "toolUse" in item:
            inp = item["toolUse"].get("input") or {}
            if any(k not in inp for k in req):
                return True
            return any(isinstance(v, str) and "<parameter" in v for v in inp.values())
    return True


class Bedrock:
    """Proxy do bedrock-runtime: conta chamadas, tokens, tempo e tool use malformado.
    `tentativas` > 1 repete a chamada quando a saída vem malformada (mitigação testada no cenário D)."""

    def __init__(self, tentativas: int = 1):
        self._c = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
        self.lock = threading.Lock()
        self.chamadas: list[dict] = []
        self.tentativas = tentativas

    def converse(self, **kw):
        for i in range(self.tentativas):
            t0 = time.perf_counter()
            resp = self._c.converse(**kw)
            u = resp.get("usage", {})
            ruim = malformado(kw, resp)
            with self.lock:
                self.chamadas.append({"modelo": kw.get("modelId"), "entrada": u.get("inputTokens", 0),
                                      "saida": u.get("outputTokens", 0), "seg": round(time.perf_counter() - t0, 3),
                                      "malformado": ruim, "tentativa": i + 1})
            if not ruim:
                break
        return resp


class Textract:
    """Proxy do Textract com cache por imagem: o OCR é o mesmo em todos os cenários (comparação justa)."""

    def __init__(self):
        self._c = boto3.client("textract", region_name=config.AWS_REGION)
        self.cache: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.paginas = 0

    def detect_document_text(self, Document):
        h = hashlib.sha256(Document["Bytes"]).hexdigest()
        with self.lock:
            if h in self.cache:
                return self.cache[h]
        r = self._c.detect_document_text(Document=Document)
        with self.lock:
            self.cache[h] = r
            self.paginas += 1
        return r


# ---------------------------------------------------------------- comparação
def _norm(s) -> str:
    t = regras.sem_acento(str(s or "")).lower()
    t = re.sub(r"(\d+)\s*[aªº°o]\b", r"\1", t)
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return " ".join(t.split())


def acertou(campo: str, ouro, pred) -> bool:
    if pred in (None, "", []):
        return False
    if campo == "cnj":
        return re.sub(r"\D", "", str(pred)) == re.sub(r"\D", "", ouro)
    if campo == "valor_causa":
        try:
            return abs(float(pred) - float(ouro)) < 0.01
        except (TypeError, ValueError):
            return False
    if campo == "oab":
        preds = pred if isinstance(pred, list) else [pred]
        return any((regras.oab_normalizar(str(p)) or _norm(p).replace(" ", "").upper()) == ouro for p in preds)
    if campo in ("departamento", "tese"):
        return pred == ouro
    if campo == "vara":  # "3ª Vara Cível do Foro Central" contém "3 vara civel"
        return _norm(ouro) in _norm(pred)
    a, b = _norm(ouro), _norm(pred)  # nomes: igual, ou um contém o outro com ≥ 2 palavras
    curto = min(a, b, key=len)
    return a == b or (len(curto.split()) >= 2 and (a in b or b in a))


# ---------------------------------------------------------------- cenários
def _predicoes(campos: dict) -> dict:
    out = {}
    for k in CAMPOS:
        c = campos.get(k)
        out[k] = {"valor": c.valor if c else None, "confianca": c.confianca if c else 0.0, "origem": c.origem if c else None}
    return out


def rodar_pipeline(item: dict, usar_llm: bool, bedrock: Bedrock, textract: Textract) -> dict:
    pb = ProcessoBruto(fonte="pdf", documentos=[DocumentoRef(nome=item["arquivo"], caminho=str(OURO / item["arquivo"]))])
    proc = pipeline.processar([pb], "eval", textract=textract, bedrock=bedrock, usar_llm=usar_llm)[0]
    return _predicoes(proc.campos)


def rodar_so_ia(item: dict, bedrock: Bedrock, textract: Textract, teses) -> dict:
    """Cenário C: nada de regras na extração; a IA recebe todos os campos e passa pelos mesmos validadores."""
    doc = ler_documento(str(OURO / item["arquivo"]), textract=textract, nome=item["arquivo"])
    paginas = [(f"{doc.id}#p{p.numero}", p.texto) for p in doc.paginas]
    campos, _, _ = llm.completar({}, list(pipeline.CAMPOS_IA), paginas, None, client=bedrock)
    texto = "\n".join(p.texto for p in doc.paginas)
    catalogo = "\n".join(f"- {t.id}: {t.nome} ({t.area}) — {t.resumo or ''}" for t in teses)
    ctx = (f"Classifique o processo. Departamentos válidos: {', '.join(DEPARTAMENTOS)}.\n"
           f"Catálogo de teses (use o id; se nenhuma servir, responda 'nova:<nome curto>'):\n{catalogo}")
    saida, _ = llm.chamar(["departamento", "tese"], llm.recortar([("autos", texto)]), ctx, bedrock)
    from baliza.contracts import Campo

    for k in ("departamento", "tese"):
        item_ = (saida or {}).get(k)
        v = item_.get("valor") if isinstance(item_, dict) else item_
        if k == "departamento":
            ok = v in DEPARTAMENTOS
        else:
            ok = isinstance(v, str) and v in {t.id for t in teses}
            if not ok and isinstance(v, str) and v.startswith("nova:"):
                v, ok = classificacao.slug(v[5:]), True
        campos[k] = Campo(valor=v if ok else None, confianca=0.8 if ok else 0.0, origem="llm")
    return _predicoes(campos)


def cenario(nome: str, itens: list[dict], fn, modelo: str, textract: Textract, tentativas: int = 1) -> dict:
    config.BEDROCK_MODEL = modelo
    bedrock = Bedrock(tentativas)
    lat: dict[str, float] = {}

    def um(item):
        t0 = time.perf_counter()
        try:
            pred = fn(item, bedrock, textract)
        except Exception as e:  # registra e segue
            print(f"  {item['arquivo']}: {type(e).__name__}: {e}", file=sys.stderr)
            pred = {k: {"valor": None, "confianca": 0.0, "origem": None} for k in CAMPOS}
        lat[item["arquivo"]] = time.perf_counter() - t0
        return item["arquivo"], pred

    with ThreadPoolExecutor(5) as ex:
        preds = dict(ex.map(um, itens))
    print(f"{nome}: {len(itens)} docs, {len(bedrock.chamadas)} chamadas", file=sys.stderr)
    return {"nome": nome, "modelo": modelo, "itens": itens, "preds": preds, "lat": lat, "chamadas": bedrock.chamadas}


# ---------------------------------------------------------------- métricas
def metricas(r: dict) -> dict:
    itens, preds = r["itens"], r["preds"]
    n = len(itens)
    por_campo, erros_conf, preenchidos, acertos_tot = {}, 0, 0, 0
    por_dif: dict[str, list[int]] = {}
    detalhe = []
    for c in CAMPOS:
        ac = cob = ec = 0
        for it in itens:
            p = preds[it["arquivo"]][c]
            ok = acertou(c, it[c], p["valor"])
            cheio = p["valor"] not in (None, "", [])
            ac += ok
            cob += cheio
            ec += cheio and not ok and p["confianca"] >= CONF_ALTA
            por_dif.setdefault(it["dificuldade"], [0, 0])
            por_dif[it["dificuldade"]][0] += ok
            por_dif[it["dificuldade"]][1] += 1
            if not ok:
                detalhe.append({"arquivo": it["arquivo"], "campo": c, "ouro": it[c], "pred": p["valor"],
                                "confianca": p["confianca"], "origem": p["origem"]})
        por_campo[c] = {"acuracia": round(ac / n, 3), "cobertura": round(cob / n, 3), "erro_confiante": ec}
        erros_conf += ec
        preenchidos += cob
        acertos_tot += ac
    ch = r["chamadas"]
    pin, pout = PRECO.get(r["modelo"], (0, 0))
    tin, tout = sum(x["entrada"] for x in ch), sum(x["saida"] for x in ch)
    lats = sorted(r["lat"].values())
    return {
        "cenario": r["nome"], "modelo": r["modelo"], "docs": n,
        "acuracia_geral": round(acertos_tot / (n * len(CAMPOS)), 3),
        "cobertura_geral": round(preenchidos / (n * len(CAMPOS)), 3),
        "erros_confiantes": erros_conf,
        "taxa_erro_confiante": round(erros_conf / preenchidos, 3) if preenchidos else 0.0,
        "por_campo": por_campo,
        "por_dificuldade": {k: round(a / t, 3) for k, (a, t) in por_dif.items()},
        "chamadas_ia": len(ch), "chamadas_malformadas": sum(1 for x in ch if x["malformado"]),
        "tokens_entrada": tin, "tokens_saida": tout,
        "custo_usd": round((tin * pin + tout * pout) / 1e6, 5),
        "custo_usd_por_doc": round((tin * pin + tout * pout) / 1e6 / n, 6),
        "latencia_media_s": round(statistics.mean(lats), 2) if lats else 0,
        "latencia_p95_s": round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 2) if lats else 0,
        "erros": detalhe,
    }


def main() -> None:
    ouro = json.loads((OURO / "gabarito.json").read_text(encoding="utf-8"))
    dificeis = [x for x in ouro if x["dificuldade"] in ("medio", "dificil")]
    teses = classificacao._catalogo()
    textract = Textract()
    # aquece o cache de OCR para a latência não punir só o primeiro cenário
    for it in ouro:
        if it["dificuldade"] == "escaneado":
            ler_documento(str(OURO / it["arquivo"]), textract=textract)

    regra = lambda i, b, t: rodar_pipeline(i, False, b, t)  # noqa: E731
    hibrido = lambda i, b, t: rodar_pipeline(i, True, b, t)  # noqa: E731
    so_ia = lambda i, b, t: rodar_so_ia(i, b, t, teses)  # noqa: E731

    if "--pos-correcao" in sys.argv:
        brutos = [
            cenario("B_regras+IA_pos_correcao", ouro, hibrido, HAIKU, textract),
            cenario("B_haiku_4.5_medios_dificeis_pos_correcao", dificeis, hibrido, HAIKU, textract),
        ]
        out = json.loads(SAIDA.read_text(encoding="utf-8"))
        novos = [metricas(r) for r in brutos]
        nomes = {m["cenario"] for m in novos}
        out["cenarios"] = [m for m in out["cenarios"] if m["cenario"] not in nomes] + novos
        out["predicoes"].update({r["nome"]: r["preds"] for r in brutos})
        out["pos_correcao_em"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        _imprimir(novos)
        return

    brutos = [
        cenario("A_regras", ouro, regra, HAIKU, textract),
        cenario("B_regras+IA", ouro, hibrido, HAIKU, textract),
        cenario("C_so_IA", ouro, so_ia, HAIKU, textract),
        cenario("D_regras+IA+retry", ouro, hibrido, HAIKU, textract, tentativas=3),
        cenario("B_haiku_4.5_medios_dificeis", dificeis, hibrido, HAIKU, textract),
        cenario("B_sonnet_4.5_medios_dificeis", dificeis, hibrido, SONNET_45, textract),
        cenario("C_haiku_4.5_medios_dificeis", dificeis, so_ia, HAIKU, textract),
        cenario("C_sonnet_4.5_medios_dificeis", dificeis, so_ia, SONNET_45, textract),
    ]
    out = {
        "gerado_em": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "limiar_confianca": config.CONFIANCA_MIN,
        "precos_usd_por_mtok": PRECO,
        "textract_paginas": textract.paginas,
        "textract_custo_usd": round(textract.paginas * PRECO_TEXTRACT_PAGINA, 4),
        "cenarios": [metricas(r) for r in brutos],
        "predicoes": {r["nome"]: r["preds"] for r in brutos},
    }
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    _imprimir(out["cenarios"])


def _imprimir(cenarios: list[dict]) -> None:
    for m in cenarios:
        print(f"{m['cenario']:32s} acc={m['acuracia_geral']:.3f} cob={m['cobertura_geral']:.3f} "
              f"errconf={m['erros_confiantes']:2d} ia={m['chamadas_ia']:3d} mal={m['chamadas_malformadas']:2d} US${m['custo_usd']:.4f} "
              f"lat={m['latencia_media_s']}s  " + " ".join(f"{k}={v['acuracia']:.2f}" for k, v in m["por_campo"].items()))


if __name__ == "__main__":
    main()

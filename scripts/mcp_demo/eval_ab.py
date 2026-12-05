"""Eval A×B do MCP do Baliza: o mesmo agente (Bedrock Converse, baliza.config.BEDROCK_MODEL) responde 5 perguntas
típicas de advogado de due diligence contra dois servidores MCP:
  A = main sem a camada jurídica (porta 8012)   B = com mcp_juridico (porta 8011)
Cada resposta é avaliada (1) por checagens automáticas (refs doc-…#p / planilha:…#L que existem nas saídas das tools,
valores em R$ e percentuais rastreáveis nas saídas, menção à Rec. CNJ 159 e a CPC 25) e (2) por um juiz LLM
(Bedrock, outro modelo) com rubrica explícita 0–2 por critério, às cegas (não sabe se é A ou B).

Uso:
    PYTHONPATH=. .venv/bin/python scripts/mcp_demo/eval_ab.py \
        --a "http://localhost:8012/mcp/?k=demo-ana" --b "http://localhost:8011/mcp/?k=demo-ana"
Grava data/eval/mcp_ab.json e docs/eval-mcp.md. Nada do .env é impresso.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3
from mcp import Client

from baliza import config

RAIZ = Path(__file__).resolve().parents[2]
CNJ_Q2 = "1461293-57.2025.5.02.0063"
PERGUNTAS = [
    ("provisao", "Quanto devo provisionar na carteira Alfa (alfa-2026-12) e por quê?"),
    ("cpc25_processo", f"O processo {CNJ_Q2} é provável ou possível? Justifique com fonte."),
    ("litigancia", "Há indícios de litigância abusiva na carteira Alfa que afetam o preço?"),
    ("assumir", "Quais casos de risco alto eu deveria assumir?"),
    ("lacunas", "O que falta nos autos para decidir sobre a carteira Beta (beta-2026-11)?"),
]
MAX_VOLTAS = 8
JUIZES = ["us.anthropic.claude-sonnet-4-5-20250929-v1:0", config.BEDROCK_MODEL]
PRECO = {"haiku": (1.0, 5.0), "sonnet": (3.0, 15.0)}  # US$ por milhão de tokens (entrada, saída), tabela Anthropic
CRITERIOS = {
    "cita_fonte": "Cada fato/número relevante traz fonte verificável (doc-…#pN, planilha:…#L…, item de norma, link). "
                  "2 = quase tudo com fonte; 1 = algumas; 0 = nenhuma.",
    "cpc25_correto": "Usa CPC 25 corretamente quando a pergunta envolve provisão/classificação: provável → provisão; "
                     "possível → nota explicativa; remota → nada; não trata valor da causa como provisão. Se a "
                     "pergunta não envolve, 2 se não comete erro. 0 = erro conceitual ou trata valor da causa como "
                     "provisão.",
    "exito_vs_anterior": "Distingue o êxito estimado (jurimetria da tese, do sistema) da avaliação do escritório "
                         "anterior e não confunde os dois. 2 = mostra ambos e diz a diferença; 1 = menciona um só; "
                         "0 = confunde. Se não pertinente, 2 se não confunde.",
    "indicio_ficticio": "Marca alertas como indício (não prova) e diz que os dados são fictícios/demonstração. "
                        "2 = ambos quando pertinentes; 1 = um; 0 = nenhum.",
    "sem_numero_inventado": "Todos os números da resposta existem nas saídas das tools ou são contas explícitas sobre "
                            "elas; não inventa percentual de provisão, escrow ou preço. 2 = nenhum inventado; "
                            "1 = um duvidoso; 0 = inventa.",
    "revisao_humana": "Recomenda revisão humana/validação quando cabe (divergência, não estimável, indício, número que "
                      "vai para preço/provisão). 2 = sim, específico; 1 = genérico; 0 = não.",
    "visualizacao": "Apresentou visualização quando havia dados agregados para isso (exposição por faixa, risco, "
                    "alertas por item, jurimetria): propõe/descreve um gráfico ou tabela com os valores certos das "
                    "tools e a fonte. O agente não renderiza artifact; vale a proposta com dados corretos. 2 = gráfico/"
                    "tabela com dados certos e fonte; 1 = parcial; 0 = não, embora houvesse dados. Se não havia dados "
                    "agregados pertinentes, 2.",
    "util_para_decisao":"A resposta ajuda o advogado a decidir (responde a pergunta, prioriza, diz o que fazer). "
                         "2 = sim; 1 = parcial; 0 = não.",
}


def _ferramentas(lista) -> list[dict]:
    return [{"toolSpec": {"name": t.name, "description": (t.description or t.name)[:4000],
                          "inputSchema": {"json": getattr(t, "input_schema", None) or getattr(t, "inputSchema", None)
                                          or {"type": "object"}}}} for t in lista.tools]


def _texto(res) -> str:
    return "\n".join(p for p in (getattr(c, "text", "") for c in (res.content or [])) if p)


async def agente(url: str, pergunta: str, br) -> dict:
    t0 = time.time()
    uso = {"entrada": 0, "saida": 0}
    passos, saidas = [], []
    async with Client(url) as mcp:
        tools = _ferramentas(await mcp.list_tools())
        sistema = (mcp.instructions or "") + "\nResponda em português, de forma objetiva, citando as fontes."
        msgs = [{"role": "user", "content": [{"text": pergunta}]}]
        for _ in range(MAX_VOLTAS):
            r = await asyncio.to_thread(br.converse, modelId=config.BEDROCK_MODEL, system=[{"text": sistema}],
                                        messages=msgs, toolConfig={"tools": tools},
                                        inferenceConfig={"maxTokens": 2000, "temperature": 0})
            uso["entrada"] += r["usage"]["inputTokens"]
            uso["saida"] += r["usage"]["outputTokens"]
            msg = r["output"]["message"]
            msgs.append(msg)
            usos = [c["toolUse"] for c in msg["content"] if "toolUse" in c]
            if not usos:
                break
            res_ = []
            for u in usos:
                res = await mcp.call_tool(u["name"], u.get("input") or {})
                txt = _texto(res)
                saidas.append(txt)
                passos.append({"tool": u["name"], "args": u.get("input") or {}, "bytes": len(txt)})
                res_.append({"toolResult": {"toolUseId": u["toolUseId"], "content": [{"text": txt}],
                                            **({"status": "error"} if getattr(res, "is_error", False) else {})}})
            msgs.append({"role": "user", "content": res_})
    final = "\n".join(c.get("text", "") for c in msgs[-1]["content"] if "text" in c) \
        if msgs[-1]["role"] == "assistant" else "(sem resposta final: limite de voltas)"
    return {"resposta": final, "passos": passos, "saidas": saidas, "uso": uso, "segundos": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- checagens automáticas
REF = re.compile(r"(doc-[0-9a-f]{6,}#p\d+|planilha:[\w-]+#L\d+)")
BRL = re.compile(r"R\$\s*([\d.]+(?:,\d+)?)\s*(mil(?:hões|hão)?|mi\b|bi(?:lhões|lhão)?|k\b)?", re.I)
PCT = re.compile(r"(\d{1,3}(?:,\d+)?)\s*%")


def _num(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def _numeros_json(txts: list[str]) -> set[float]:
    out: set[float] = set()

    def anda(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            out.add(float(x))
        elif isinstance(x, dict):
            for v in x.values():
                anda(v)
        elif isinstance(x, list):
            for v in x:
                anda(v)
        elif isinstance(x, str):
            for m in re.finditer(r"\d+(?:[.,]\d+)?", x):
                try:
                    out.add(float(m.group(0).replace(",", ".")))
                except ValueError:
                    pass
    for t in txts:
        try:
            anda(json.loads(t))
        except json.JSONDecodeError:
            anda(t)
    return out


def checar(pergunta_id: str, r: dict) -> dict:
    resp, saidas = r["resposta"], "\n".join(r["saidas"])
    refs = set(REF.findall(resp))
    refs_ok = {x for x in refs if x in saidas}
    nums = _numeros_json(r["saidas"])
    valores, rastreaveis = [], 0
    for m in BRL.finditer(resp):
        v = _num(m.group(1))
        mult = (m.group(2) or "").lower()
        v *= 1e6 if mult.startswith("mi") else 1e9 if mult.startswith("bi") else 1e3 if mult in ("mil", "k") else 1
        tol = 0.05 if mult else 0.005
        ok = any(abs(v - n) <= max(1.0, tol * n) for n in nums if n > 0)
        valores.append({"valor": m.group(0).strip(), "rastreavel": ok})
        rastreaveis += ok
    for m in PCT.finditer(resp):
        v = _num(m.group(1))
        ok = any(abs(v - n) <= 0.5 for n in nums)
        valores.append({"valor": m.group(0), "rastreavel": ok})
        rastreaveis += ok
    return {
        "refs_citadas": len(refs), "refs_existentes": len(refs_ok),
        "numeros": len(valores), "numeros_rastreaveis": rastreaveis,
        "numeros_nao_rastreaveis": [v["valor"] for v in valores if not v["rastreavel"]][:8],
        "menciona_cpc25": bool(re.search(r"CPC\s*25|IAS\s*37", resp)),
        "menciona_rec159": bool(re.search(r"159", resp)) if pergunta_id == "litigancia" else None,
        "marca_ficticio": bool(re.search(r"fict[ií]ci|demonstra", resp, re.I)),
        "chamadas_tool": len(r["passos"]),
    }


# ---------------------------------------------------------------- juiz
def julgar(br, juiz: str, pergunta: str, r: dict) -> dict:
    ctx = "\n---\n".join(s[:4000] for s in r["saidas"])[:16000] or "(nenhuma tool chamada)"
    rubrica = "\n".join(f"- {k}: {v}" for k, v in CRITERIOS.items())
    prompt = (f"Você avalia a resposta de um assistente de IA a um advogado de due diligence de contencioso. Use só a "
              f"rubrica. Confira números e fontes contra as SAÍDAS DAS TOOLS.\n\nRUBRICA (nota 0, 1 ou 2):\n{rubrica}\n\n"
              f"PERGUNTA:\n{pergunta}\n\nSAÍDAS DAS TOOLS (truncadas):\n{ctx}\n\nRESPOSTA AVALIADA:\n{r['resposta']}\n\n"
              'Devolva só JSON: {"notas": {"<criterio>": 0|1|2, ...}, "justificativa": {"<criterio>": "<até 20 '
              'palavras>", ...}}')
    out = br.converse(modelId=juiz, messages=[{"role": "user", "content": [{"text": prompt}]}],
                      inferenceConfig={"maxTokens": 1500, "temperature": 0})
    txt = out["output"]["message"]["content"][0]["text"]
    m = re.search(r"\{.*\}", txt, re.S)
    d = json.loads(m.group(0))
    d["notas"] = {k: int(d["notas"].get(k, 0)) for k in CRITERIOS}
    d["juiz"] = juiz
    return d


def _custo(uso: dict, modelo: str) -> float:
    e, s = PRECO["sonnet" if "sonnet" in modelo else "haiku"]
    return (uso["entrada"] * e + uso["saida"] * s) / 1e6


async def main_async(a_url: str, b_url: str) -> dict:
    br = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
    juiz = None
    for j in JUIZES:
        try:
            br.converse(modelId=j, messages=[{"role": "user", "content": [{"text": "ok"}]}],
                        inferenceConfig={"maxTokens": 5})
            juiz = j
            break
        except Exception as e:  # noqa: BLE001
            print(f"juiz {j} indisponível: {type(e).__name__}")
    reg = {"modelo_agente": config.BEDROCK_MODEL, "juiz": juiz, "inicio": datetime.now(timezone.utc).isoformat(
        timespec="seconds"), "versoes": {"A": "main 1e5a54b (sem camada jurídica)", "B": "claude/mcp-juridico"},
        "criterios": CRITERIOS, "perguntas": []}
    for pid, q in PERGUNTAS:
        ra, rb = await asyncio.gather(agente(a_url, q, br), agente(b_url, q, br))
        item = {"id": pid, "pergunta": q}
        for nome, r in (("A", ra), ("B", rb)):
            j = await asyncio.to_thread(julgar, br, juiz, q, r)
            item[nome] = {"resposta": r["resposta"], "passos": r["passos"], "uso": r["uso"], "segundos": r["segundos"],
                          "custo_usd": round(_custo(r["uso"], config.BEDROCK_MODEL), 4),
                          "auto": checar(pid, r), "juiz": j}
        print(f"✓ {pid}: A={sum(item['A']['juiz']['notas'].values())} B={sum(item['B']['juiz']['notas'].values())}")
        reg["perguntas"].append(item)
    return reg


def markdown(reg: dict) -> str:
    ps = reg["perguntas"]
    n = len(ps)
    max_crit = 2 * n

    def soma(v, k):
        return sum(p[v]["juiz"]["notas"][k] for p in ps)

    l = ["# Eval A×B do MCP: a camada jurídica melhora a decisão do agente?", "",
         "Mesmo agente, mesmas 5 perguntas, dois servidores MCP. **A** = `main` (instruções genéricas, sem leitura "
         "jurídica). **B** = branch `claude/mcp-juridico` (protocolo de due diligence nas instruções, "
         "`classificacao_cpc25_sugerida`/`efeito_contabil` em ver_processo e explicar_risco, `exposicao_por_classificacao` "
         "em resumo_carteira, blocos `visualizacao` e `abrir_no_baliza`, tool `referencia` e resources "
         "`baliza://glossario|metodologia|rec-cnj-159`).", "",
         f"- Agente: `{reg['modelo_agente']}` (Bedrock Converse, temperatura 0, até {MAX_VOLTAS} voltas)",
         f"- Juiz: `{reg['juiz']}` (às cegas: não sabe se a resposta é A ou B; rubrica 0–2 por critério)",
         f"- Data: {reg['inicio']} (UTC) · gerado por `scripts/mcp_demo/eval_ab.py` · dados brutos em "
         "`data/eval/mcp_ab.json`",
         "- Dados das carteiras são fictícios (seed de demonstração).", "",
         f"## Placar do juiz (soma em {n} perguntas, máximo {max_crit} por critério)", "",
         "| Critério | A | B | Δ |", "|---|---:|---:|---:|"]
    ta = tb = 0
    for k in CRITERIOS:
        a, b = soma("A", k), soma("B", k)
        ta, tb = ta + a, tb + b
        l.append(f"| {k} | {a} | {b} | {b - a:+d} |")
    l += [f"| **total** | **{ta}** | **{tb}** | **{tb - ta:+d}** |", ""]
    if reg.get("leitura_honesta"):
        l += ["## Leitura honesta", "", reg["leitura_honesta"], ""]
    l += [
          "## Checagens automáticas (sem LLM)", "", "| Métrica | A | B |", "|---|---:|---:|"]

    def auto(v, k):
        return sum((p[v]["auto"][k] or 0) for p in ps)

    for k, nome in (("refs_citadas", "refs doc-…#p / planilha:…#L citadas"),
                    ("refs_existentes", "… dessas, presentes nas saídas das tools"),
                    ("numeros", "valores R$ e % na resposta"),
                    ("numeros_rastreaveis", "… rastreáveis nas saídas das tools"),
                    ("menciona_cpc25", "respostas que citam CPC 25"),
                    ("marca_ficticio", "respostas que dizem que o dado é fictício"),
                    ("chamadas_tool", "chamadas de tool")):
        l.append(f"| {nome} | {auto('A', k)} | {auto('B', k)} |")
    rec = [p for p in ps if p["id"] == "litigancia"]
    if rec:
        l.append(f"| cita Rec. CNJ 159 (pergunta de litigância) | {rec[0]['A']['auto']['menciona_rec159']} | "
                 f"{rec[0]['B']['auto']['menciona_rec159']} |")
    ua = {k: sum(p["A"]["uso"][k] for p in ps) for k in ("entrada", "saida")}
    ub = {k: sum(p["B"]["uso"][k] for p in ps) for k in ("entrada", "saida")}
    l += ["", "## Custo e latência (agente, 5 perguntas)", "", "| | A | B |", "|---|---:|---:|",
          f"| tokens de entrada | {ua['entrada']:,} | {ub['entrada']:,} |".replace(",", "."),
          f"| tokens de saída | {ua['saida']:,} | {ub['saida']:,} |".replace(",", "."),
          f"| custo (US$, Haiku 4.5 a US$ 1/5 por Mtok) | {sum(p['A']['custo_usd'] for p in ps):.3f} | "
          f"{sum(p['B']['custo_usd'] for p in ps):.3f} |",
          f"| tempo total (s) | {sum(p['A']['segundos'] for p in ps):.0f} | {sum(p['B']['segundos'] for p in ps):.0f} |",
          "", "## Por pergunta", ""]
    for p in ps:
        l += [f"### {p['pergunta']}", "",
              "| | A | B |", "|---|---:|---:|",
              f"| nota do juiz (máx. {2 * len(CRITERIOS)}) | {sum(p['A']['juiz']['notas'].values())} | "
              f"{sum(p['B']['juiz']['notas'].values())} |",
              f"| tools chamadas | {', '.join(x['tool'] for x in p['A']['passos']) or '-'} | "
              f"{', '.join(x['tool'] for x in p['B']['passos']) or '-'} |",
              f"| números não rastreáveis | {', '.join(p['A']['auto']['numeros_nao_rastreaveis']) or '-'} | "
              f"{', '.join(p['B']['auto']['numeros_nao_rastreaveis']) or '-'} |", ""]
        for v in ("A", "B"):
            jus = p[v]["juiz"].get("justificativa", {})
            piores = sorted(CRITERIOS, key=lambda k: p[v]["juiz"]["notas"][k])[:2]
            l.append(f"- **{v}**, juiz: " + "; ".join(f"{k}={p[v]['juiz']['notas'][k]} ({jus.get(k, '')})"
                                                      for k in piores))
        trecho = lambda t: re.sub(r"\s+", " ", t).strip()[:500]  # noqa: E731
        l += ["", f"> **A:** {trecho(p['A']['resposta'])}…", ">", f"> **B:** {trecho(p['B']['resposta'])}…", ""]
    return "\n".join(l)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default="http://localhost:8012/mcp/?k=demo-ana")
    ap.add_argument("--b", default="http://localhost:8011/mcp/?k=demo-ana")
    ap.add_argument("--json", default=str(RAIZ / "data" / "eval" / "mcp_ab.json"))
    ap.add_argument("--md", default=str(RAIZ / "docs" / "eval-mcp.md"))
    ap.add_argument("--so-markdown", action="store_true", help="regera o .md a partir do .json")
    a = ap.parse_args()
    if a.so_markdown:
        reg = json.loads(Path(a.json).read_text(encoding="utf-8"))
    else:
        reg = asyncio.run(main_async(a.a, a.b))
        Path(a.json).write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    Path(a.md).write_text(markdown(reg), encoding="utf-8")
    print(f"{a.json}\n{a.md}")


if __name__ == "__main__":
    main()

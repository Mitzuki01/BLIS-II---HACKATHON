"""Evidência de uso da IA: um agente real (Bedrock Converse, modelo de baliza.config.BEDROCK_MODEL) cujas tools são as
tools do MCP do Baliza buscadas AO VIVO via cliente MCP (streamable HTTP). Roda 3 perguntas e grava a transcrição.

Uso:
    PYTHONPATH=. .venv/bin/python scripts/mcp_demo/conversa.py --url "http://localhost:8011/mcp/?k=demo-ana"

Credenciais AWS e região vêm do .env (python-dotenv, carregado por baliza.config). Nada do .env é impresso.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3
from mcp import Client

from baliza import config

PERGUNTAS = [
    "Quais processos de risco alto deram match comigo?",
    "A Alfa Distribuidora aparece em outra carteira? Com que fonte?",
    "Há indícios de litigância abusiva? Explique com o item da Recomendação.",
]
MAX_VOLTAS = 6
RAIZ = Path(__file__).resolve().parents[2]


def _ferramentas(lista) -> list[dict]:
    out = []
    for t in lista.tools:
        schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {"type": "object"}
        out.append({"toolSpec": {"name": t.name, "description": (t.description or t.name)[:4000],
                                 "inputSchema": {"json": schema}}})
    return out


def _texto(res) -> str:
    partes = [getattr(c, "text", "") for c in (res.content or [])]
    return "\n".join(p for p in partes if p)


async def conversar(url: str) -> dict:
    br = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
    registro = {"modelo": config.BEDROCK_MODEL, "url": url.split("?")[0], "inicio": datetime.now(timezone.utc).isoformat(
        timespec="seconds"), "perguntas": []}
    async with Client(url) as mcp:
        tools = _ferramentas(await mcp.list_tools())
        sistema = (mcp.instructions or "") + "\nResponda em português, de forma objetiva, citando as fontes."
        registro["tools"] = len(tools)
        for pergunta in PERGUNTAS:
            msgs = [{"role": "user", "content": [{"text": pergunta}]}]
            passos, t0 = [], time.time()
            for _ in range(MAX_VOLTAS):
                r = br.converse(modelId=config.BEDROCK_MODEL, system=[{"text": sistema}], messages=msgs,
                                toolConfig={"tools": tools}, inferenceConfig={"maxTokens": 1500, "temperature": 0})
                msg = r["output"]["message"]
                msgs.append(msg)
                usos = [c["toolUse"] for c in msg["content"] if "toolUse" in c]
                if not usos:
                    break
                resultados = []
                for u in usos:
                    res = await mcp.call_tool(u["name"], u.get("input") or {})
                    txt = _texto(res)
                    passos.append({"tool": u["name"], "args": u.get("input") or {}, "bytes": len(txt),
                                   "trecho": txt[:600]})
                    resultados.append({"toolResult": {"toolUseId": u["toolUseId"], "content": [{"text": txt}],
                                                      **({"status": "error"} if getattr(res, "is_error", False) else {})}})
                msgs.append({"role": "user", "content": resultados})
            final = "\n".join(c.get("text", "") for c in msgs[-1]["content"] if "text" in c) \
                if msgs[-1]["role"] == "assistant" else "(sem resposta final: limite de voltas)"
            registro["perguntas"].append({"pergunta": pergunta, "passos": passos, "resposta": final,
                                          "segundos": round(time.time() - t0, 1)})
            print(f"✓ {pergunta} ({len(passos)} chamadas de tool)")
    return registro


def markdown(reg: dict) -> str:
    l = ["# Conversa real com o MCP do Baliza", "",
         "Registro, gerado por script, de uma conversa entre um modelo (Claude Haiku 4.5) e o servidor MCP do Baliza: "
         "as ferramentas que ele chamou, o início de cada resposta delas e a resposta final do modelo. Servidor com a "
         "camada jurídica (protocolo de due diligence, classificação CPC 25 sugerida, `visualizacao`); comparação "
         "A×B em `docs/eval-mcp.md`.", "",
         f"- Modelo: `{reg['modelo']}` (Amazon Bedrock, API Converse, temperatura 0)",
         f"- Data: {reg['inicio']} (UTC)",
         f"- Ferramentas: {reg['tools']}, listadas ao vivo em `{reg['url']}` por um cliente MCP (streamable HTTP), "
         "com o token demo-ana (OAB SP100001)",
         "- Gerado por `scripts/mcp_demo/conversa.py`. Dados das carteiras são fictícios (ver `natureza_dos_dados`).", ""]
    for i, q in enumerate(reg["perguntas"], 1):
        l += [f"## {i}. {q['pergunta']}", "", f"Tempo: {q['segundos']} s · chamadas de tool: {len(q['passos'])}", ""]
        for p in q["passos"]:
            l += [f"**Tool** `{p['tool']}` `{json.dumps(p['args'], ensure_ascii=False)}` → {p['bytes']} bytes", "",
                  "```json", p["trecho"] + (" …" if p["bytes"] > len(p["trecho"]) else ""), "```", ""]
        l += ["**Resposta final do modelo:**", "", q["resposta"].strip(), ""]
    return "\n".join(l)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8011/mcp/?k=demo-ana")
    ap.add_argument("--saida", default=str(RAIZ / "docs" / "conversa-mcp.md"))
    a = ap.parse_args()
    reg = asyncio.run(conversar(a.url))
    Path(a.saida).write_text(markdown(reg), encoding="utf-8")
    print(f"transcrição: {a.saida}")


if __name__ == "__main__":
    main()

"""Cliente do Basaltu: JSON-RPC sobre Streamable HTTP (resposta JSON ou SSE `data:`), com cache em disco.

`chamar(tool, args)` devolve o JSON de `content[0].text` já decodificado. Funciona anônimo; com BASALTO_TOKEN
manda `Authorization: Bearer`. Ferramentas de análise longas devolvem {"status": "computing", "job_id", ...}:
`chamar_analise` espera o job (tjsp_job_get) e repete a chamada, que então sai do cache do servidor.
Cache local: data/cache/basaltu/<sha>.json (só respostas finais; nunca 'computing'/'busy'/erro).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Optional

import httpx

from baliza import config

URL_PADRAO = "https://mcp.basaltu.com.br/mcp"
CACHE = config.DADOS / "cache" / "basaltu"
_ID = 0


class BasaltuErro(RuntimeError):
    pass


def _url() -> str:
    return config.BASALTO_URL or URL_PADRAO


def _headers() -> dict[str, str]:
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if config.BASALTO_TOKEN:
        h["Authorization"] = f"Bearer {config.BASALTO_TOKEN}"
    return h


def parse_resposta(texto: str) -> dict:
    """Corpo JSON puro ou SSE ("event: message\\ndata: {...}"): devolve a última mensagem JSON-RPC."""
    t = (texto or "").strip()
    if t.startswith("{"):
        return json.loads(t)
    datas = [l[5:].strip() for l in t.splitlines() if l.startswith("data:")]
    datas = [d for d in datas if d]
    if not datas:
        raise BasaltuErro(f"resposta sem JSON: {t[:200]}")
    return json.loads(datas[-1])


def _resultado(msg: dict) -> dict:
    if "error" in msg:
        raise BasaltuErro(f"JSON-RPC: {msg['error']}")
    res = msg.get("result") or {}
    content = res.get("content") or []
    txt = content[0].get("text", "") if content else ""
    try:
        dados = json.loads(txt) if txt else {}
    except json.JSONDecodeError:
        dados = {"texto": txt}
    if res.get("isError"):
        raise BasaltuErro(str(dados.get("error") or dados.get("texto") or txt)[:300])
    if isinstance(dados, dict) and set(dados) == {"error"}:
        raise BasaltuErro(str(dados["error"])[:300])
    return dados if isinstance(dados, dict) else {"resultados": dados}


def _chave(tool: str, args: dict) -> Path:
    raw = json.dumps([tool, args], sort_keys=True, ensure_ascii=False)
    return CACHE / f"{hashlib.sha256(raw.encode()).hexdigest()[:32]}.json"


def _cacheavel(d: dict) -> bool:
    return d.get("status") not in ("computing", "busy")


def chamar(tool: str, args: Optional[dict] = None, timeout: float = 60, usar_cache: bool = True) -> dict:
    """Chama uma tool do Basaltu e devolve o JSON do resultado. Levanta BasaltuErro em erro do servidor."""
    global _ID
    args = args or {}
    arq = _chave(tool, args)
    if usar_cache and arq.exists():
        return json.loads(arq.read_text(encoding="utf-8"))
    _ID += 1
    corpo = {"jsonrpc": "2.0", "id": _ID, "method": "tools/call", "params": {"name": tool, "arguments": args}}
    try:
        r = httpx.post(_url(), headers=_headers(), json=corpo, timeout=timeout)
    except httpx.HTTPError as e:
        raise BasaltuErro(f"{tool}: {type(e).__name__}: {e}") from e
    if r.status_code >= 400:
        raise BasaltuErro(f"{tool}: HTTP {r.status_code}")
    dados = _resultado(parse_resposta(r.text))
    if usar_cache and _cacheavel(dados):
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return dados


def aguardar_job(job_id: str, max_s: float = 60, intervalo: float = 5, dormir=time.sleep) -> dict:
    """Consulta tjsp_job_get até state=done/failed ou estourar max_s. Devolve o último estado."""
    inicio = time.monotonic()
    while True:
        st = chamar("tjsp_job_get", {"job_id": job_id}, usar_cache=False)
        if st.get("state") in ("done", "failed", "error"):
            return st
        if time.monotonic() - inicio >= max_s:
            return st
        dormir(intervalo)


def chamar_analise(tool: str, args: dict, max_s: float = 60, dormir=time.sleep) -> Optional[dict]:
    """Para tjsp_*_analyze: se vier 'computing', espera o job e repete; 'busy' tenta de novo uma vez."""
    d = chamar(tool, args)
    for _ in range(2):
        if d.get("status") == "computing" and d.get("job_id"):
            st = aguardar_job(d["job_id"], max_s=max_s, dormir=dormir)
            if st.get("state") != "done":
                return None
        elif d.get("status") == "busy":
            dormir(min(float(d.get("retry_after_s") or 5), max_s))
        else:
            return d
        d = chamar(tool, args)
    return d if _cacheavel(d) else None


def agora() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")

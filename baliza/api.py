"""API REST do Baliza + MCP montado em /mcp. Rotas e tools chamam a mesma camada baliza.services."""
from __future__ import annotations

import contextlib
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from baliza.mcp_server import OAB_ATUAL, mcp, oab_do_token
from baliza.services import catalogo as svc
from baliza.services import estado, ingestao

_mcp_app = mcp.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True, host="0.0.0.0")


class IdentidadeMCP:
    """Lê ?k=TOKEN ou header X-Baliza-Token e fixa a OAB do advogado para as tools."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        token = None
        if scope["type"] == "http":
            from urllib.parse import parse_qs

            token = (parse_qs(scope.get("query_string", b"").decode()).get("k") or [None])[0]
            for k, v in scope.get("headers", []):
                if k == b"x-baliza-token":
                    token = v.decode()
        tok = OAB_ATUAL.set(oab_do_token(token))
        try:
            await self.app(scope, receive, send)
        finally:
            OAB_ATUAL.reset(tok)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio

    from baliza.config import BACKEND

    async def _aquecer():  # abre o TLS com o Aura e pré-calcula alertas antes da 1ª requisição
        if BACKEND == "neo4j":
            with contextlib.suppress(Exception):
                await asyncio.to_thread(svc.alertas_litigancia, None)

    asyncio.get_running_loop().create_task(_aquecer())
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Baliza API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/mcp", IdentidadeMCP(_mcp_app))


@app.get("/api/saude")
def saude():
    return {"ok": True}


@app.get("/api/carteiras")
def carteiras():
    return svc.listar_carteiras()


@app.post("/api/carteiras", status_code=202)
async def nova_carteira(nome: str = Form(...), perfil: str = Form("aquisicao"),
                        file: Optional[list[UploadFile]] = File(None), files: Optional[list[UploadFile]] = File(None)):
    """Upload (xlsx/csv/zip/pdf, um ou vários) → job de ingestão em background. Acompanhe por SSE em
    /api/jobs/{job_id}/eventos (ou /api/carteiras/{carteira}/eventos) ou consulte /api/jobs/{job_id}."""
    ups = [u for u in (file or []) + (files or []) if u is not None and u.filename]
    if not ups:
        raise HTTPException(400, "envie ao menos um arquivo (campo 'file' ou 'files')")
    invalidos = [u.filename for u in ups if not any(u.filename.lower().endswith(e) for e in ingestao.EXTENSOES)]
    if invalidos:
        raise HTTPException(415, f"formato não suportado: {', '.join(invalidos)} (use xlsx, csv, zip ou pdf)")
    arquivos = [(u.filename, await u.read()) for u in ups]
    job = ingestao.iniciar_upload(nome, perfil, arquivos)
    return {"job_id": job.id, "carteira": job.carteira_id, "status": job.status,
            "eventos": f"/api/jobs/{job.id}/eventos", "status_url": f"/api/jobs/{job.id}"}


def _sse(job: estado.Job):
    from sse_starlette.sse import EventSourceResponse

    async def gen():
        async for ev in estado.seguir(job):
            yield {"event": ev.etapa, "data": ev.model_dump_json()}

    return EventSourceResponse(gen())


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    j = estado.job(job_id)
    if not j:
        raise HTTPException(404, f"job {job_id} não encontrado")
    return j.resumo()


@app.get("/api/jobs/{job_id}/eventos")
def job_eventos(job_id: str):
    j = estado.job(job_id)
    if not j:
        raise HTTPException(404, f"job {job_id} não encontrado")
    return _sse(j)


@app.get("/api/carteiras/{carteira}/eventos")
def carteira_eventos(carteira: str):
    """SSE do job mais recente da carteira (replay + ao vivo até 'fim'/'erro')."""
    js = estado.jobs_da_carteira(carteira)
    if not js:
        raise HTTPException(404, f"nenhum processamento para a carteira {carteira}")
    return _sse(js[-1])


@app.post("/api/importar")
def importar(cnj: str, fonte: str = "datajud"):
    return svc.importar_processo(cnj, fonte)


@app.get("/api/carteiras/{carteira}/resumo")
def resumo(carteira: str):
    return svc.resumo_carteira(carteira)


@app.get("/api/processos")
def processos(carteira: Optional[str] = None, risco: Optional[str] = None, departamento: Optional[str] = None,
              tese: Optional[str] = None, texto: Optional[str] = None, divergencia: Optional[bool] = None,
              valor_min: Optional[float] = None, limite: int = 200,
              prazo_de: Optional[str] = None, prazo_ate: Optional[str] = None):
    try:
        return svc.buscar_processos(carteira, risco, departamento, tese, texto, divergencia, valor_min, limite,
                                    prazo_de=prazo_de, prazo_ate=prazo_ate)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/processos/{cnj}")
def processo(cnj: str):
    return svc.ver_processo(cnj)


@app.get("/api/processos/{cnj}/risco")
def risco(cnj: str):
    return svc.explicar_risco(cnj)


@app.get("/api/processos/{cnj}/sugestoes")
def sugestoes(cnj: str, limite: int = 3):
    return svc.sugerir_advogados(cnj, limite)


@app.post("/api/processos/{cnj}/aceitar")
def aceitar(cnj: str, oab: str):
    return svc.aceitar_caso(cnj, oab)


@app.post("/api/processos/{cnj}/recusar")
def recusar(cnj: str, oab: str, motivo: str = ""):
    return svc.recusar_caso(cnj, oab, motivo)


@app.get("/api/teses")
def teses(carteira: Optional[str] = None):
    return svc.listar_teses(carteira)


@app.get("/api/teses/{tese}")
def tese(tese: str):
    return svc.jurimetria_tese(tese)


@app.get("/api/teses/{tese}/processos")
def tese_processos(tese: str, carteira: Optional[str] = None):
    return svc.processos_da_tese(tese, carteira)


@app.get("/api/departamentos")
def departamentos(carteira: Optional[str] = None):
    return svc.listar_departamentos(carteira)


@app.get("/api/lacunas")
def lacunas(carteira: Optional[str] = None):
    return svc.lacunas(carteira)


@app.get("/api/advogados/{oab}")
def advogado(oab: str):
    return svc.perfil_advogado(oab)


@app.get("/api/advogados/{oab}/casos")
def casos(oab: str):
    return svc.meus_casos(oab)


@app.get("/api/grafo")
def grafo(carteira: Optional[str] = None, foco: Optional[str] = None, limite: int = 600):
    return svc.grafo(carteira, foco, limite)


@app.get("/api/rastreio")
def rastreio(q: str):
    return svc.rastrear_entidade(q)


@app.get("/api/alertas")
def alertas(carteira: Optional[str] = None):
    return svc.alertas_litigancia(carteira)


# ---------------------------------------------------------------- documentos-fonte (rastreabilidade de `Campo.fonte`)
import hashlib as _hashlib  # noqa: E402
import re as _re  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

from fastapi.responses import FileResponse as _FileResponse  # noqa: E402

from baliza import config as _config  # noqa: E402

_DOC_ID = _re.compile(r"^[\w.-]+$")
_DOCS_SEED = _config.DADOS / "seed" / "docs"
_UPLOADS_POR_ID: dict[str, _Path] = {}  # cache doc-id → arquivo enviado


def _doc_de_upload(doc_id: str) -> Optional[_Path]:
    """Uploads ficam em data/uploads/<job>/<nome>.pdf; o id é "doc-" + sha256(bytes)[:8] (baliza.ingest.ocr)."""
    alvo = _UPLOADS_POR_ID.get(doc_id)
    if alvo and alvo.is_file():
        return alvo
    raiz = ingestao.UPLOADS
    if not raiz.exists():
        return None
    for f in raiz.rglob("*"):
        if f.is_file() and f.suffix.lower() == ".pdf" and f not in _UPLOADS_POR_ID.values():
            _UPLOADS_POR_ID["doc-" + _hashlib.sha256(f.read_bytes()).hexdigest()[:8]] = f
    return _UPLOADS_POR_ID.get(doc_id)


@app.get("/api/documentos/{doc_id}")
def documento(doc_id: str):
    """PDF de origem de um campo (`doc-ab12cd34#p3` → /api/documentos/doc-ab12cd34#page=3), aberto inline."""
    if not _DOC_ID.match(doc_id) or doc_id.startswith("."):
        raise HTTPException(404, "documento não encontrado")
    nome = doc_id[:-4] if doc_id.lower().endswith(".pdf") else doc_id
    alvo = _DOCS_SEED / f"{nome}.pdf"
    if not alvo.is_file():
        alvo = _doc_de_upload(nome)
    if not alvo:
        raise HTTPException(404, "documento não encontrado")
    return _FileResponse(alvo, media_type="application/pdf", filename=f"{nome}.pdf", content_disposition_type="inline")


# ---------------------------------------------------------------- front (web/dist) na mesma URL, com fallback de SPA
from pathlib import Path as _Path  # noqa: E402

from fastapi.responses import FileResponse  # noqa: E402

_WEB = _Path(__file__).resolve().parent.parent / "web" / "dist"


@app.get("/{caminho:path}", include_in_schema=False)
def _spa(caminho: str):
    if caminho.startswith(("api/", "mcp")):
        raise HTTPException(404)
    if not _WEB.exists():
        raise HTTPException(404, "front não compilado: rode `cd web && npm run build`")
    alvo = (_WEB / caminho).resolve()
    if caminho and alvo.is_file() and _WEB in alvo.parents:
        return FileResponse(alvo)
    return FileResponse(_WEB / "index.html")

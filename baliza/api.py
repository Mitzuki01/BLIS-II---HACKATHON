"""API REST do Baliza + MCP montado em /mcp. Rotas e tools chamam a mesma camada baliza.services."""
from __future__ import annotations

import contextlib
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from baliza.mcp_server import OAB_ATUAL, mcp, oab_do_token
from baliza.services import catalogo as svc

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


@app.get("/api/carteiras/{carteira}/resumo")
def resumo(carteira: str):
    return svc.resumo_carteira(carteira)


@app.get("/api/processos")
def processos(carteira: Optional[str] = None, risco: Optional[str] = None, departamento: Optional[str] = None,
              tese: Optional[str] = None, texto: Optional[str] = None, divergencia: Optional[bool] = None,
              valor_min: Optional[float] = None, limite: int = 200):
    return svc.buscar_processos(carteira, risco, departamento, tese, texto, divergencia, valor_min, limite)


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

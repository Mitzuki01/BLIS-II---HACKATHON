"""D3 (#4): conector Basalto → ProcessoBruto (com partes e advogados).

A documentação da API ainda não foi colada na issue — até lá, quando
`url` (ou $BASALTO_URL) está vazio o cliente lê fixtures locais:

- buscar_por_cnj: tests/fixtures/connectors/basalto_<20 dígitos>.json
- listar_carteira: tests/fixtures/connectors/basalto_carteira.json

Interface já pronta para a API real: GET {url}/processos/<digits> e
GET {url}/carteiras/<id>/processos, Authorization: Bearer <token>.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

import httpx

from baliza.contracts import AdvogadoBruto, Assunto, DocumentoRef, Movimento, ParteBruta, ProcessoBruto

log = logging.getLogger(__name__)

_TIMEOUT = 15.0
_FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "connectors"


def _digits(cnj: str) -> str:
    return "".join(c for c in (cnj or "") if c.isdigit())


def _mascara(d: str) -> str:
    return f"{d[:7]}-{d[7:9]}.{d[9:13]}.{d[13]}.{d[14:16]}.{d[16:]}"


def _bruto(d: dict) -> ProcessoBruto:
    """JSON (fixture ou API real) → ProcessoBruto de fonte='basalto'."""
    dig = _digits(d.get("cnj") or "")
    return ProcessoBruto(
        cnj=_mascara(dig) if len(dig) == 20 else d.get("cnj"),
        fonte="basalto",
        tribunal=d.get("tribunal"),
        classe=d.get("classe"),
        assuntos=[Assunto(**a) if isinstance(a, dict) else Assunto(nome=str(a))
                  for a in d.get("assuntos") or []],
        orgao_julgador=d.get("orgao_julgador"),
        comarca=d.get("comarca"),
        data_ajuizamento=d.get("data_ajuizamento"),
        valor_causa=d.get("valor_causa"),
        fase=d.get("fase"),
        partes=[ParteBruta(**p) for p in d.get("partes") or []],
        advogados=[AdvogadoBruto(**a) for a in d.get("advogados") or []],
        movimentos=[Movimento(**m) for m in d.get("movimentos") or []],
        documentos=[DocumentoRef(**doc) for doc in d.get("documentos") or []],
        avaliacao_advogado=d.get("avaliacao_advogado"),
        extras=d.get("extras") or {},
    )


class BasaltoClient:
    """Cliente do conector Basalto. Sem url → modo fixture (mock local)."""

    def __init__(self, url: Optional[str] = None, token: Optional[str] = None):
        self.url = (url if url is not None else os.getenv("BASALTO_URL", "")).rstrip("/")
        self.token = token if token is not None else os.getenv("BASALTO_TOKEN", "")
        self.mock = not self.url

    # ---------------------------------------------------------------- leitura
    def _fixture(self, nome: str):
        caminho = _FIXTURES / nome
        if not caminho.exists():
            log.info("basalto(mock): fixture %s não existe", caminho)
            return None
        try:
            return json.loads(caminho.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("basalto(mock): erro lendo %s: %s", caminho, e)
            return None

    def _get(self, rota: str):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            with httpx.Client(timeout=_TIMEOUT) as http:
                r = http.get(f"{self.url}{rota}", headers=headers)
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                return r.json()
        except Exception as e:
            log.warning("basalto: erro GET %s: %s", rota, e)
            return None

    # ---------------------------------------------------------------- API
    def buscar_por_cnj(self, cnj: str) -> Optional[ProcessoBruto]:
        digits = _digits(cnj)
        if len(digits) != 20:
            log.warning("basalto: cnj inválido %r", cnj)
            return None
        dados = (
            self._fixture(f"basalto_{digits}.json")
            if self.mock
            else self._get(f"/processos/{digits}")
        )
        if not dados:
            return None
        try:
            return _bruto(dados)
        except Exception as e:
            log.warning("basalto: erro ao mapear %s: %s", cnj, e)
            return None

    def listar_carteira(self, carteira_id: Optional[str] = None) -> list[ProcessoBruto]:
        if self.mock:
            dados = self._fixture("basalto_carteira.json") or []
        else:
            dados = self._get(f"/carteiras/{carteira_id}/processos") if carteira_id else self._get("/processos")
            dados = dados if isinstance(dados, list) else (dados or {}).get("processos", [])
        out = []
        for d in dados or []:
            try:
                out.append(_bruto(d))
            except Exception as e:
                log.warning("basalto: registro ignorado: %s", e)
        return out

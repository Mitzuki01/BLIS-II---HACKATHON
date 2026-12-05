"""Estado mutável em runtime: carteiras/teses adicionadas por upload ou importação, e os jobs de ingestão.

A seed (services/seed.py) é imutável e cacheada; `seed.carregar()` devolve seed + o que está aqui, então
catálogo, grafo em memória, matching e classificação enxergam as carteiras novas sem mudar de assinatura.
Thread-safe (o pipeline roda em thread de background). Não importa seed (evita ciclo).
"""
from __future__ import annotations

import asyncio
import re
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from baliza.contracts import Carteira, EventoJob, Processo, Tese

_LOCK = threading.RLock()
_CARTEIRAS: dict[str, Carteira] = {}
_TESES: dict[str, Tese] = {}
_JOBS: dict[str, "Job"] = {}
_ULTIMA: dict[str, str] = {}  # CNJ (só dígitos) → carteira que recebeu a versão mais recente


ETAPAS_FINAIS = ("fim", "erro")


# ---------------------------------------------------------------- carteiras e teses
def carteiras() -> list[Carteira]:
    with _LOCK:
        return list(_CARTEIRAS.values())


def teses() -> list[Tese]:
    with _LOCK:
        return list(_TESES.values())


def _digitos(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def _marcar(carteira_id: str, processos: list[Processo]) -> None:
    for p in processos:
        d = _digitos(p.id)
        if len(d) == 20:
            _ULTIMA[d] = carteira_id


def carteira_mais_recente(cnj: str) -> Optional[str]:
    """Carteira de runtime onde o CNJ entrou por último (reenvio/importação), ou None se só existe na seed."""
    with _LOCK:
        return _ULTIMA.get(_digitos(cnj))


def adicionar_carteira(c: Carteira) -> Carteira:
    """Insere ou substitui a carteira inteira (mesmo id)."""
    with _LOCK:
        _CARTEIRAS[c.id] = c
        _marcar(c.id, c.processos)
    return c


def adicionar_processos(carteira_id: str, processos: list[Processo], nome: Optional[str] = None,
                        perfil: str = "aquisicao") -> Carteira:
    """Acrescenta processos (substitui os de mesmo id) a uma carteira de runtime, criando-a se preciso."""
    with _LOCK:
        c = _CARTEIRAS.get(carteira_id) or Carteira(id=carteira_id, nome=nome or carteira_id, perfil=perfil)
        ids = {p.id for p in processos}
        c.processos = [p for p in c.processos if p.id not in ids] + [p.model_copy(update={"carteira_id": carteira_id})
                                                                       for p in processos]
        _CARTEIRAS[carteira_id] = c
        _marcar(carteira_id, processos)
        return c


def adicionar_teses(ts: list[Tese]) -> None:
    with _LOCK:
        for t in ts:
            _TESES.setdefault(t.id, t)


def resetar() -> None:
    with _LOCK:
        _CARTEIRAS.clear()
        _TESES.clear()
        _JOBS.clear()
        _ULTIMA.clear()


# ---------------------------------------------------------------- jobs
@dataclass
class Job:
    id: str
    carteira_id: str
    status: str = "na_fila"  # na_fila | rodando | concluido | erro
    eventos: list[EventoJob] = field(default_factory=list)
    criado_em: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    arquivos: list[str] = field(default_factory=list)
    processos: int = 0
    erro: Optional[str] = None
    neo4j: Optional[dict] = None
    _cond: threading.Condition = field(default_factory=lambda: threading.Condition(_LOCK), repr=False)

    def resumo(self) -> dict:
        ult = self.eventos[-1] if self.eventos else None
        return {"job_id": self.id, "carteira": self.carteira_id, "status": self.status, "criado_em": self.criado_em,
                "arquivos": self.arquivos, "processos": self.processos, "erro": self.erro, "neo4j": self.neo4j,
                "eventos": len(self.eventos), "ultimo_evento": ult.model_dump() if ult else None,
                "progresso": ult.progresso if ult else 0.0}


def novo_job(carteira_id: str, arquivos: Optional[list[str]] = None) -> Job:
    j = Job(id=f"job-{uuid.uuid4().hex[:10]}", carteira_id=carteira_id, arquivos=arquivos or [])
    with _LOCK:
        _JOBS[j.id] = j
    return j


def job(job_id: str) -> Optional[Job]:
    with _LOCK:
        return _JOBS.get(job_id)


def jobs_da_carteira(carteira_id: str) -> list[Job]:
    with _LOCK:
        return [j for j in _JOBS.values() if j.carteira_id == carteira_id]


def emitir(j: Job, ev: EventoJob) -> None:
    with _LOCK:
        j.eventos.append(ev)
        if ev.etapa == "erro":
            j.status = "erro"
        j._cond.notify_all()


async def seguir(j: Job, desde: int = 0, intervalo: float = 0.25):
    """Gera os eventos do job: replay dos passados e depois os novos, até 'fim'/'erro'.
    O executor (services/ingestao) garante um único evento final por job."""
    i = desde
    while True:
        with _LOCK:
            novos = j.eventos[i:]
            terminado = j.status in ("concluido", "erro")
        for ev in novos:
            i += 1
            yield ev
            if ev.etapa in ETAPAS_FINAIS:
                return
        if terminado and not novos:
            return
        await asyncio.sleep(intervalo)

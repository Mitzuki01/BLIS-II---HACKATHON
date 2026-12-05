"""Carrega a seed. Prioridade: data/seed/*.json (gerado pelo D1) → docs/ux/baliza-ux.json (protótipo).

`carregar()` = seed (imutável, cacheada) + carteiras/teses adicionadas em runtime (services/estado: upload e
importar_processo). `carregar.cache_clear()` continua valendo (limpa só a seed).
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from baliza.config import DADOS, RAIZ
from baliza.contracts import Advogado, Carteira, Pessoa, Processo, Tese, risco_por_exito

SEED = DADOS / "seed"
UX = RAIZ / "docs" / "ux" / "baliza-ux.json"


def _do_prototipo() -> tuple[list[Carteira], list[Tese], list[Advogado]]:
    d = json.loads(UX.read_text(encoding="utf-8"))["dados_ficticios"]
    c = d["carteira"]
    teses = [Tese(**t) for t in d["teses"]]
    procs = []
    for p in d["processos"]:
        p = dict(p)
        parte = p.pop("parte_contraria", None)
        risco = p.pop("risco_comprador", None)
        procs.append(
            Processo(
                **{k: v for k, v in p.items() if k in Processo.model_fields},
                carteira_id=c["id"],
                departamento=p.get("area"),
                parte_contraria=Pessoa(nome=parte) if parte else None,
                empresa=Pessoa(nome=c["empresa_alvo"], tipo="empresa"),
                risco_comprador=risco if risco in ("alto", "medio", "baixo") else risco_por_exito(p.get("exito_baliza")),
            )
        )
    cart = Carteira(
        id=c["id"], nome=c["nome"], perfil=c["perfil"], empresa_alvo=Pessoa(nome=c["empresa_alvo"], tipo="empresa"),
        recebida_em=c.get("recebida_em"), data_corte=c.get("data_corte"), processos=procs,
    )
    return [cart], teses, []


@lru_cache
def _base() -> tuple[list[Carteira], list[Tese], list[Advogado]]:
    base = Path(os.environ["BALIZA_SEED_DIR"]) if os.environ.get("BALIZA_SEED_DIR") else SEED  # override p/ testes
    arq_c, arq_t, arq_a = base / "carteiras.json", base / "teses.json", base / "advogados.json"
    if arq_c.exists() and arq_t.exists():
        carteiras = [Carteira(**x) for x in json.loads(arq_c.read_text(encoding="utf-8"))]
        if os.environ.get("BALIZA_SEED_VAZIO", "").lower() in ("1", "true", "sim"):
            carteiras = []  # demo: começa sem carteiras/processos; mantém catálogo de teses (jurimetria) e advogados
        teses = [Tese(**x) for x in json.loads(arq_t.read_text(encoding="utf-8"))]
        advs = [Advogado(**x) for x in json.loads(arq_a.read_text(encoding="utf-8"))] if arq_a.exists() else []
        return carteiras, teses, advs
    return _do_prototipo()


def carregar() -> tuple[list[Carteira], list[Tese], list[Advogado]]:
    from baliza.services import estado

    cs, ts, advs = _base()
    extra_c, extra_t = estado.carteiras(), estado.teses()
    if not extra_c and not extra_t:
        return cs, ts, advs
    ids_c = {c.id for c in extra_c}
    ids_t = {t.id for t in ts}
    return ([c for c in cs if c.id not in ids_c] + extra_c, ts + [t for t in extra_t if t.id not in ids_t], advs)


carregar.cache_clear = _base.cache_clear  # type: ignore[attr-defined]

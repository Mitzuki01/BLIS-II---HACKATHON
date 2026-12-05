"""Textos e formato de saída de alertas (Rec. CNJ 159/2024, Anexo A) e rastreio — comuns a memory e Neo4j."""
from __future__ import annotations

from typing import Iterable, Optional

from baliza.contracts import Alerta
from baliza.graph import chaves as K

FONTE = "Recomendação CNJ 159/2024, Anexo A"
RESSALVA = "Indício para revisão, não prova de litigância abusiva."


def _brl(v: float) -> str:
    return f"R$ {v:,.0f}".replace(",", ".")


def _tese(tid: str) -> str:
    """Nome da tese para o advogado (o id é interno); cai no id se a tese não estiver no catálogo."""
    from baliza.services import seed

    return next((t.nome for t in seed.carregar()[1] if t.id == tid), tid)


def a6(escopo: str, chave: str, nome: str, tese: str, processos: list[str]) -> Alerta:
    return Alerta(
        id=f"rec159-A6:{escopo}:{chave}:{tese}", regra="rec159-A6", gravidade="media",
        titulo=f"Mesmo autor em {len(processos)} ações da tese {_tese(tese)}",
        descricao=(f"{FONTE}, item 6 (fracionamento de pretensões): {nome} é autor de {len(processos)} processos "
                   f"da tese {_tese(tese)}. {RESSALVA}"),
        processos=sorted(processos), entidades=[K.gid("Pessoa", chave), K.gid("Tese", tese)])


def a7(escopo: str, h: str, oab: str, resumo: Optional[str], autores: int, processos: list[str]) -> Alerta:
    trecho = (resumo or "")[:120]
    return Alerta(
        id=f"rec159-A7:{escopo}:{h}:{oab}", regra="rec159-A7", gravidade="alta",
        titulo=f"Petição com texto idêntico em {len(processos)} ações de {autores} autores",
        descricao=(f"{FONTE}, item 7 (petições padronizadas): {len(processos)} processos de {autores} autores "
                   f"diferentes, com o mesmo patrono ({oab}), trazem o mesmo texto: \"{trecho}\". {RESSALVA}"),
        processos=sorted(processos), entidades=[K.gid("Advogado", oab)])


def a13(escopo: str, oab: str, nome: str, tese: str, autores: int, comarcas: list[str], tribunais: list[str],
        processos: list[str]) -> Alerta:
    uf = K.uf_oab(oab)
    ufs_trib = {K.uf_tribunal(t) for t in tribunais} - {None}
    fora = f" Inscrição OAB/{uf} atuando em {', '.join(tribunais)} (fora da seccional)." if uf and ufs_trib and uf not in ufs_trib else ""
    com = f" Comarcas: {', '.join(comarcas)}." if comarcas else ""
    return Alerta(
        id=f"rec159-A13:{escopo}:{oab}:{tese}", regra="rec159-A13", gravidade="alta",
        titulo=f"{nome} ({oab}) representa {autores} autores na tese {_tese(tese)}",
        descricao=(f"{FONTE}, item 13 (concentração de ações em um mesmo patrono): o advogado adverso {nome} "
                   f"(OAB {oab}) representa {autores} autores distintos em {len(processos)} processos da tese "
                   f"{_tese(tese)}.{com}{fora} {RESSALVA}"),
        processos=sorted(processos), entidades=[K.gid("Advogado", oab), K.gid("Tese", tese)])


def a16(escopo: str, tese: str, media: float, sigma: float, fora: list[tuple[str, float]]) -> Alerta:
    lista = "; ".join(f"{pid}: {_brl(v)}" for pid, v in sorted(fora, key=lambda x: -x[1]))
    return Alerta(
        id=f"rec159-A16:{escopo}:{tese}", regra="rec159-A16", gravidade="baixa",
        titulo=(f"{len(fora)} {'valor da causa atípico' if len(fora) == 1 else 'valores da causa atípicos'} "
                f"na tese {_tese(tese)}"),
        descricao=(f"{FONTE}, item 16 (valor da causa desproporcional): acima da média da tese mais dois "
                   f"desvios-padrão (média {_brl(media)}; desvio-padrão {_brl(sigma)}). {lista}. "
                   f"Valor da causa é referência, não perda esperada. {RESSALVA}"),
        processos=sorted(pid for pid, _ in fora), entidades=[K.gid("Tese", tese)])


_GRAV = {"alta": 0, "media": 1, "baixa": 2}


def ordenar(als: list[Alerta]) -> list[Alerta]:
    return sorted(als, key=lambda a: (_GRAV[a.gravidade], -len(a.processos), a.id))


def formatar_rastreio(grupos: Iterable[dict]) -> list[dict]:
    """Entrada: {tipo, entidade:set, grupo, carteiras:{id:{id,nome,escritorio}}, processos:set}."""
    out = []
    for r in grupos:
        cs = sorted(r["carteiras"].values(), key=lambda c: c["id"])
        escs = sorted({c["escritorio"] for c in cs if c["escritorio"]})
        multi = len(escs) > 1
        out.append({
            "tipo": r["tipo"], "entidade": " / ".join(sorted(r["entidade"])), "nomes": sorted(r["entidade"]),
            "grupo": r["grupo"], "carteiras": cs, "processos": sorted(r["processos"]),
            "escritorios": escs, "multi_escritorio": multi,
            "destaque": (f"Mesmo {'grupo econômico (raiz ' + r['grupo'] + ')' if r['grupo'] else r['tipo'].lower()} "
                         f"em carteiras de {len(escs)} escritórios diferentes: {', '.join(escs)}.") if multi else None,
        })
    return sorted(out, key=lambda x: (not x["multi_escritorio"], -len(x["processos"]), x["entidade"]))

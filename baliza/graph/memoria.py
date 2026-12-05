"""Backend memory do grafo, rastreio e alertas (sem Neo4j). Mesma saída de baliza.graph.queries."""
from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Optional

from baliza.contracts import Alerta, ArestaGrafo, Carteira, Grafo, NoGrafo, Processo
from baliza.graph import chaves as K
from baliza.graph import textos
from baliza.services import seed


def _carteiras(carteira: Optional[str] = None) -> list[Carteira]:
    return [c for c in seed.carregar()[0] if carteira in (None, c.id)]


# ---------------------------------------------------------------- grafo 3D
def grafo(carteira: Optional[str] = None, foco: Optional[str] = None, limite: int = 600) -> Grafo:
    g = Grafo()
    vistos: set[str] = set()
    arestas: set[tuple[str, str, str]] = set()
    teses = {t.id: t for t in seed.carregar()[1]}

    def no(tipo, chave, rot, **props):
        i = K.gid(tipo, chave)
        if i not in vistos:
            vistos.add(i)
            g.nos.append(NoGrafo(id=i, tipo=tipo, rotulo=rot, props=props))
        return i

    def ar(o, d, tipo, **props):
        if (o, d, tipo) not in arestas:
            arestas.add((o, d, tipo))
            g.arestas.append(ArestaGrafo(origem=o, destino=d, tipo=tipo, props=props))

    def empresa(e):
        ie = no("Empresa", K.chave_empresa(e), e.nome, cnpj=e.documento)
        raiz = K.raiz_cnpj(e.documento)
        if raiz:
            ar(ie, no("GrupoEconomico", raiz, f"Grupo {raiz}", raiz=raiz), "DO_GRUPO")
        return ie

    for c in _carteiras(carteira):
        ic = no("Carteira", c.id, c.nome, perfil=c.perfil, processos=len(c.processos))
        if c.escritorio_origem:
            ar(ic, no("Escritorio", c.escritorio_origem.nome, c.escritorio_origem.nome), "ORIGINOU_DE")
        if c.empresa_alvo:
            ar(ic, empresa(c.empresa_alvo), "ALVO")
        for p in sorted(c.processos, key=lambda p: -(p.valor_causa or 0))[:limite]:
            ip = K.gid_processo(p.id, c.id)
            no("Processo", ip.split(":", 1)[1], p.id, risco=p.risco_comprador, valor_causa=p.valor_causa, exito=p.exito_baliza,
                    diverge=p.diverge, tese=p.tese, departamento=p.departamento, comarca=p.comarca, carteira=c.id)
            ar(ip, ic, "NA_CARTEIRA")
            if p.empresa:
                ar(empresa(p.empresa), ip, "PARTE_EM", polo=K.polos(p)[0])
            if p.tese:
                t = teses.get(p.tese)
                it = no("Tese", p.tese, t.nome if t else p.tese)
                ar(ip, it, "SOBRE_TESE")
                if t and t.area:
                    ar(it, no("Departamento", t.area, t.area), "DO_DEPARTAMENTO")
            if p.departamento:
                ar(ip, no("Departamento", p.departamento, p.departamento), "DO_DEPARTAMENTO")
            if p.advogado_adverso:
                a = p.advogado_adverso
                ar(no("Advogado", K.chave_advogado(a), a.nome, oab=a.oab, interno=False), ip, "REPRESENTA")
    for al in alertas(carteira):
        ia = no("Alerta", al.id, al.titulo, regra=al.regra, gravidade=al.gravidade)
        for pid in al.processos:
            if K.gid("Processo", pid) in vistos:
                ar(ia, K.gid("Processo", pid), "ENVOLVE")
        for ent in al.entidades:
            if ent in vistos:
                ar(ia, ent, "ENVOLVE")
    if foco:
        g = _vizinhanca(g, foco, saltos=2)
    return g


_HUBS = {"Carteira", "Departamento"}


def _vizinhanca(g: Grafo, foco: str, saltos: int = 2) -> Grafo:
    f, fd = K.norm(foco), K.digitos(foco)
    alvo = {n.id for n in g.nos
            if n.id == foco or n.id.split(":", 1)[1] == foco or f and f in K.norm(n.rotulo)
            or (n.tipo == "Processo" and len(fd) == 20 and K.digitos(n.id) == fd)}
    tipo = {n.id: n.tipo for n in g.nos}
    viz, fronteira = set(alvo), set(alvo)
    for salto in range(saltos):
        # hubs (carteira, departamento) não servem de passagem: mesmo corte do Neo4j (queries._HUB)
        exp = fronteira if salto == 0 else {i for i in fronteira if tipo.get(i) not in _HUBS}
        novos = ({a.destino for a in g.arestas if a.origem in exp} | {a.origem for a in g.arestas if a.destino in exp}) - viz
        viz |= novos
        fronteira = novos
    return Grafo(nos=[n for n in g.nos if n.id in viz],
                 arestas=[a for a in g.arestas if a.origem in viz and a.destino in viz])


# ---------------------------------------------------------------- rastreio entre carteiras
def rastrear(consulta: str) -> list[dict]:
    d, q = K.digitos(consulta), K.norm(consulta)
    oab = K.alnum(consulta)
    grupos: dict[tuple, dict] = {}

    def acha(chave, tipo, entidade, grupo, c: Carteira, p: Optional[Processo]):
        r = grupos.setdefault(chave, {"tipo": tipo, "entidade": set(), "grupo": grupo, "carteiras": {}, "processos": set()})
        r["entidade"].add(entidade)
        r["carteiras"][c.id] = {"id": c.id, "nome": c.nome,
                                "escritorio": c.escritorio_origem.nome if c.escritorio_origem else None}
        if p:
            r["processos"].add(p.id)

    def bate_empresa(e) -> Optional[str]:
        raiz = K.raiz_cnpj(e.documento)
        if len(d) >= 8 and len(d) != 11 and raiz and raiz == K.alnum(consulta)[:8]:
            return raiz
        if len(d) < 8 and q and q in K.norm(e.nome):
            return raiz or K.chave_empresa(e)
        return None

    for c in _carteiras():
        if c.empresa_alvo and (gr := bate_empresa(c.empresa_alvo)):
            acha(("Empresa", gr), "Empresa", c.empresa_alvo.nome, K.raiz_cnpj(c.empresa_alvo.documento), c, None)
        for p in c.processos:
            if p.empresa and (gr := bate_empresa(p.empresa)):
                acha(("Empresa", gr), "Empresa", p.empresa.nome, K.raiz_cnpj(p.empresa.documento), c, p)
            pc = p.parte_contraria
            if pc and ((len(d) >= 8 and K.alnum(pc.documento) == d) or (len(d) < 8 and q and q in K.norm(pc.nome))):
                acha(("Pessoa", K.chave_pessoa(pc)), "Pessoa", pc.nome, None, c, p)
            a = p.advogado_adverso
            if a and ((a.oab and K.alnum(a.oab) == oab) or (len(d) < 8 and q and q in K.norm(a.nome))):
                acha(("Advogado", K.chave_advogado(a)), "Advogado", f"{a.nome} (OAB {a.oab})" if a.oab else a.nome, None, c, p)
    return textos.formatar_rastreio(grupos.values())


# ---------------------------------------------------------------- alertas Rec. CNJ 159/2024
def alertas(carteira: Optional[str] = None) -> list[Alerta]:
    # o mesmo CNJ em duas carteiras é um processo só (como o nó único do Neo4j): conta uma vez
    vistos: dict[str, Processo] = {}
    for c in _carteiras(carteira):
        for p in c.processos:
            vistos.setdefault(K.chave_processo(p.id, c.id), p)
    ps = list(vistos.values())
    escopo = carteira or "todas"
    out: list[Alerta] = []

    def autor(p: Processo) -> Optional[str]:
        pc = p.parte_contraria
        return K.chave_pessoa(pc) if pc and K.polos(p)[1] == "ativo" and not K.ente_publico(pc.nome) else None

    # A6: mesmo autor, ≥3 processos da mesma tese
    g6 = defaultdict(list)
    for p in ps:
        if autor(p) and p.tese:
            g6[(autor(p), p.tese)].append(p)
    for (ch, tese), lst in g6.items():
        if len(lst) >= K.A6_MIN_PROCESSOS:
            out.append(textos.a6(escopo, ch, lst[0].parte_contraria.nome, tese, [p.id for p in lst]))

    # A7: mesmo texto de resumo, mesmo patrono, autores diferentes
    g7 = defaultdict(list)
    for p in ps:
        h = K.hash_resumo(p.resumo)
        if h and p.advogado_adverso:
            g7[(h, K.chave_advogado(p.advogado_adverso))].append(p)
    for (h, oab), lst in g7.items():
        autores = {autor(p) for p in lst if autor(p)}
        if len(lst) >= K.A7_MIN_PROCESSOS and len(autores) >= K.A7_MIN_PROCESSOS:
            out.append(textos.a7(escopo, h, oab, lst[0].resumo, len(autores), [p.id for p in lst]))

    # A13: mesmo advogado adverso, ≥8 autores distintos na mesma tese
    g13 = defaultdict(list)
    for p in ps:
        if p.advogado_adverso and p.tese:
            g13[(K.chave_advogado(p.advogado_adverso), p.tese)].append(p)
    for (oab, tese), lst in g13.items():
        autores = {autor(p) for p in lst if autor(p)}
        if len(autores) >= K.A13_MIN_AUTORES:
            out.append(textos.a13(escopo, oab, lst[0].advogado_adverso.nome, tese, len(autores),
                                  sorted({p.comarca for p in lst if p.comarca}),
                                  sorted({p.tribunal for p in lst if p.tribunal}), [p.id for p in lst]))

    # A16: valor da causa > média + 2σ dentro da tese
    g16 = defaultdict(list)
    for p in ps:
        if p.tese and p.valor_causa is not None:
            g16[p.tese].append(p)
    for tese, lst in g16.items():
        if len(lst) < K.A16_MIN_AMOSTRA:
            continue
        vs = [p.valor_causa for p in lst]
        m, s = statistics.fmean(vs), statistics.pstdev(vs)
        fora = [p for p in lst if s > 0 and p.valor_causa > m + 2 * s]
        if fora:
            out.append(textos.a16(escopo, tese, m, s, [(p.id, p.valor_causa) for p in fora]))
    return textos.ordenar(out)

"""Pipeline de extração: leitura → OCR → regras → confiança → IA → classificação → estimativa.

`processar(entradas, carteira_id, on_evento)` devolve list[Processo] e emite EventoJob a cada etapa.
Avaliação do escritório anterior é copiada como veio. Sem jurimetria → nao_estimavel com motivo.
"""
from __future__ import annotations

import re
import uuid
from typing import Any, Callable, Optional

from baliza import config
from baliza.contracts import (
    AdvogadoBruto, Andamento, Campo, EventoJob, Pessoa, Processo, ProcessoBruto, Tese, risco_por_exito,
)
from baliza.ingest import classificacao, llm, regras
from baliza.ingest.ocr import Documento, Pagina, ler_documento

CAMPOS_ESSENCIAIS = ["cnj", "valor_causa", "autor", "reu", "vara", "comarca"]
CAMPOS_IA = ["cnj", "valor_causa", "autor", "reu", "vara", "comarca", "oab"]
ROTULO = {"cnj": "Número CNJ", "valor_causa": "Valor da causa", "autor": "Autor", "reu": "Réu", "vara": "Vara",
          "comarca": "Comarca", "oab": "OAB", "departamento": "Departamento"}


def _lacuna(campo: str, detalhe: str = "não encontrado nos documentos") -> str:
    return f"{ROTULO.get(campo, campo)}: {detalhe}"

# TR dos TJs (J=8) → sigla
_TJ = {
    "01": "TJAC", "02": "TJAL", "03": "TJAP", "04": "TJAM", "05": "TJBA", "06": "TJCE", "07": "TJDFT", "08": "TJES",
    "09": "TJGO", "10": "TJMA", "11": "TJMT", "12": "TJMS", "13": "TJMG", "14": "TJPA", "15": "TJPB", "16": "TJPR",
    "17": "TJPE", "18": "TJPI", "19": "TJRJ", "20": "TJRN", "21": "TJRS", "22": "TJRO", "23": "TJRR", "24": "TJSC",
    "25": "TJSE", "26": "TJSP", "27": "TJTO",
}

_EMPRESA = re.compile(r"\b(s\.?\s?a\.?|ltda\.?|eireli|me|epp|s/a|banco|bank|companhia|cia\.?)\b", re.I)


def tribunal_por_cnj(cnj: Optional[str]) -> Optional[str]:
    d = re.sub(r"\D", "", cnj or "")
    if len(d) != 20:
        return None
    j, tr = d[13], d[14:16]
    if j == "8":
        return _TJ.get(tr)
    if j == "5":
        return f"TRT{int(tr)}" if tr != "00" else "TST"
    if j == "4":
        return f"TRF{int(tr)}"
    return None


def exito_por_jurimetria(t: Tese) -> Optional[int]:
    """Êxito da empresa ré ≈ improcedente% + parcial%/2, arredondado a múltiplos de 5."""
    j = t.jurimetria
    if j is None:
        return None
    tot = (j.procedente + j.parcial + j.improcedente) or 100
    bruto = (j.improcedente + j.parcial / 2) * 100 / tot
    return int(max(0, min(100, 5 * round(bruto / 5))))


def _exito_pct(procedente: float, parcial: float, improcedente: float) -> float:
    tot = (procedente + parcial + improcedente) or 100
    return (improcedente + parcial / 2) * 100 / tot


def _arred5(x: float) -> int:
    return int(max(0, min(100, 5 * round(x / 5))))


def jurimetria_departamento(dep: Optional[str], catalogo: list[Tese]) -> Optional[tuple[int, int, int]]:
    """Êxito do departamento = média dos êxitos das teses do catálogo daquele departamento, ponderada pelo
    nº de casos de cada uma. Devolve (êxito, casos, nº de teses) ou None. Só usa jurimetria já existente."""
    if not dep:
        return None
    ts = [t for t in catalogo if t.area == dep and t.jurimetria and t.jurimetria.casos > 0 and not t.nova]
    if not ts:
        return None
    n = sum(t.jurimetria.casos for t in ts)
    media = sum(_exito_pct(t.jurimetria.procedente, t.jurimetria.parcial, t.jurimetria.improcedente)
                * t.jurimetria.casos for t in ts) / n
    return _arred5(media), n, len(ts)


_BASALTU: Optional[list[dict]] = None


def _cache_basaltu() -> list[dict]:
    """Cache local do Basaltu (data/seed/enriquecimento_basaltu.json). Nenhuma chamada nova na ingestão."""
    global _BASALTU
    if _BASALTU is None:
        _BASALTU = []
        try:
            import json

            with open(config.DADOS / "seed" / "enriquecimento_basaltu.json", encoding="utf-8") as f:
                dados = json.load(f)
            for tid, e in (dados or {}).items():
                jr = (e or {}).get("jurimetria_real") or {}
                tpu = jr.get("assunto_tpu") or {}
                if jr.get("casos") and tpu and None not in (jr.get("procedente"), jr.get("parcial"), jr.get("improcedente")):
                    _BASALTU.append({"tese": tid, "jr": jr, "codigo": tpu.get("codigo"),
                                     "nomes": {regras.sem_acento(x).lower().strip() for x in (tpu.get("nome"), tpu.get("termo")) if x}})
        except Exception:
            _BASALTU = []
    return _BASALTU


def exito_basaltu(pb: ProcessoBruto) -> Optional[tuple[int, int, str]]:
    """Êxito pelo assunto TPU do processo no cache do Basaltu: (êxito, casos, rótulo do assunto) ou None."""
    for a in pb.assuntos:
        nome = regras.sem_acento(a.nome or "").lower().strip()
        for e in _cache_basaltu():
            if (a.codigo is not None and a.codigo == e["codigo"]) or (nome and nome in e["nomes"]):
                jr = e["jr"]
                ex = _arred5(_exito_pct(jr["procedente"], jr["parcial"], jr["improcedente"]))
                return ex, int(jr["casos"]), f"{jr['assunto_tpu'].get('nome')} (TPU {e['codigo']})"
    return None


_AVAL = {"remota": "baixo", "possivel": "medio", "provavel": "alto"}


def _risco_avaliacao(av: Optional[str]) -> Optional[str]:
    if not av:
        return None
    a = regras.sem_acento(av).lower()
    for k, r in _AVAL.items():
        if k in a:
            return r
    m = re.search(r"(\d{1,3})\s*%", a)  # percentual de perda
    if m:
        p = int(m.group(1))
        return "alto" if p > 65 else "baixo" if p < 45 else "medio"
    return None


def _eh_empresa(nome: Optional[str]) -> bool:
    return bool(nome and _EMPRESA.search(nome))


def _campo_bruto(valor: Any, fonte: str, conf: float = 0.9) -> Campo:
    origem = {"planilha": "planilha", "seed": "seed"}.get(fonte, "api")
    return Campo(valor=valor, confianca=conf, origem=origem, fonte=fonte)


def _juntar_bruto(campos: dict[str, Campo], pb: ProcessoBruto) -> None:
    """Combina o que veio estruturado (planilha/API) com o extraído dos autos. Divergência derruba a confiança."""
    estrut: dict[str, Any] = {}
    if pb.cnj and regras.cnj_valido(pb.cnj):
        estrut["cnj"] = regras.cnj_formatar(pb.cnj)
    if pb.valor_causa is not None:
        estrut["valor_causa"] = float(pb.valor_causa)
    if pb.comarca:
        estrut["comarca"] = pb.comarca
    if pb.orgao_julgador:
        estrut["vara"] = pb.orgao_julgador
    for p in pb.partes:
        estrut.setdefault("autor" if p.polo == "ativo" else "reu", p.nome)
    if pb.proximo_prazo:  # registrado com a linha da planilha como fonte
        fonte = f"{pb.fonte}#L{pb.linha_planilha}" if pb.linha_planilha else pb.fonte
        campos["proximo_prazo"] = Campo(valor=pb.proximo_prazo.isoformat(), confianca=0.9,
                                        origem=_campo_bruto(None, pb.fonte).origem, fonte=fonte,
                                        trecho=pb.prazo_descricao)
    for k, v in estrut.items():
        atual = campos.get(k)
        if atual is None or atual.valor is None:
            campos[k] = _campo_bruto(v, pb.fonte)
            continue
        if k in ("cnj", "valor_causa"):
            igual = atual.valor == v if k == "cnj" else abs(float(atual.valor) - v) < 0.01
            if not igual:
                atual.confianca = round(atual.confianca * 0.5, 3)
                atual.trecho = (atual.trecho or "") + f" [diverge de {pb.fonte}: {v}]"


def _fmt(nome: str, v: Any) -> str:
    if nome == "valor_causa" and isinstance(v, (int, float)):
        return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(v)


def _mesmo(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 0.01
    return regras.sem_acento(str(a)).lower().strip() == regras.sem_acento(str(b)).lower().strip()


def _tratar_conflito(nome: str, cands: list[dict], campo: Optional[Campo], conf_regra: Optional[float]
                     ) -> tuple[Optional[Campo], str, bool]:
    """As regras acharam valores diferentes para `nome` no documento. Devolve (campo ajustado, aviso, revisar).

    A escolha da IA só passa do limiar se um cheque determinístico a corrobora: é o único candidato cujo valor por
    extenso confere com o numeral. Senão a confiança volta à da regra (< limiar) e o processo fica para revisão.
    Os dois (ou mais) candidatos ficam visíveis no aviso; nada é inventado."""
    vals = " vs ".join(f"{_fmt(nome, c['valor'])} ({c['fonte']})" for c in cands)
    paginas = {c["fonte"] for c in cands}
    titulo = ("conflito capa × corpo" if len(paginas) > 1 else "conflito no documento") if nome == "valor_causa" \
        else f"conflito no documento ({nome})"
    if campo is None or campo.valor is None:
        return campo, f"{titulo}: {vals} — nenhum valor confirmado; revisar", True
    quem = "IA" if campo.origem == "llm" else "regra"
    escolhido = _fmt(nome, campo.valor)
    if campo.origem == "llm":
        por_extenso = [c for c in cands if c.get("extenso")]
        if len(por_extenso) == 1 and _mesmo(por_extenso[0]["valor"], campo.valor):
            return campo, f"{titulo}: {vals} — IA escolheu {escolhido} (confere com o valor por extenso); revisar", False
    teto = conf_regra if conf_regra is not None else 0.5
    teto = min(teto, round(config.CONFIANCA_MIN - 0.01, 3))
    if campo.confianca > teto:
        campo = campo.model_copy(update={"confianca": teto})
    return campo, f"{titulo}: {vals} — {quem} escolheu {escolhido}; revisar", True


def processar(
    entradas: list[ProcessoBruto],
    carteira_id: str,
    on_evento: Optional[Callable[[EventoJob], None]] = None,
    job_id: Optional[str] = None,
    textract: Any = None,
    bedrock: Any = None,
    teses: Optional[list[Tese]] = None,
    teses_novas: Optional[list[Tese]] = None,
    usar_llm: bool = True,
) -> list[Processo]:
    """`textract`/`bedrock`: clientes boto3 injetáveis (testes). `teses_novas` (opcional) recebe as Tese(nova=True)."""
    job = job_id or f"job-{uuid.uuid4().hex[:8]}"
    total = max(1, len(entradas))
    catalogo = classificacao._catalogo() if teses is None else teses
    por_id = {t.id: t for t in catalogo}
    saida: list[Processo] = []

    def ev(etapa: str, msg: str, i: int, proc: Optional[str] = None, **kw):
        if on_evento:
            try:
                on_evento(EventoJob(job_id=job, etapa=etapa, processo=proc, mensagem=msg,
                                    progresso=round(min(1.0, i / total), 3), **kw))
            except Exception:
                pass

    for i, pb in enumerate(entradas):
        ref = pb.cnj or f"TMP-{i + 1}"
        ev("recebimento", f"recebido ({pb.fonte}, {len(pb.documentos)} documento(s))", i, ref, estado_ponto="recebido")
        avisos: list[str] = []

        # leitura + OCR
        docs: list[Documento] = []
        for d in pb.documentos:
            try:
                docs.append(ler_documento(d.caminho, textract=textract, nome=d.nome))
            except Exception as e:
                avisos.append(f"{d.nome}: não foi possível ler ({type(e).__name__})")
        paginas: list[tuple[str, Pagina]] = [(doc.id, p) for doc in docs for p in doc.paginas]
        ev("leitura", f"{len(docs)} documento(s), {len(paginas)} página(s)", i, ref, estado_ponto="em_analise")
        ocr = [p for _, p in paginas if p.origem == "ocr"]
        if ocr:
            ok = sum(1 for p in ocr if p.texto)
            ev("ocr", f"{len(ocr)} página(s) sem texto; OCR em {ok}", i, ref)
        for doc in docs:
            avisos.extend(doc.avisos)

        # regras + confiança
        ex = regras.extrair(paginas)
        campos = dict(ex.campos)
        _juntar_bruto(campos, pb)
        ev("extracao", "regras: " + ", ".join(f"{k}={v.confianca:.2f}" for k, v in campos.items()) or "nada", i, ref)
        conf_regra = {k: c.confianca for k, c in campos.items()}

        # IA para o que ficou abaixo do limiar
        lacunas: list[str] = []
        baixos = [k for k in CAMPOS_IA if campos.get(k) is None or campos[k].valor is None
                  or campos[k].confianca < config.CONFIANCA_MIN]
        texto_paginas = [(f"{d}#p{p.numero}", p.texto) for d, p in paginas]
        if usar_llm and baixos and any(t.strip() for _, t in texto_paginas):
            prio = sorted({pg for k in baixos for pg in ex.paginas_relevantes.get(k, [])})
            campos, lac, av = llm.completar(campos, baixos, texto_paginas, ex.falhas, client=bedrock, prioridade=prio)
            avisos.extend(av)
            ev("extracao", f"IA: {', '.join(baixos)}" + (f" · {av[0]}" if av else ""), i, ref)
        faltam = [k for k in CAMPOS_ESSENCIAIS if campos.get(k) is None or campos[k].valor is None]
        lacunas = [_lacuna(k) for k in faltam]

        # conflito entre candidatos detectado pelas regras: a IA não o apaga
        for k, cands in ex.conflitos.items():
            c, aviso, revisar = _tratar_conflito(k, cands, campos.get(k), conf_regra.get(k))
            if c is not None:
                campos[k] = c
            avisos.append(aviso)
            if revisar and k not in faltam:
                lacunas.append(_lacuna(k, "conflito no documento, revisar"))

        # classificação
        texto = "\n".join(p.texto for _, p in paginas)
        dep, tese_c = classificacao.classificar(pb, texto, client=bedrock, teses=catalogo, usar_llm=usar_llm)
        campos["departamento"], campos["tese"] = dep, tese_c
        tese_obj = por_id.get(tese_c.valor) if tese_c.valor else None
        if tese_c.valor and tese_obj is None:
            nome = (tese_c.trecho or "").removeprefix("nova:").strip() or tese_c.valor
            tese_obj = Tese(id=tese_c.valor, nome=nome[:1].upper() + nome[1:], area=dep.valor or "Outro", nova=True)
            por_id[tese_obj.id] = tese_obj
            if teses_novas is not None:
                teses_novas.append(tese_obj)
        if dep.valor is None:
            lacunas.append(_lacuna("departamento", "não classificado"))
        ev("classificacao", f"departamento={dep.valor} ({dep.confianca:.2f}) · tese={tese_c.valor}"
           + (" (nova)" if tese_obj and tese_obj.nova else ""), i, ref)

        # estimativa
        exito = exito_por_jurimetria(tese_obj) if tese_obj else None
        justificativa = (f"Jurimetria da tese '{tese_obj.nome}': êxito estimado {exito}% "
                         f"(improcedentes + metade das parciais)") if exito is not None else None
        msg_estimativa = None
        if exito is None:
            # estimativa hierárquica: tese sem jurimetria → assunto TPU no cache do Basaltu → departamento
            bas = exito_basaltu(pb)
            jdep = None if bas else jurimetria_departamento(dep.valor, catalogo)
            if bas:
                exito, casos, rotulo = bas
                justificativa = (f"Estimativa pelo assunto {rotulo} no Basaltu (cache local, {casos} casos); "
                                 "sem jurimetria da tese")
                campos["exito"] = Campo(valor=exito, confianca=0.6, origem="api", fonte="basaltu#cache",
                                        trecho=justificativa)
                msg_estimativa = f"Êxito estimado {exito}% pelo Basaltu, assunto {rotulo} (tese sem jurimetria própria)"
            elif jdep:
                exito, casos, n_teses = jdep
                justificativa = (f"Estimativa pelo departamento {dep.valor} (média de {casos} casos de {n_teses} "
                                 f"tese(s)); sem jurimetria da tese")
                campos["exito"] = Campo(valor=exito, confianca=0.4, origem="regra",
                                        fonte=f"departamento#{dep.valor}", trecho=justificativa)
                msg_estimativa = (f"Êxito estimado {exito}% pelo departamento {dep.valor} "
                                  "(tese sem jurimetria própria)")
            if exito is not None:
                avisos.append(justificativa)
                lacunas.append("Êxito: estimado sem jurimetria da tese, revisar")
        risco = risco_por_exito(exito)
        motivo = None
        if exito is None:
            motivo = "tese nova, sem jurimetria" if tese_obj and tese_obj.nova else "tese sem jurimetria"
        r_adv = _risco_avaliacao(pb.avaliacao_advogado)
        diverge = bool(r_adv and risco != "nao_estimavel" and r_adv != risco)
        ordem = {"baixo": 0, "medio": 1, "alto": 2}
        sentido = None
        if diverge:
            sentido = "mais risco" if ordem[risco] > ordem[r_adv] else "menos risco"

        # montagem
        v = lambda k: campos[k].valor if k in campos else None  # noqa: E731
        cnj = v("cnj")
        autor, reu = v("autor"), v("reu")
        if _eh_empresa(autor) and not _eh_empresa(reu):
            empresa, contraria, polo = autor, reu, "Autora"
        else:
            empresa, contraria, polo = reu, autor, "Ré"
        oab = v("oab")
        oab1 = oab[0] if isinstance(oab, list) and oab else oab
        adv = None
        if pb.advogados:
            adv = next((a for a in pb.advogados if a.polo != ("passivo" if polo == "Ré" else "ativo")), pb.advogados[0])
        elif oab1:
            adv = AdvogadoBruto(nome=f"Advogado OAB {oab1}", oab=oab1)

        proc = Processo(
            id=cnj or ref,
            carteira_id=carteira_id,
            tese=tese_obj.id if tese_obj else None,
            departamento=dep.valor,
            area=dep.valor,
            tribunal=pb.tribunal or tribunal_por_cnj(cnj),
            comarca=v("comarca"),
            vara=v("vara"),
            parte_contraria=Pessoa(nome=contraria, tipo="empresa" if _eh_empresa(contraria) else "pessoa") if contraria else None,
            empresa=Pessoa(nome=empresa, tipo="empresa") if empresa else None,
            polo_empresa=polo if empresa else None,
            advogado_adverso=adv,
            distribuicao=pb.data_ajuizamento,
            fase=pb.fase or v("fase"),
            valor_causa=v("valor_causa"),
            proximo_prazo=pb.proximo_prazo,  # como veio da fonte; não calculamos prazo processual
            prazo_descricao=pb.prazo_descricao,
            avaliacao_advogado=pb.avaliacao_advogado,  # como veio, sem conversão
            exito_baliza=exito,
            risco_comprador=risco,
            diverge=diverge,
            sentido_divergencia=sentido,
            nao_estimavel_motivo=motivo,
            documentos=[d.id for d in docs],
            andamento=[Andamento(data=m.data, evento=m.nome) for m in pb.movimentos],
            justificativa=justificativa,
            campos=campos,
            lacunas=sorted(set(lacunas)),
            avisos=list(dict.fromkeys(avisos)),
        )
        saida.append(proc)
        estado = "estimado" if exito is not None else "nao_estimavel"
        ev("estimativa", (f"{msg_estimativa} · " if msg_estimativa else "") + f"risco {risco}"
           + (f" · {motivo}" if motivo else "") + (f" · avisos: {len(avisos)}" if avisos else ""),
           i + 1, proc.id, estado_ponto=estado, risco=risco)

    saida = _mesclar_por_cnj(saida)
    ev("fim", f"{len(saida)} processo(s) processado(s)", total)
    return saida


def _mesclar_por_cnj(procs: list[Processo]) -> list[Processo]:
    """Mesmo CNJ vindo de PDF e de planilha vira um processo só: o lido dos autos é a base; da planilha entram a
    avaliação do escritório anterior, o próximo prazo e a fase (com a fonte da linha), e a divergência é recalculada."""
    chave = lambda p: re.sub(r"\D", "", p.id or "")  # noqa: E731
    grupos: dict[str, list[Processo]] = {}
    ordem: list[str] = []
    for p in procs:
        k = chave(p)
        if len(k) != 20:
            k = f"__{id(p)}"
        if k not in grupos:
            ordem.append(k)
        grupos.setdefault(k, []).append(p)
    out: list[Processo] = []
    for k in ordem:
        g = grupos[k]
        if len(g) == 1:
            out.append(g[0])
            continue
        base = max(g, key=lambda p: (len(p.documentos), len(p.campos)))
        for o in g:
            if o is base:
                continue
            upd: dict[str, Any] = {}
            for f in ("avaliacao_advogado", "proximo_prazo", "prazo_descricao", "fase", "valor_causa", "comarca", "vara"):
                if getattr(base, f, None) in (None, "") and getattr(o, f, None) not in (None, ""):
                    upd[f] = getattr(o, f)
            campos = dict(base.campos)
            for ck, cv in o.campos.items():
                campos.setdefault(ck, cv)
            upd["campos"] = campos
            base = base.model_copy(update=upd)
        r_adv = _risco_avaliacao(base.avaliacao_advogado)
        risco = base.risco_comprador
        diverge = bool(r_adv and risco not in (None, "nao_estimavel") and r_adv != risco)
        ordem_r = {"baixo": 0, "medio": 1, "alto": 2}
        sentido = ("mais risco" if ordem_r[risco] > ordem_r[r_adv] else "menos risco") if diverge else None
        lac = [x for x in base.lacunas if not (base.avaliacao_advogado and "avalia" in x.lower())]
        out.append(base.model_copy(update={"diverge": diverge, "sentido_divergencia": sentido, "lacunas": lac}))
    return out

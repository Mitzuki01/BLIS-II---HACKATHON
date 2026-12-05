"""Gera as seeds da demo (issue #2): data/seed/{carteiras,teses,advogados}.json.

    python -m scripts.seed.gerar

Determinístico (random.seed(42)). Tudo fictício: nomes, CPFs/CNPJs, OABs e CNJs.
- Carteira A (alfa-2026-12): converte docs/ux/baliza-ux.json · dados_ficticios (128 processos, 11 teses),
  mantendo exito_baliza/risco do protótipo; acrescenta advogado adverso e proveniência (`campos`).
- Carteira B (beta-2026-11): 40 processos com padrões plantados: rastreio (filial Campinas, raiz 11222333),
  Rec. CNJ 159 item 13 (MG999001, 12 autores, mesma tese e resumo) e item 6 (J. R. Fracionado, 4 processos).
- 8 advogados do escritório comprador com histórico gerado a partir da jurimetria + habilidade oculta.
"""
from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from pathlib import Path

from baliza.contracts import (
    Advogado, AdvogadoBruto, Andamento, Campo, Carteira, CasoHistorico, Escritorio, Julgado, Jurimetria, Pessoa,
    Processo, Tese, risco_por_exito,
)

RAIZ = Path(__file__).resolve().parents[2]
UX = RAIZ / "docs" / "ux" / "baliza-ux.json"
SAIDA = RAIZ / "data" / "seed"

ALFA = Pessoa(nome="Alfa Distribuidora S.A.", documento="11222333000181", tipo="empresa")
FILIAL = Pessoa(nome="Alfa Distribuidora Filial Campinas", documento="11222333000262", tipo="empresa")
BETA = Pessoa(nome="Beta Varejo S.A.", documento="44555666000177", tipo="empresa")

# ---------------------------------------------------------------- tese nova (Desportivo)
RESCISAO_ATLETA = Tese(
    id="rescisao-atleta", nome="Rescisão de contrato de atleta profissional", area="Desportivo", tribunal="TRT-2",
    resumo="Atleta pede rescisão indireta por salários e direito de imagem atrasados e a cláusula compensatória.",
    jurimetria=Jurimetria(casos=184, procedente=44, parcial=31, improcedente=25, meses=14,
                          condenacao="R$ 210 mil", camaras="3ª e 8ª Turmas do TRT-2"),
    julgados=[
        Julgado(orgao="TST · 2025 · turma", sentido="contra",
                texto="Atraso de salário por três meses autoriza a rescisão indireta do contrato desportivo.",
                peso="Alto · mesma tese"),
        Julgado(orgao="TRT-2 · 2024 · turma", sentido="favor",
                texto="Direito de imagem pago por contrato civil autônomo não integra a remuneração.",
                peso="Médio · depende de prova"),
    ],
    pro=["Contrato de imagem separado e registrado."],
    contra=["Extratos mostram atraso de salário acima de 90 dias."],
    falta=["Contrato especial de trabalho desportivo registrado na federação."],
)

# ---------------------------------------------------------------- nomes fictícios
ADV_ADVERSOS_A = [
    ("Dr. Paulo Henrique Arantes", "SP201113"), ("Dra. Marina Coelho Prado", "SP202274"),
    ("Dr. Renato Farias Lobo", "SP203385"), ("Dra. Sílvia Antunes Reis", "SP204496"),
    ("Dr. Otávio Mendes Guerra", "SP205507"), ("Dra. Lúcia Barreto Siqueira", "SP206618"),
    ("Dr. Caio Nogueira Brandão", "SP207729"), ("Dra. Tereza Pimentel Rocha", "SP208830"),
    ("Dr. Gustavo Leal Monteiro", "SP209941"), ("Dra. Helena Duarte Vasconcelos", "SP210152"),
    ("Dr. Rodrigo Teles Fontana", "SP211263"), ("Dra. Bianca Moraes Quintela", "SP212374"),
    ("Dr. André Lacerda Paiva", "SP213485"), ("Dra. Vanessa Rangel Cardoso", "SP214596"),
    ("Dr. Leonardo Bastos Alencar", "SP215607"),
]
ADV_ADVERSOS_B = [
    ("Dr. Sérgio Valadares Pinto", "SP301118"), ("Dra. Camila Rezende Furtado", "SP302229"),
    ("Dr. Eduardo Simões Barros", "SP303330"), ("Dra. Patrícia Gouveia Lins", "SP304441"),
    ("Dr. Fernando Aguiar Costa", "SP305552"), ("Dra. Juliana Matos Ribeiro", "SP306663"),
    ("Dr. Ricardo Pacheco Neves", "SP307774"), ("Dra. Aline Falcão Moreira", "SP308885"),
]
REPETIDO = AdvogadoBruto(nome="Dr. Fictício Repetido", oab="MG999001", polo="ativo")
NOMES = ["Marcos", "Juliana", "Roberto", "Fernanda", "Ricardo", "Patrícia", "Carlos", "Aline", "Eduardo", "Beatriz",
         "Thiago", "Larissa", "Rafael", "Camila", "Diego", "Renata", "Vinícius", "Tatiane", "Felipe", "Priscila",
         "Leandro", "Natália", "Gabriel", "Débora", "Murilo", "Simone", "Igor", "Viviane", "Alexandre", "Cristina"]
SOBRENOMES = ["Vieira", "Lopes", "Azevedo", "Carvalho", "Teixeira", "Barbosa", "Correia", "Cunha", "Dias", "Freitas",
              "Macedo", "Moreira", "Nascimento", "Pires", "Ramos", "Rezende", "Sales", "Tavares", "Xavier", "Pacheco"]
COMARCAS_SP = ["São Paulo", "Campinas", "Ribeirão Preto", "Sorocaba", "Jundiaí", "Piracicaba", "Bauru",
               "Santos", "São José dos Campos", "Limeira", "Americana", "Indaiatuba", "Franca", "Marília"]
FASES = ["Conhecimento · antes da sentença", "Conhecimento · instrução", "Sentença publicada",
         "Recurso no tribunal", "Cumprimento de sentença"]
AVALIACOES = ["Remota", "Possível", "Possível", "Provável", None]

# ---------------------------------------------------------------- utilitários
def cnj(seq: int, ano: int, j: int, tr: int, origem: int) -> str:
    """CNJ fictício com dígito verificador válido (mod 97, Res. CNJ 65/2008)."""
    n = f"{seq:07d}"
    base = int(f"{n}{ano}{j}{tr:02d}{origem:04d}00")
    dv = 98 - base % 97
    return f"{n}-{dv:02d}.{ano}.{j}.{tr:02d}.{origem:04d}"


def doc_id(pid: str, sufixo: str) -> str:
    return "doc-" + hashlib.sha1(f"{pid}:{sufixo}".encode()).hexdigest()[:8]


def brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def palavras(s: str, n: int = 25) -> str:
    w = s.split()
    return " ".join(w[:n])


def conf(a: float, b: float) -> float:
    return round(random.uniform(a, b), 2)


def campos_de(p: Processo, linha: int) -> tuple[dict[str, Campo], list[str]]:
    """4–6 campos com proveniência variada + lacunas plausíveis."""
    ini, cont = doc_id(p.id, "inicial"), doc_id(p.id, "contestacao")
    c: dict[str, Campo] = {}
    lac: list[str] = []
    # valor da causa
    if random.random() < 0.7:
        c["valor_causa"] = Campo(valor=p.valor_causa, confianca=1.0, origem="planilha", fonte=f"planilha#L{linha}",
                                 trecho=f"Valor da causa: {brl(p.valor_causa or 0)}")
    else:
        c["valor_causa"] = Campo(valor=p.valor_causa, confianca=conf(0.7, 0.95), origem="ocr", fonte=f"{ini}#p1",
                                 trecho=f"Dá-se à causa o valor de {brl(p.valor_causa or 0)} para efeitos fiscais.")
    # parte contrária
    nome = p.parte_contraria.nome if p.parte_contraria else None
    o = random.choice(["texto", "texto", "ocr", "planilha"])
    if o == "planilha":
        c["parte_contraria"] = Campo(valor=nome, confianca=1.0, origem="planilha", fonte=f"planilha#L{linha}",
                                     trecho=f"Parte contrária: {nome}")
    else:
        c["parte_contraria"] = Campo(valor=nome, confianca=conf(0.9, 0.99) if o == "texto" else conf(0.7, 0.92),
                                     origem=o, fonte=f"{ini}#p1",
                                     trecho=f"{nome}, já qualificado nos autos, vem propor a presente ação em face da ré.")
    # tese
    if random.random() < 0.6:
        c["tese"] = Campo(valor=p.tese, confianca=conf(0.6, 0.8), origem="llm", fonte=f"{ini}#p{random.randint(2, 4)}",
                          trecho=palavras(p.resumo or "", 25))
    else:
        c["tese"] = Campo(valor=p.tese, confianca=conf(0.85, 0.95), origem="regra", fonte=f"{ini}#p2",
                          trecho=palavras(p.resumo or "", 18))
    # departamento (derivado da tese)
    c["departamento"] = Campo(valor=p.departamento, confianca=conf(0.9, 1.0), origem="regra",
                              fonte=f"planilha#L{linha}", trecho=f"Área: {p.departamento}")
    # fase (opcional)
    if random.random() < 0.7:
        if random.random() < 0.5:
            c["fase"] = Campo(valor=p.fase, confianca=1.0, origem="planilha", fonte=f"planilha#L{linha}",
                              trecho=f"Fase: {p.fase}")
        else:
            ult = p.andamento[-1].evento if p.andamento else p.fase
            c["fase"] = Campo(valor=p.fase, confianca=conf(0.75, 0.9), origem="texto", fonte=f"{cont}#p1",
                              trecho=f"Último andamento: {ult}")
    # avaliação do escritório anterior (como veio)
    if p.avaliacao_advogado:
        if random.random() < 0.6 or len(c) < 4:
            c["avaliacao_advogado"] = Campo(valor=p.avaliacao_advogado, confianca=1.0, origem="planilha",
                                            fonte=f"planilha#L{linha}",
                                            trecho=f"Prognóstico do escritório: {p.avaliacao_advogado}")
    else:
        lac.append("Sem avaliação do escritório anterior: coluna de prognóstico vazia na planilha")
    # não estimável: o motivo já vem em nao_estimavel_motivo (não repetir como lacuna)
    if random.random() < 0.12:
        lac.append(f"Documento ilegível: {ini}#p{random.randint(3, 6)} (OCR com confiança abaixo de 60%)")
    if random.random() < 0.08:
        lac.append("Contestação ausente no pacote recebido")
    return c, lac


def justificar(exito: int | None, t: Tese | None) -> str | None:
    """Justificativa do êxito a partir de dados conferíveis da própria seed: jurimetria da tese e o ponto contra."""
    if exito is None or t is None:
        return None
    partes = []
    if t.jurimetria:
        j = t.jurimetria
        partes.append(f"Jurimetria da tese: {j.procedente}% procedentes, {j.parcial}% parciais e "
                      f"{j.improcedente}% improcedentes em {j.casos} casos.")
    if t.contra:
        partes.append(f"Pesa contra a empresa: {t.contra[0][0].lower()}{t.contra[0][1:]}")
    partes.append("Dados fictícios (demonstração).")
    return " ".join(partes)


def distribuir(processos: list[Processo], pool: list[tuple[str, str]]) -> None:
    """Advogado adverso por tese em rodízio: nenhum patrono repete 5× numa tese (evita A7/A13 acidentais)."""
    por_tese: dict[str, list[Processo]] = {}
    for p in processos:
        por_tese.setdefault(p.tese or "", []).append(p)
    for _, lst in sorted(por_tese.items()):
        ordem = pool[:]
        random.shuffle(ordem)
        for i, p in enumerate(lst):
            nome, oab = ordem[i % len(ordem)]
            p.advogado_adverso = AdvogadoBruto(nome=nome, oab=oab, polo="ativo")


# ---------------------------------------------------------------- carteira A
def carteira_a(ux: dict) -> Carteira:
    c = ux["carteira"]
    procs = []
    for p in ux["processos"]:
        p = dict(p)
        parte = p.pop("parte_contraria", None)
        risco = p.pop("risco_comprador", None)
        procs.append(Processo(
            **{k: v for k, v in p.items() if k in Processo.model_fields},
            carteira_id=c["id"], departamento=p.get("area"),
            parte_contraria=Pessoa(nome=parte) if parte else None, empresa=ALFA,
            risco_comprador=risco if risco in ("alto", "medio", "baixo") else risco_por_exito(p.get("exito_baliza")),
        ))
    distribuir(procs, ADV_ADVERSOS_A)
    teses = {t["id"]: Tese(**t) for t in ux["teses"]}
    for i, p in enumerate(procs):
        p.campos, p.lacunas = campos_de(p, i + 2)
        p.justificativa = justificar(p.exito_baliza, teses.get(p.tese or ""))
    return Carteira(
        id=c["id"], nome=c["nome"], perfil=c["perfil"], escritorio_origem=Escritorio(nome="Moura & Teles Advogados"),
        empresa_alvo=ALFA, recebida_em=c.get("recebida_em"), data_corte=c.get("data_corte"),
        metodo_versao=c.get("metodo_versao", "0.2"), processos=procs,
    )


# ---------------------------------------------------------------- carteira B
def nome_unico(usados: set[str]) -> str:
    while True:
        n = f"{random.choice(NOMES)} {random.choice(SOBRENOMES)} {random.choice(SOBRENOMES)}"
        if n not in usados:
            usados.add(n)
            return n


def cpf_ficticio() -> str:
    return "".join(str(random.randint(0, 9)) for _ in range(11))


def processo_b(seq: int, tese: Tese, autor: str, comarca: str, resumo: str | None = None) -> Processo:
    trt = tese.tribunal and tese.tribunal.startswith("TRT")
    ano = random.choice([2023, 2024, 2025])
    pid = cnj(1000000 + seq * 7919 % 900000, ano, 5 if trt else 8, 2 if trt else 26, random.randint(1, 999))
    d0 = date(ano, random.randint(1, 12), random.randint(1, 28))
    exito = random.randint(20, 75)
    if tese.area == "Desportivo":
        valor = float(random.randint(180, 900) * 1000)
    elif tese.area == "Trabalhista":
        valor = float(random.randint(40, 220) * 1000)
    else:
        valor = float(random.randint(8, 60) * 1000 + random.choice([0, 300, 500, 800]))
    aval = random.choice(AVALIACOES)
    risco = risco_por_exito(exito)
    diverge = (aval == "Remota" and risco == "alto") or (aval == "Provável" and risco == "baixo")
    and_ = [Andamento(data=d0.strftime("%d/%m/%Y"), evento="Distribuição"),
            Andamento(data=(d0 + timedelta(days=random.randint(30, 70))).strftime("%d/%m/%Y"), evento="Citação da empresa")]
    if random.random() < 0.7:
        and_.append(Andamento(data=(d0 + timedelta(days=random.randint(80, 140))).strftime("%d/%m/%Y"),
                              evento="Contestação juntada"))
    return Processo(
        id=pid, carteira_id="beta-2026-11", tese=tese.id, departamento=tese.area, area=tese.area,
        tribunal=tese.tribunal, comarca=comarca,
        vara=f"{random.randint(1, 12)}ª Vara {'do Trabalho' if trt else 'Cível'}",
        parte_contraria=Pessoa(nome=autor, documento=cpf_ficticio()), empresa=BETA, polo_empresa="Ré",
        distribuicao=d0.strftime("%d/%m/%Y"), fase=random.choice(FASES), valor_causa=valor,
        resumo=resumo or tese.resumo, avaliacao_advogado=aval, exito_baliza=exito, risco_comprador=risco,
        diverge=diverge, sentido_divergencia=("mais risco" if aval == "Remota" else "menos risco") if diverge else None,
        documentos=["Petição inicial", "Contestação"] if len(and_) > 2 else ["Petição inicial"], andamento=and_,
        justificativa=justificar(exito, tese),
    )


def carteira_b(teses: dict[str, Tese]) -> Carteira:
    usados: set[str] = set()
    procs: list[Processo] = []
    seq = 0

    def novo(tese_id, autor=None, comarca=None, resumo=None):
        nonlocal seq
        seq += 1
        p = processo_b(seq, teses[tese_id], autor or nome_unico(usados), comarca or random.choice(COMARCAS_SP), resumo)
        procs.append(p)
        return p

    # Rec. 159 item 13: 12 autores distintos, mesmo patrono de MG, mesma tese, resumo idêntico (petição-modelo)
    modelo = ("Autor alega negativação indevida por dívida já quitada, pede exclusão imediata do cadastro, "
              "danos morais de dez salários mínimos e tutela de urgência.")
    a13 = [novo("negativacao", resumo=modelo) for _ in range(12)]
    for p in a13:
        p.advogado_adverso = REPETIDO.model_copy()
    # Rec. 159 item 6: um mesmo autor fraciona a demanda em 4 processos da mesma tese
    a6 = [novo("atraso-entrega", autor="J. R. Fracionado") for _ in range(4)]
    for p in a6:
        p.parte_contraria = Pessoa(nome="J. R. Fracionado", documento="98765432100")
    # Desportivo: atletas do clube patrocinado
    desp = [novo("rescisao-atleta", comarca="São Paulo") for _ in range(3)]
    # demais: teses do catálogo
    outras = ["tarifa-cadastro", "vicio-produto", "cobranca-cancelamento", "horas-extras-confianca", "equiparacao",
              "insalubridade", "negativacao", "atraso-entrega", "tarifa-cadastro", "horas-extras-confianca"]
    resto = [novo(random.choice(outras)) for _ in range(21)]
    distribuir(a6 + desp + resto, ADV_ADVERSOS_B)
    # rastreio: 10 processos contra a filial Campinas (mesma raiz 11222333 da Carteira A)
    for p in a13[:4] + resto[:6]:
        p.empresa = FILIAL
        p.comarca = "Campinas" if p in resto[:6] else p.comarca
    for i, p in enumerate(procs):
        p.campos, p.lacunas = campos_de(p, i + 2)
    return Carteira(
        id="beta-2026-11", nome="Carteira Beta Varejo", perfil="aquisicao",
        escritorio_origem=Escritorio(nome="Prado Rocha Sociedade de Advogados"), empresa_alvo=BETA,
        recebida_em="18/11/2026 09h40", data_corte="31/10/2026", metodo_versao="0.2", processos=procs,
    )


# ---------------------------------------------------------------- advogados do escritório comprador
# habilidade oculta: chave = tese id ou departamento; somada à probabilidade de vitória
PERFIS = [
    ("SP100001", "Ana Lima", ["Trabalhista", "Tributário"],
     {"Trabalhista": +0.25, "Tributário": -0.25}, {"horas-extras-confianca": 14, "equiparacao": 10, "insalubridade": 8,
                                                     "icms-pis-cofins": 6, "credito-icms-uso": 6}),
    ("SP100002", "Bruno Sato", ["Consumidor"],
     {"negativacao": +0.3, "Consumidor": +0.08, "Trabalhista": -0.1},
     {"negativacao": 18, "tarifa-cadastro": 10, "atraso-entrega": 6, "horas-extras-confianca": 6}),
    ("SP100003", "Carla Mendes", ["Desportivo", "Trabalhista"],
     {"rescisao-atleta": +0.25, "Trabalhista": 0.0},
     {"rescisao-atleta": 18, "horas-extras-confianca": 8, "equiparacao": 6}),
    ("SP100004", "Diego Ramos", ["Tributário"],
     {"Tributário": +0.2}, {"icms-pis-cofins": 12, "iss-software": 10, "credito-icms-uso": 12}),
    ("SP100005", "Elisa Couto", ["Consumidor"],
     {"vicio-produto": +0.2, "atraso-entrega": -0.2},
     {"vicio-produto": 14, "atraso-entrega": 12, "cobranca-cancelamento": 8, "tarifa-cadastro": 6}),
    ("SP100006", "Fábio Nunes", ["Trabalhista"],
     {"insalubridade": +0.25, "equiparacao": -0.15}, {"insalubridade": 14, "equiparacao": 12, "horas-extras-confianca": 8}),
    ("SP100007", "Gabriela Torres", ["Consumidor", "Cível"],
     {}, {"tarifa-cadastro": 10, "negativacao": 10, "vicio-produto": 8, "cobranca-cancelamento": 8}),
    ("SP100008", "Heitor Campos", ["Tributário", "Consumidor"],
     {"Tributário": -0.1, "Consumidor": -0.05}, {"iss-software": 10, "credito-icms-uso": 8, "tarifa-cadastro": 10, "negativacao": 6}),
]


def esperado(t: Tese) -> int:
    j = t.jurimetria
    base = (j.improcedente + j.parcial / 2) if j else 50  # chance de êxito da defesa
    return max(5, min(95, round(base + random.uniform(-15, 15))))


def advogados(teses: dict[str, Tese]) -> list[Advogado]:
    out = []
    for k, (oab, nome, deps, skill, mix) in enumerate(PERFIS):
        hist = []
        for tid, n in mix.items():
            t = teses[tid]
            trt = (t.tribunal or "").startswith("TRT")
            for _ in range(n):
                e = esperado(t)
                pr = max(0.02, min(0.98, e / 100 + skill.get(tid, skill.get(t.area, 0.0))))
                u = random.random()
                res = "ganho" if u < pr else ("parcial" if u < pr + 0.12 else "perdido")
                ano = random.randint(2019, 2024)
                fim = date(random.randint(ano + 1, 2026), random.randint(1, 12), random.randint(1, 28))
                hist.append(CasoHistorico(
                    cnj=cnj(random.randint(1, 9999999), ano, 5 if trt else (4 if t.tribunal == "TRF-3" else 8),
                            2 if trt else (3 if t.tribunal == "TRF-3" else 26), random.randint(1, 999)),
                    tese=tid, departamento=t.area, tribunal=t.tribunal, exito_esperado=e, resultado=res,
                    encerrado_em=fim.isoformat()))
        hist.sort(key=lambda c: c.encerrado_em)
        out.append(Advogado(oab=oab, nome=nome, escritorio="Escritório comprador (fictício)", departamentos=deps,
                            capacidade=random.randint(20, 40), token=f"demo-{oab.lower()}", historico=hist))
    return out


# ---------------------------------------------------------------- main
def gerar() -> tuple[list[Carteira], list[Tese], list[Advogado]]:
    random.seed(42)
    ux = json.loads(UX.read_text(encoding="utf-8"))["dados_ficticios"]
    teses = [Tese(**t) for t in ux["teses"]] + [RESCISAO_ATLETA]
    por_id = {t.id: t for t in teses}
    carteiras = [carteira_a(ux), carteira_b(por_id)]
    return carteiras, teses, advogados(por_id)


def main() -> None:
    carteiras, teses, advs = gerar()
    SAIDA.mkdir(parents=True, exist_ok=True)
    for nome, objs in (("carteiras", carteiras), ("teses", teses), ("advogados", advs)):
        (SAIDA / f"{nome}.json").write_text(
            json.dumps([o.model_dump() for o in objs], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(carteiras)} carteiras ({sum(len(c.processos) for c in carteiras)} processos), "
          f"{len(teses)} teses, {len(advs)} advogados ({sum(len(a.historico) for a in advs)} casos) → {SAIDA}")


if __name__ == "__main__":
    main()

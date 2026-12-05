"""Contratos do Baliza: a fonte da verdade dos formatos trocados entre ingestão, grafo, API, MCP e front.

Regras (docs/00 e docs/ux/baliza-ux.json · regras_de_exibicao):
- valor da causa é referência; nunca chamar de perda esperada nem de provisão;
- avaliação do escritório anterior fica exatamente como veio (Remota/Possível/Provável/percentual);
- sem estimativa: risco_comprador = "nao_estimavel" + motivo; nunca 0% ou 50% inventado;
- todo campo extraído carrega confiança, origem e fonte (Campo).
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# ---------------------------------------------------------------- enums
Origem = Literal["texto", "ocr", "regra", "llm", "planilha", "api", "seed", "manual"]
FonteSistema = Literal["basalto", "datajud", "escavador", "planilha", "pdf", "zip", "seed"]
Risco = Literal["alto", "medio", "baixo", "nao_estimavel"]
Polo = Literal["ativo", "passivo"]
StatusMatch = Literal["sugerido", "aceito", "recusado"]
Perfil = Literal["aquisicao", "migracao"]

DEPARTAMENTOS = [
    "Trabalhista", "Consumidor", "Cível", "Tributário", "Desportivo", "Previdenciário",
    "Penal", "Ambiental", "Administrativo", "Família", "Empresarial", "Eleitoral", "Militar", "Outro",
]

# Régua provisória do protótipo (docs/ux/baliza-ux.json · modelo_de_dados.regra_risco_do_prototipo)
LIMIAR_ALTO = 35  # êxito < 35 → alto
LIMIAR_BAIXO = 55  # êxito > 55 → baixo


def risco_por_exito(exito: Optional[int]) -> Risco:
    if exito is None:
        return "nao_estimavel"
    if exito < LIMIAR_ALTO:
        return "alto"
    if exito > LIMIAR_BAIXO:
        return "baixo"
    return "medio"


# ---------------------------------------------------------------- proveniência
class Campo(BaseModel):
    """Um valor extraído com sua proveniência. Sem fonte → valor None e vira lacuna."""

    valor: Any = None
    confianca: float = Field(0.0, ge=0.0, le=1.0)
    origem: Origem = "regra"
    fonte: Optional[str] = None  # "doc-ab12cd34#p3" · "planilha#L12" · "datajud#mov-123" · "basalto"
    trecho: Optional[str] = None  # até ~25 palavras


# ---------------------------------------------------------------- ingestão (saída dos conectores)
class ParteBruta(BaseModel):
    nome: str
    polo: Polo
    documento: Optional[str] = None  # CPF ou CNPJ só dígitos (CNPJ pode ser alfanumérico)
    tipo: Literal["pessoa", "empresa"] = "pessoa"


class AdvogadoBruto(BaseModel):
    nome: str
    oab: Optional[str] = None  # formato "SP123456"
    polo: Optional[Polo] = None


class Movimento(BaseModel):
    data: str  # ISO "2024-04-13"
    nome: str
    codigo: Optional[int] = None  # código TPU


class DocumentoRef(BaseModel):
    nome: str
    caminho: str  # s3://bucket/key ou caminho local
    mime: str = "application/pdf"
    hash: Optional[str] = None


class Assunto(BaseModel):
    nome: str
    codigo: Optional[int] = None  # código TPU


class ProcessoBruto(BaseModel):
    """O que todo conector (Basalto, DataJud, planilha, PDF) devolve. Nada aqui é estimativa."""

    cnj: Optional[str] = None  # com máscara NNNNNNN-DD.AAAA.J.TR.OOOO quando houver
    fonte: FonteSistema
    tribunal: Optional[str] = None
    classe: Optional[str] = None
    assuntos: list[Assunto] = []
    orgao_julgador: Optional[str] = None
    comarca: Optional[str] = None
    data_ajuizamento: Optional[str] = None
    valor_causa: Optional[float] = None
    fase: Optional[str] = None
    partes: list[ParteBruta] = []
    advogados: list[AdvogadoBruto] = []
    movimentos: list[Movimento] = []
    documentos: list[DocumentoRef] = []
    avaliacao_advogado: Optional[str] = None  # como veio
    linha_planilha: Optional[int] = None
    proximo_prazo: Optional[date] = None  # como veio da fonte (planilha); o Baliza não calcula prazo processual
    prazo_descricao: Optional[str] = None  # "Contestação", "Audiência"…
    extras: dict[str, Any] = {}


# ---------------------------------------------------------------- domínio
class Andamento(BaseModel):
    data: str
    evento: str


class Pessoa(BaseModel):
    nome: str
    documento: Optional[str] = None
    tipo: Literal["pessoa", "empresa"] = "pessoa"


class Julgado(BaseModel):
    orgao: str
    sentido: Literal["favor", "contra"]
    texto: str
    peso: str


class Jurimetria(BaseModel):
    casos: int
    procedente: int
    parcial: int
    improcedente: int
    meses: int
    condenacao: str
    camaras: str


class Tese(BaseModel):
    id: str
    nome: str
    area: str  # = departamento
    tribunal: Optional[str] = None
    resumo: Optional[str] = None
    jurimetria: Optional[Jurimetria] = None
    julgados: list[Julgado] = []
    pro: list[str] = []
    contra: list[str] = []
    falta: list[str] = []
    nova: bool = False  # tese candidata criada na ingestão


class Processo(BaseModel):
    id: str  # CNJ com máscara (ou TMP-n)
    carteira_id: str
    tese: Optional[str] = None  # Tese.id
    departamento: Optional[str] = None  # um de DEPARTAMENTOS
    area: Optional[str] = None  # alias legado da spec (= departamento)
    tribunal: Optional[str] = None
    comarca: Optional[str] = None
    vara: Optional[str] = None
    parte_contraria: Optional[Pessoa] = None
    empresa: Optional[Pessoa] = None  # a empresa da carteira (cliente / alvo)
    polo_empresa: Optional[str] = None  # "Ré" | "Autora"
    advogado_adverso: Optional[AdvogadoBruto] = None
    distribuicao: Optional[str] = None  # dd/mm/aaaa
    fase: Optional[str] = None
    valor_causa: Optional[float] = None
    proximo_prazo: Optional[date] = None  # vem da fonte (planilha); o Baliza não calcula prazo processual
    prazo_descricao: Optional[str] = None
    resumo: Optional[str] = None
    avaliacao_advogado: Optional[str] = None
    exito_baliza: Optional[int] = None  # 0..100, sem casas
    risco_comprador: Risco = "nao_estimavel"
    diverge: bool = False
    sentido_divergencia: Optional[Literal["mais risco", "menos risco"]] = None
    nao_estimavel_motivo: Optional[str] = None
    documentos: list[str] = []
    andamento: list[Andamento] = []
    justificativa: Optional[str] = None
    campos: dict[str, Campo] = {}  # proveniência por campo: {"valor_causa": Campo(...), ...}
    lacunas: list[str] = []
    avisos: list[str] = []


class Escritorio(BaseModel):
    nome: str
    cnpj: Optional[str] = None


class Carteira(BaseModel):
    id: str
    nome: str
    perfil: Perfil = "aquisicao"
    escritorio_origem: Optional[Escritorio] = None
    empresa_alvo: Optional[Pessoa] = None
    recebida_em: Optional[str] = None
    data_corte: Optional[str] = None
    metodo_versao: str = "0.2"
    processos: list[Processo] = []


# ---------------------------------------------------------------- advogados e matching
class CasoHistorico(BaseModel):
    cnj: str
    tese: str
    departamento: str
    tribunal: Optional[str] = None
    exito_esperado: int  # 0..100 no início do caso (dificuldade = 100 - exito_esperado)
    resultado: Literal["ganho", "parcial", "perdido"]
    encerrado_em: str


class Advogado(BaseModel):
    oab: str  # "SP123456"
    nome: str
    escritorio: Optional[str] = None
    departamentos: list[str] = []
    capacidade: int = 30  # casos ativos que comporta
    token: Optional[str] = None  # token do MCP (só demo)
    historico: list[CasoHistorico] = []


class ForcaFraqueza(BaseModel):
    chave: str  # tese id ou departamento
    tipo: Literal["tese", "departamento"]
    n: int
    habilidade: float  # resíduo encolhido; >0 = vence mais que o esperado
    taxa_bruta: float


class PerfilAdvogado(BaseModel):
    oab: str
    nome: str
    ganhabilidade: float  # habilidade global, ponderada por dificuldade
    casos: int
    forcas: list[ForcaFraqueza] = []
    fraquezas: list[ForcaFraqueza] = []
    carga_atual: int = 0


class Match(BaseModel):
    cnj: str
    oab: str
    score: float
    motivo: str
    status: StatusMatch = "sugerido"


class Alerta(BaseModel):
    id: str
    regra: str  # ex.: "rec159-A13"
    titulo: str
    descricao: str
    gravidade: Literal["alta", "media", "baixa"] = "media"
    processos: list[str] = []
    entidades: list[str] = []


# ---------------------------------------------------------------- grafo para o front 3D
class NoGrafo(BaseModel):
    id: str
    tipo: str  # label Neo4j: Processo, Empresa, Advogado, Tese, Departamento, Carteira, Escritorio, Pessoa, Alerta
    rotulo: str
    props: dict[str, Any] = {}


class ArestaGrafo(BaseModel):
    origem: str
    destino: str
    tipo: str
    props: dict[str, Any] = {}


class Grafo(BaseModel):
    nos: list[NoGrafo] = []
    arestas: list[ArestaGrafo] = []


# ---------------------------------------------------------------- envelope (docs/06)
class FonteRef(BaseModel):
    ref: str
    trecho: Optional[str] = None


class Envelope(BaseModel):
    dados: Any = None
    fontes: list[FonteRef] = []
    avisos: list[str] = []
    lacunas: list[str] = []
    atualizado_em: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))


# ---------------------------------------------------------------- eventos do processamento ao vivo (SSE)
class EventoJob(BaseModel):
    job_id: str
    etapa: Literal["recebimento", "leitura", "ocr", "extracao", "classificacao", "jurimetria", "estimativa", "grafo", "fim", "erro"]
    processo: Optional[str] = None
    mensagem: str
    estado_ponto: Optional[Literal["recebido", "em_analise", "estimado", "nao_estimavel", "fora_do_escopo"]] = None
    risco: Optional[Risco] = None
    progresso: Optional[float] = None  # 0..1

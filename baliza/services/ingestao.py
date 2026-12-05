"""Ingestão ao vivo: upload de carteira (xlsx/csv/zip/pdf) e importação de um processo por CNJ (DataJud/Basalto).

Fluxo do upload: salva o arquivo (S3 em entrada/<job>/<arquivo> se BALIZA_S3_BUCKET; cópia local sempre em
data/uploads/<job>/ para o pipeline ler) → conectores (D3, baliza.ingest.connectors.arquivo, import tardio com
fallback próprio para pdf e zip de pdfs) → ingest.pipeline.processar (eventos EventoJob → estado.Job, servidos por
SSE) → carteira entra no estado em memória e, se BALIZA_BACKEND=neo4j, é carregada no grafo (graph.carga).

Decisão (C3): a memória (seed + estado) é o modelo de LEITURA de carteiras/processos/teses em qualquer backend;
o Neo4j guarda o grafo (rastreio entre carteiras, alertas, grafo 3D) e o matching. Por isso toda carteira nova
é escrita nos dois lugares.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import unicodedata
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from baliza import config
from baliza.contracts import Assunto, Carteira, DocumentoRef, EventoJob, ParteBruta, Processo, ProcessoBruto, Tese
from baliza.services import estado

log = logging.getLogger(__name__)

UPLOADS = config.DADOS / "uploads"
CARTEIRA_IMPORTADOS = "importados"
EXTENSOES = {".xlsx", ".xls", ".csv", ".zip", ".pdf"}
_CNJ = re.compile(r"(\d{7})\D?(\d{2})\D?(\d{4})\D?(\d)\D?(\d{2})\D?(\d{4})")


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "carteira"


def usar_llm() -> bool:
    """IA (Bedrock) só com credencial AWS. BALIZA_USAR_LLM=0/1 força."""
    forca = os.environ.get("BALIZA_USAR_LLM")
    if forca is not None:
        return forca.strip().lower() in ("1", "true", "sim", "yes")
    try:
        import boto3

        return boto3.Session().get_credentials() is not None
    except Exception:
        return False


# ---------------------------------------------------------------- armazenamento
def salvar(job_id: str, nome: str, dados: bytes) -> Path:
    nome = Path(nome or "arquivo").name
    destino = UPLOADS / job_id / nome
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    if config.S3_BUCKET:
        try:
            import boto3

            boto3.client("s3", region_name=config.AWS_REGION).put_object(
                Bucket=config.S3_BUCKET, Key=f"entrada/{job_id}/{nome}", Body=dados)
        except Exception as e:
            log.warning("upload S3 falhou (%s); segue com a cópia local", e)
    return destino


# ---------------------------------------------------------------- leitura (conectores D3 + fallback)
def _cnj_do_nome(nome: str) -> Optional[str]:
    m = _CNJ.search(nome)
    return "{}-{}.{}.{}.{}.{}".format(*m.groups()) if m else None


def _pdf_bruto(caminho: Path) -> ProcessoBruto:
    return ProcessoBruto(cnj=_cnj_do_nome(caminho.name), fonte="pdf",
                         documentos=[DocumentoRef(nome=caminho.name, caminho=str(caminho))])


def _ler_fallback(caminho: Path) -> list[ProcessoBruto]:
    ext = caminho.suffix.lower()
    if ext == ".pdf":
        return [_pdf_bruto(caminho)]
    if ext == ".zip":
        destino = caminho.with_suffix("")
        destino.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(caminho) as z:
            for info in z.infolist():
                alvo = (destino / info.filename).resolve()
                if info.is_dir() or not str(alvo).startswith(str(destino.resolve())):  # zip-slip
                    continue
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(z.read(info))
        out: list[ProcessoBruto] = []
        for f in sorted(destino.rglob("*")):
            if f.is_file() and f.suffix.lower() in EXTENSOES - {".zip"} and not f.name.startswith("."):
                out.extend(ler_arquivo(f))
        return out
    if ext in (".csv", ".xlsx", ".xls"):
        return _planilha_fallback(caminho)
    raise ValueError(f"{caminho.name}: formato {ext} não suportado.")


_SINONIMOS = {
    "cnj": ("processo", "numero", "cnj", "n processo", "no processo", "numero do processo"),
    "valor_causa": ("valor da causa", "valor"),
    "avaliacao_advogado": ("prognostico", "avaliacao", "risco", "probabilidade"),
    "autor": ("autor", "parte contraria", "reclamante", "requerente"),
    "orgao_julgador": ("vara", "orgao", "orgao julgador", "juizo"),
    "fase": ("fase",),
    "assunto": ("assunto", "tese", "materia"),
}


def _norm_col(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split("(")[0].strip().replace("  ", " ")


def _valor(s) -> Optional[float]:
    if s is None or s == "":
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = re.sub(r"[^\d,.\-]", "", str(s))
    if "," in t and t.rfind(",") > t.rfind("."):
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def _planilha_fallback(caminho: Path) -> list[ProcessoBruto]:
    """Leitor mínimo de planilha (até o conector D3 chegar): colunas por sinônimo, avaliação como veio."""
    import csv

    if caminho.suffix.lower() == ".csv":
        texto = caminho.read_text(encoding="utf-8-sig", errors="replace")
        dialeto = csv.Sniffer().sniff(texto[:2000], delimiters=",;\t")
        linhas = list(csv.reader(texto.splitlines(), dialeto))
    else:
        from openpyxl import load_workbook

        ws = load_workbook(caminho, read_only=True, data_only=True).active
        linhas = [list(r) for r in ws.iter_rows(values_only=True)]
    if not linhas:
        return []
    cab = [_norm_col(c) for c in linhas[0]]
    idx: dict[str, int] = {}
    for campo, sins in _SINONIMOS.items():
        for i, c in enumerate(cab):
            if c in sins or any(c.startswith(s) for s in sins):
                idx.setdefault(campo, i)
                break
    out = []
    for n, row in enumerate(linhas[1:], start=2):
        if not any(row):
            continue
        g = lambda k: (row[idx[k]] if k in idx and idx[k] < len(row) else None)  # noqa: E731
        cnj = _cnj_do_nome(str(g("cnj") or "")) or (str(g("cnj")).strip() if g("cnj") else None)
        autor = g("autor")
        out.append(ProcessoBruto(
            cnj=cnj, fonte="planilha", valor_causa=_valor(g("valor_causa")),
            avaliacao_advogado=str(g("avaliacao_advogado")).strip() if g("avaliacao_advogado") else None,
            orgao_julgador=str(g("orgao_julgador")) if g("orgao_julgador") else None,
            fase=str(g("fase")) if g("fase") else None,
            assuntos=[Assunto(nome=str(g("assunto")))] if g("assunto") else [],
            partes=[ParteBruta(nome=str(autor), polo="ativo")] if autor else [],
            linha_planilha=n,
        ))
    return out


def ler_arquivo(caminho: Path) -> list[ProcessoBruto]:
    try:
        from baliza.ingest.connectors import arquivo  # D3 (Devin)

        return list(arquivo.ler_arquivo(str(caminho)))
    except ImportError:
        return _ler_fallback(caminho)


# ---------------------------------------------------------------- execução
def _teses_catalogo() -> list[Tese]:
    from baliza.services import seed

    return seed.carregar()[1]


def _rodar_pipeline(job: estado.Job, entradas: list[ProcessoBruto], carteira_id: str) -> tuple[list[Processo], list[Tese]]:
    from baliza.ingest import pipeline

    def on_evento(ev: EventoJob) -> None:
        if ev.etapa != "fim":  # o fim é emitido por _finalizar, depois da carga no grafo
            estado.emitir(job, ev)

    teses_novas: list[Tese] = []
    procs = pipeline.processar(entradas, carteira_id, on_evento=on_evento, job_id=job.id,
                               teses=_teses_catalogo(), teses_novas=teses_novas, usar_llm=usar_llm())
    return procs, teses_novas


def _carregar_grafo(job: estado.Job, carteira: Carteira, teses_novas: list[Tese]) -> None:
    if config.BACKEND != "neo4j":
        return
    try:
        from baliza.graph import carga

        job.neo4j = carga.carregar_carteira(carteira, teses_novas)
        estado.emitir(job, EventoJob(job_id=job.id, etapa="grafo", progresso=1.0,
                                     mensagem=f"grafo: {job.neo4j['processos']} processo(s) no Neo4j"))
    except Exception as e:
        job.neo4j = {"erro": f"{type(e).__name__}: {e}"}
        estado.emitir(job, EventoJob(job_id=job.id, etapa="grafo", progresso=1.0,
                                     mensagem=f"grafo indisponível ({type(e).__name__}); carteira segue em memória"))


def _finalizar(job: estado.Job, msg: str) -> None:
    job.status = "concluido"
    estado.emitir(job, EventoJob(job_id=job.id, etapa="fim", mensagem=msg, progresso=1.0))


def _falhar(job: estado.Job, e: Exception) -> None:
    log.exception("job %s falhou", job.id)
    job.erro = f"{type(e).__name__}: {e}"
    estado.emitir(job, EventoJob(job_id=job.id, etapa="erro", mensagem=job.erro))


def executar_upload(job: estado.Job, caminhos: list[Path], nome: str, perfil: str) -> None:
    job.status = "rodando"
    try:
        entradas: list[ProcessoBruto] = []
        for c in caminhos:
            lidos = ler_arquivo(c)
            entradas.extend(lidos)
            estado.emitir(job, EventoJob(job_id=job.id, etapa="recebimento", progresso=0.0,
                                         mensagem=f"{c.name}: {len(lidos)} processo(s) lido(s)"))
        if not entradas:
            raise ValueError("nenhum processo encontrado nos arquivos enviados")
        procs, teses_novas = _rodar_pipeline(job, entradas, job.carteira_id)
        estado.adicionar_teses(teses_novas)
        carteira = estado.adicionar_carteira(
            Carteira(id=job.carteira_id, nome=nome, perfil=perfil, processos=procs))
        job.processos = len(procs)
        _carregar_grafo(job, carteira, teses_novas)
        _finalizar(job, f"{len(procs)} processo(s) na carteira {carteira.id}")
    except Exception as e:
        _falhar(job, e)


def iniciar_upload(nome: str, perfil: str, arquivos: list[tuple[str, bytes]], em_thread: bool = True) -> estado.Job:
    """Salva os arquivos, cria o job e dispara o processamento (thread de fundo)."""
    if perfil not in ("aquisicao", "migracao"):
        perfil = "aquisicao"
    carteira_id = f"{slug(nome)}-{uuid.uuid4().hex[:4]}"
    job = estado.novo_job(carteira_id, [Path(n).name for n, _ in arquivos])
    caminhos = [salvar(job.id, n, d) for n, d in arquivos]
    if em_thread:
        threading.Thread(target=executar_upload, args=(job, caminhos, nome, perfil), daemon=True,
                         name=f"baliza-{job.id}").start()
    else:
        executar_upload(job, caminhos, nome, perfil)
    return job


# ---------------------------------------------------------------- importar um processo (DataJud / Basalto)
def _buscar(cnj: str, fonte: str) -> Optional[ProcessoBruto]:
    fonte = (fonte or "datajud").lower()
    if fonte in ("basalto", "basaltu"):
        from baliza.enriquecimento import processo  # Basaltu: tjsp_case_get (C7)

        return processo.buscar_por_cnj(cnj)
    if fonte == "datajud":
        from baliza.ingest.connectors import datajud

        return datajud.buscar_por_cnj(cnj)
    raise ValueError(f"fonte '{fonte}' desconhecida (use datajud ou basaltu)")


def importar_processo(cnj: str, fonte: str = "datajud") -> tuple[estado.Job, Optional[Processo]]:
    """Busca o processo na fonte, roda o pipeline e põe na carteira 'importados'. Síncrono (um processo só)."""
    job = estado.novo_job(CARTEIRA_IMPORTADOS, [f"{fonte}:{cnj}"])
    job.status = "rodando"
    try:
        try:
            pb = _buscar(cnj, fonte)
        except ImportError:
            raise RuntimeError(f"conector {fonte} ainda não disponível (D3)")
        if pb is None:
            raise LookupError(f"processo {cnj} não encontrado em {fonte}")
        estado.emitir(job, EventoJob(job_id=job.id, etapa="recebimento", processo=pb.cnj or cnj, progresso=0.0,
                                     mensagem=f"{fonte}: dados recebidos"))
        procs, teses_novas = _rodar_pipeline(job, [pb], CARTEIRA_IMPORTADOS)
        estado.adicionar_teses(teses_novas)
        carteira = estado.adicionar_processos(CARTEIRA_IMPORTADOS, procs, nome="Processos importados")
        job.processos = len(procs)
        _carregar_grafo(job, carteira, teses_novas)
        _finalizar(job, f"processo importado para a carteira {CARTEIRA_IMPORTADOS}")
        return job, (procs[0] if procs else None)
    except Exception as e:
        _falhar(job, e)
        return job, None

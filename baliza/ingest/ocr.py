"""Leitura de PDF por página: camada de texto do PyMuPDF; página sem texto vai para o Amazon Textract."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional

from baliza import config

MIN_CHARS = 20
DPI_OCR = 200


@dataclass
class Pagina:
    numero: int  # 1-based
    texto: str
    origem: Literal["texto", "ocr"] = "texto"
    confianca: float = 1.0
    aviso: Optional[str] = None


@dataclass
class Documento:
    id: str  # "doc-" + sha256[:8]
    paginas: list[Pagina] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    nome: Optional[str] = None


def doc_id(dados: bytes) -> str:
    return "doc-" + hashlib.sha256(dados).hexdigest()[:8]


def _bytes(fonte: str | Path | bytes) -> bytes:
    if isinstance(fonte, (bytes, bytearray)):
        return bytes(fonte)
    s = str(fonte)
    if s.startswith("s3://"):
        import boto3

        bucket, _, key = s[5:].partition("/")
        obj = boto3.client("s3", region_name=config.AWS_REGION).get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()
    return Path(s).read_bytes()


def _textract_client():
    import boto3

    return boto3.client("textract", region_name=config.AWS_REGION)


def _ocr_textract(png: bytes, client: Any) -> tuple[str, float]:
    resp = client.detect_document_text(Document={"Bytes": png})
    linhas = [b for b in resp.get("Blocks", []) if b.get("BlockType") == "LINE"]
    if not linhas:
        return "", 0.0
    texto = "\n".join(b.get("Text", "") for b in linhas)
    conf = sum(float(b.get("Confidence", 0.0)) for b in linhas) / len(linhas) / 100.0
    return texto, round(max(0.0, min(1.0, conf)), 3)


def ler_documento(fonte: str | Path | bytes, textract: Any = None, nome: Optional[str] = None) -> Documento:
    """Lê o PDF inteiro. `textract` injetável (testes); None → boto3 sob demanda."""
    import fitz  # PyMuPDF

    dados = _bytes(fonte)
    doc = Documento(id=doc_id(dados), nome=nome)
    pdf = fitz.open(stream=dados, filetype="pdf")
    cliente = textract
    textract_falhou = False
    for i, page in enumerate(pdf, start=1):
        texto = page.get_text() or ""
        if len(texto.strip()) >= MIN_CHARS:
            doc.paginas.append(Pagina(i, texto, "texto", 1.0))
            continue
        # página sem camada de texto útil → OCR
        aviso = None
        if not textract_falhou:
            try:
                if cliente is None:
                    cliente = _textract_client()
                png = page.get_pixmap(dpi=DPI_OCR).tobytes("png")
                t, c = _ocr_textract(png, cliente)
                doc.paginas.append(Pagina(i, t, "ocr", c, None if t else "Textract não encontrou texto"))
                continue
            except Exception as e:  # sem credencial, sem rede, região sem Textract...
                textract_falhou = True
                aviso = f"OCR indisponível ({type(e).__name__}); página {i} sem texto"
        else:
            aviso = f"OCR indisponível; página {i} sem texto"
        doc.paginas.append(Pagina(i, "", "ocr", 0.0, aviso))
        doc.avisos.append(f"{doc.id}#p{i}: {aviso}")
    pdf.close()
    return doc


def ler_pdf(caminho_ou_bytes: str | Path | bytes, textract: Any = None) -> list[Pagina]:
    return ler_documento(caminho_ou_bytes, textract=textract).paginas

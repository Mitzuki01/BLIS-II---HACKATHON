"""Chaves normalizadas do grafo (as mesmas no backend memory e no Neo4j)."""
from __future__ import annotations

import hashlib
import hmac
import re
import unicodedata
from typing import Optional

from baliza import config
from baliza.contracts import AdvogadoBruto, Pessoa, Processo

# limiares das regras da Rec. CNJ 159/2024 (Anexo A)
A6_MIN_PROCESSOS = 3   # mesmo autor, mesma tese
A7_MIN_PROCESSOS = 5   # mesmo texto, autores diferentes, mesmo patrono
A13_MIN_AUTORES = 8    # mesmo advogado adverso, autores distintos, mesma tese
A16_MIN_AMOSTRA = 5    # tamanho mínimo da tese para medir outlier de valor da causa


def digitos(s: Optional[str]) -> str:
    return re.sub(r"\D", "", s or "")


def alnum(s: Optional[str]) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", s or "").upper()


def norm(s: Optional[str]) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]", " ", s.lower())).strip()


def cnj20(cnj: str) -> str:
    d = digitos(cnj)
    return d if len(d) == 20 else (cnj or "").strip()


def cnj_valido(cnj: Optional[str]) -> bool:
    return len(digitos(cnj)) == 20


def chave_processo(pid: str, carteira_id: Optional[str]) -> str:
    """Chave do nó Processo: CNJ de 20 dígitos (o mesmo processo em duas carteiras é um nó só); sem CNJ válido
    (ex.: 'TMP-1' do pipeline), a chave é qualificada pela carteira ('<carteira>:TMP-1') para não colidir."""
    return cnj20(pid) if cnj_valido(pid) else f"{carteira_id or '?'}:{(pid or '').strip()}"


def raiz_cnpj(doc: Optional[str]) -> Optional[str]:
    d = alnum(doc)
    return d[:8] if len(d) == 14 else None


def chave_empresa(p: Pessoa) -> str:
    d = alnum(p.documento)
    return d if d else "NOME:" + norm(p.nome)


def chave_cpf(cpf: str) -> str:
    """CPF nunca vai em claro para o grafo: HMAC-SHA256 com segredo fora do banco (SHA puro é reversível por
    força bruta: são ~10⁹ CPFs)."""
    mac = hmac.new(config.HMAC_KEY.encode(), digitos(cpf).encode(), hashlib.sha256).hexdigest()
    return "cpf:" + mac[:32]


def eh_cpf(doc: Optional[str]) -> bool:
    return len(alnum(doc)) == 11 and alnum(doc).isdigit()


def mascara_cpf(doc: Optional[str]) -> Optional[str]:
    d = digitos(doc)
    return f"***.{d[3:6]}.{d[6:9]}-**" if len(d) == 11 else None


def chave_pessoa(p: Pessoa) -> str:
    d = alnum(p.documento)
    if eh_cpf(d):
        return chave_cpf(d)
    return "doc:" + d if d else "nome:" + norm(p.nome)


def chave_advogado(a: AdvogadoBruto) -> str:
    return alnum(a.oab) if a.oab else "NOME:" + norm(a.nome)


_ENTES = re.compile(r"\b(municipio|estado de|uniao|fazenda|ministerio publico|inss|procuradoria|prefeitura)\b")


def ente_publico(nome: Optional[str]) -> bool:
    """Entes públicos litigam em massa por natureza; ficam fora das regras de autor (A6/A7/A13)."""
    return bool(_ENTES.search(norm(nome)))


def hash_resumo(resumo: Optional[str]) -> Optional[str]:
    n = norm(resumo)
    return hashlib.sha1(n.encode()).hexdigest()[:16] if len(n) >= 20 else None


def polos(p: Processo) -> tuple[str, str]:
    """(polo da empresa, polo da parte contrária)."""
    if (p.polo_empresa or "").lower().startswith("autor"):
        return "ativo", "passivo"
    return "passivo", "ativo"


def uf_oab(oab: Optional[str]) -> Optional[str]:
    m = re.match(r"^([A-Z]{2})", alnum(oab))
    return m.group(1) if m else None


def uf_tribunal(tribunal: Optional[str]) -> Optional[str]:
    m = re.match(r"^TJ([A-Z]{2})$", (tribunal or "").upper())
    return m.group(1) if m else None


# prefixos de id do grafo para o front (tipo → prefixo)
PREFIXO = {"Carteira": "c", "Escritorio": "esc", "Empresa": "e", "GrupoEconomico": "g", "Processo": "p",
           "Tese": "t", "Departamento": "d", "Advogado": "a", "Alerta": "al", "Pessoa": "pe"}


def gid_processo(pid: str, carteira_id: Optional[str]) -> str:
    """id do processo no grafo do front: 'p:<id>' com CNJ válido; sem CNJ, qualificado pela carteira."""
    return gid("Processo", pid if cnj_valido(pid) else chave_processo(pid, carteira_id))


def gid(tipo: str, chave: str) -> str:
    return f"{PREFIXO.get(tipo, tipo.lower())}:{chave}"

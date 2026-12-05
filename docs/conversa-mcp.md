# Conversa real com o MCP do Baliza

Registro, gerado por script, de uma conversa entre um modelo (Claude Haiku 4.5) e o servidor MCP do Baliza: as ferramentas que ele chamou, o início de cada resposta delas e a resposta final do modelo. Servidor com a camada jurídica (protocolo de due diligence, classificação CPC 25 sugerida, `visualizacao`); comparação A×B em `docs/eval-mcp.md`.

- Modelo: `us.anthropic.claude-haiku-4-5-20251001-v1:0` (Amazon Bedrock, API Converse, temperatura 0)
- Data: 2026-12-05T20:21:00+00:00 (UTC)
- Ferramentas: 22, listadas ao vivo em `http://localhost:8011/mcp/` por um cliente MCP (streamable HTTP), com o token demo-ana (OAB SP100001)
- Gerado por `scripts/mcp_demo/conversa.py`. Dados das carteiras são fictícios (ver `natureza_dos_dados`).

## 1. Quais processos de risco alto deram match comigo?

Tempo: 53.1 s · chamadas de tool: 1

**Tool** `meus_casos` `{"risco": "alto", "limite": 20}` → 9348 bytes

```json
{"dados": [{"status": "sugerido", "score": 0.32, "motivo_match": "Resultado 26 p.p. acima do esperado em Equiparação salarial (10 casos); carga 0/30", "cnj": "1293003-22.2025.5.02.0205", "carteira": "beta-2026-11", "tese": "equiparacao", "departamento": "Trabalhista", "valor_causa": 214000.0, "risco_comprador": "alto", "exito_baliza": 31, "avaliacao_advogado_anterior": null, "cpc25_sugerida": "provável", "divergencia": null, "fonte": "planilha:beta-2026-11#L38"}, {"status": "sugerido", "score": 0.22, "motivo_match": "Resultado 16 p.p. acima do esperado em Horas extras de cargo de confiança (14 …
```

**Resposta final do modelo:**

Você tem **14 processos de risco alto sugeridos** (nenhum aceito ainda). Todos estão em status **sugerido**, o que significa que são recomendações baseadas no seu desempenho histórico, mas ainda não foram aceitos por você.

## Resumo dos matches:

| CNJ | Tese | Carteira | Valor da Causa | Êxito Baliza | Avaliação Anterior | Divergência | Motivo do Match |
|-----|------|----------|-----------------|--------------|-------------------|-------------|-----------------|
| **1293003-22.2025.5.02.0205** | Equiparação salarial | beta-2026-11 | R$ 214.000 | 31% | — | — | +26 p.p. em Equiparação (score 0,32) |
| **1413250-74.2022.5.02.0461** | Horas extras confiança | alfa-2026-12 | R$ 308.500 | 17% | Possível | **Mais risco** | +16 p.p. em Horas extras confiança |
| **1432861-76.2025.5.02.0461** | Horas extras confiança | alfa-2026-12 | R$ 297.900 | 16% | Provável | — | +16 p.p. em Horas extras confiança |
| **1447254-41.2023.5.02.0201** | Horas extras confiança | alfa-2026-12 | R$ 141.100 | 32% | Provável | — | +16 p.p. em Horas extras confiança |
| **1461293-57.2025.5.02.0063** | Horas extras confiança | alfa-2026-12 | R$ 407.300 | 16% | Possível | **Mais risco** | +16 p.p. em Horas extras confiança |
| **1464737-78.2022.5.02.0011** | Horas extras confiança | alfa-2026-12 | R$ 353.900 | 28% | Provável | — | +16 p.p. em Horas extras confiança |
| **1472136-61.2023.5.02.0011** | Horas extras confiança | alfa-2026-12 | R$ 300.000 | 26% | Possível | **Mais risco** | +16 p.p. em Horas extras confiança |
| **1483032-49.2024.5.02.0461** | Horas extras confiança | alfa-2026-12 | R$ 279.300 | 22% | Possível | **Mais risco** | +16 p.p. em Horas extras confiança |
| **1503461-50.2022.5.02.0063** | Horas extras confiança | alfa-2026-12 | R$ 226.100 | 25% | Possível | **Mais risco** | +16 p.p. em Horas extras confiança |
| **1512461-68.2025.5.02.0201** | Horas extras confiança | alfa-2026-12 | R$ 269.500 | 24% | Provável | — | +16 p.p. em Horas extras confiança |
| **1518467-31.2021.5.02.0201** | Horas extras confiança | alfa-2026-12 | R$ 349.300 | 34% | Provável | — | +16 p.p. em Horas extras confiança |
| **1526665-68.2021.5.02.0201** | Horas extras confiança | alfa-2026-12 | R$ 224.300 | 31% | — | — | +16 p.p. em Horas extras confiança |
| **1534505-67.2021.5.02.0461** | Horas extras confiança | alfa-2026-12 | R$ 241.300 | 33% | — | — | +16 p.p. em Horas extras confiança |
| **1197975-49.2025.5.02.0618** | Horas extras confiança | beta-2026-11 | R$ 88.000 | 24% | — | — | +16 p.p. em Horas extras confiança |

## Alertas importantes:

1. **Divergências com o escritório anterior** (5 casos): CNJ **1413250-74.2022.5.02.0461**, **1461293-57.2025.5.02.0063**, **1472136-61.2023.5.02.0011**, **1483032-49.2024.5.02.0461** e **1503461-50.2022.5.02.0063** têm avaliação anterior "Possível" mas classificação sugerida "Provável" — isso muda o efeito contábil (de nota para provisão). Recomendo revisar esses antes de aceitar.

2. **Êxito baixo**: Vários casos têm êxito Baliza entre 16–22%, próximos ao limiar de 35% para "provável". Recomendo chamar `explicar_risco()` para cada um antes de aceitar.

**Próximos passos**: Quer que eu detalhe o risco de algum desses processos? Ou prefere aceitar/recusar algum?

## 2. A Alfa Distribuidora aparece em outra carteira? Com que fonte?

Tempo: 5.3 s · chamadas de tool: 1

**Tool** `rastrear_entidade` `{"consulta": "Alfa Distribuidora"}` → 3666 bytes

```json
{"dados": [{"tipo": "Empresa", "entidade": "Alfa Distribuidora Filial Campinas / Alfa Distribuidora S.A.", "grupo_cnpj_raiz": "11222333", "multi_escritorio": true, "destaque": "Mesmo grupo econômico (raiz 11222333) em carteiras de 2 escritórios diferentes: Moura & Teles Advogados, Prado Rocha Sociedade de Advogados.", "processos": 138, "carteiras": [{"escritorio": "Moura & Teles Advogados", "id": "alfa-2026-12", "nome": "Carteira Alfa Distribuidora", "processos": 128, "valor_causa_total": 22572400.0, "amostra_maior_risco": [{"cnj": "1461293-57.2025.5.02.0063", "empresa": "Alfa Distribuidora S. …
```

**Resposta final do modelo:**

Sim, a **Alfa Distribuidora aparece em 2 carteiras diferentes**, do mesmo grupo econômico (raiz CNPJ 11222333):

| Escritório | Carteira | Processos | Valor da Causa Total | Maior Risco |
|---|---|---|---|---|
| **Moura & Teles Advogados** | Carteira Alfa Distribuidora (alfa-2026-12) | 128 | R$ 22.572.400 | Alto |
| **Prado Rocha Sociedade de Advogados** | Carteira Beta Varejo (beta-2026-11) | 10 | R$ 498.500 | Alto |

**Amostra dos 3 processos de maior risco em cada carteira:**

**Moura & Teles (Alfa Distribuidora S.A.):**
1. CNJ 1461293-57.2025.5.02.0063 | Risco alto | R$ 407.300 | Fonte: doc-9975de94#p1
2. CNJ 1413250-74.2022.5.02.0461 | Risco alto | R$ 308.500 | Fonte: planilha:alfa-2026-12#L74
3. CNJ 1472136-61.2023.5.02.0011 | Risco alto | R$ 300.000 | Fonte: doc-b72db9f8#p1

**Prado Rocha (Alfa Distribuidora Filial Campinas):**
1. CNJ 1197975-49.2025.5.02.0618 | Risco alto | R$ 88.000 | Fonte: doc-d77f271b#p1
2. CNJ 1174218-25.2023.8.26.0247 | Risco alto | R$ 46.000 | Fonte: planilha:beta-2026-11#L23
3. CNJ 1190056-02.2025.8.26.0485 | Risco alto | R$ 27.300 | Fonte: planilha:beta-2026-11#L25

**Aviso:** Os dados são fictícios (seed de demonstração). O valor da causa é referência, não perda esperada nem provisão.

## 3. Há indícios de litigância abusiva? Explique com o item da Recomendação.

Tempo: 8.8 s · chamadas de tool: 1

**Tool** `alertas_litigancia` `{}` → 7730 bytes

```json
{"dados": {"alertas": [{"recomendacao": "Recomendação CNJ 159/2024, Anexo A, item 13 (concentração de ações em um mesmo patrono)", "gravidade": "alta", "titulo": "Dr. Fictício Repetido (MG999001) representa 12 autores na tese Negativação indevida", "descricao": "o advogado adverso Dr. Fictício Repetido (OAB MG999001) representa 12 autores distintos em 12 processos da tese Negativação indevida. Comarcas: Americana, Bauru, Limeira, Ribeirão Preto, Santos, Sorocaba, São José dos Campos, São Paulo. Inscrição OAB/MG atuando em TJSP (fora da seccional). Indício para revisão, não prova de litigância  …
```

**Resposta final do modelo:**

Sim, há **8 indícios de litigância abusiva** conforme a **Recomendação CNJ 159/2024, Anexo A**. Todos são **indícios para revisão, não prova**. Veja:

## **Indícios de Alta Gravidade**

### **Item 13 – Concentração em um mesmo patrono**
- **Dr. Fictício Repetido (OAB MG999001)** representa **12 autores distintos** em 12 processos da tese **Negativação indevida**
- Comarcas: Americana, Bauru, Limeira, Ribeirão Preto, Santos, Sorocaba, São José dos Campos, São Paulo
- **Nota**: OAB/MG atuando em TJSP (fora da seccional)
- **Amostra com fonte**:
  - 1063352-04.2024.8.26.0153 (planilha:beta-2026-11#L9)
  - 1007919-72.2025.8.26.0737 (planilha:beta-2026-11#L2)
  - 1095028-04.2025.8.26.0389 (doc-88e233e0#p1)

### **Item 7 – Petições padronizadas**
- **12 processos** de 12 autores diferentes, mesmo patrono (MG999001), com **texto idêntico**:
  - *"Autor alega negativação indevida por dívida já quitada, pede exclusão imediata do cadastro, danos morais de dez salários"*
- **Amostra com fonte**: mesmos 3 processos acima

---

## **Indícios de Gravidade Média**

### **Item 6 – Fracionamento de pretensões**
- **J. R. Fracionado** é autor de **4 processos** da tese **Atraso na entrega** (mesmo autor, mesma tese)
- **Amostra com fonte**:
  - 1102947-87.2025.8.26.0601 (planilha:beta-2026-11#L14)
  - 1126704-72.2024.8.26.0528 (planilha:beta-2026-11#L17)
  - 1118785-33.2024.8.26.0657 (planilha:beta-2026-11#L16)

---

## **Indícios de Baixa Gravidade**

### **Item 16 – Valor da causa desproporcional**
Valores acima da média + 2 desvios-padrão:
- **Atraso na entrega**: 3 processos (média R$ 21.405; σ R$ 13.763)
  - 1102947-87.2025.8.26.0601: R$ 50.300
  - 1126704-72.2024.8.26.0528: R$ 50.000
  - 1237570-26.2025.8.26.0848: R$ 49.000
- **Cobrança após cancelamento**: 1 processo (média R$ 13.100; σ R$ 6.006)
  - 1277165-26.2024.8.26.0150: R$ 25.800
- **Adicional de insalubridade**: 1 processo (média R$ 114.860; σ R$ 41.386)
  - 1285084-54.2024.5.02.0451: R$ 206.000
- **Negativação indevida**: 1 processo (média R$ 30.045; σ R$ 14.702)
  - 1087109-56.2024.8.26.0693: R$ 59.500
- **Vício do produto**: 1 processo (média R$ 20.036; σ R$ 12.214)
  - 1174218-25.2023.8.26.0247: R$ 46.000

---

## **Recomendação**

**Revise os itens 13 e 7 com prioridade**: a concentração de 12 ações em um único advogado com petições idênticas é padrão que justifica aprofundamento. Use `rastrear_entidade("MG999001")` para mapear esse advogado em todas as carteiras e `ver_processo(cnj)` para confirmar o padrão em cada auto.

**Fonte**: Recomendação CNJ 159/2024, Anexo A (itens 6, 7, 13 e 16). Dados fictícios.

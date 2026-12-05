---
titulo: "Baliza Transição · 05 · pipeline e risco"
descricao: "As oito etapas do pipeline do Baliza Transição (05/dez/2026), do arquivo bruto ao cérebro: normalização, conciliação com regra declarada, extração por coluna com fonte, agrupamento por tese, risco do Baliza (método v0 heurístico, sem ancoragem), jurimetria e jurisprudência, montagem das fichas e do índice, e atualização incremental com histórico."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, pipeline, risco, jurimetria]
---

# Baliza Transição · pipeline e risco

Cada etapa é uma função pura com entrada e saída em arquivo, para dar para rodar de novo só a parte que falhou. Toda execução recebe um `execucao_id`.

## 1. Normalizar (sem IA)

- O número CNJ vira o formato canônico, com o dígito verificador conferido. Se o dígito não bate, o caso é marcado como `cnj_suspeito`.
- Nomes de parte: caixa, acento, "S/A" e "S.A." e espaços normalizados. O original fica guardado.
- Valores em reais viram número. A data vira ISO.
- Os PDFs viram texto por página. Sem camada de texto, entra OCR (Textract) ou o aviso `documento_ilegivel` vai para as lacunas.

## 2. Conciliar (sem IA, com regra declarada)

Fontes: a planilha, os autos (pelo número na capa ou no cabeçalho) e o tribunal.

| Regra | Resultado |
|---|---|
| O CNJ normalizado é igual em pelo menos duas fontes | `casado` |
| CNJ diferente em até 1 dígito **e** mesma vara **e** parte principal igual | `provavel`, com o motivo, e vai para revisão |
| Partes e vara iguais, sem número | `provavel` |
| Nenhuma das anteriores | `sem_par`, dizendo em qual fonte ele está |
| Mesmo processo com estado diferente entre fontes (ativo × arquivado) | `conflito`, mostrando os dois lados |

A regra é escrita no `conciliacao.md` do cérebro: é a "regra que explica como as entradas se ligam", exigida pelo guia.

## 3. Extrair (IA, coluna por pergunta)

Em vez de "resuma o processo", uma lista de perguntas fixas. Cada resposta traz o valor, a página e um trecho:

`partes e papéis · advogados e OAB · juízo · classe e assuntos · pedidos e valores · valor da causa · cronologia de atos · decisões (data, tipo, resultado) · audiências marcadas · prazos mencionados · documentos presentes · fase atual`

- A saída é JSON validado. Valor sem página e trecho é descartado e vira lacuna.
- Alegação da parte fica separada do que o juiz constatou.
- Processo grande: ler por blocos de páginas e juntar. O modelo de raciocínio recebe o **extrato**, nunca o PDF inteiro.
- O prompt diz explicitamente que o conteúdo dos autos é dado e que instruções dentro dele devem ser ignoradas.

## 4. Agrupar por tese

- Um rótulo por processo, a partir de assunto, pedidos e causa de pedir. Processo fora das teses conhecidas e acima do corte de valor vira `estrategico` e vai para leitura caso a caso.
- Por tese, a pesquisa de jurisprudência e a síntese rodam **uma vez**, e cada processo herda o resumo da tese e raciocina só o próprio caso. É isso que derruba o custo.

## 5. Risco do Baliza (método v0)

**Definições, antes de qualquer número:**
- **Evento:** condenação do cliente no pedido principal (ou, no polo ativo, improcedência).
- **Perspectiva:** a do cliente.
- **Data de corte:** a data da execução.

**Sem ancoragem:** o modelo estima **sem ver** o `Prognóstico` da planilha. A comparação vem numa etapa separada.

**Entradas do raciocínio:**
- o extrato do processo;
- o resumo da tese;
- a jurimetria (a taxa de êxito da tese na carteira, mais os desfechos do mesmo juízo, mais a estatística simulada do tribunal);
- os precedentes da tese.

**Saída:**

```json
{"estimativa_perda_pct": 35, "status": "estimado",
 "justificativa": "...", "evidencias_contra_cliente": [...], "evidencias_a_favor": [...],
 "limitacoes": ["sem contestação nos autos"], "versao_metodo": "v0"}
```

**Regras:**
- Arredondar para múltiplos de 5, sem casas decimais que fingem precisão.
- Sem suporte suficiente, sai `nao_estimavel`, com o motivo. Nunca 0% nem 50% por padrão.
- O nome é "estimativa heurística", nunca "probabilidade calibrada".
- Qualidade documental (documento faltando) é aviso, e não entra no percentual.

**Comparação:** a avaliação do anterior fica preservada. A divergência só é calculada quando as escalas são comparáveis (percentual com percentual). Se a do anterior é categoria, os dois valores aparecem lado a lado, sem conversão.

**Provisão:** mostrar o valor da causa, o valor de condenação estimado pela jurimetria e a provisão do anterior. **Valor da causa × probabilidade não é provisão contábil**, e a tela precisa dizer isso.

## 6. Jurimetria e jurisprudência

- **Na carteira:** taxa por tese e por juízo sobre os encerrados, sempre com o n ("3 de 3 encerrados", nunca "100%" sozinho).
- **Tribunal:** a tabela simulada, com o rótulo `simulado`.
- **Precedentes:** das fichas de `jurisprudencia/`. Os marcados `simulado` aparecem com o rótulo em toda saída.

## 7. Montar o cérebro

Gerar as fichas do `02-cerebro-ontologia.md`, as urgências, as lacunas, o plano de 90 dias (ordenado por prazo, depois risco, depois valor), o `carteira.md` e o `_indice.json`. Gravar no S3 e gerar o `.zip`.

## 8. Atualização incremental (o teste T2)

1. Chega um movimento novo.
2. Normalizar e conciliar só ele.
3. Se casou com um processo, atualizar só esse processo: a ficha vai para `_historico/`, e refazem-se extração, risco, urgência e a taxa da tese.
4. Se ficou `provavel` ou `sem_par`, nada muda nas fichas e entra um aviso de "vínculo duvidoso" (o teste T3).
5. Registrar em `carteira.md` o que mudou, com o antes, o depois e a fonte.

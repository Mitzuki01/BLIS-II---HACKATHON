# Eval da extração: a IA melhora? (H4)

Rodado em 05/12/2026 contra **Bedrock e Textract reais** (us-east-1). Reproduzir:

```bash
PYTHONPATH=. python scripts/eval/gerar_ouro.py   # 20 PDFs + gabarito em data/eval/ouro/
PYTHONPATH=. python scripts/eval/rodar.py        # data/eval/resultados.json (métricas, erros e predições)
PYTHONPATH=. python scripts/eval/rodar.py --pos-correcao   # só os B (Haiku), gravados com sufixo _pos_correcao
```

## Conjunto ouro

20 petições iniciais sintéticas (fictícias, CNJ com DV mod 97 válido), 8 campos cada: `cnj`, `valor_causa`, `autor`,
`reu`, `oab`, `vara`, `departamento`, `tese`.

| grupo | n | o que tem |
|---|---|---|
| fácil | 8 | âncoras claras (`Processo nº`, `AUTOR:`, `Valor da causa: R$`, `OAB/SP 123456`) |
| médio | 6 | partes em parágrafo corrido, valor sem âncora padrão ("o proveito econômico perseguido corresponde a R$..."), OAB em formato estranho (`OAB-SP n.º 123.456`, `OAB 123456 SP`, "Seção SP, sob o n.º") |
| difícil | 4 | CNJ com ruído (`6795524- 95.2025...`), protocolo com DV inválido ao lado, extenso divergente do numeral, duas varas citadas, partes só em lista pontilhada |
| escaneado | 2 | página como imagem (JPEG, rotação ±0,8°, sal e pimenta, blur) → OCR pelo Textract |

Match normalizado: CNJ por dígitos; valor com tolerância de R$ 0,01; OAB normalizada (`SP123456`); vara por contenção
("3 vara civel" dentro do texto extraído); nomes iguais sem acento/pontuação, ou um contido no outro com ≥ 2 palavras;
departamento e tese por igualdade exata. Campo vazio conta como erro.

## Resultados (20 documentos, 160 campos)

| cenário | modelo | acurácia | cobertura | erro confiante¹ | chamadas IA | tool use malformado | custo US$/1000 docs² | latência média (p95) |
|---|---|---|---|---|---|---|---|---|
| **A** só regras | — | 78,1% | 80,0% | 1 | 0 | — | 0 | 0,5 s (2,8 s)³ |
| **B** regras + IA < 0,8 (padrão) | Haiku 4.5 | 93,1% | 93,8% | 1 | 26 | 3 | 3,44 | 2,0 s (4,7 s) |
| **C** só IA | Haiku 4.5 | **100%** | 100% | 0 | 40 | 0 | 7,35 | 3,7 s (5,3 s) |
| **D** = B + retry no malformado | Haiku 4.5 | 93,1% | 93,8% | 1 | 32 | 9 | 4,39 | 2,5 s (8,1 s) |
| **B após correção**⁴ | Haiku 4.5 | **99,4%** | 100% | 1 | 26 | 0 | 4,07 | 2,3 s (4,0 s) |

¹ campo preenchido, errado e com confiança ≥ 0,8. O único caso em A/B/D é `reu = "União"` contra o gabarito
"União (Fazenda Nacional)": discutível (a parte é a União; "Fazenda Nacional" é quem a representa).
² só Bedrock, tokens × preço on-demand (Haiku 4.5 US$ 1/5 por Mtok de entrada/saída; Sonnet 4.5 US$ 3/15).
Textract: 4 páginas OCR, US$ 0,006 no total (US$ 1,50/1000 páginas), igual em todos os cenários (cache por imagem).
³ inclui OCR das páginas escaneadas.
⁴ mesmo cenário B, re-rodado em 05/12/2026 depois da correção em `baliza/ingest/llm.py` (schema plano + detecção de
saída malformada com um retry pedindo todos os campos). As linhas B e D acima são as de antes da correção, mantidas
para comparação. O único erro restante é o `reu = "União"` da nota 1.

Acurácia por campo:

| campo | A | B | C | B após correção |
|---|---|---|---|---|
| cnj | 80% | 90% | 100% | 100% |
| valor_causa | 80% | 95% | 100% | 100% |
| autor | 50% | 85% | 100% | 100% |
| reu | 45% | 80% | 100% | 95% |
| oab | 80% | 95% | 100% | 100% |
| vara | 100% | 100% | 100% | 100% |
| departamento | 90% | 100% | 100% | 100% |
| tese | 100% | 100% | 100% | 100% |

Por dificuldade (acurácia): A fácil 98% · médio 56% · difícil 62% · escaneado 94%; B 98% · 92% · 81% · 100%; C 100% em todos;
B após correção 98% · 100% · 100% · 100%.

## Escolha de modelo (cenário B nos 10 médios e difíceis)

| modelo | acurácia | tool use malformado | custo US$/1000 docs | latência média | cenário C no mesmo subconjunto |
|---|---|---|---|---|---|
| Haiku 4.5 (`us.anthropic.claude-haiku-4-5-20251001-v1:0`) | 87,5% | 3 de 18 | 5,25 | 2,6 s | 100% · US$ 7,38 · 3,4 s |
| Sonnet 4.5 (`us.anthropic.claude-sonnet-4-5-20250929-v1:0`) | 97,5% | 1 de 18 | 16,90 | 5,1 s | 98,8% · US$ 22,90 · 6,7 s |
| Haiku 4.5, após correção | **100%** | 0 de 18 | 6,36 | 3,0 s | (não re-rodado) |

O Sonnet mais novo listado em `list_inference_profiles` é `us.anthropic.claude-sonnet-5-5`, mas a role do workshop
recebe `AccessDeniedException` no `InvokeModel`; ficou fora do eval.

**Recomendação:** manter o **Haiku 4.5** e corrigir o formato da chamada (abaixo), em vez de pagar 3,2× pelo Sonnet.
Confirmado após a correção: o Haiku no B foi a 100% nos médios/difíceis, acima do Sonnet sem correção, a ~38% do custo.
O ganho do Sonnet no cenário B vem quase todo de ele quebrar menos o tool use, não de ler melhor: no cenário C,
com o mesmo texto, o Haiku acerta 100% e o Sonnet 98,8% (errou a tese de um caso, criando `nova:` em vez de usar
`insalubridade` do catálogo). A US$ 3–7 por mil documentos, custo não decide; latência e confiabilidade do formato decidem.

## Conclusões honestas

1. **A IA melhora, e muito, onde não há âncora.** Só regras acertam 56% dos médios e 62% dos difíceis; com a IA abaixo
   do limiar (B), 92% e 81%. Autor e réu sem rótulo `AUTOR:` são o grande buraco das regras (50% e 45%). Nos fáceis a
   IA não acrescenta nada (98% → 98%) e quase não é chamada, que é o comportamento desejado. Vara, departamento e tese já
   estavam bons nas regras/catálogo neste conjunto e a IA não mudou nada ali.
2. **O cenário B perde para o "só IA" por um defeito de formato, não de inteligência.** Em 3 de 26 chamadas o Haiku
   devolveu o tool use quebrado: em vez de `{campo: {valor, fonte, trecho}}`, veio
   `{"valor_causa": "\n<parameter name=\"valor\">12000.75", "fonte": ..., "trecho": ...}` e os demais campos sumiram.
   `llm.completar` tratava isso como "IA não encontrou" e o processo ficava com lacunas (doc 13 perdeu 4 campos). O defeito
   é **determinístico** para o mesmo prompt (temperatura 0): repetir a chamada (cenário D) gastou 28% a mais e não
   recuperou nada (9 de 9 tentativas malformadas). Acontece com o prompt do B (subconjunto de campos + lista de falhas
   das regras); com o prompt do C (todos os campos, sem lista de falhas) foram 0 de 40. **Corrigido** em
   `baliza/ingest/llm.py`: schema achatado (`cnj`, `cnj_fonte`, `cnj_trecho` no primeiro nível, tipos simples),
   detecção de saída malformada (não-objeto, campo pedido ausente ou `<parameter` vazado) com **um** retry pedindo todos
   os campos sem a lista de falhas, e a mesma revalidação de antes. Re-medido: **0 de 26** chamadas malformadas, B foi
   de 93,1% a 99,4% (100% nos médios/difíceis), a US$ 4,07/1000 docs contra 7,35 do C. O retry nem chegou a disparar
   no eval: o schema plano sozinho eliminou o defeito; o retry fica como rede de proteção (custo extra só quando quebra).
3. **Erro confiante é raro em todos os cenários, mas o conjunto é fácil demais para a IA.** Os validadores (DV do CNJ,
   valor que precisa aparecer literalmente no texto, OAB normalizada, departamento da lista) seguram a IA: zero erros
   confiantes vindos da IA no B, D e C-Haiku. Só que 100% no C significa que estes 20 PDFs curtos (≤ 2 páginas, bem
   abaixo do recorte de 6 mil caracteres) não estressam o modelo. Antes de confiar no número, o conjunto precisa de autos
   reais longos (o recorte passa a importar), litisconsórcio, emendas à inicial que mudam o valor e OCR ruim de verdade.
   Também não medimos o efeito de prompt injection nos autos.

## Fine-tuning: por que não fizemos

Não houve tempo: um ajuste fino sério pede um conjunto rotulado de centenas a milhares de exemplos, uma rodada de
treino e uma reavaliação limpa, e o hackathon tem horas. Também não haveria como saber se ajudou sem antes ter este
eval. O que faríamos depois: usar o próprio gerador e o gabarito deste eval (ampliado com autos reais anonimizados e
revisados por advogado) mais o corpus **LeNER-Br** (entidades nomeadas em textos jurídicos brasileiros) para montar
pares texto → campos; ajustar um modelo pequeno e barato no Bedrock (por exemplo o **Amazon Nova Micro**, que aceita
fine-tuning) só para a extração de partes, valor e OAB; e compará-lo neste mesmo eval contra o Haiku 4.5 com o prompt
corrigido. Só valeria a pena se ganhasse em latência ou custo sem perder acurácia, o que hoje não sabemos.

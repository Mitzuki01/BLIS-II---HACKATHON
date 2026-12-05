# Ontologia do grafo · revisão crítica (H5)

Revisão de `baliza/graph/schema.cypher`, `baliza/graph/carga.py`, `baliza/graph/chaves.py` e `baliza/graph/queries.py`
pelo olhar do direito processual brasileiro. **Nada foi alterado no schema**: este documento só registra o que está
bom, o que está frágil e o que recomendamos mudar depois do hackathon.

## 1. A ontologia como está

```mermaid
graph LR
  Escritorio[Escritorio<br/>nome]
  Carteira[Carteira<br/>id]
  Processo[Processo<br/>cnj 20 dígitos]
  Empresa[Empresa<br/>cnpj]
  Grupo[GrupoEconomico<br/>raiz CNPJ 8]
  Pessoa[Pessoa<br/>chave doc:CPF ou nome:]
  Advogado[Advogado<br/>oab UF+número]
  Tese[Tese<br/>id]
  Dep[Departamento<br/>nome]
  Comarca[Comarca<br/>tribunal+nome]
  Tribunal[Tribunal<br/>sigla]
  Documento[Documento<br/>hash]
  Caso[CasoHistorico<br/>oab+cnj]
  Alerta[Alerta<br/>id rec159-Ann]

  Processo -- NA_CARTEIRA --> Carteira
  Carteira -- ORIGINOU_DE --> Escritorio
  Carteira -- ALVO --> Empresa
  Empresa -- DO_GRUPO --> Grupo
  Empresa -- "PARTE_EM {polo}" --> Processo
  Pessoa -- "PARTE_EM {polo}" --> Processo
  Advogado -- "REPRESENTA {polo}" --> Processo
  Processo -- "SOBRE_TESE {confianca, origem}" --> Tese
  Tese -- DO_DEPARTAMENTO --> Dep
  Processo -- "DO_DEPARTAMENTO {confianca, origem}" --> Dep
  Processo -- TRAMITA_EM --> Comarca
  Comarca -- DO_TRIBUNAL --> Tribunal
  Processo -- TEM_DOCUMENTO --> Documento
  Advogado -- "ATUOU_EM {resultado, exito_esperado}" --> Caso
  Processo -- "SUGERIDO_PARA {score, motivo, status}" --> Advogado
  Processo -- "ACEITO_POR {em}" --> Advogado
  Alerta -- ENVOLVE --> Processo
  Alerta -- ENVOLVE --> Advogado
  Alerta -- ENVOLVE --> Pessoa
```

## 2. Leitura crítica, tema a tema

### CNJ como chave do processo: certo, com dois furos

O número único (Res. CNJ 65/2008, `NNNNNNN-DD.AAAA.J.TR.OOOO`, DV mod 97) é a chave natural certa: é nacional, estável
entre instâncias do mesmo processo e já carrega segmento (J), tribunal (TR) e unidade de origem (OOOO). Guardar 20
dígitos sem máscara (`chaves.cnj20`) evita duplicata por formatação.

Furos:
- **Processo sem CNJ válido vira `TMP-<n>`** e `cnj20("TMP-1")` devolve `"TMP-1"`. Duas carteiras com `TMP-1` caem no
  **mesmo nó** pelo `MERGE (p:Processo {cnj: ...})`. A chave provisória precisa incluir a carteira (`TMP:<carteira>:<n>`).
- **Mesmo CNJ em duas carteiras** (o caso do rastreio comprador × vendedor) também é o mesmo nó, o que é desejável,
  mas as propriedades de *opinião* (`avaliacao_advogado`, `risco_comprador`, `exito_baliza`, `diverge`, `carteira_id`)
  são sobrescritas pela última carga. Fato do processo e visão de cada carteira estão misturados no mesmo nó.

### Polo ativo/passivo e litisconsórcio

`PARTE_EM {polo}` é o desenho certo (a parte não "é" autora; ela é autora *naquele* processo). Mas:
- a carga cria **uma** parte contrária e **uma** empresa por processo (`parte_contraria`, `empresa`). Litisconsórcio
  ativo (vários autores, típico em ação coletiva de consumidor e em reclamação plúrima) e passivo (banco + correspondente,
  tomadora + prestadora na terceirização, Súmula 331 do TST) se perdem;
- só existem `ativo`/`passivo`. Terceiros relevantes para due diligence ficam de fora: assistente, denunciado à lide,
  chamado ao processo, terceiro interessado, e o próprio Ministério Público como *custos legis*;
- `REPRESENTA {polo}` liga o advogado ao processo, não à parte. Com litisconsórcio, não dá para saber quem o advogado
  representa (e a procuração é por parte).

### Grupo econômico pela raiz do CNPJ: nome enganoso

A raiz (8 primeiros caracteres) identifica a **mesma pessoa jurídica** (matriz e filiais), não um grupo econômico.
Grupo econômico no direito do trabalho (CLT, art. 2º, §§ 2º e 3º) e na prática societária reúne CNPJs com raízes
**diferentes** sob controle ou interesse comum. Para o rastreio entre carteiras a raiz é a chave certa; o nome do nó é
que promete mais do que entrega. Grupo de verdade só por fonte externa (QSA da Receita, declaração do cliente).
Ponto positivo: `chaves.alnum` já aceita o CNPJ alfanumérico (IN RFB 2.229/2024, a partir de julho de 2026).

### OAB/UF e inscrição suplementar

A chave `SP123456` trata a inscrição como se fosse o advogado. Pelo Estatuto (Lei 8.906/1994, art. 10, § 2º), quem
atua com habitualidade (mais de cinco causas por ano) em outra seccional precisa de **inscrição suplementar**: a mesma
pessoa tem `SP123456` e `RJ234567`, e hoje vira dois nós. Isso quebra justamente o A13 (mesmo advogado, muitos autores)
quando a advocacia de massa se espalha por vários estados. Também falta o tipo da inscrição (principal, suplementar,
estagiário `E`, transferida). `chaves.uf_oab` × `chaves.uf_tribunal` já permitem o sinal "atua fora da UF de inscrição",
mas sem o nó da pessoa não dá para saber se há suplementar.

### Classe e assunto: TPU ausente

`ProcessoBruto` tem `classe` e `assuntos[].codigo` (TPU, Res. CNJ 46/2007), e `Movimento.codigo` também, mas o grafo
só tem `Tese` (nossa taxonomia). Sem `Classe` e `Assunto` com código TPU:
- não dá para cruzar com DataJud/jurimetria pública, que agrega por código TPU;
- a classificação por departamento perde o atalho mais confiável (assunto TPU → área);
- `Tese` acaba fazendo dois papéis: a questão jurídica (nossa) e o assunto oficial (do CNJ).

### Rec. CNJ 159/2024 como alertas: desenho certo

Modelar as condutas do Anexo A como `Alerta` ligado por `ENVOLVE` é o tom correto: a recomendação fala em **indícios**
de litigância abusiva, que exigem análise do juiz, e não em conclusão. O nó guarda regra, gravidade e escopo. Faltam:
a versão do limiar usado (`A13_MIN_AUTORES = 8` é uma escolha nossa, não da recomendação), a data da análise e a
evidência (quais arestas dispararam), para o alerta ser auditável e reproduzível.

### LGPD: CPF em claro na chave

`Pessoa.chave = "doc:" + CPF` grava o CPF em claro como chave e o índice full-text cobre `nome`. Para due diligence
o tratamento tem base legal (LGPD, art. 7º, VI e IX; art. 11 não se aplica porque CPF não é dado sensível), mas
minimização (art. 6º, III) e segurança (art. 46) pedem pseudonimização. Atenção: **SHA-256 puro de CPF não protege**,
porque há só ~10⁹ CPFs válidos e a tabela inteira se calcula em minutos. Tem de ser HMAC com segredo guardado fora do
banco (Secrets Manager), e o CPF mascarado (`***.456.789-**`) só para exibição.

## 3. Consultas de exemplo (Cypher)

**Rastreio entre carteiras pela raiz do CNPJ** (a empresa-alvo de uma carteira aparece em processos de outra):
```cypher
MATCH (g:GrupoEconomico {raiz: $raiz})<-[:DO_GRUPO]-(e:Empresa)-[pe:PARTE_EM]->(p:Processo)-[:NA_CARTEIRA]->(c:Carteira)
OPTIONAL MATCH (c)-[:ORIGINOU_DE]->(esc:Escritorio)
RETURN c.id AS carteira, esc.nome AS escritorio, e.nome AS empresa, pe.polo AS polo,
       count(DISTINCT p) AS processos, sum(p.valor_causa) AS soma_valor_causa
ORDER BY processos DESC
```

**Mesmo advogado adverso nas duas carteiras** (o vendedor e o comprador enfrentam o mesmo patrono):
```cypher
MATCH (a:Advogado)-[:REPRESENTA]->(p1:Processo)-[:NA_CARTEIRA]->(c1:Carteira {id: $origem}),
      (a)-[:REPRESENTA]->(p2:Processo)-[:NA_CARTEIRA]->(c2:Carteira {id: $destino})
RETURN a.oab, a.nome, collect(DISTINCT p1.cnj) AS na_origem, collect(DISTINCT p2.cnj) AS no_destino
```

**Alerta A13** (mesmo advogado adverso, ≥ 8 autores distintos, mesma tese; o que `queries.Q_A13` roda):
```cypher
MATCH (a:Advogado)-[:REPRESENTA]->(p:Processo)-[:SOBRE_TESE]->(t:Tese)
WHERE NOT coalesce(a.interno, false) AND ($carteira IS NULL OR p.carteira_id = $carteira)
OPTIONAL MATCH (pe:Pessoa)-[:PARTE_EM {polo: 'ativo'}]->(p) WHERE NOT coalesce(pe.ente_publico, false)
WITH a, t, collect(DISTINCT p.cnj) AS ps, count(DISTINCT pe) AS autores,
     collect(DISTINCT p.comarca) AS comarcas
WHERE autores >= 8
RETURN a.oab, a.nome, t.id AS tese, autores, size(ps) AS processos, comarcas
ORDER BY autores DESC
```

**Matching processo → advogado interno** (quem já ganhou a mesma tese, de preferência no mesmo tribunal;
`exito_esperado` baixo com resultado bom pesa mais, porque era caso difícil):
```cypher
MATCH (p:Processo {cnj: $cnj})-[:SOBRE_TESE]->(t:Tese)
MATCH (a:Advogado {interno: true})-[at:ATUOU_EM]->(ch:CasoHistorico {tese: t.id})
WITH p, a, count(ch) AS casos,
     avg(CASE at.resultado WHEN 'ganho' THEN 1.0 WHEN 'parcial' THEN 0.5 ELSE 0.0 END) AS taxa,
     avg((100 - at.exito_esperado) / 100.0) AS dificuldade,
     sum(CASE WHEN ch.tribunal = p.tribunal THEN 1 ELSE 0 END) AS no_tribunal
WHERE casos >= 2 AND NOT (p)-[:ACEITO_POR]->(a)
RETURN a.oab, a.nome, casos, round(taxa * 100) AS exito_pct, round(dificuldade * 100) AS dificuldade_media, no_tribunal
ORDER BY taxa * (0.5 + dificuldade) DESC, no_tribunal DESC LIMIT 5
```

Observação: `Advogado` hoje mistura o time interno (`interno = true`, vindo da carga de advogados) e o advogado
adverso (vindo dos processos) no mesmo rótulo e na mesma chave OAB. Se um advogado da equipe já atuou contra a
empresa, os dois papéis colapsam num nó só, o que pode ser útil (conflito de interesse) mas precisa estar explícito.

## 4. Ajustes recomendados (não aplicados)

1. **Separar fato de opinião.** `Processo` (chave CNJ) guarda só o que é do processo (classe, órgão, partes, valor da
   causa, andamentos). A visão de cada carteira vai para a aresta `(Processo)-[:NA_CARTEIRA {avaliacao_advogado,
   risco_comprador, exito_baliza, diverge, recebido_em}]->(Carteira)` ou para um nó `PosicaoNaCarteira`. E a chave
   provisória passa a ser `TMP:<carteira>:<n>`. Resolve a sobrescrita e a colisão de `TMP-1`.
2. **Litisconsórcio e representação por parte.** Carga com todas as partes (`partes[]` do `ProcessoBruto`), polo
   ampliado (`ativo | passivo | terceiro`, com `papel`: assistente, denunciado, MP) e representação ligada à parte:
   `(Advogado)-[:REPRESENTA {polo, parte: <chave>}]->(Processo)` ou um nó `Procuracao`.
3. **Advogado ≠ inscrição.** `(:Advogado {id})-[:INSCRITO {tipo: principal|suplementar|estagiario, situacao}]->
   (:InscricaoOAB {uf, numero})`. A13 e matching agregam pelo advogado; o alerta "atua fora da UF sem suplementar"
   vira consulta direta.
4. **TPU como nós.** `(:Classe {codigo})` e `(:Assunto {codigo})` da TPU ligados ao processo; `Tese` liga-se aos
   assuntos que cobre (`(:Tese)-[:ABRANGE]->(:Assunto)`). Departamento passa a sair do assunto quando houver código.
   Junto, `(:OrgaoJulgador {codigo_serventia})` no lugar de `vara` como texto, para jurimetria por juízo.
5. **LGPD e nomes honestos.** `Pessoa.chave = "cpf:" + HMAC-SHA256(segredo, cpf)` e `cpf_mascarado` para exibição;
   renomear `GrupoEconomico` para `RaizCNPJ` (ou manter o rótulo e acrescentar `(:GrupoEconomico)` de verdade, só com
   fonte: QSA ou declaração); `Alerta` com `versao_regra`, `limiar`, `avaliado_em` e `evidencia`.

// Ontologia Baliza · Neo4j 5 (Aura Free compatível: sem GDS)
// Chaves normalizadas: Processo.cnj = 20 dígitos (sem CNJ válido: "<carteira_id>:TMP-n"); Empresa.cnpj = 14 chars
// (só dígitos/alfanum); Advogado.oab = "SP123456"; Pessoa.chave = "cpf:<HMAC-SHA256>" | "doc:<CNPJ>" | "nome:<nome>"
// (CPF nunca em claro: chaves.chave_cpf, segredo BALIZA_HMAC_KEY).

CREATE CONSTRAINT processo_cnj IF NOT EXISTS FOR (n:Processo) REQUIRE n.cnj IS UNIQUE;
CREATE CONSTRAINT carteira_id IF NOT EXISTS FOR (n:Carteira) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT escritorio_nome IF NOT EXISTS FOR (n:Escritorio) REQUIRE n.nome IS UNIQUE;
CREATE CONSTRAINT empresa_cnpj IF NOT EXISTS FOR (n:Empresa) REQUIRE n.cnpj IS UNIQUE;
CREATE CONSTRAINT grupo_raiz IF NOT EXISTS FOR (n:GrupoEconomico) REQUIRE n.raiz IS UNIQUE;
CREATE CONSTRAINT pessoa_chave IF NOT EXISTS FOR (n:Pessoa) REQUIRE n.chave IS UNIQUE;
CREATE CONSTRAINT advogado_oab IF NOT EXISTS FOR (n:Advogado) REQUIRE n.oab IS UNIQUE;
CREATE CONSTRAINT tese_id IF NOT EXISTS FOR (n:Tese) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT departamento_nome IF NOT EXISTS FOR (n:Departamento) REQUIRE n.nome IS UNIQUE;
CREATE CONSTRAINT tribunal_sigla IF NOT EXISTS FOR (n:Tribunal) REQUIRE n.sigla IS UNIQUE;
CREATE CONSTRAINT comarca_chave IF NOT EXISTS FOR (n:Comarca) REQUIRE n.chave IS UNIQUE;
CREATE CONSTRAINT documento_hash IF NOT EXISTS FOR (n:Documento) REQUIRE n.hash IS UNIQUE;
CREATE CONSTRAINT alerta_id IF NOT EXISTS FOR (n:Alerta) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT caso_historico_id IF NOT EXISTS FOR (n:CasoHistorico) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT precedente_id IF NOT EXISTS FOR (n:Precedente) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT norma_urn IF NOT EXISTS FOR (n:Norma) REQUIRE n.urn IS UNIQUE;

// risco/êxito/avaliação saíram do nó Processo (agora na aresta NA_CARTEIRA): o índice antigo não serve mais
DROP INDEX processo_risco IF EXISTS;
CREATE INDEX processo_id IF NOT EXISTS FOR (n:Processo) ON (n.id);
CREATE INDEX processo_resumo_hash IF NOT EXISTS FOR (n:Processo) ON (n.resumo_hash);
CREATE INDEX alerta_escopo IF NOT EXISTS FOR (n:Alerta) ON (n.escopo);
CREATE FULLTEXT INDEX nomes IF NOT EXISTS FOR (n:Pessoa|Empresa|Advogado) ON EACH [n.nome];

// Arestas (documentação):
// (Processo)-[:NA_CARTEIRA {carteira_id, avaliacao_advogado, exito_baliza, risco_comprador, diverge,
//     sentido_divergencia, nao_estimavel_motivo, justificativa, lacunas}]->(Carteira)   // visão de cada carteira
// (Carteira)-[:ORIGINOU_DE]->(Escritorio)
// (Carteira)-[:ALVO]->(Empresa)-[:DO_GRUPO]->(GrupoEconomico)          // rastreio entre carteiras pela raiz do CNPJ
// (Empresa|Pessoa)-[:PARTE_EM {polo}]->(Processo)
// (Advogado)-[:REPRESENTA {polo}]->(Processo)                           // advogado das partes (adverso)
// (Processo)-[:SOBRE_TESE {confianca, origem}]->(Tese)-[:DO_DEPARTAMENTO]->(Departamento)
// (Processo)-[:DO_DEPARTAMENTO {confianca, origem}]->(Departamento)
// (Processo)-[:TRAMITA_EM]->(Comarca)-[:DO_TRIBUNAL]->(Tribunal)
// (Processo)-[:TEM_DOCUMENTO]->(Documento)
// (Advogado)-[:ATUOU_EM {resultado, exito_esperado, encerrado_em}]->(CasoHistorico)  // histórico p/ ganhabilidade
// (Processo)-[:SUGERIDO_PARA {score, motivo, status}]->(Advogado)       // matching ≠ aceite
// (Processo)-[:ACEITO_POR {em}]->(Advogado)
// (Alerta)-[:ENVOLVE]->(Processo|Advogado|Pessoa|Tese)                   // alertas do escopo recriados a cada cálculo
// (Precedente|Norma)-[:FUNDAMENTA {artigos}]->(Tese)                     // enriquecimento Basaltu

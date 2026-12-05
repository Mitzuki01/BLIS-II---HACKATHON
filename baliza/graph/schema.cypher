// Ontologia Baliza · Neo4j 5 (Aura Free compatível: sem GDS)
// Chaves normalizadas: Processo.cnj = 20 dígitos; Empresa.cnpj = 14 chars (só dígitos/alfanum); Advogado.oab = "SP123456"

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

CREATE INDEX processo_risco IF NOT EXISTS FOR (n:Processo) ON (n.risco_comprador);
CREATE FULLTEXT INDEX nomes IF NOT EXISTS FOR (n:Pessoa|Empresa|Advogado) ON EACH [n.nome];

// Arestas (documentação):
// (Processo)-[:NA_CARTEIRA]->(Carteira)-[:ORIGINOU_DE]->(Escritorio)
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
// (Alerta)-[:ENVOLVE]->(Processo|Advogado|Pessoa|Empresa)

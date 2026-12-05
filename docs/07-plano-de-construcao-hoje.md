---
titulo: "Baliza Transição · 07 · plano de construção de hoje"
descricao: "Os seis blocos de construção do Baliza Transição no BLIS II (05/dez/2026), com entregável e critério de pronto de cada um; os papéis no time; o corte se o tempo apertar; o pitch de quatro slides; o roteiro da demo de quatro minutos; e o vídeo de backup."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, plano, hackathon]
---

# Baliza Transição · plano de hoje

Ordem pensada para que, se o tempo acabar em qualquer bloco, já exista algo demonstrável.

| Bloco | Entregável | Pronto quando |
|---|---|---|
| **B1 · base** | Repositório criado, docs copiados, `.env` configurado, acesso ao Bedrock testado com uma chamada e o gerador da carteira fictícia rodando (`04`) | 40 processos, autos em PDF, planilha, metadados e gabarito no S3 |
| **B2 · conferência** | Normalizar e conciliar (`05` §1–2) e gerar `conciliacao.md` e `urgencias.md` | Os pares batem com o gabarito: 2 prováveis, 1 sem par, 1 conflito e as 2 urgências encontradas |
| **B3 · extração** | Extração por coluna com fonte (`05` §3) e as fichas de processo, parte, juízo, decisão, nota do anterior, documento e lacuna | Ficha do P-17 completa, com todos os campos com fonte; documento ilegível e injeção de instrução tratados |
| **B4 · Baliza** | Teses, risco, jurimetria e jurisprudência (`05` §4–6) e o plano de 90 dias | Todo processo com estimativa ou com "não estimável" e o motivo; divergência com o anterior; taxa por tese com n |
| **B5 · integração** | Servidor MCP com as 7 ferramentas (`06`), o `.zip` e a tela da demo | O Claude ou o Devin respondem às 4 perguntas do roteiro com fonte |
| **B6 · prova** | Testes T1, T2 e T3 automatizados contra o gabarito, vídeo de backup e os 4 slides | Planilha de evidência (entrada, esperado, observado, fonte) preenchida pela execução real |

**Se apertar, corte nesta ordem:** o plano de 90 dias, depois a tela (demo direto no chat da IA com MCP), depois a jurisprudência real (fica só a simulada, marcada). **Nunca corte:** a fonte por campo, o teste T2 e os avisos e lacunas.

## Papéis (sugestão)

- **Dev 1:** dados fictícios, normalização, conciliação e testes (B1, B2 e B6).
- **Dev 2:** infraestrutura AWS, extração, MCP e tela (B1, B3 e B5).
- **Jurídico do time:** revisa os autos fictícios (se soam reais), as teses, os precedentes e a regra de risco (B1 e B4).
- **Josué:** arquitetura do cérebro, critérios do Baliza, pitch e demo (B4 e B6).

Usar o Devin ou o Claude Code com os prompts do `08`. Um agente por bloco, e nada de vários agentes conversando entre si: o custo de tokens explode.

## Pitch: 4 slides (o formato do guia)

1. **Dor:** "um escritório herda 40, 400 ou 4.000 processos. Recebe planilha, PDF e e-mail que não batem. Prazo perdido, provisão errada e semanas de associado conferindo."
2. **Solução:** "o Baliza Transição entrega a carteira dentro de um cérebro: conferida, com partes, decisões, notas do anterior, teses, risco e lacunas, cada coisa com a fonte. O escritório liga à IA que já usa."
3. **Fluxo:** planilha, autos e tribunal → conciliação com regra → extração com fonte → tese e risco → cérebro → MCP → IA do escritório.
4. **Evidência:** os números da execução contra o gabarito (pares, urgências, campos com fonte) e o T2 com antes e depois. **Limitação real:** risco heurístico, ainda não calibrado contra desfecho real, e dados fictícios.

## Demo: 4 minutos

| Tempo | O quê |
|---|---|
| 0:00–0:40 | Dor, slide 1 |
| 0:40–1:10 | Solução e fluxo, slides 2 e 3 |
| 1:10–2:10 | T1: a carteira processada; a IA responde às urgências e ao P-17, com a fonte aberta |
| 2:10–3:10 | T2: entra a sentença do P-17; só ele muda; mostrar o antes e o depois e o histórico |
| 3:10–3:40 | T3: o homônimo do P-08 vira "revisar" |
| 3:40–4:00 | Evidência e limitação, slide 4 |

**Backup:** gravar a demo inteira em vídeo assim que o B5 passar. Mockup não substitui a demo.

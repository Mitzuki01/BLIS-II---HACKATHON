---
titulo: "Baliza Transição · 06 · integração com a IA do escritório"
descricao: "Como o escritório liga o cérebro do Baliza Transição à IA que já usa (05/dez/2026): servidor MCP somente leitura com sete ferramentas e respostas sempre com fonte e avisos; pacote Markdown para projetos do Claude, do ChatGPT e Gemas do Gemini; API JSON; e as regras de segurança."
data: 2026-12-05
tipo: projeto-dev
gerado-por-claude: true
tags: [baliza, transicao, dev, mcp, integracao]
---

# Baliza Transição · integração com a IA do escritório

A promessa do produto é que o escritório não precisa trocar de ferramenta. O cérebro chega por três portas, e todas servem o mesmo conteúdo.

## Porta 1 · Servidor MCP (a principal na demo)

O MCP é somente leitura e funciona por URL com token por carteira. Funciona com o Claude (conector), com clientes compatíveis com MCP e com agentes como o Devin.

**Ferramentas:**

| Ferramenta | Entrada | Devolve |
|---|---|---|
| `resumo_carteira` | nada | Números, risco total, teses, quantidade de urgências e avisos |
| `buscar_processo` | cnj ou texto (nome da parte, assunto) | A ficha do processo, com os campos e as fontes |
| `listar_urgencias` | `dias` (padrão 15) | Prazo, audiência e procuração faltando, ordenados, com fonte |
| `tese` | nome ou slug | Os processos, a taxa na carteira (com n), a jurisprudência e o argumento |
| `quem_e` | nome | A parte, o advogado ou o juízo e onde aparece (processos e papel) |
| `lacunas` | cnj opcional | O que falta e de quem pedir |
| `conciliacao` | filtro opcional (`provavel`, `sem_par`, `conflito`) | A situação de cada registro, com o motivo |

**Formato de toda resposta:**

```json
{
  "dados": { ... },
  "fontes": [{"ref": "doc-3fa2c1d0#p2", "trecho": "..."}],
  "avisos": ["2 precedentes desta tese são simulados", "conflito: planilha diz ativo, tribunal diz arquivado"],
  "lacunas": ["contestação ausente nos autos"],
  "atualizado_em": "2026-12-05T15:00:00-03:00"
}
```

**Regras do servidor:**
- Devolver só o que se aplica à pergunta. Nada de despejar a carteira inteira.
- Os avisos e as lacunas são **obrigatórios** quando existem. É assim que a IA do escritório sinaliza o problema em vez de inventar (critério de rastreabilidade e risco do guia).
- A descrição de cada ferramenta (que a IA lê) diz: "cite as fontes; não complete o que estiver em lacunas".

## Porta 2 · Pacote Markdown

- Um `.zip` (ou uma pasta no Drive) com o cérebro inteiro e o `LEIA-PRIMEIRO.md` na raiz.
- **Claude:** criar um Projeto e subir a pasta, ou ligar o conector do Drive.
- **ChatGPT:** Projeto com os arquivos, ou o conector do Drive.
- **Gemini:** Gem com a pasta do Drive.
- O `LEIA-PRIMEIRO.md` traz as regras do `02-cerebro-ontologia.md` §8 e um índice curto do que existe e onde está. Conector lê por busca, então o nome dos arquivos importa.

## Porta 3 · API JSON (para depois)

Os mesmos endpoints das ferramentas MCP, por HTTP, para o sistema de gestão do escritório puxar os dados. Hoje basta documentar.

## Segurança (mesmo com dado fictício, construir certo)

- O token é por carteira, e a carteira de um cliente nunca aparece na consulta de outro.
- Somente leitura: nenhuma ferramenta escreve no cérebro.
- Registrar cada consulta: quem, ferramenta, parâmetros e hora. O conteúdo da resposta não entra no log.
- Na apresentação, a URL e o token da demo são trocados depois do evento.

## Roteiro da IA na demo

1. "Quais são as urgências desta carteira?" A resposta mostra a audiência em 10 dias e o prazo em curso, cada uma com a fonte.
2. "Como está o P-17 e qual o risco?" A resposta traz a ficha, o Baliza contra o anterior e a divergência.
3. Entra a sentença do P-17 (teste T2) e a pergunta é repetida. A resposta muda, mostrando o que mudou e a fonte nova.
4. "A decisão de ontem no processo 1004321… é do P-08?" A resposta é "vínculo duvidoso: partes e vara diferentes; revisar" (teste T3).

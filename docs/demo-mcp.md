# Demo: Baliza no chat de IA (MCP)

O Baliza expõe a API REST e um servidor MCP (Streamable HTTP, stateless, JSON) no mesmo processo
(`baliza.api:app`, porta 8000). O MCP fica em `/mcp/`; o token `?k=` identifica o advogado
(`demo-ana` → OAB SP100001, `demo-bruno` → SP100002; mapa em `BALIZA_MCP_TOKENS`). Só demo:
em produção seria OAuth 2.1.

## Onde está no ar

**Situação em 05/12/2026:** a conta do workshop (role `WSParticipantRole`) tem uma SCP que nega
`apprunner:CreateService`. Imagem no ECR (`baliza`) e roles IAM já criadas, mas o serviço App Runner
não pode ser criado nesta conta. O que está no ar é o **fallback: container local + túnel Cloudflare**
(seção abaixo). A URL `*.trycloudflare.com` muda a cada vez que o túnel reinicia: atualize o conector.

- **Túnel (HTTPS):** `https://<algo>.trycloudflare.com` — impressa pelo `cloudflared`.
- **App Runner (se a conta permitir):** `https://<URL_APP_RUNNER>`, impressa no fim de
  `scripts/deploy/deploy_apprunner.py` (`[deploy] no ar: ...`), serviço `baliza-api`.
- **MCP:** `https://<URL>/mcp/?k=demo-ana`

Abaixo, `<URL_APP_RUNNER>` vale para qualquer uma das duas URLs.

Teste rápido:

```bash
URL=https://<URL_APP_RUNNER>
curl -s $URL/api/saude                     # {"ok":true}
curl -s $URL/api/carteiras | head -c 300
curl -s -X POST "$URL/mcp/?k=demo-ana" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## Conectar

**Claude Code**

```bash
claude mcp add --transport http baliza "https://<URL_APP_RUNNER>/mcp/?k=demo-ana"
claude mcp list        # baliza: ... ✓ Connected
```

**claude.ai (custom connector)**: Configurações → Conectores → *Adicionar conector personalizado* →
nome `Baliza`, URL `https://<URL_APP_RUNNER>/mcp/?k=demo-ana` (sem OAuth). Depois, no chat, habilite o
conector Baliza no menu de ferramentas.

## Deploy / redeploy

```bash
# na raiz do repo, com .env preenchido (credenciais AWS, NEO4J_*, BASALTO_*, BALIZA_*)
.venv/bin/python scripts/deploy/deploy_apprunner.py            # build amd64 + push ECR + cria/atualiza serviço
.venv/bin/python scripts/deploy/deploy_apprunner.py --sem-build # só reaplica config/variáveis com :latest
# .env em outro lugar: BALIZA_ENV_FILE=/caminho/.env
```

O script é idempotente: repo ECR `baliza`, role `AppRunnerECRAccessRole` (pull do ECR), role
`BalizaAppRunnerInstanceRole` (Bedrock, Textract, S3) e serviço `baliza-api` (1 vCPU, 2 GB, porta 8000,
health check `/api/saude`). Se o IAM negar a instance role, as credenciais AWS temporárias do `.env`
vão como variáveis de ambiente do serviço; elas expiram: rode o script de novo depois de renovar o `.env`.

## Fallback: túnel Cloudflare (sem App Runner)

```bash
docker build -t baliza .
grep -vE '^\s*#|^\s*$' .env | sed -E 's/[[:space:]]+#.*$//' > /tmp/baliza.env
docker run -d --name baliza -p 8000:8000 --env-file /tmp/baliza.env baliza
# cloudflared: https://github.com/cloudflare/cloudflared/releases (binário linux-amd64 em ~/.local/bin)
cloudflared tunnel --url http://localhost:8000    # imprime https://<algo>.trycloudflare.com
```

Use `https://<algo>.trycloudflare.com/mcp/?k=demo-ana` no lugar da URL do App Runner.

## Roteiro: 6 perguntas em linguagem natural

Conectado como **Ana (demo-ana, SP100001)**. Carteira da demo: `alfa-2026-12` (Carteira Alfa
Distribuidora, 128 processos fictícios). Toda resposta traz `fontes`, `avisos` e `lacunas`: o Claude
deve citar que os dados são fictícios e que valor da causa não é perda esperada.

1. **"Quais processos de risco alto deram match comigo?"**
   Tools: `meus_casos` (+ `buscar_processos` com `risco=alto`).
   Esperado: lista dos casos sugeridos à Ana pelo matching, com CNJ, tese, valor da causa e êxito
   estimado, deixando claro que sugestão não é aceite. Se o seed de advogados não estiver carregado,
   o Claude diz que não há casos sugeridos e mostra os processos de risco alto da carteira.

2. **"A Alfa Distribuidora aparece em outra carteira?"**
   Tool: `rastrear_entidade("Alfa Distribuidora")`.
   Esperado: a empresa (fictícia), as carteiras em que aparece (hoje `alfa-2026-12`; com mais carteiras
   carregadas, inclusive de outros escritórios) e os CNJs ligados a ela.

3. **"Quais sinais de litigância abusiva existem na carteira?"**
   Tool: `alertas_litigancia("alfa-2026-12")`.
   Esperado: alertas da Recomendação CNJ 159/2024 (Anexo A) com regra, gravidade e processos, por
   exemplo "valor da causa atípico na tese cobranca-cancelamento" (item 16) no processo
   `1394393-48.2024.8.26.0003`. O Claude deve frisar: indício para revisão, não prova.

4. **"Explique o risco do processo 1394393-48.2024.8.26.0003."**
   Tool: `explicar_risco(cnj)` (e talvez `ver_processo`).
   Esperado: de onde vem o percentual: jurimetria da tese, julgados ponderados, pontos a favor e
   contra, confiança e origem de cada dado (regra, OCR ou IA).

5. **"Aceite o caso 1394393-48.2024.8.26.0003."**
   Tool: `aceitar_caso(cnj)`. É ação com efeito: o Claude confirma antes de executar.
   Esperado: confirmação de que o caso passou a ser da Ana; aparece em `meus_casos` como aceito e
   na plataforma (mesma camada `baliza.services`).

6. **"Qual meu ponto forte?"**
   Tool: `perfil_advogado()` (OAB do token).
   Esperado: ganhabilidade ponderada pela dificuldade, teses/departamentos em que a Ana vai acima do
   esperado, pontos fracos e carga atual.

Perguntas extras se sobrar tempo: "Como está a carteira Alfa?" (`resumo_carteira`), "O que falta pedir
ao vendedor?" (`lacunas`), "Quem deveria cuidar desse processo?" (`sugerir_advogados`).

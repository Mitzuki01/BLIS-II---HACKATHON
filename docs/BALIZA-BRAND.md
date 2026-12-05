---
titulo: "BALIZA-BRAND · a marca do Baliza"
descricao: "Sistema de marca completo do Baliza, separado da Intelligente (v1.0, 02/dez/2026): posição de private banking, nome, símbolo A por geometria de três círculos e a reduzida R, assinaturas e área de proteção, paleta Aubergine com champanhe e régua de risco do comprador, Instrument Serif, DM Sans e DM Mono, fundos em conversa (veludo e grão com arcos aninhados), 30 ícones, dado (medidor em arco, divergência, trilho), movimento com a assinatura animada v2, voz sênior com termos de M&A em inglês, aplicações (deck, relatório, planilha, digital) e o mapa de arquivos e scripts."
data: 2026-12-02
versao: "1.0"
tipo: doc-de-marca
gerado-por-claude: true
tags: [baliza, marca, identidade-visual, deck, motion, iconografia, manual]
---

# BALIZA-BRAND · v1.0

O documento que decide a marca do Baliza, projeto à parte da Intelligente. O **manual da marca** em PDF (`manual/baliza-manual-da-marca.pdf`, 25 páginas) é a versão para o grupo; este arquivo é a versão de trabalho e vence o manual se os dois divergirem. Origem: [[baliza-marca-ponderacoes]] (15 decisões, 02/dez) e as escolhas do Josué no mesmo dia: paleta roxa, logo A, fontes locais, texturas 3 e 5 em conversa, assinatura 2 refinada, branding completo sem o pitch (o pitch é feito em outra conversa).

**Regra de ouro:** tudo o que é desenho sai dos scripts em `scripts/`. Mudar a marca é mudar o script e gerar de novo; nenhum SVG, PNG ou vídeo se edita à mão.

## 1 · Posição

- **O que é:** o Baliza revisa a carteira judicial de uma empresa processo a processo, estima a chance de êxito com jurisprudência e jurimetria e mostra onde a avaliação recebida diverge. Para escritórios de M&A e equipes que incorporam carteiras de contencioso.
- **Registro:** private banking aplicado ao risco judicial. Discrição, exatidão, nada que pareça caro, tudo que pareça certo. Luxo é precisão e subtração (a mesma definição da Intelligente, outro tom).
- **Personalidade, que decide todo empate:** sóbria · exata · discreta · tecnológica.
- **Respeito ao dinheiro do cliente,** em três sinais visíveis: sobriedade (pouca cor, nenhum brilho), rastreabilidade (número com fonte ao lado, que é também a aba de evidências do produto) e discrição (o relatório é do comprador e não circula).

## 2 · Nome e tagline

| | Regra |
|---|---|
| No texto | **Baliza**, com inicial maiúscula |
| No logo | **baliza**, minúsculas, sempre o desenho em contorno |
| Gênero | **o Baliza**, como o marco |
| Tagline | **Referência para avançar.** Em português, com o ponto final |
| Evite | BALIZA em caixa alta no texto corrido (caixa alta só em eyebrow de DM Mono); "a Baliza" |

Baliza é o marco que delimita e orienta (topografia, navegação, pista). No Brasil, a primeira associação de muita gente é a baliza do exame de direção: a capa firma o sentido de marco. `baliza.com.br` está registrado por terceiro (Registro.br, 02/dez); domínio e INPI (classes 42 e 45) seguem pendentes.

## 3 · Símbolo e assinaturas

Três círculos e uma haste numa caixa de 100 × 100, base em y = 100 (`scripts/simbolo.mjs`):

| Parte | Significado | A (padrão) | R (reduzida) |
|---|---|---|---|
| Haste | o eixo de referência | x 0 a 24 | x 0 a 25 |
| Arco | a passagem | círculo (50, 80) r 50 | (50, 80) r 50 |
| Vão | o crescente de fundo | (53, 90) r 41, recorta o arco | (49, 88) r 39 |
| Marco | o domo que assenta | (60, 105) r 35, cortado pela base | (58, 106) r 31 |

- **A** é o padrão de **48 px para cima** (Josué, 02/dez): o arco afina até a ponta. **R** abaixo de 48 px: vão aberto e ponta grossa. **B** e **C** ficam de reserva.
- **Nome:** DM Sans Bold convertida em contorno, tracking −0,012 em; letra a letra em `simbolo/baliza-wordmark.json` (a assinatura animada usa).
- **Horizontal (padrão):** símbolo da altura da haste do b; espaço de 0,42 do símbolo (quase duas hastes). **Vertical:** símbolo 1,5 vez a haste, centrado sobre o nome.
- **Área de proteção:** x = altura do marco = 35% da altura do símbolo, em volta de toda a assinatura.
- **Mínimos:** horizontal com 96 px de largura na tela e 25 mm no papel; símbolo A com 48 px; abaixo, a R.
- **Nunca:** esticar, girar, recolorir fora da paleta, contorno, sombra ou brilho, fundo sem contraste, nome em outra fonte, mexer no desenho (o manual mostra os oito casos).
- **Arquivos:** `simbolo/` (SVG de A, B, C e R em aubergine e porcelana, horizontal, vertical, nome, favicon), `simbolo/png/` (PNG transparente para Word, PowerPoint e WhatsApp; favicons de 16 a 512).

## 4 · Cor

Tokens em `tokens/baliza-tokens.css` (`--bz-*`) e `tokens/baliza-tokens.json`. Contraste WCAG medido em 02/dez; hexadecimais medidos nos pixels da prancha (os escritos nela eram desenho do gerador).

| Token | Hex | Papel | Contraste |
|---|---|---|---|
| Aubergine profunda `aubergine-950` | `#1C0E1B` | Fundo do deck, palco, filme | porcelana sobre ela 16,6:1 |
| Aubergine `aubergine-900` | `#3B1F3D` | Cor da marca; texto no claro | 12,9:1 com porcelana |
| Vinho `vinho-800` | `#5A1A3C` | Arcos; viradas de seção | porcelana sobre ele 11,4:1 |
| Ameixa `ameixa-500` | `#7A4B6B` | Arcos; texto secundário no claro | sobre porcelana 6,1:1; no escuro só decorativo |
| Gelo `gelo-200` | `#D8C8D6` | Texto secundário no escuro | sobre aubergine profunda 11,7:1; no claro só decorativo |
| Porcelana `porcelana` | `#F4F1F3` | Fundo claro; texto no escuro | neutra, sem o creme quente da prancha |
| Champanhe `champanhe` | `#D2BE8C` | O único acento, só no escuro | sobre aubergine profunda 10,2:1; no claro não serve |

- **Proporção numa peça escura:** aubergine profunda 55%, aubergine 15%, vinho 10%, porcelana e gelo 12%, ameixa 5%, champanhe até 5% (nunca em título nem em eyebrow, lugares do ouro na Intelligente).
- **Dois modos:** escuro para deck, palco e filme; claro (`data-modo="claro"`) para planilha, relatório, documento e telas de tabela.
- **Régua de risco do comprador**, só em dado, sempre com o rótulo escrito ao lado:

| | Escuro | Claro | Planilha (preenchimento) |
|---|---|---|---|
| Risco baixo | `#A7B7A2` (8,8:1) | `#5E7A5A` (4,2:1) | `#E3EAE1` |
| Risco médio | `#D2BE8C` (10,2:1) | `#8A6A2C` (4,5:1) | `#F3ECDB` |
| Risco alto | `#E07A6A` (6,3:1) | `#A63A32` (5,7:1) | `#F5DFDC` |

- A cor mede a **exposição de quem compra, nunca o "êxito"**, que muda de sinal conforme a empresa-alvo seja autora ou ré. Vermelho nunca vira superfície.
- Fora: roxo vivo ou neon, degradê roxo-azul de SaaS, brilho, folha de ouro, laranja.

## 5 · Tipografia

| Papel | Fonte | Deck (palco 1920) | Documento | Uso |
|---|---|---|---|---|
| Display grande | Instrument Serif | 168 px | 46 pt | Capa, afirmação |
| Display | Instrument Serif | 112 px | 30 pt | Abertura de seção |
| Título | Instrument Serif | 76 px | 22 pt | Título de tela e de página |
| Número de destaque | DM Sans 500, tabular | 240 px | 28 pt | Uma métrica por tela, número do medidor |
| Apoio | DM Sans | 40 px | 12 pt | A linha sob o visual |
| Corpo | DM Sans | 30 px | 10 pt | Texto e rótulos |
| Eyebrow | DM Mono, caixa alta, +0,16 em | 22 px | 8,5 pt | Seção e contexto |
| Referência | DM Mono | 20 px | 7 pt | Fonte no pé; nunca menor |

- O itálico da Instrument Serif marca a segunda metade da frase (champanhe no escuro, vinho no claro). Caixa alta só em DM Mono.
- O zero cortado da DM Mono é proposital em tabela, rótulo e número de processo (separa 0 de O). Número de destaque vai em DM Sans, onde o zero é redondo.
- **Fontes locais** em `fontes/` (woff2, Google Fonts, OFL, baixadas em 02/dez com o sim do Josué). Toda peça HTML leva a pasta junto e funciona sem internet.
- **Office:** Aptos no texto, Georgia no título (substituta da Instrument Serif), Consolas no número (substituta da DM Mono); números alinhados à direita com casas fixas.

## 6 · Fundos

O fundo escuro não fica liso (Josué, 02/dez). Duas texturas escolhidas, que se alternam e conversam (`motion/baliza-fundo.js`):

| Tipo | O que é | Onde |
|---|---|---|
| `veludo` | Luz de vinho num canto, ameixa fraca no oposto, grão fino de papel impresso | Telas de conteúdo |
| `arcos` | Arcos aninhados com pernas, da linguagem de formas do logo; calmos à esquerda | Abertura de seção, fluxo |
| `combinado` | A conversa: a luz do veludo mora no fundo do corredor de arcos | Capa, fecho, peças digitais |
| `papel` (claro) | Porcelana com grão leve; `veludo` e `arcos` também existem no claro | Dado, tabela, medidores |
| liso | Aubergine profunda sem textura | Sinal de demonstração |

- Nunca três telas seguidas com o mesmo fundo.
- **Em movimento:** a luz respira e um pulso atravessa os arcos, em loop de exatamente 12 s; 30 quadros por segundo ao vivo; `prefers-reduced-motion` mostra o quadro parado.
- **Arquivos:** `fundos/*.jpg` (1920 × 1080 escuros e claros, A4 e 4:5), `fundos/baliza-fundo-combinado-loop.mp4` (12 s, emenda perfeita, para telão e pausa de evento). Uso: `BalizaFundo.desenhar(ctx, W, H, t, { tipo, modo, grao })` ou `BalizaFundo.animar(canvas, { tipo })`.
- A exploração das cinco texturas de 02/dez fica em `texturas/` como histórico.

## 7 · Ícones

30 ícones em `icones/` (`scripts/icones.mjs`): grade de 24, traço de 1,5, pontas retas, cantos vivos, curvas em arco de círculo, uma cor (`currentColor`); champanhe só no ícone em foco. Desenhados em código; emoji nunca.

- **Fluxo e negócio (18):** carteira, processo, extração, tese, método do especialista, base de tribunais, estimativa, divergência, painel vivo, o escritório decide, cofre, prazo, três caminhos, red flag, valor em risco, deal, migração de carteira, planilha.
- **Interface (12):** avançar, baixar, conferido, atenção, informação, busca, sigilo, pessoa, fonte, data, conversa, filtro.
- **Sprite:** `icones/baliza-icones.svg` (`<use href="#bz-tese"/>`). Num HTML aberto como arquivo local o Chrome não carrega `<use>` de outro arquivo: embuta o sprite na página (`scripts/modelos.mjs` faz isso entre os marcadores `ICONES:INICIO` e `ICONES:FIM`).

## 8 · Dado

- **Medidor em arco:** o arco do logo vira o dado. A chance de êxito chega varrendo até o valor; a cor vem da régua de risco; o número em DM Sans e o rótulo em DM Mono (`BZ.medidor(valor, 'baixo'|'medio'|'alto', rótulo)`).
- **Divergência:** a linha acende em vermelho quando a estimativa aponta risco diferente da avaliação recebida; a avaliação do advogado aparece como veio, sem conversão automática.
- **Trilho:** as etapas de um fluxo, a da vez acesa (champanhe no escuro, vinho no claro), só ela com nome.
- **Formato:** `R$ 1.250.000,00` · `72%` · `0001234-56.2024.8.26.0100` · `05/12/2026`.
- **Dado ilustrativo é declarado** na própria tela ou página. Número real só com a fonte no mesmo lugar.

## 9 · Movimento

- **Princípios:** o movimento significa algo (chegou, é o próximo, é a prova, é nosso); mola criticamente amortecida, sem quique; texto entra na ordem de leitura e fica o tempo de ser lido; o dado se move (cada ponto é um processo, cada percentual chega como arco).
- **Tokens:** rápido 250 ms, base 370 ms, marco 465 ms, lento 665 ms, câmera 1240 ms; curva `--bz-ease`.
- **Fora:** brilho, neon, partícula decorativa, digitação letra a letra, quique, zoom de túnel.
- **3D permitido** para visualização de dados (o grafo da ontologia na tela inicial): nós e arestas nas cores da marca, fundo aubergine, câmera com mola sem quique, sem brilho nem bloom. 3D decorativo continua fora.

### A assinatura animada (v2, "o arco")

Escolha do Josué em 02/dez (opção 2), refinada na madrugada de 03/dez. `motion/baliza-assinatura.js`, gerado por `scripts/gerar-assinatura.mjs`.

| s | O que acontece |
|---|---|
| 0,15 | A haste sobe de dentro da linha de base (assenta em 0,62 s) |
| 0,52 | O arco varre o próprio círculo, de baixo da haste até a ponta na base (1,18 s), começando com a haste a ~85% |
| 1,30 | O marco sobe da base, por último no símbolo (0,58 s) |
| 1,64 | O nome sobe letra a letra, 55 ms entre letras |
| 2,38 | A frase entra |
| 3,10 | Tudo assentado; o vídeo segura até 4,7 s (o GIF some em 0,42 s e recomeça) |

Refinos da v2 sobre a opção de 02/dez: o nome sobe letra a letra (antes, em bloco); 50 quadros por segundo; motion blur de verdade (cada quadro em movimento é a média de 8 subquadros, obturador de 180°); a cunha que revela o arco recorta só o arco e o vão se apaga fora dela, sem o fio que aparecia na borda; arco sobreposto à haste em 0,6 unidade, sem emenda; frase maior.

**Arquivos em `assinatura/v2/`:** `baliza-assinatura-16x9.mp4` (1920 × 1080, 50 fps, sobre veludo; abertura e fecho de deck e vídeo), `baliza-assinatura-1x1.mp4` (1080 × 1080, redes), `baliza-assinatura-loop.gif` (960 × 540, fundo liso, em loop), `baliza-assinatura-transparente.webm` (fundo transparente, para editar vídeo no estúdio do Dell), `baliza-simbolo-loop.gif` (400 × 400, só o símbolo; tela de carregamento). As três opções de 02/dez ficam em `assinatura/opcoes-02dez/`.

### Biblioteca para HTML

`motion/baliza-motion.css` e `.js` (`BZ`): título que sobe linha a linha de dentro da máscara (`data-bz-titulo`), fragmentos (`.bz-frag`, automáticos com `.bz-auto`), contagem (`data-bz-conta`), medidor, trilho (`.bz-trilho`), blocos que entram ao aparecer (`data-bz="entrar"`, `BZ.observar()`); `BZ.entrarSlide(slide)` e `BZ.proximoFragmento(slide)` para deck. Impressão e `prefers-reduced-motion` mostram o estado final.

## 10 · Voz

- **Registro:** sênior, econômico, impessoal (sem "você" nem "o senhor" em deck, planilha e produto). O leitor é sócio de M&A: nada de explicar o que é due diligence. Fala-se do que mexe no deal: preço, escrow, holdback, indenização, prazo até o signing.
- **Inglês onde o deal team fala inglês:** due diligence (legal DD), red flag report, data room (VDR), deal, deal team, target, signing, closing, SPA, R&W, disclosure schedule, escrow, holdback, price adjustment, indemnity, workstream, carve-out, benchmark.
- **Português onde ele é o termo técnico:** contingência, carteira de contencioso, provável, possível e remota (CPC 25), valor da causa, provisão, tese, jurimetria, jurisprudência.
- **Fora:** game changer, next level, AI-powered, cutting-edge, disruptivo, revolucionário, mágico; "elimina o risco"; promessa de resultado.

| Assim sim | Assim não |
|---|---|
| Cada percentual com a fonte ao lado. | Precisão revolucionária com IA. |
| Segunda opinião para o comprador, antes do signing. | Elimine todo o risco do seu deal. |
| Estimativa de êxito, processo a processo. | Garantimos o resultado do processo. |

**Mensagens:**
- **Uma linha:** Baliza revisa contingências judiciais para M&A e migração de carteira, processo a processo, com estimativa de êxito, fonte ao lado e o mapa de onde a avaliação recebida diverge.
- **Um parágrafo:** Numa aquisição, o passivo judicial da empresa-alvo entra no preço, e quem avaliou o risco costuma ser quem quer vender. O Baliza lê a carteira processo a processo, agrupa por tese, pesquisa jurisprudência e jurimetria uma vez por tese e devolve, para cada processo, a estimativa de êxito com a fonte e a divergência com a avaliação recebida. O escritório confere e decide.
- **Por público:** sócio de M&A, "uma segunda opinião auditável sobre a carteira da empresa-alvo, antes do signing"; escritório que incorpora carteira, "a carteira que chega, lida processo a processo, com uma régua só"; banca e investidor, "pesquisa por tese, decisão por processo: consistência na análise e custo que cai com o volume".
- **Frases da casa:** "Quem avaliou o risco é quem quer vender." · "Pesquisa por tese, decisão por processo." · "Cada percentual com a fonte ao lado."
- "Mais preciso" só como o Josué decidiu em 02/dez para o pitch: a análise com jurimetria e jurisprudência tende a ser mais precisa. Número só com fonte.
- Regras do vault: sem "não é X, é Y"; sem travessão no que sai para fora.

## 11 · Aplicações

| Peça | Arquivo | Especificação |
|---|---|---|
| Modelo de deck | `aplicacoes/deck-modelo/deck.html` | 16:9, palco 1920 × 1080 escalado à janela; 11 tipos de tela (capa, seção, afirmação, métrica, medidores, tabela, fluxo, comparação, grade, demonstração, fecho); fundo animado por tela; assinatura ao vivo na capa e no fecho; → ou espaço avança, ← volta, F tela cheia, B tela preta, número + Enter salta; telas de referência em `telas/` |
| Relatório | `aplicacoes/documento/relatorio-modelo.html` e `.pdf` | A4: capa escura com a textura combinada, selo "Confidencial · uso do comprador"; miolo claro e liso para imprimir; sumário executivo, tabela processo a processo, referência no pé |
| Planilha | `aplicacoes/planilha/baliza-planilha-modelo.xlsx` | Abas Leia-me, Carteira e Evidências; régua de risco por formatação condicional, listas suspensas (risco, avaliação do advogado, divergência), painel congelado, filtro, rodapé confidencial; validada como zip e XML em 02/dez, ainda não aberta no Excel |
| Capa do LinkedIn | `aplicacoes/digital/baliza-linkedin-capa.png` | 1584 × 396; assinatura à direita, porque o avatar cobre o canto inferior esquerdo |
| Avatar | `aplicacoes/digital/baliza-avatar.png` | 400 × 400, símbolo A sobre veludo |
| Imagem de link | `aplicacoes/digital/baliza-og.png` | 1200 × 630 |
| Post | `aplicacoes/digital/baliza-post-4x5-modelo.png` | 1080 × 1350; eyebrow, título em Instrument Serif, símbolo no canto; fundo `fundos/baliza-fundo-social-4x5-*.jpg` |
| Assinatura de e-mail | `aplicacoes/email/assinatura-email.html` | Tabela com Georgia e Arial; o PNG do símbolo precisa ir para um endereço público antes de colar no Gmail |
| Favicon | `simbolo/baliza-favicon.svg`, `simbolo/png/baliza-favicon-*.png` | R abaixo de 48 px de símbolo, A acima |

O pitch do Blizz é feito em outra conversa, a partir do modelo de deck e deste documento.

## 12 · Arquivos e comandos

```
node scripts/wordmark.mjs           # nome em contorno, inteiro e letra a letra (precisa de internet)
node scripts/gerar.mjs              # tokens, símbolos, assinaturas, ícones, sprite, prancha.html
node scripts/gerar-assinatura.mjs   # motion/baliza-assinatura.js
node scripts/render-assinatura.mjs  # assinatura/v2 (cerca de 15 min no Samsung)
node scripts/fundos.mjs [--loop]    # fundos/*.jpg e o loop de 12 s
node scripts/aplicacoes.mjs         # peças digitais, PNG do logo, favicons, e-mail
node scripts/modelos.mjs            # embute ícones e assinaturas; telas do deck; relatório em PDF
node scripts/planilha.mjs           # planilha XLSX
node scripts/manual.mjs             # manual da marca em PDF
node scripts/render.mjs prancha/prancha.html prancha/prancha.png 1920 1080 1
```

Pastas: `simbolo/`, `fontes/`, `tokens/`, `fundos/`, `motion/`, `assinatura/`, `icones/`, `aplicacoes/`, `manual/`, `prancha/`, `texturas/` (exploração), `referencias/`, `scripts/`. Os scripts usam o playwright-core do motor de imagem do vault e o Chrome da máquina; o ffmpeg vem do winget.

## 13 · O que vem da Intelligente e o que nunca vem

Vem o método: número com fonte, deck que ancora a fala (mais telas, menos texto), ofício de movimento (mola sem quique, leitura primeiro), ícone em SVG. Nunca vem a identidade: azul-noite, laranja, o ouro da Intelligente, caneta, Ponto Final, Newsreader, Archivo, Spline Sans, o BeccarIA. Material do grupo sai sem a marca da Intelligente.

## Pendências

- [ ] Domínio e busca no INPI (classes 42 e 45).
- [ ] Marca da Basaltu em telas de integração: só com autorização deles.
- [ ] Abrir a planilha-modelo no Excel e no Google Sheets para conferir a formatação condicional.
- [ ] Desenho próprio do nome (hoje DM Sans Bold em contorno), depois do pitch.

## Histórico

- 1.0 · 02/dez/2026 · branding completo: assinatura animada v2 (letra a letra, 50 fps, motion blur, sem o fio da borda) em cinco formatos; fundos 3 e 5 em conversa, com módulo animado, JPEGs e loop de 12 s; 30 ícones com sprite; biblioteca de movimento em HTML; tokens de tipo e JSON; PNG do logo e favicons; modelo de deck, relatório, planilha, peças digitais e assinatura de e-mail; manual da marca em PDF; número de destaque em DM Sans.
- 0.2 · 02/dez/2026 · logo A como padrão (R abaixo de 48 px); fontes locais em `fontes/`; cinco texturas e três assinaturas animadas para escolha.
- 0.1 · 02/dez/2026 · primeira versão: ponderações aceitas no default, paleta roxa no lugar da verde, símbolo por geometria (A, B, C, R), nome em contorno, 18 ícones, prancha.

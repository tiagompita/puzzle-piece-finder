# 2026-12-03 — Juntas: validação humana do desenho (A recorte × B pintar)

## Porquê

As três rondas das juntas (desenho, posição, relevo) falharam os critérios e ficaram desligadas. O defeito de método foi avaliar o recorte contra medidas do próprio programa. Os 37 contornos manuais do C3a já estão «vistos», e a correção de registo de hoje diz que a faixa escura pode ser sombra real no papel em parte das peças; nas escuras e nas verdes nada se sabe. Esta ronda obtém verdade de terreno nova — os olhos do Tiago — sobre duas versões do desenho, com critérios fixados aqui antes de gerar qualquer imagem.

**Nada se liga em `projects/alpes`.** Entram lá só `validacao_juntas/` (imagens pré-calculadas + `amostra.json`) e, quando o Tiago responder, `validacao_juntas.jsonl` (escrito pelo servidor). Log, índice, `placements.json`, tabuleiro e sugestões não mudam.

## Decisões

### As versões (fixadas antes de gerar imagens; código em `tools/diagnostico/juntas/validacao/variantes.py`)

- **Hoje:** `render.piece_ready(face=False)`, o desenho atual.
- **A (recorte):** `render.piece_ready(face=True)` + `render.draw_pose` (face-2 de `src/face.py`, tal como está, nada afinado). As vizinhas também em A.
- **B (pintar):** o tuplo de hoje com silhueta, pose e `s = None` intactos; só o RGB dos píxeis `alfa > 0 ∧ ¬face` muda para a cor da face: `_fill_transparent(alfa ∧ face, BAND_MM / mmpp)` (o mesmo do bleed da face), desfoque gaussiano σ = 0,15 mm só dentro da faixa, `ext` refeito com `_bleed_rgba` (alfa do `ext` igual ao de hoje, verificado por `assert` em cada peça). Peças com aresta pintada e peças sem face: iguais a hoje. As vizinhas também em B. B não entra em `src/`: só se promove se passar.
- Composições: `compose_board(region = 3 × 3 à volta da célula, layers = ("art", "pieces"), ready = …)` a 300 dpi × 2. Por peça: `hoje.jpg`, `A.jpg`, `A_linha.jpg` (A com a linha da face da peça do meio e das vizinhas, fio de 1 px ciano), `B.jpg`.

### Amostra (`tools/diagnostico/juntas/validacao/amostra.py`, semente 20261203; cópia em `docs/diagnostico/juntas/validacao/amostra.json`)

- Só peças colocadas. Excluídas: peças do C3a (`latest_arestas`), contorno manual, pose manual, filas sem arte (`rows_with_art`).
- Classe pela mediana Lab da face erodida 2 mm: **clara** = L\* ≥ 75 (o `light` do `face.py`), senão **verde** = a\* ≤ −6, senão **escura**.
- Estratos disjuntos, por esta ordem, 6 peças cada: dúvida (ao acaso no top 10 % de irregularidade = IQR + máximo do recuo silhueta → face por ponto, `recess_on_ray`), céu com nuvens (zona céu e 15–85 % dos píxeis da face com L\* ≥ 88 e croma ≤ 20), claras, escuras, verdes. 30 peças + 3 repetições escondidas (sorteadas entre os itens da 1.ª metade, postas na 2.ª metade); ordem baralhada com a mesma semente.

**Dois desvios ao plano, decididos antes de gerar imagens (os números são da cópia do projeto, log `f65378c3…`):**

1. **Nuvens: croma ≤ 20 em vez de ≤ 10.** Com ≤ 10 havia 0 candidatas no céu (as zonas brancas do scan têm b\* ≈ 10). Relaxei só o croma, em passos de 5, até haver ≥ 12 candidatas (2 × o estrato): 15 → 9, 20 → 25 (24 livres depois do estrato dúvida).
2. **Ordem da classe: clara antes de verde.** O plano tinha verde (a\* ≤ −6) → clara → escura. Com essa ordem, 333 das 852 peças do céu (ciano claro, L\* 84–97) eram «verdes» e metade das nuvens sorteadas caía em «verdes», contra o próprio plano («claras (inclui as nuvens)»). Com clara primeiro: claras 552 (517 céu), escuras 278 (220 céu), verdes 335 (207 relva, 115 céu escuro). A regra continua calculável e é a mesma da face (`light`).

Outros pormenores de implementação:
- As respostas guardam-se por **item** (`i01`…`i33`), não por peça: as 3 repetições têm a mesma peça e precisam de resposta própria. Cada linha leva também o `pid`.
- `validacao_juntas/` e `validacao_juntas.jsonl` ficam fora do git (como `previsoes.jsonl`); o resultado da análise vai para `docs/`.

### Critérios (fixados aqui, nunca ajustados depois)

**Unidade.** Uma resposta por peça e por versão (itens originais; as repetições só medem consistência).
- **Bom:** A «recorte certo»; B «bom».
- **Mau:** A «corta», «sombra» ou «fundo» (aparece o fundo entre peças); B «linha falsa».
- «Não sei» e sem resposta são **neutros**: fora do denominador.

**Tipos de decisão:** claras (inclui as nuvens), escuras, verdes. As peças de «dúvida» contam no tipo da sua classe e são também relatadas à parte.

1. **Passa num tipo:** bons + maus ≥ 6 e bons / (bons + maus) ≥ 0,85. Maus tolerados:

   | Respostas não neutras | Maus tolerados |
   |---|---|
   | 6 | 0 (5/6 = 0,83 falha) |
   | 7–13 | 1 |
   | 14–19 | 2 |

   Os limites (6 com 1 má; 7 com 1; 13 com 1; 14 com 2) são testados em `tests/test_validacao_analise.py`.
2. **Sem decisão num tipo:** < 6 respostas não neutras, ou neutros > ⅓ das peças do tipo (em qualquer das versões). Diz-se ao Tiago e não se escolhe.
3. **Escolha por tipo:** só uma versão passa → essa; as duas passam → a que tem mais bons, em empate **B** (não mexe na pose nem nas medidas); nenhuma passa → fica o desenho de hoje nesse tipo.
4. **Resultado global:** a mesma versão nos três tipos → essa versão; versões diferentes → **mistura por tipo** (pela regra de classe acima); hoje em todos → nada muda. Um tipo sem decisão → sem decisão global.
5. **Ressalvas** (não mudam a escolha; ditas antes de qualquer proposta de ligar): a versão escolhida tem ≥ 2 maus entre as peças de dúvida do tipo → «rever as peças de dúvida antes de ligar»; as nuvens têm < 0,85 bons numa versão que passa nas claras → «as nuvens falham».
6. **Consistência:** nas 3 repetições, se em ≥ 2 a resposta da mesma versão muda de bom para mau (ou ao contrário), o resultado é «inconsistente» e não se propõe ligar nada; mostra-se ao Tiago.
7. **Diagnóstico** (só relatado): em A, as contagens de «corta», «sombra» e «fundo», cada uma à parte e por tipo. As notas livres são listadas.
8. **Texto do resultado** (`analise.py`), por tipo e versão: o intervalo de Wilson a 95 % da proporção de bons, seguido da frase «chega para escolher o desenho (reversível); não prova que a versão está certa em geral».

**Ligar** fica sempre para uma ronda seguinte, com decisão do Tiago. Esta ronda não liga nada.

## Prompt verbatim

Pedido do gestor (o plano aprovado com as alterações do Tiago está em `C:\Users\tiago\.claude\plans\agente-implementer-skills-cv-v-glittery-brook-of-9dc0fa00-db9c-4abe-b137-6dd6dd4aef7a.md`, fora do repositório; o essencial está acima):

> Executa ATÉ AO FIM o plano aprovado no ficheiro C:\Users\tiago\.claude\plans\agente-implementer-skills-cv-v-glittery-brook-of-9dc0fa00-db9c-4abe-b137-6dd6dd4aef7a.md (lê-o inteiro; é a especificação, incluindo as alterações do Tiago: resposta A «fundo» = mau, tabela exata do critério 1, Wilson 95 % + frase no texto do resultado). Sem perguntas a meio; decisões pendentes numa lista no fim.
>
> Restrições duras: NADA se liga em projects/alpes; só escreve lá projects/alpes/validacao_juntas/ (imagens+amostra) e nada mais (o jsonl é criado pelo servidor ao responder; não crie respostas reais). Log, índice, placements.json, puzzle.json iguais por sha antes/depois. […] Qualquer ação irreversível sobre projects/alpes ou images/: para e pergunta.

## Resultado para o Tiago

**Consegui**
- No Diagnóstico há um ecrã novo, «Validar juntas»: mostra 33 vezes a mesma zona do tabuleiro desenhada de três maneiras (a de hoje, A e B) e tens botões simples para dizer o que vês em cada uma. Guarda tudo, avança sozinho, tem «Desfazer» e histórico, e funciona no PC e no telemóvel (tocar numa imagem abre-a em ecrã inteiro).
- As imagens já estão preparadas para as peças escolhidas (claras, nuvens, escuras, verdes e algumas mais difíceis).
- O programa sabe ler as tuas respostas e dizer, por tipo de peça, se A, B ou o desenho de hoje ganha, com as regras escritas antes de veres as imagens.
- Nada mudou no tabuleiro, nas sugestões nem nos teus dados.

**Não consegui / ficou por fazer**
- Não ficou guardado no histórico do código a parte do programa (só as regras e a amostra): o guardar foi recusado porque tens alterações tuas no projeto ainda por guardar, e não as quis mexer. Funciona na mesma no teu computador.
- A decisão sobre o desenho só existe depois das tuas respostas.

**Onde verificar**
- `docs/prompts/2026-12-03-juntas-validacao.md` (este ficheiro: regras, desvios, resultado técnico)
- `docs/HANDOFF.md` (passo a passo para responder)
- `docs/decisoes.md` (entrada de 2026-12-03 «validação humana»)
- `docs/diagnostico/juntas/validacao/amostra.json`
- `tools/diagnostico/juntas/validacao/` e `src/validacao.py`, `src/web/novo/validacao.js`

**Precisa de ti**
- Abrir Menu › Diagnóstico › «Validar juntas» e responder às 33 (pode ser em várias vezes); depois dizer ao Claude que acabaste.
- Antes ou depois: guardar ou descartar as tuas alterações pendentes no projeto (as do saco 7 · nº 1 e afins), para o código desta ronda poder ficar guardado.

## Resultado técnico

**Commits:** `1be1041` (critérios, versões, amostra e guiões `variantes.py`/`amostra.py`/`analise.py`, antes de qualquer imagem). Código e testes **não commitados**: o pre-commit (stage completo, 2026-11-28) recusou porque `projects/alpes` tem alterações fora do stage que não são desta ronda (`fetch.json`, `fetch.md`, `log.jsonl`, `project.json`, `reports.jsonl`, `scans/S0034.json`, `scans/S0041.json` por rastrear). Não contornado. Ficam no stage: `.gitignore`, `src/server.py`, `src/validacao.py`, `src/web/novo/{diagnostico.js,index.html,novo.css,novo.js,validacao.js}`, `tests/test_validacao.py`, `tests/test_validacao_analise.py`, `tests/test_server_validacao.py`, `tests/test_gui_novo_validacao.py`, `tools/gui/prova.py`, `tools/diagnostico/juntas/validacao/imagens.py`.

**Desvios ao plano (antes das imagens, ver Decisões):** croma das nuvens 10 → 20; ordem da classe clara → verde → escura; respostas por item (as repetições têm a mesma peça); `responder(proj, item, …)` em vez de `pid`; notas como `versao: "nota"`; `validacao_juntas/` e `validacao_juntas.jsonl` no `.gitignore`. A irregularidade calcula-se direto com `recess_on_ray(face, contorno, normals)` (não com `compute_sheet(with_measure)`): é a mesma grandeza.

**Amostra** (cópia do projeto, log `f65378c3…`, faces de `python -m src.face` na cópia em 96 s): pool 1165 (excluídas 35 C3a, 0 contorno manual além delas, 4 pose manual, 64 filas sem arte); candidatos dúvida 121 (limiar irr top 10 %), nuvens 24, claras 540, escuras 278, verdes 335. Tipos: claras 18 (6 claras + 6 nuvens + 6 dúvida, todas claras), escuras 6 (todas céu escuro), verdes 6 (4 relva, 2 céu). 33 itens, repetições i19←i13 (P0240), i20←i15 (P0486), i29←i02 (P0771). Nenhuma peça de vale/montanha escura nem montanha verde na amostra (proporcional ao pool).

**Imagens** (`imagens.py`, 79 s): 30 × 4 JPEG (q 90, 3 × 3 células a 600 dpi, 1311 × 1269 px; P0240 na fila 1: 846 px de altura) em `projects/alpes/validacao_juntas/img/` (49 MB, fora do git) + `amostra.json` (igual byte a byte à cópia em `docs/`) + `imagens.json`. Em B o alfa do recorte e do `ext` é igual ao de hoje em todas as peças (`assert`) [V]. Fração de píxeis diferentes de hoje: A 0,68–1,00 (a pose de desenho muda subpíxel), B 0,02–0,08 [V].

**6+ imagens vistas** (montagens hoje | A / A com linha | B, recorte do centro):
- P1412 (dúvida, clara céu): hoje com faixas verde-escuras a O/E e nos blanks; A limpa as faixas mas deixa tiras do fundo cinzento numa junta de cima e restos negros em blanks; a linha da face tem «pelos» radiais nos fundos dos blanks; B fecha as juntas, com linhas claras finas e restos escuros nos blanks.
- P1279 (nuvens): hoje com sombra a O/E; A sem sombra mas com fundo cinzento à vista em duas juntas e riscas negras radiais num blank; B parecido com A, com uma linha escura fina numa junta vertical.
- P0771 (escura, céu azul): hoje com linhas escuras finas; A e B com «degraus» em blocos azul-claros numa junta vertical; restos escuros nos blanks nas duas.
- P0486 (verde, relva): hoje com orla clara à volta dos tabs, sombra pouco visível na textura; A com bocados escuros (fundo) numa junta vertical; B com manchas lisas sem textura ao longo da junta (o tipo «linha falsa / mancha»).
- P1315 (clara): hoje com faixas negras largas; A limpa, restos negros nos cantos dos blanks; B com riscas e manchas claras bem visíveis nas faixas largas (pior do que A aqui).
- P0860 (dúvida, montanha, fronteira em baixo): A e B com riscas verticais acastanhadas no prolongamento das peças sobre o fundo (sangria pela cor mais perto); hoje com orla verde-escura.
- Leitura (não decide nada; quem decide é o Tiago): A troca sombra por fundo à vista em parte das juntas; B não abre buracos mas pinta riscas/manchas onde a faixa é larga.

**Servidor e GUI:** `GET /api/validacao_juntas`, `GET /api/validacao_juntas/img/{pid}/{variante}.jpg` (só pid da amostra e variantes conhecidas; 404 no resto), `POST /api/validacao_juntas/responder` (`Gui.val_lock`, nunca o `wlock`; `inversa`; SSE `validacao_changed`). Diagnóstico › «Validar juntas» (`validacao.js`, contador = itens por completar). Ensaio numa cópia com o servidor real a 1366 e 390 px: 2 peças respondidas, desfazer, comutador, sem scroll horizontal, 0 erros de consola; 5 linhas no `validacao_juntas.jsonl` da cópia (a última `resposta: null`) [V].

**Análise:** `analise.py` sobre respostas sintéticas na amostra real (caso misto): claras → A, escuras → B, verdes → B (empate), global «mistura», 2 de 3 repetições mudam → inconsistente, texto com Wilson e a frase [V]. Respostas reais: nenhuma (não criadas).

**Verificação:** `tools.verify --rapido` no início código 0 (65 s) e no fim código 0 (58 s) [V]; testes da área 110 passed [V]; suite completa `1507 passed, 1 skipped` em 28 min [V]; `tools.gui.prova` código 0, 58 capturas (inclui `diag_juntas` a 1366 e 390) [V]; `graphify update .` feito. OpenCV 5.0 [NT].

**Shas do projeto real antes = depois [V]:** log sha1 `f65378c34381df7fc367b52249224628b39088c8` (sha256 `52439ea7…`); índice sha256 `638dbe148df3013b85a51b958fe6caf43490c0d5a637dd8259280bb877a38670` (674 ficheiros); `placements.json` `ee89ed37…`; `puzzle.json` `c7d5a21f…`. Nenhum `render/face/` nem `validacao_juntas.jsonl` no projeto real.

**Pendentes técnicos:** commit do código (depende das alterações do Tiago em `projects/alpes`); as imagens no PC ficam a ≈ 330 px de largura (tocar abre em ecrã inteiro); «pelos» da linha da face e riscas da sangria na fronteira existem em A (e as riscas também em B) e vão influenciar as respostas — é parte do que se mede.

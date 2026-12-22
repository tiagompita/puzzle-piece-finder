# F0 — Inventário da GUI atual → destino no redesenho

_2026-11-11. Feito por leitura de `src/interface/web/index.html`, `app.js`, `holes.js`, `queue.js`, `activity.js`, `pose.js`, `editor.js`, `src/interface/server.py` (`LEGEND`, `confirm`, `cell_json`, `fetch_json`, `alta_json`, `hole_action`, `_unplace`, `pose_*`), `src/projeto/state.py`, `src/projeto/confirm.py`, `src/encaixe/query.py`, e dos testes `tests/test_gui_*`/`tests/test_server*.py`. Destinos já ajustados às respostas do Tiago de 2026-11-11 (ESPEC §8)._

Estado das afirmações: a tabela é o resultado da leitura do código **[V por leitura]**; nenhuma linha foi testada no browser nesta fase.

## 1. Elementos e textos → destino

**Coluna «GUI nova (2026-11-30)»** (F5 parte 2; preparação da F6): onde cada elemento está na GUI nova (`/novo/`) ou o que falta e porquê. D = menu › Diagnóstico. Lido no código desta ronda e verificado pelos testes `tests/test_gui_novo*.py` e pela prova (`python -m tools.gui.prova`); «não verificado» quando não foi visto. 141 linhas; 127 sem falta; 14 com uma parte em falta (T10, B13, VB14, VB26, ME1, ME2, ME5, ME9, H3, RP2, RJ1, X5, ED11, SV3). **Atualização F6 passo 1 (2026-11-30):** B13, H3, RJ1 e X5 passaram para a GUI nova (escolha do Tiago); ME5 não passa (decisão do Tiago); ficam 10 com uma parte em falta (T10, VB14, VB26, ME1, ME2, ME5, ME9, RP2, ED11, SV3), ME5 por decisão e a nova está em `/` (a antiga em `/antiga/` até ao passo 2). Nenhuma ligação da GUI nova abre a interface completa (`tests/test_novo_sem_links_antigos.py`).

Legenda:
- **Destino:** M = Montar; P = Peças; I = Importar scan; C = painel da Célula (peça no tabuleiro); V = Lugar vazio; G = Grupos soltos; E = Corrigir recorte; D = Diagnóstico (no «⋯»); R = removido.
- **F** = fase em que o elemento nasce no ecrã novo.

### 1.1 Barra de topo (`index.html` `#top`)

| # | Elemento / texto (origem) | Destino | F | Justificação | GUI nova (2026-11-30) |
|---|---|---|---|---|---|
| T1 | `<title>` e `#puzzle-name` «Mesa de montagem» (`drawProgress`) | Topo: nome do puzzle («Os Alpes») | 1b | ESPEC §3 | feito em: topo (nome do puzzle) |
| T2 | `#progress-txt` «N colocadas · X por confirmar (foto) · Y marcadas por ti · Z por colocar (de T)» | Topo: «N de 3008 peças», em que N = colocadas + lugares marcados cheios pelo Tiago; «cheia na foto, por confirmar» não conta (P12). A partir de F4, mais «K em grupos soltos». O detalhe foto/pista vai para D › Números | 1b | §3, §8.7 (P12) | feito em: topo «N de 3008 peças» (F1b); o pormenor foto / marcado por ti em D › Números (lugar: fonte, por confirmar) |
| T3 | Barra `#pb-placed`/`#pb-legacy` + `title` | A barra fica (P12), com o mesmo N de T2; a parte «foto» vai para D | 1b | §8.7 | feito em: topo (barra) |
| T4 | Aba «Vai buscar»/«Buscar» + `#n-buscar` (+ classe `aviso`) | Aba **Montar** (contador = total na fila) | 1b | §2, §4.1 | feito em: separador Montar |
| T5 | Aba «Guardadas» + `#n-guardadas` | P, filtro «À espera» | 3 | §2, §4.7, P9/P13 | feito em: Peças, filtro «À espera» (F3) |
| T6 | Aba «Lotes» | **Peças** | 3 | §2, §4.7 | feito em: separador Peças (F3) |
| T7 | Aba «Mesa» + `#n-mesa` | **Grupos soltos** (tabuleiro + lista) | 4 | §2, §4.9 | feito em: Montar › «Grupos soltos» (F4) |
| T8 | Aba «Importar» | **Importar scan** | 3 (na F1b, o formulário de hoje adaptado) | §3, §4.8 | feito em: separador Importar scan (F3) |
| T9 | Aba «Reports» + `#n-reports` | D › Problemas reportados + Peças suspeitas | 5 | §4.11 | feito em: menu › Diagnóstico › Problemas reportados e Peças suspeitas (F5 parte 2) |
| T10 | Pesquisa `#search-btn`/`#q`, placeholder «P0778 · 4,10 · R0019 · S0020 · buracos» (`parseQuery`/`locateQuery`) | Lupa «procurar peça ou lugar»: aceita «7 20», «saco 7 nº 20», «4,57», «linha 4 coluna 57» e também P####. R####, S#### e «buracos» abrem D | 1b (peça/lugar), 5 (D) | §3 | feito em: lupa Peça | Lugar (saco e nº, P####, linha e coluna); falta: R####, S#### e «buracos» na lupa (decisão c: a lupa fica como está; chega-se lá pelo menu › Diagnóstico) |
| T11 | `#job-pill` («fila: n · a importar saco 9 (folha 1/2)») | Chip discreto «a importar saco 9…» em Importar scan; detalhe em D › Atividade | 1b | Útil ao utilizador; texto simplificado | feito em: Importar scan (linha da fila ao vivo) e D › Atividade › Fila de importação |
| T12 | Interruptores «Fantasmas» e «Grelha» (`#tg-ghost`, `#tg-grid`, localStorage) | «⋯» › Definições (fantasmas desligados por omissão; grelha automática pelo zoom) | 1b | §3 | feito em: menu › «Mostrar a forma esperada»; grelha automática pelo zoom |
| T13 | Interruptor «Sugestões» (`#tg-sug`, `drawSuggestions`) | R no Montar; substituído pelo «Lugar provável» tracejado dos grupos | 4 | §4.9 | feito em: Grupos soltos, «Lugar provável» tracejado (F4) |
| T14 | Botões «Atividade» (`#tg-act`) e «≣» (`#z-act`) | D › Atividade do programa | 5 (na F1b, «⋯» › «Atividade» abre a gaveta de hoje) | §4.11 | feito em: menu › «Atividade do programa» → D › Atividade (F5 parte 2) |

### 1.2 Tabuleiro (`#board-wrap`, `app.js`)

| # | Elemento | Destino | F | Justificação | GUI nova (2026-11-30) |
|---|---|---|---|---|---|
| B1 | Raster `#raster` + `#detail` (`drawBoard`, `loadDetail`) | Igual, código partilhado (`board.js`) | 1a | Reaproveitamento | feito em: tabuleiro (board.js partilhado) |
| B2 | Zoom «+», «−», «⤢» (`#z-in`, `#z-out`, `#z-fit`) | Ficam («⤢» com `aria-label` «Ver o tabuleiro inteiro») | 1b | Maquete Main | feito em: tabuleiro (+, −, ⤢) |
| B3 | `#board-hint` «roda ou pinça: zoom · arrastar: mover · toque numa célula: abrir» | R no ecrã; gestos e atalhos listados em D | 1b | §4.1 | feito em: D › Manutenção › Gestos e teclas (a dica saiu do ecrã) |
| B4 | Camada `lyr-legado` (tracejado «ocupada sem silhueta») | Cinza muito ténue, sem entrada na legenda curta; legenda completa em D | 1b | §4.1 | feito em: tabuleiro (camada ténue); legenda completa em D › Manutenção |
| B5 | `lyr-borda` («Borda em falta») | «⋯» › Camadas (desligada por omissão); legenda completa em D | 1b | Hoje é só (1,29) | feito em: menu › «Mostrar a borda em falta» |
| B6 | `lyr-conhecida` («Posição conhecida») | «⋯» › Camadas; P, filtro «À espera» | 1b/3 | Não é a peça atual | feito em: menu › «Mostrar as peças por confirmar»; Peças › «À espera» |
| B7 | `lyr-fantasma` (forma da gémea) | «⋯» › Definições › Fantasmas | 1b | Vocabulário técnico | feito em: menu › «Mostrar a forma esperada» |
| B8 | `lyr-buscar` (células `b-buscar`, `b-buscar-ambigua`, `b-buscar-par`) | O alvo atual a âmbar com a etiqueta «vai aqui» (classe nova `b-alvo`); as 3 seguintes com contorno ténue | 1b | §4.1 | feito em: Montar (alvo âmbar «vai aqui» e as seguintes ténues) |
| B9 | `lyr-sug` + `#sug-pick` «Sugestões em (l, c)» / «Abrir a célula (l, c)» | G: «Lugar provável» tracejado; tocar abre o painel do grupo | 4 | §4.9 | feito em: Grupos soltos (lugar provável, F4) |
| B10 | `lyr-mesa` (pré-visualização violeta) | G: o grupo desenhado na posição livre | 4 | §4.9 | feito em: Grupos soltos (o grupo na posição livre, F4) |
| B11 | `lyr-grelha` | Igual (automática pelo zoom) | 1a | — | feito em: tabuleiro (automática) |
| B12 | `lyr-sel` («Selecionada») | Igual | 2 | — | feito de outra forma: realce do lugar procurado e do alvo (não há camada «Selecionada») |
| B13 | `#hole-layer` (pré-visualização do encaixe com as vizinhas) | V: «ver como fica»; números em D | 2/5 | §4.5 | feito em (F6 passo 1, 2026-11-30): «Ver encaixe» no painel do lugar vazio e em D › Buracos (camada `#lyr-encaixe`, o desenho da antiga por `holeDraw` de holes_core.js; «Voltar» e Esc repõem a vista e o ecrã) |
| B14 | `#pose-layer` (editor de pose) | C › «Mais opções» › «Ajustar posição» | 5 | P8 | feito em: painel da peça › Mais opções › «Ajustar posição» (F5 parte 1) |
| B15 | Gestos: roda (Ctrl+roda = zoom do browser, Alt+roda = rodar a pose), pinça, arrastar, duplo clique = zoom, toque = abrir célula | Iguais; o toque passa pelo gancho `S.onBoardTap` (F1a); no ecrã novo, uma peça abre C e um lugar vazio abre V | 1a/2 | §4.4–4.5 | feito em: tabuleiro (gancho S.onBoardTap; toque duplo só em touch) |
| B16 | Legenda `#legend-box` «Legenda» (14 linhas de `LEGEND` do servidor, `drawLegend`) | Legenda curta de 3 entradas («Onde vai a peça», «Grupo ainda sem ligação» a partir da F4, «Por montar»); a completa vai para D | 1b | §4.1 | feito em: legenda curta no tabuleiro; a completa em D › Manutenção |
| B17 | `#sheet-handle` (folha deslizante no telemóvel) | Mantém-se o mecanismo | 1b | 390 px | feito de outra forma: a 390 px a GUI nova tem o seu próprio arranjo (capturas da prova) |

### 1.3 Aba «Vai buscar» (`renderBuscar`, `proposalCard`, `altaCard` em `holes.js`)

| # | Elemento / texto | Destino | F | Justificação | GUI nova (2026-11-30) |
|---|---|---|---|---|---|
| VB1 | Resumo «N peças para ir buscar em K saco(s): X aceites, Y com dúvida, Z pelo encaixe (alta). Pela ordem…» | M: contador «1 de 3 neste saco · 10 no total» | 1b | §4.1; «aceite» e «alta» proibidos | feito em: Montar (contador por saco e total) |
| VB2 | `CARD_KEY` «Em cada peça: ▲ = topo…» | R (a imagem já vem rodada; o ▲ fica como marca sem texto) | 1b | §6 | feito em: Montar (removido; imagem já rodada) |
| VB3 | Cabeçalho «Coloca agora (N) · têm uma vizinha montada…» | R (implícito na fila) | 1b | §4.1 | feito em: Montar (implícito na fila) |
| VB4 | `lot-head` «Saco K · n peças» | M: contador por saco + lista «A seguir» | 1b | §4.1, §8.2 | feito em: Montar (contador por saco + «A seguir») |
| VB5 | Vazio «Nada a ir buscar agora. Importa o scan…» + «Importar scan» | M: «Nada para ir buscar. Digitaliza mais um saco.» + botão «Importar scan» | 1b | §4.1 | feito em: Montar (ecrã vazio + «Importar scan») |
| VB6 | `altaBanner` «buracos: a calcular tiras n/N (s)» | M, estado a preparar: «A preparar sugestões… n de N» | 1b | §4.1 | feito em: Montar («A preparar sugestões…») |
| VB7 | `altaBanner` «pelo encaixe · alta · acertos/falhas/total · precisão · IC 95 % · últimas 20» | D › Rejeições e acertos | 5 (na F1b, um painel provisório de números) | §4.11 | feito em: D › Rejeições e acertos (contador, precisão, IC, últimas decisões) |
| VB8 | Pausa «≥ 3 rejeições nas últimas 20…» + «Reativar sugestões alta» | M: uma linha «Algumas sugestões estão em pausa» com ligação para D; o botão «Reativar» fica em D | 1b/5 | Afeta a fila; números só em D | feito em: Montar (linha «Algumas sugestões estão em pausa» → D › Rejeições e acertos, com «Reativar») |
| VB9 | `holesEntry` «Buracos: média, baixa e sem fiável N» | V («O programa acha que pode ser») + D › Números (página Buracos) | 2/5 | §4.5, §4.11 | feito em: painel do lugar vazio (sugestão) + D › Buracos |
| VB10 | `details` «N sugestões não mostradas (candidata única, por política)» | D | 5 | Maquete Diagnóstico | feito em: D › Números › «Sugestões não mostradas» (F5 parte 2) |
| VB11 | Imagem `pieceImage` + «rodada como fica (▲ = topo)» / «como foi digitalizada (rotação desconhecida)» | M: imagem rodada; tocar amplia-a e mostra a folha (P7); «rotação por confirmar» só quando é desconhecida | 1b | §4.1, §8.7 | feito em: Montar (imagem rodada; tocar amplia e mostra a folha) |
| VB12 | «Saco N · nº X» (`.who`) | M, em grande | 1b | §4.1 | feito em: Montar (em grande) |
| VB13 | «→ célula (l, c)» + `tag` (aceite / ambígua / colocável / candidata / par proposto / confirmado / sem lugar) | M: «Linha l · coluna c» + «quase certo» / «a confirmar por ti» com 3 traços (regra §8.3) | 1b | §2, §8.3 | feito em: Montar («Linha l · coluna c» + quase certo / a confirmar por ti com traços) |
| VB14 | Chips «gémea», «pelo encaixe · alta», «encaixe ok (n viz.)», «encaixe incompatível», «conflito: gémea diz (l,c)» | D › Números da sugestão; o efeito (incompatível passa a «a confirmar por ti») vai para as palavras | 1b/5 | §2 | feito em: D › Números (origem, decisão, encaixe com as vizinhas); falta: o chip «conflito: gémea diz» das sugestões «alta» (só na interface completa; os dois lugares aparecem em D › Números da peça e do lugar) |
| VB15 | Linha `small muted` «origem P#### em (l,c) · P#### · rodar θ°» | D | 1b/5 | §2 | feito em: D › Números (P####, gémea, rotação) |
| VB16 | `ul.reasons` (`plain_reasons`: «forma: diferença x mm (limite y)», «margem…», «imagem: ΔE…») | M › «Porquê esta peça?» (3 frases com traços, «não verificado» com traços vazios, §8.4) + D (números) | 1b | §4.3, §8.4 | feito em: Montar › «Porquê esta peça?» + D › Números («Razões do programa») |
| VB17 | Mini-mapa `miniMap` + «linha · coluna» | R (o tabuleiro desloca-se até ao alvo) | 1b | §4.1 | feito em: Montar (removido; o tabuleiro desloca-se) |
| VB18 | Miniatura da folha «folha S####: nº X a âmbar (toca para ampliar)» + lightbox | M: só ao tocar na imagem da peça (P7); C «Na folha que digitalizaste»; painel da peça em P | 1b/2/3 | §8.7 | feito em: Montar (tocar na imagem), painel do lugar e painel da peça solta |
| VB19 | Botão «Coloquei» (`act place` / `holeAct confirmar` / fundido `gemea:true`) | M «**Encaixa**» (o servidor diz que pedido fazer) | 1b | §2, §6 | feito em: Montar «Encaixa» |
| VB20 | «Não encaixa» (`reject` / `holes/rejeitar`) | M «**Não encaixa**» → ecrã §4.2 (motivo opcional, desfazer) | 1b | §4.2, §8.1 | feito em: Montar «Não encaixa» → «Porquê?» com desfazer |
| VB21 | «Guardar posição» (`position_known`) | Painel da peça em P («Guardar à parte com o lugar») | 3 | P9 | feito em: Montar «Colocar aqui» (por confirmar, F1d) |
| VB22 | «Guardei num saquinho (l, c)» (cartões `guarda_posicao`) | P, filtro «À espera», painel da peça | 3 | P9 | feito em: Peças › «À espera» + painel da peça |
| VB23 | «⚠ Reportar» / «✎ Editar report» | C «Algo está errado»; a edição fica em D | 2/5 | §4.4 | feito em: painéis «Algo está errado»; a edição em D › Problemas reportados («Editar o texto») |
| VB24 | «Ver no tabuleiro» | R (automático) | 1b | §4.1 | feito em: Montar (automático; botão «localizar») |
| VB25 | `details.tech` «razões técnicas» | D | 5 | §4.11 | feito em: D › Números («Razões do programa») |
| VB26 | `altaCard` mini-SVG «no buraco, com as vizinhas (ciano)» + «Pré-visualizar encaixe» | M mostra a mesma imagem rodada; a pré-visualização vai para V e D | 2/5 | §6 | feito em: Montar (a imagem rodada); falta: a pré-visualização no tabuleiro (ver B13) |
| VB27 | Toast `warnPlaceable` «Peça P (saquinho (l,c)) já tem vizinha montada: vai buscar o saquinho» | M: «Saco N · nº X (guardada à parte) já pode ir para o lugar» | 1b | Mesmo aviso em palavras | feito de outra forma: uma peça por confirmar que ganha vizinha volta à fila do Montar como cartão (sem aviso próprio; não verificado no browser nesta ronda) |

### 1.4 Aba «Guardadas» (`renderGuardadas`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| GU1 | Aviso «Não procurar ainda: estas peças têm posição provável mas nenhuma vizinha…» | P, filtro «À espera» (moldura + uma frase curta no filtro) | 3 | feito em: Peças › «À espera» (F3) |
| GU2 | `details.guardadas` «Guardadas com posição, ainda sem vizinha (N)» + cartões | P, grelha do saco (moldura «À espera») + painel da peça | 3 | feito em: Peças (moldura «À espera») + painel da peça (F3) |
| GU3 | Vazio «Nenhuma peça guardada à espera de vizinha.» | P: estado vazio do filtro | 3 | feito em: Peças (vazio do filtro, F3) |

### 1.5 Aba «Lotes» (`renderLotes`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| L1 | «Cada saco tem as suas folhas (scans)…» | R | 3 | feito em: removido (F3) |
| L2 | `st-key` (solta, em par, posição conhecida, colocada, em grupo, descartada) | Filtros de P com legenda nas molduras: Todas, Para ir buscar, Em grupos soltos, Já no tabuleiro, À espera (= soltas sem sugestão + guardadas à parte + pares). Descartadas só em «Todas», com marca própria (P13) | 3 | feito em: Peças, filtros com a legenda das molduras (F3) |
| L3 | `details.lot` «Saco N / Sem saco (legado e GT)» + contagens por estado | P: bloco por saco «32 peças · 3 para ir buscar»; «Sem saco» passa a «Peças antigas (sem saco)» | 3 | feito em: Peças, bloco por saco; «Peças antigas · folha N» (F3) |
| L4 | Folhas (`figure` «S#### · n peças», lightbox) | P: «Folhas (2)» no cabeçalho do bloco | 3 | feito em: Peças, «Folhas» no bloco (F3) |
| L5 | `pgrid`/`ptile` (nº + célula ou estado, `title` P#### · estado) | P: grelha com nº e moldura por estado; tocar abre o painel da peça | 3 | feito em: Peças, grelha; tocar abre o painel (F3) |

### 1.6 Aba «Mesa» (`renderMesa`, `mesaRow`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| ME1 | Pesquisa `#mesa-q` «Grupo, peça ou célula: G0021, P0294, 3,32» | G, lista: filtro por saco/nº e lugar; G#### em D | 4 | falta: a lista dos grupos soltos não tem filtro por saco / nº / lugar (a lista é curta; G#### em D só pela interface completa) |
| ME2 | Filtros «Seguras (n)» / «A confirmar (n)» | G: «quase certo» / «a confirmar por ti» (regra §8.3) | 4 | falta: a lista dos grupos não separa «quase certo» / «a confirmar por ti»; o «Fixar aqui» avisa a âmbar quando uma peça diz outra rotação (F4) |
| ME3 | `#mesa-info` «N grupos sem lugar. «Ver» mostra…» | R | 4 | feito em: removido (F4) |
| ME4 | Linha: miniatura, «G0071 · 4 peças», «melhor zona (l,c)», selo, «Ver»/«Fechar» | G: «Grupo de 4 peças · sacos 3, 7» + «Levar para o lugar provável» | 4 | feito em: Grupos soltos, lista e painel do grupo (F4) |
| ME5 | «Zona k) (l,c) rot θ espelho · margem m» | D | 4/5 | não passa (decisão do Tiago, 2026-11-30, F6 passo 1): os números dos lugares candidatos dos grupos (zona, rotação, margem) ficam só na interface antiga e saem com ela |
| ME6 | Avisos «parte fica fora da grelha», «n célula(s) já colocadas», «O programa não decidiu este grupo…» | G: o grupo não sai do tabuleiro nem se sobrepõe; aviso em palavras («ainda a confirmar por ti») | 4 | feito em: Grupos soltos (o grupo não sai do tabuleiro nem se sobrepõe, F4) |
| ME7 | «É aqui em (l,c)» + `confirm()` | G «**Fixar aqui**» (`anchor`); num grupo «a confirmar por ti», confirmação de um clique (P6) | 4 | feito em: Grupos soltos «Fixar aqui» com confirmação (F4) |
| ME8 | «ou (l,c) rot θ · Ver» (outras zonas) | G: «Lugar provável» seguinte | 4 | feito de outra forma: um lugar provável por grupo; os outros candidatos só na interface completa |
| ME9 | «ⓘ notas da ingestão» | D | 5 | falta: as notas da ingestão de cada grupo só na interface completa (pequeno, fica para a F6) |
| ME10 | Vazio «A mesa está vazia. Não há grupos soltos sem lugar.» | G: «Não há grupos soltos.» | 4 | feito em: Grupos soltos (vazio) |

### 1.7 Página «Buracos» (`holes.js`: `renderHolesTab`, `holeRow`, `holeCard`, `holeActions`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| H1 | «← voltar», «Buracos: candidatas por confiança», resumo, ajuda, filtro, grupos (alta · em pausa, alta · em «Vai buscar», conflito, média, baixa (1 vizinha), sem fiável) | D › Números das sugestões › Buracos | 5 | feito em: D › Buracos (grupos por confiança, o mesmo agrupamento: holes_core.js) |
| H2 | Cartões com #rank, custo, margem, rodar θ, chips, «atribuída», «é a melhor para», linhas por lado (forma mm, ΔE, \|ΔL\|, penalização) | D | 5 | feito em: D › Buracos (rank, custo, margem, rodar, atribuída, «é a melhor para», linhas por lado) |
| H3 | Ações «Coloquei», «Não encaixa», «Ver no tabuleiro», «Pré-visualizar encaixe», «Reportar», «Abrir célula» | V: 1.ª candidata com «Encaixa»/«Não encaixa»; o resto em D | 2/5 | feito em: D › Buracos «Encaixa» / «Não encaixa» (com desfazer) e o painel do lugar vazio; «Ver encaixe» no tabuleiro (F6 passo 1, ver B13) |
| H4 | `holesBlock` «Candidatas para este buraco» na gaveta | V «O programa acha que pode ser» + «ver outras» em D | 2 | feito em: painel do lugar vazio («O programa acha que pode ser»); as outras em D › Números (lugar) |

### 1.8 Gaveta da célula (`renderCell`) e da peça solta (`openPiece`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| C1 | «← voltar» | «Voltar à fila» | 2 | feito em: painel («Voltar à fila», F2) |
| C2 | «Célula (l, c)» | «Linha l · coluna c» (+ «na borda de cima») | 2 | feito em: painel («Linha l · coluna c» + borda, F2) |
| C3 | «Localizar peça» (`locateIcon`) | R (tocar já centra) | 2 (teste muda na F6) | feito em: removido (tocar já centra; «localizar» no cartão) |
| C4 | `zoomFigure` «o teu tabuleiro (300 dpi)» / «a arte da caixa» | V mostra a arte (P10); o resto em D | 2/5 | feito em: painel do lugar vazio (arte); o resto em D › Números |
| C5 | `kv` estado («ocupada (sem silhueta)», «cheia na foto, por confirmar», «· borda», «· fonte X») | C: «No lugar · posta por ti a 9 nov» (precisa da data, `posta_em`); fonte em D | 2 | feito em: painel da peça («No lugar · posta por ti a …»); a fonte em D › Números (lugar) |
| C6 | `kv` gémea (ligação à célula e estado) | D | 5 | feito em: D › Números (lugar › Gémea, F5 parte 2) |
| C7 | `kv` peça «saco · nº · P#### · estado», «como chegou», «fantasma» | Saco/nº em grande + P#### pequeno; o resto em D | 2 | feito em: painel da peça (saco e nº em grande, P#### pequeno); o resto em D › Números |
| C8 | «Está montada» (`cell_full`) | V «**Já tem peça, mas não a digitalizei**» | 2 | feito em: painel do lugar vazio «Já tem peça, mas não a digitalizei» |
| C9 | «Está vazia» (`cell_empty` em `ocupada_legado`) | Painel do lugar ocupado sem peça: «Afinal está vazio», visível quando o lugar foi marcado pelo Tiago (P8) | 2 | feito em: painel do lugar marcado «Afinal está vazio» |
| C10 | `reportButton` / `reportInline` | C «**Algo está errado**» (diálogo simplificado); um report aberto aparece como «já reportaste: …»; edição completa em D | 2 | feito em: painéis «Algo está errado» e «Já reportaste»; edição em D › Problemas reportados |
| C11 | «✎ Editar contorno» + selo «contorno manual» | C «**Corrigir recorte**» → E; selo em D | 2 (porta) / 5 (E) | feito em: painéis «Corrigir recorte» (F5 parte 1); selo em D › Números (Recorte) |
| C12 | «⤧ Editar posicionamento» + selo «pose manual θ dx dy» | C › «Mais opções» › «Ajustar posição» (pose.js reaproveitado, P8); selo em D | 5 | feito em: painel › Mais opções › «Ajustar posição» (F5 parte 1); selo em D › Números (Posição) |
| C13 | Cartão «como está no tabuleiro», «classe X · n lado(s) liso(s)», «ver na folha do scan» | C: «Na folha que digitalizaste» (miniatura com a peça marcada, toca para ampliar); classe em D | 2 | feito em: painel «Na folha que digitalizaste»; classe em D › Números |
| C14 | «Desfazer colocação» (com `confirm()`) | C «**Tirar do lugar**» sem confirmação, com «Desfazer»; neutro para os contadores (P7b) | 2 | feito em: painel «Tirar do lugar» com desfazer (F2) |
| C15 | «Desfazer «É aqui» do grupo G####» | C de uma peça de grupo fixado: o botão diz «Tirar o grupo inteiro do lugar (N peças)» (`unanchor`, P6) | 2/4 | feito em: painel «Tirar o grupo inteiro do lugar» (F2/F4) |
| C16 | «Proposta(s) para esta célula» + `CARD_KEY` + cartões | V «O programa acha que pode ser: Saco N · nº X · a confirmar por ti / quase certo» + «Encaixa» | 2 | feito em: painel do lugar vazio («O programa acha que pode ser» + «Encaixa») |
| C17 | «Posição conhecida: … guardada à parte, à espera de uma vizinha» | V: «Guardada à parte: Saco N · nº X» | 2 | feito em: painel do lugar (peça por confirmar) |
| C18 | Nota «Ainda nenhuma pista para esta célula…» | V: «Sem sugestão por agora.» | 2 | feito em: painel do lugar vazio («Sem sugestão por agora») |
| C19 | «Vizinhas» N/E/S/O com ligações | R (o tabuleiro mostra-as); D | 2 | feito em: D › Números (lugar › Vizinha N / E / S / O, F5 parte 2) |
| C20 | Peça solta: cabeçalho, «rodada como ficará / como foi digitalizada», «P#### · estado», «classe · lados lisos · grupo», «ver na folha do scan» | P › painel da peça (Saco/nº, folha, estado em palavras); o resto em D | 3 | feito em: Peças › painel da peça solta (F3); o resto em D › Números |
| C21 | Peça solta: «Sem proposta para esta peça por agora…» | P › painel: «À espera: ainda sem lugar» | 3 | feito em: Peças › painel («À espera: ainda sem lugar», F3) |
| C22 | Peça solta: «Descartar (não é peça / repetida)» + `confirm()` | P › painel › «Mais opções» › «Não é uma peça / está repetida» (P9) | 3 | feito em: Peças › painel › Mais opções › «Não é uma peça / está repetida» com desfazer (F3) |

### 1.9 Pesquisa (mensagens de `locate*`)

| # | Texto | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| S1 | «P####: não encontrado (não existe)», «… está em Vai buscar / Guardadas», «… existe: estado (saco, nº), sem proposta», «célula (l,c) vazia / sem peça: estado», «(l,c): não encontrado (fora da grelha 47×64)», «Escreve uma peça (P0778)…», ««x»: não encontrado (usa …)» | Lupa: as mesmas respostas em palavras novas («Saco 7 · nº 20 está na fila», «Linha 4 · coluna 57 está vazia», «Não encontrei «x». Escreve o saco e o nº, ou a linha e a coluna») | 1b | feito em: lupa (mensagens em palavras, F2b) |

### 1.10 Aba «Importar» (`renderImportar`, `queue.js`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| I1 | «Importar scans» + resumo «Um saco pode ter várias folhas…» | I: «Junta um saco novo» + 3 passos numerados | 3 | feito em: Importar scan (F3) |
| I2 | Ficheiros «Scans do saco (JPEG/PNG/TIFF ou PDF…)» | Passo 1 «A folha digitalizada»: largar aqui ou clicar | 3 | feito em: Importar scan, passo 1 (F3) |
| I3 | «Número do saco (lote)» (`nextFreeLote`) | Passo 2 «Número do saco onde as guardas», − / + e «o seguinte ao último» | 3 | feito em: Importar scan, passo 2 (F3) |
| I4 | «Resolução (dpi, opcional…)» | I › «Mais opções» | 3 | feito em: Importar scan › Mais opções (F3); com o tipo de folha (montadas / blocos), F5 parte 2 |
| I5 | «Pôr na fila» | Passo 3 «Importar» | 3 | feito em: Importar scan, passo 3 (F3) |
| I6 | `#joblog` + «abrir «Vai buscar»» · «ver o saco N» | I: «Encontrei N peças; K podes ir já buscar» + «Ir montar» / «Ver o saco» | 3 | feito em: Importar scan («Encontrei N peças…», F3) |
| I7 | `#import-queue` «Fila de importação» + «ver a fila inteira» + linhas (▲, ▼, Cancelar, Repetir, estados) | I: linha compacta por trabalho com Cancelar/Repetir; a fila inteira vai para D › Atividade | 3/5 | feito em: Importar scan (▲/▼, Cancelar, Repetir) e a fila inteira em D › Atividade (F5 parte 2) |
| I8 | Nota «Os ficheiros ficam em images/pieces/lotes/… junta-os ao git…» | D › Manutenção | 5 | feito em: D › Manutenção › Ficheiros das importações e D › Atividade (ficheiro do registo, F5 parte 2) |
| I9 | Regras de captura (hoje não existem) | I: 3 desenhos simples (fundo verde, peças afastadas, 300 dpi) (P11) | 3 | feito em: Importar scan (3 desenhos, F3) |

### 1.11 Aba «Reports» (`renderReports`, `renderSuspeitas`, diálogos)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| RP1 | «Suspeitas (N)», extra «+ n em reports · n falsos alarmes (obsoletos)», texto, filtro, linhas com chips de grau, «Falso alarme», «Falsos alarmes (N)», «Restaurar», `#estado-dlg` do falso alarme | D › Peças suspeitas | 5 | feito em: D › Peças suspeitas (Mostrar no tabuleiro, Falso alarme / Restaurar com desfazer, falsos alarmes ativo / obsoleto) |
| RP2 | Contagem, filtros Abertos/Resolvidos/Eliminados, linhas expandíveis (miniaturas «no tabuleiro»/«no scan», captura, texto, nota, Histórico, «Ver no tabuleiro», «Editar», «Marcar resolvido», «Eliminar», «Reabrir», «Restaurar»), `#estado-dlg` | D › Problemas reportados | 5 | feito em: D › Problemas reportados (abertos / todos / eliminados, captura, texto, nota, histórico, fechar / reabrir / eliminar / restaurar com nota e desfazer, editar o texto, mostrar no tabuleiro); falta: as miniaturas «no tabuleiro» / «no scan» de cada report (a captura chega) |
| RP3 | `#report-dlg` «Reportar um problema», tipos (mal lida / mal recortada, mal colocada, não encaixa, outro), «O que viste (opcional)», «Enviar»/«Guardar edição»/«Cancelar» | C «Algo está errado»: diálogo com os tipos em palavras simples («O recorte está mal», «Está no lugar errado», «Não encaixa», «Outra coisa»); os tipos internos mantêm-se | 2 | feito em: painéis «Algo está errado» (F2) |

### 1.12 Rejeições (novo)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| RJ1 | (não existe hoje) Lista das rejeições (`twin_rejected`, `hole_rejected`, `pair_rejected`) com o motivo, quando houver | D › Rejeições e acertos, cada uma com «anular» (alteração 3 de 2026-11-11) | 5 | feito em: D › Rejeições e acertos (gémea e molde do buraco, com o motivo; «Anular» com desfazer); os pares de soltas rejeitados numa lista própria «Pares de peças soltas», com «Anular» e desfazer (F6 passo 1) |

### 1.13 Elementos globais

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| X1 | `#prep` «A preparar o projeto» + `#prep-log` | M, estado a preparar («A preparar o programa… isto só acontece depois de atualizar»); o registo vai para D | 1b | feito em: Montar «A preparar…»; o registo em D › Atividade |
| X2 | `#lightbox` «Fechar» | Igual | 1b | feito em: lightbox |
| X3 | `#toast` com as `mensagens` do servidor («P0123 colocada em (4, 57) (origem gemeo, pose …)») | No ecrã novo **não** se mostram: têm «(l, c)», «origem» e P####, o que viola o §6. Toasts próprios («Saco 7 · nº 20 no lugar · Desfazer»); as mensagens vão para D › Atividade | 1b | feito em: toasts próprios; as mensagens do servidor vão para o registo (D › Atividade) |
| X4 | Toast «INVARIANTES: …» | «Algo correu mal ao gravar (ver Diagnóstico)», com a lista em D | 1b | feito em: «Algo correu mal ao gravar (ver Diagnóstico)» |
| X5 | Menu de contexto das miniaturas «Copiar imagem (PNG)» / «Guardar PNG» (`initPngMenu`) | Fica em todas as imagens de peça (só com o botão direito) | 2 | feito em (F6 passo 1): botão direito em qualquer miniatura de peça → «Copiar imagem» / «Guardar imagem» (`src/interface/web/png_core.js`, partilhado com a antiga); para o toque, «Mais opções» do painel da peça (no lugar e solta); sem Clipboard (fora de localhost/https) só «Guardar imagem» |
| X6 | Gaveta `#atividade`: abas «Atividade» / «Fila de importação», contagem, filtros por tipo e nível, «ficheiro: …», «limpar vista», «Fechar» | D › Atividade do programa | 5 (na F1b, acessível pelo «⋯») | feito em: D › Atividade (filtros por tipo e nível, ficheiro, fila, «Limpar a vista») |
| X7 | Teclado: Esc (fecha lightbox, menu, picker; volta da célula), atalhos do editor e da pose | Mantém-se; novos no Montar (Enter, N, S, Ctrl+Z), listados em D | 1b | feito em: teclas do Montar; listadas em D › Manutenção › Gestos e teclas |
| X8 | `confirm()` nativos («Retirar P de (l,c)?», «Descartar P…?», «Desfazer o É aqui…?», «É aqui: G…?») | Substituídos por desfazer. Exceção: «Fixar aqui» num grupo «a confirmar por ti» mantém uma confirmação de um clique (P6) | 2/4 | feito em: desfazer em vez de confirm(); «Fixar aqui» com confirmação |

### 1.14 Editor de contorno (`editor.js`, `#ced`) → E

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| ED1 | Ferramentas «Laço», «Pincel», «Borracha» (teclas) | Pincéis «**Tirar**» (sombra, fundo) e «**Acrescentar**» (peça cortada); laço e borracha em «Mais opções» | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED2 | Marcas «É peça», «Não é peça», «Incerto» | Acrescentar = `peca`; Tirar = `fundo`; Incerto em «Mais opções» (o motor A2 não muda) | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED3 | «Raio» | «Tamanho do pincel» | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED4 | «Desfazer», «Refazer», «Limpar traços» (`confirm`) | «Desfazer», «Recomeçar»; Refazer em «Mais opções» e com Ctrl+Y | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED5 | «Afastar», «Aproximar», «Ajustar» | «+», «−» (ajustar com duplo clique) | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED6 | Vistas «Scan», «Atual», «Diferença», «Final», «Lado a lado» | «**Como fica**» (Final); as outras em «Mais opções» › Vistas | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED7 | «Afinar vértices» | «Mais opções» | 5 | feito em: Corrigir recorte › Mais opções (F5 parte 1) |
| ED8 | `CED_AJUDA` (texto longo) e `CED_LEGENDA` | «Pinta por cima do que está errado» + «Só a peça, sem sombra»; o texto longo fica em «Mais opções» | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED9 | «Nota (opcional)» | «Mais opções» | 5 | feito em: Corrigir recorte › Mais opções (F5 parte 1) |
| ED10 | «Gravar», «Cancelar», «Descartar as alterações ao contorno?» | «Guardar», «Cancelar», a mesma pergunta | 5 | feito em: Corrigir recorte (F5 parte 1) |
| ED11 | Banner da gémea «Contorno sugerido pela gémea G (RMS x mm)», «Usar como ponto de partida», «Ignorar», «Voltar ao automático», «não utilizável: motivo» | «**Usar o recorte da peça gémea**» (recolhido); o RMS vai para D | 5 | feito em: Corrigir recorte «Usar o recorte da peça gémea» (F5 parte 1); falta: o RMS da gémea em D (pequeno, fica para a F6) |
| ED12 | Chips «contorno manual», «contorno da segmentação», «por aplicar»; linha «P#### · S#### · (l,c) · classe» | D; cabeçalho «Corrigir recorte · Saco N · peça nº X» | 5 | feito em: cabeçalho «Corrigir recorte · Saco N · peça nº X»; recorte manual em D › Números (Recorte) |
| ED13 | Toasts («sem contorno resolvido para afinar», «um contorno precisa de ≥ 3 vértices», …) | Iguais, em palavras simples | 5 | feito em: Corrigir recorte (F5 parte 1) |

### 1.15 Editor de pose (`pose.js`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| PO1 | Painel «Editar posicionamento · P em (l,c)», campos θ/dx/dy, «Pose automática», «Alinhar a 90°», juntas N/E/S/O «+x mm folga / sobrepõe», consistência, «face à automática: Δθ…», «nota (opcional)», «Gravar», «Repor automática», «Cancelar», ajuda de teclado, `confirm()` | C › «Mais opções» › «Ajustar posição», o mesmo painel; os números ficam, por ser uma ferramenta de afinação (P8) | 5 | feito em: painel › Mais opções › «Ajustar posição» (F5 parte 1) |

### 1.16 O que o servidor dá à GUI (`src/interface/server.py`, `src/projeto/confirm.py`)

| # | Elemento | Destino | F | GUI nova (2026-11-30) |
|---|---|---|---|---|
| SV1 | `LEGEND` (14 linhas, rótulos «Vai buscar», «Vai buscar (ambígua)», «Par de soltas», «Sugestão segura», «Grupo da mesa»…) | Fica para D/legenda completa; linhas novas só da GUI nova (`alvo`, `grupo_solto`) marcadas para a legenda curta e filtradas de `/api/board` | 1b | feito em: legenda curta (/api/board ui=novo); a completa em D › Manutenção |
| SV2 | `ESTADO_TXT`, `CELL_TXT`, `CELL_SOURCE_TXT`, `ORIGIN_TXT`, `plain_reasons` | D; o ecrã novo usa textos próprios gerados em `src/interface/montar.py` | 1b | feito em: textos próprios (src/interface/montar.py); os do servidor em D |
| SV3 | `AQUI_TXT = "É aqui"` (`src/projeto/confirm.py`) | «Fixar aqui» só na F6 (o teste `test_no_ancorar…` fixa «É aqui») | 6 | falta: F6 (o teste da interface completa fixa «É aqui»; muda quando a GUI nova for a de omissão) |

## 2. Testes que dependem de textos, seletores ou estrutura que mudam

Regra: nas fases 1–5 a GUI antiga continua em `/` e **nenhum teste da GUI antiga muda de asserções**. Só mudam os testes que leem *ficheiros* que vão ser partidos (F1a) e, na F6, os testes da GUI antiga (reescritos para a nova ou apagados; cada um na mensagem do commit).

| Teste | O que verifica hoje | O que muda | Fase |
|---|---|---|---|
| `test_server.py::test_legend_covers_every_board_class` | As classes `b-*` de `app.css`/`app.js`/`index.html` têm linha em `LEGEND`; cada linha tem estilo em `app.css`; os `cls("id")` de `app.js` existem | A lista de ficheiros varridos passa a incluir `core.js`/`board.js`/`board.css` (o CSS e o JS do tabuleiro mudam de ficheiro) | 1a |
| `test_gui_mesa_b.py::test_no_ancorar_in_web_sources_or_server_texts` | Nenhum «ancor» em `app.js`/`index.html`/`app.css`; `AQUI_TXT == "É aqui"` | 1a: a varrida passa a incluir os ficheiros novos (asserções iguais). F6: `AQUI_TXT == "Fixar aqui"` | 1a, 6 |
| `test_gui_static.py` (3) | «Localizar peça»/`locateIcon` em `app.js`; `class: "btn slim report"` e «⚠ Reportar»; CSS da legenda com setas | Apagados ou reescritos para a GUI nova | 6 |
| `test_gui_layout.py` (`test_layout`, `test_tabs_in_top_bar`, `test_top_bar_no_overlap…`, `test_search_in_top_bar`) | 6 abas `["buscar","guardadas","lotes","mesa","importar","reports"]`, `#tab-*`, `#legend-box`, 1 cartão visível, Ctrl+roda, pílula do trabalho, pesquisa | Reescritos sobre a GUI nova (3 abas, «⋯», legenda curta, cartão do Montar) | 6 |
| `test_gui_flows.py` (2) | Grupos de «Vai buscar», `#tab-guardadas`, «Coloquei», «Reportar», «Está montada» | Montar → Encaixa; V «Já tem peça, mas não a digitalizei» | 6 |
| `test_gui_guardadas.py` (2) | `#tab-buscar` vazio, `#tab-guardadas details.guardadas` fechado | P filtro «À espera»; a regra «sem vizinha ortogonal» testada em `/api/montar` | 6 |
| `test_gui_mesa.py`, `test_gui_mesa_b.py` (8) | `#mesa-q`, `.mrow`, «G0044 · 2 peças», filtros, «É aqui», `#tg-sug`, `#sug-pick`, localStorage | Reescritos para G; os de `#tg-sug` apagados | 6 |
| `test_gui_search.py` (7, parametrizados) | Pesquisa P/R/S/célula, `#tab-lotes .lot-hit`, `#tab-guardadas .card.sel`, `#toast` | A lupa nova | 6 |
| `test_gui_reports.py` (5) | `#tab-reports`, `.report-row`, estados, report em linha, «✎ Editar report» | D › Problemas reportados e C «Algo está errado» | 5/6 |
| `test_gui_suspeitas.py` (3) | `#tab-reports details.suspeitas`, `.suspeita-row`, «Falso alarme», `.falsos` | D › Peças suspeitas | 5/6 |
| `test_gui_holes.py` (2) | `.holes-block`, `.hole-card`, `#hole-layer`, pesquisa «buracos», `#tab-buracos` | V + D › Buracos | 6 |
| `test_gui_buscar_buracos.py` (2) | `.card.hole-sug` em `#tab-buscar`, `.alta-count`, página de buracos, pausa/reativar | M (entrada `buraco` na fila) + D (contador, reativar) | 6 |
| `test_gui_png.py` (3) | `#ctx-menu` sobre `.pimg`, `img.rthumb`, `.rthumbs img` | Seletores das imagens novas | 6 |
| `test_gui_pose.py` (2) | `[data-pose-btn]`, `#pose-panel`, `#pose-layer` | Entrada por C › Mais opções | 5/6 |
| `test_gui_contorno.py` (4) | `#ced`, ids `ced-*`, `[data-contorno]`, traços, convenção, sugestão da gémea, layout | Os ids que o redesenho do editor mudar; a lógica fica | 5 |
| `test_gui_atividade.py` | `#tg-act`, `#atividade`, `#act-filters`, `.act-line` | D › Atividade | 5/6 |
| `test_gui_fila.py` | `#import-form`, `#joblog`, `#fila-pane`, `[data-job]` | I + D | 3/6 |
| `test_server.py::test_legend_row_legado_says_unconfirmed` | Texto da linha `legado` | Só se a F6 reescrever os rótulos | 6 (talvez) |
| `test_server.py::test_confirm_*`, `test_server_alta.py`, `test_server_holes.py` | Contrato de `/api/confirm` e `/api/holes/*` | **Não mudam** (campos novos aditivos) | — |
| `test_server_idle.py`, `test_server_queue.py` | SSE e fila | Não mudam | — |

## 3. Os 5 pontos do ESPEC §5: o que o servidor já faz e o que falta

| # | Já existe | Falta |
|---|---|---|
| 1. Desfazer uma rejeição | `twin_rejected`/`hole_rejected` acrescentam `(piece, cell, origin)` a `Model.rejections` (`state.apply`). Usam esse conjunto `query._rejected` e `fit._rejected_for`. `pair_rejected` muda o par para `rejeitado` e as peças para `solta`. `confirm(reject=True)` escreve 1 evento por entrada (gémea, borda ou par); o cartão fundido escreve `hole_rejected` + `twin_rejected`. **Nenhum evento anula uma rejeição.** | Ação nova `rejection_undone` {piece, cell, origin, ref_t} em `state.ACTIONS` + `apply` (retira de `rejections`) + `Project.undo_rejection`. `pair_unrejected` (par volta a `proposto`, peças a `emparelhada`). `confirm(undo_reject=…)` com reconsulta incremental; `/api/confirm` `acao: "undo_reject"`. `fit.alta_counter`/`report` ignoram decisões anuladas (§8.1: uma ação desfeita não conta). Custo conhecido: uma ação nova no log faz com que checkouts antigos deixem de o ler. |
| 2. Motivo da rejeição | Não existe. `_hole_meta` só aceita `HOLE_META` (inclui `nota`, texto livre). | Evento informativo `rejection_noted` {piece, cell, origin, motivo ∈ forma \| imagem \| nao_sei, ref_t} (decisão P1) + `acao: "reject_reason"`; contagem por motivo em `python -m src.encaixe.fit --relatorio`. |
| 3. Posição livre de um grupo solto | `Section.anchor` só guarda o «Fixar aqui» real; `sections_json` dá `candidatos` (cell0, rot, mirror, footprint, margem). Não há posição livre. | Evento de estado `section_moved` {section, l0, c0, rot, mirror} → `Section.mesa`; `sections_json` devolve `mesa` (ou uma posição inicial proposta) e o seu `footprint`. Validação no servidor: dentro da grelha, sem colocadas por baixo, sem outro grupo. Não toca no `Board`. |
| 4. Verificações de uma peça escolhida à mão | `query._fit_check(ctx, pid, cell, theta)` (forma + tira de imagem por lado contra as vizinhas montadas, regra F, `t_abs`; privado, precisa de `_Ctx`); `fit.theta_for`, `board_dirs`; `POST /api/pieces/{pid}/pose/avaliar` (só peças colocadas); `locate.de_cell`. `POST /api/confirm` `place` **ignora** `theta_deg` do corpo, e `confirm()` recusa θ quando a lista já tem pose para a célula. | `POST /api/cell/{l}/{c}/verificar {piece, rot?}` (não bloqueante para a GUI: «a verificar…», «Pôr na mesma») → 4 rotações com {theta_deg, borda, forma, imagem ∈ ok \| falha \| nao_testado, frases}, a partir de `_fit_check` promovido a função pública (sem mudar a lógica). `place` aceita `theta_deg` do corpo e o θ do Tiago manda (P10b). `piece.png?theta=`. `bbox` das peças na folha para «Escolher na folha». |
| 5. Ordenação da fila por saco | O cliente agrupa por `lote` crescente e ordena por `ordem` (a ordem dos passos da consulta), com os `buraco` depois das gémeas. O servidor não ordena por saco. | `src/interface/montar.py` (puro) `fila(...)` + `GET /api/montar`: filtra `coloca_agora` e estados pendentes, junta as `alta` (fundidas = 1 item), começa pelo saco do último scan importado (sem importação recente, o saco com mais «quase certo»), saco fixo até esgotar; dentro do saco, por confiança e depois `ordem`; «Saltar» = fim do saco, 2.ª vez = fim de tudo, só na sessão (§8.2). |

Extra, fora do §5 mas necessário:
- `posta_em` (data do `placed`) em `cell_json`, para «posta por ti a 9 nov».
- Na F2/F5, a regra P7b («Tirar do lugar» passa a falha se outra peça acabar nesse lugar) precisa de cruzar `unplaced` com o `placed` seguinte na mesma célula, no contador.

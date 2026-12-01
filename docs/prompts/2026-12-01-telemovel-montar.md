# 2026-12-01 — Montar no telemóvel

## Porquê

No telemóvel (390 × 844) o ecrã «Montar» empilhava, por cima do tabuleiro, três linhas de topo (nome e progresso, separadores, «Procurar Peça | Lugar») e, por baixo, o comutador «Peça a peça | Grupos soltos» e o cartão inteiro. O tabuleiro ficava com uma faixa de 264 px de altura, a legenda tapava parte dela, e a 360 × 740 os botões «Encaixa» / «Não encaixa» já ficavam abaixo do fundo do ecrã. O Tiago quer, ao mesmo tempo e sem scroll: (1) o menu, (2) o tabuleiro, (3) a imagem da peça sugerida, (4) os botões.

## Decisões

### Maquetes (antes do código)

Duas propostas, feitas como protótipo CSS + JS injetado na GUI real, servida sobre uma **cópia** do projeto (`tools/diagnostico/gui/guarda.py`), com o mesmo cartão («Saco 10 · peça nº 5», a testar). O protótipo está em `docs/gui/telemovel/maq.js`, `maqA.css` e `maqB.css`; as capturas em `docs/gui/telemovel/` (JPEG, 390 × 844 e 360 × 740).

Comum às duas: a lupa passa a um só ícone no topo (os campos aparecem ao tocar), o comutador «Peça a peça | Grupos soltos» passa a um ícone no topo, a legenda fica escondida com um botão (olho) no canto do tabuleiro, o cartão fica uma faixa no fundo (imagem, saco · nº, «Encaixa» / «Não encaixa», e um botão ▲ «mais» para o resto).

- **A (conservadora):** topo em duas linhas (nome/progresso + ícones; os 4 separadores como hoje, mais baixos); faixa do cartão em duas linhas: imagem pequena (64 px) + saco · nº + ▲, e os dois botões a toda a largura por baixo. `maqA_390.jpg`, `maqA_360.jpg`.
- **B (máxima):** topo numa só linha (nome/progresso + lupa + grupos + histórico + menu); os separadores «Montar / Testar / Peças / Importar scan» passam para dentro do menu (o menu já tinha «Testar encaixes»); faixa do cartão: imagem maior (92 px) à esquerda das duas linhas (saco · nº + ▲ em cima, os dois botões em baixo). `maqB_390.jpg`, `maqB_360.jpg`.

### Regra de escolha e medida

Regra (do prompt): ganha a que mostra **mais área de tabuleiro** com os 4 elementos visíveis. Medida: píxeis do `#board-wrap` dentro da janela cujo elemento do topo (`document.elementFromPoint`, amostra a cada 4 px, 16 px² por amostra) é o SVG do tabuleiro (a legenda, os botões de zoom e o botão da legenda contam como tapados). Os 4 elementos: `#menu-btn`, a imagem da peça do cartão, `#b-encaixa`, `#b-nao`, cada um dentro da janela e com o centro não tapado (`elementFromPoint`).

| | 390 × 844: tabuleiro | 4 elementos | 360 × 740: tabuleiro | 4 elementos |
|---|---|---|---|---|
| antes (`antes_390.jpg`, `antes_360.jpg`) | 96 096 px² | sim | 74 304 px² | **não** (botões abaixo do fundo) |
| A | 221 456 px² | sim | 167 440 px² | sim |
| **B** | **246 288 px²** | sim | **190 480 px²** | sim |

**Escolhida: B** (+11 % de tabuleiro sobre A a 390, +14 % a 360; 2,6× o de antes a 390). Custo conhecido de B: «Peças», «Importar scan» e «Testar» passam a estar a dois toques (menu → separador) no telemóvel; o separador atual diz-se no topo. A 360 px o protótipo B deixava «Não encaixa» sair do cartão: o código final reduz a imagem e o espaçamento nessa largura.

### Como fica cada tipo de cartão na faixa

- **Gémea / borda / pelo encaixe / «a testar» / uma vizinha:** imagem · saco e nº · ▲ · «Encaixa» / «Não encaixa». As frases «A testar: …» / «Pelo encaixe, com só uma peça ao lado…», a confiança, o lugar e «localizar», «Ver lugar», «Saltar», «Porquê?» e «A seguir» ficam atrás do ▲.
- **Rotação ambígua (duas maneiras):** no lugar da imagem as duas orientações pequenas, lado a lado, com «1.ª» / «2.ª»; os botões ficam «Encaixa 1.ª», «Encaixa 2.ª» e «Não encaixa» (no PC o texto continua «Encaixa da 1.ª maneira»…).
- **Ainda sem peças ao lado («guardar»):** imagem · saco e nº · ▲ · «Colocar aqui» / «Não pertence aqui» (contorno tracejado do cartão mantém-se).
- **Grupo que montaste:** imagem do grupo · «Grupo de N peças» · ▲ · «Encaixa» / «Não encaixa»; depois de «Encaixa», a confirmação («Encaixa» / «Cancelar») aparece na faixa, por cima dos botões.
- **▲ (mais):** abre o cartão inteiro como era (o painel volta a ocupar a metade de baixo); ▼ volta à faixa. Uma peça nova abre sempre na faixa.
- Outros ecrãs do separador Montar (painel do lugar, «Porquê?», «Pôr uma peça à mão», lista dos grupos soltos, ecrã vazio) ficam como estavam: o painel volta à disposição de antes.

### No PC nada muda

Tudo o que é novo está dentro de `@media (max-width: 900px)`; os botões novos (lupa, grupos, legenda, ▲) estão escondidos fora dele. Prova: teste que compara a caixa de todos os elementos visíveis do ecrã Montar a 1366 × 768 com uma referência tirada antes da mudança, e capturas antes/depois.

## Prompt verbatim

> Ronda: Montar no telemóvel. Ficheiro: docs/prompts/2026-12-01-telemovel-montar.md.
>
> Prioridade do Tiago no telemóvel (390×844): (1) acesso ao menu, (2) ver o tabuleiro, (3) ver a imagem da peça sugerida, (4) os botões «Encaixa» / «Não encaixa», tudo visível ao mesmo tempo sem scroll.
> - Os campos de procurar peça/lugar só aparecem ao tocar na lupa (e fecham-se depois).
> - O comutador «Peça a peça | Grupos soltos» deixa de ocupar uma linha: vai para o menu ou passa a um ícone pequeno.
> - A legenda do tabuleiro fica escondida por omissão, com um botão para mostrar/esconder (escolha guardada por aparelho).
> - O cartão do Montar fica compacto: imagem da peça + saco · nº + «Encaixa» / «Não encaixa» numa faixa no fundo; o resto (porquê, mais opções) atrás de um toque.
> - No PC nada muda.
> Maquete antes do código: duas propostas em captura a 390×844 no ficheiro da ronda; escolher a que mostra mais tabuleiro com os 4 elementos visíveis. Playwright: os 4 elementos visíveis sem scroll a 390×844 e a 360×740. Prova da GUI no fim. Regras do CLAUDE.md, graphify, commits sem co-author. Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

Cuidados do gestor (verbatim): «No PC nada muda»: prova-o (capturas 1366×768 antes/depois iguais à vista, ou teste que compara a disposição). Os testes Playwright novos verificam visibilidade real (dentro da janela, não tapados: elementFromPoint), com o cartão de cada tipo que exista na cópia. […] Tem atenção à barra do browser no telemóvel (usa dvh/svh, não 100vh) e ao teclado virtual quando a lupa abre.

## Resultado para o Tiago

**Consegui**
- No telemóvel, o ecrã «Montar» mostra ao mesmo tempo, sem deslizar: o menu em cima, o tabuleiro (cerca de duas vezes e meia maior do que antes) e, em baixo, uma faixa com a imagem da peça, o saco e o número, e «Encaixa» / «Não encaixa». Num telemóvel mais pequeno também cabe tudo (antes os botões ficavam fora do ecrã).
- O resto do cartão (onde vai, «Porquê esta peça?», «Saltar por agora», «Ver lugar», as seguintes) aparece ao tocar na seta da faixa e volta a esconder-se na outra seta; a peça seguinte começa sempre só com o essencial.
- Cada tipo de cartão tem a sua faixa: «Colocar aqui» / «Não pertence aqui» nas peças ainda sem vizinhas; as duas imagens e «Encaixa 1.ª» / «Encaixa 2.ª» / «Não encaixa» quando a peça encaixa de duas maneiras; nos grupos, a pergunta «Confirma na mesa…» aparece na própria faixa.
- Procurar peça ou lugar só aparece ao tocar na lupa, por baixo da barra de cima (longe do teclado), e fecha-se depois de procurar.
- «Peça a peça | Grupos soltos» passou a um ícone pequeno no topo (fica roxo quando estás nos grupos).
- A legenda do tabuleiro começa escondida e o botão do olho mostra-a; o telemóvel lembra-se da escolha.
- «Montar», «Testar», «Peças» e «Importar scan» estão no menu; o nome de onde estás aparece no topo.
- Os avisos em baixo ficam por cima da faixa, sem tapar os botões.
- No computador nada mudou (comparado peça a peça do ecrã, e as capturas de antes e de depois são iguais).

**Não consegui / ficou por fazer**
- Não experimentei num telemóvel a sério (só no simulador do browser): falta ver a barra do browser a aparecer e a desaparecer, o teclado com a lupa aberta, e o telemóvel deitado.
- Para ganhar tabuleiro, «Peças», «Importar scan» e «Testar» passaram a estar a dois toques no telemóvel (menu e depois o separador).

**Onde verificar**
- `docs/prompts/2026-12-01-telemovel-montar.md` (este ficheiro: as duas maquetes, a medida e a escolha)
- `docs/gui/telemovel/` (capturas de antes, das maquetes A e B, e de depois, também no PC)
- `docs/decisoes.md` (entrada «2026-12-01 (noite) — Montar no telemóvel»)
- `docs/HANDOFF.md` («Para o Tiago testar», item «Montar no telemóvel»)
- `tests/test_gui_novo_telemovel.py`

**Precisa de ti**
- Experimenta no telemóvel pelo guião do `docs/HANDOFF.md` e diz se os separadores no menu te atrasam. Se sim, há a outra maquete (separadores numa linha própria, com um pouco menos de tabuleiro).

## Resultado técnico

- **Commits:** `5d975ef` (maquetes A/B, medidas, escolha e referência da disposição do PC, antes do código); o commit do código e dos testes desta ronda (ver `git log`).
- **Ficheiros:** `src/web/novo/index.html` (`#tab-atual`, `#lupa-tel`, `#vista-tel` + `#vista-tel-n`, `#lg-btn` dentro de `.zoom-ui`, `#m-tabs`), `src/web/novo/novo.css` (bloco `@media (max-width: 900px)` reescrito + `@media (max-width: 380px)`; `.icon-btn.so-tel, .menu-tabs.so-tel, .tab-atual { display: none }` fora do media), `src/web/novo/novo.js` (`TEL_MQ`, `chaveCartao`, `aplicarCompacto`, `botaoMais`, `S.compacto`/`S.cartaoAberto`, textos curtos das duas maneiras, `TAB_NOME`, separadores do menu, lupa por `#search[data-aberta]`, `setLegenda`/`initLegenda`, `posToast` acima da faixa), `src/web/novo/grupos.js` (`#vista-tel` no `drawVistaSw`, ▲ no `grupoCartao`), `tests/test_gui_novo_telemovel.py` (novo, 24 casos), `tests/data/telemovel_pc_1366.json`, testes ajustados (lista em `docs/decisoes.md`).
- **Área do tabuleiro (px², elementos do topo = SVG, amostra de 4 px) numa cópia do projeto real:** 390 × 844: antes 96 096, A 221 456, B 246 288, final 249 184; 360 × 740: antes 74 304 (botões fora do ecrã), A 167 440, B 190 480, final 193 152; 1366 × 768: 694 272 antes e depois [V].
- **4 elementos visíveis [V]:** `tests/test_gui_novo_telemovel.py::test_quatro_elementos_{gemea,guardar,buraco[uma_vizinha|a_testar],rotacao_ambigua,grupo}` a 390 × 844 e 360 × 740: `#menu-btn`, a imagem (`.pimg`; nas duas maneiras as duas imagens de `#m-orient`), os botões do tipo (incl. `#b-grupo-sim`/`#b-grupo-cancelar` depois de «Encaixa» no grupo), cada um dentro da janela e com o centro não tapado (`elementFromPoint`); sem scroll da página nem do painel; tabuleiro ≥ ¼ do ecrã. Mais: ▲/▼, lupa (foco no campo, caixa no 45 % de cima, fecha depois de procurar), ícone dos grupos, legenda guardada no aparelho (recarregar), separadores no menu, aviso do fundo acima da faixa.
- **PC igual [V]:** `test_pc_igual_{gemea,guardar,buraco_a_testar,rotacao_ambigua,grupo}` (caixa de cada elemento visível de `#app` a 1366 × 768 igual à referência do código de antes, gerada duas vezes igual byte a byte); capturas 1366 × 768 da cópia antes/depois iguais píxel a píxel (`ImageChops.difference(...).getbbox() is None`), `docs/gui/telemovel/pc_antes_1366.jpg`, `pc_depois_1366.jpg`.
- **Mudança depois da maquete:** o botão da legenda saiu do canto de baixo à esquerda (onde estava no protótipo) para baixo dos botões de zoom: ali recebia os arrastos de um dedo do tabuleiro (`test_arrastar_com_um_dedo_o_grupo_escolhido_cdp`, `test_m3_pointerup_perdido_nao_mata_o_tabuleiro` falharam) [V depois da mudança].
- **Capturas:** `docs/gui/telemovel/` (antes, maqA, maqB, depois, por tipo; JPEG); as dos testes com `PPF_SHOTS`; prova da GUI em `%TEMP%/ppf_prova_gui/prova_gui/20261201-223319` (56 capturas), vistas montar/lupa/peças/peça/testar a 390.
- **Verify:** `--rapido` no início código 0 (54,2 s), no fim código 0 (69,8 s). **Suite:** `1359 passed, 1 skipped, 3270 warnings in 2304.08s` (código 0; perto do `timeout 2400`). **Prova:** `prova da GUI: código 0 em 253.8 s; 56 capturas`. `graphify update .` feito. `sha1(projects/alpes/log.jsonl)` = `0717ab69…` no início e no fim [V].
- **[NT]:** telemóvel real (Safari/iPhone, Chrome/Android: `100dvh` com a barra a entrar e sair, teclado virtual com a lupa aberta, `:has()` no Safari ≥ 15.4), paisagem.
- **Decisões pendentes (técnicas):** nenhuma; para o Tiago, a dos separadores no menu (B) contra a linha própria (A).

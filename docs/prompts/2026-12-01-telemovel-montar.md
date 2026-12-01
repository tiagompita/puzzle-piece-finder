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

(por preencher no fim da ronda)

## Resultado técnico

(por preencher no fim da ronda)

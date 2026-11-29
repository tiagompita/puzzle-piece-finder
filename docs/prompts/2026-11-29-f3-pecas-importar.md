# 2026-11-29 (4) — F3 da GUI nova: «Peças» e «Importar scan»

## Porquê

Ordem das fases decidida pelo Tiago em 2026-11-29: depois das correções dos grupos soltos vem a F3. Na GUI nova, «Peças» era um ecrã vazio com ligação à GUI antiga e «Importar scan» um formulário mínimo (sem passos, sem dpi, sem fila à vista, sem resultado). O Tiago pediu os dois ecrãs completos (ESPEC §4.7, §4.8, P9, P11, P13; maquetes `Pecas.dc.html`, `Importar.dc.html`) sem perder nada do que a GUI antiga faz, e registou dois pedidos para depois dos ecrãs (arrastar grupos sem «Mover»; o bug da lupa na P0980).

## Decisões

- Plano aprovado com dois ajustes do Tiago: (1) «Descartar» tem desfazer: ação inversa nova no log `piece_undiscarded` (`desfaz: true`), com teste de ida e volta igual ao replay de antes, faixa «Desfazer» como nas outras ações, confirmação antes; (2) a lupa numa peça solta abre o novo painel da peça solta com a imagem, confirmado com a P0980 numa cópia.
- «Peças» e «Importar scan» ocupam a largura toda; o tabuleiro fica escondido por baixo.
- Filtros: «Já no tabuleiro» > «posta de lado» (só em «Todas») > «Em grupos soltos» > «Para ir buscar» (cartão no Montar) > «À espera» (o resto, P13).
- Sacos do mais recente para o mais antigo; peças antigas num bloco por folha, no fim.
- Nº do saco proposto pelo servidor (o mesmo nas duas GUIs).
- Por defeito (a confirmar): «Mudar de saco» e importar folhas de montado/blocos ficam só no CLI; guardadas à parte contam como «À espera».
- Pormenor em `docs/decisoes.md` (2026-11-29d).

## Prompt verbatim

---
0. Registos (antes do código), no backlog do HANDOFF e em docs/decisoes.md (2026-11-29, pedidos do Tiago para DEPOIS dos ecrãs; não fazer agora):
   - Grupos soltos: o «Mover» deixa de ser botão; um grupo selecionado já se arrasta; enquanto se move, botões «Rodar à esquerda» / «Rodar à direita».
   - Bug: procurar a peça P0980 na lupa mostra «ainda não foi colocada» mas sem a imagem/recorte da peça no painel lateral.
1. F3 da GUI nova (docs/gui/redesenho/ESPEC.md §4.7, §4.8, §8.7 P9, P11, P13; maquetes Pecas.dc.html e Importar.dc.html; F0_INVENTARIO.md para o que a GUI antiga faz e não se pode perder):
   a. Separador «Peças»: um bloco por saco (peças do legado num bloco próprio por folha), grelha com nº, filtros Todas / Para ir buscar / Em grupos soltos / Já no tabuleiro / À espera, estado pela moldura com legenda nos filtros; descartadas só em «Todas» com marca própria; tocar numa peça abre o painel da peça (o da F2) com «Descartar» em «Mais opções». Rápido com ~1500 peças (miniaturas só quando entram na área visível, como nos grupos).
   b. Separador «Importar scan»: três passos (ficheiros, nº do saco proposto e editável, Importar), vários ficheiros e PDF, usa a fila de importação que já existe (progresso, cancelar, repetir), regras de captura em desenhos simples; no fim diz quantas peças entraram e leva ao Montar/Peças desse saco.
   c. Os três separadores Montar · Peças · Importar scan deixam de abrir a GUI antiga; nenhuma capacidade de hoje se perde (confirmar contra o inventário).
2. Testes Playwright (1366 e 390 px, sem scroll horizontal, alvos ≥ 44 px), python -m tools.gui.prova com os ecrãs novos, suite com o .venv (com slow), python -m tools.verify. Importar testado numa cópia do projeto, nunca no real.
3. graphify query antes de ler código; graphify update . no fim. Ficheiro da ronda com os dois «Resultado»; FUNCIONALIDADES; HANDOFF «Para o Tiago testar / decidir» com a lista curta do teste destes dois ecrãs.
Ajustes na aprovação do plano: «1. Descartar tem desfazer: ação inversa no log (com teste de ida e volta igual ao replay de antes), faixa «Desfazer» como nas outras ações; mantém a confirmação antes. Regista a ação nova em docs/decisoes.md. 2. Se a lupa → peça solta puder abrir o novo painel da peça solta (com a imagem), faz isso: deve resolver o bug da P0980 do backlog. Confirma com a P0980 numa cópia e diz no relatório; se exigir mais do que isso, deixa no backlog. O resto fica como está.»
---

## Resultado para o Tiago

**Consegui**
- O separador «Peças» na interface nova: todas as peças digitalizadas, um bloco por saco (o mais recente em cima) e as peças antigas por folha no fim. Os filtros «Para ir buscar», «Em grupos soltos», «Já no tabuleiro» e «À espera» mostram só essas peças, e a cor da moldura de cada peça é a do ponto no filtro. As peças postas de lado só aparecem em «Todas», riscadas. Abre depressa mesmo com todas as peças: as imagens só se pedem quando aparecem no ecrã.
- Tocar numa peça: se já está no tabuleiro, abre o painel do lugar com «Voltar às peças»; se está solta, abre a peça com a imagem, a folha onde está marcada, o saco e o número, e a seta volta à lista no mesmo sítio e com o mesmo filtro.
- «Não é uma peça / está repetida» (em «Mais opções» de uma peça solta), com pergunta antes e «Desfazer» depois, como nas outras ações. Uma peça posta de lado também se pode devolver às peças.
- O separador «Importar scan» em três passos: largar ou escolher as folhas (várias, imagem ou PDF), o número do saco já vem proposto (e muda-se com − e +), e «Importar». A fila mostra cada saco a avançar, com «Cancelar» e «Repetir». No fim diz quantas peças entraram e quantas se podem ir já buscar, com «Ir montar» e «Ver o saco». As três regras do scan estão em desenhos.
- Os separadores Montar, Peças e Importar scan já não mandam para a interface antiga.
- O problema da lupa na P0980: procurar uma peça solta abre agora o painel dela com a imagem. Confirmei numa cópia do projeto (saco 4, nº 22), no PC e no tamanho de telemóvel.

**Não consegui / ficou por fazer**
- «Corrigir recorte» ainda abre a interface antiga: o editor novo é a fase seguinte.
- Mudar a ordem dos sacos na fila de importação (setas para cima e para baixo) continua só na interface antiga, até à fase seguinte.
- Arrastar um grupo solto sem carregar em «Mover»: ficou registado para depois dos ecrãs, como pediste.
- Não testei no iPhone real nem em Firefox ou Safari.

**Onde verificar**
- `docs/prompts/2026-11-29-f3-pecas-importar.md`
- `docs/decisoes.md` (entrada 2026-11-29d)
- `docs/HANDOFF.md` (secção «Para o Tiago testar / decidir», ponto 1)
- `docs/FUNCIONALIDADES.md`
- `docs/gui/screenshots/2026-11-29d/`

**Precisa de ti**
- Na tua máquina, os dados do teu uso de hoje (as mudanças no projeto que ainda não estavam guardadas) ficaram guardados no histórico antes do código novo, como nas outras vezes; diz se não querias isso.
- Quando procuras uma peça solta, aparece em cima a caixa da procura e por baixo o painel da peça, com o saco e o número repetidos. Preferes só o painel?
- Mudar uma peça de saco e importar folhas de peças já montadas continuam só pela linha de comandos. Queres isso na interface?

## Resultado técnico

**Commits:** `6244f9e` dados: uso do Tiago 29/11 (o log, a mesa, os contornos manuais e S0024 que estavam por guardar no disco; o pre-commit recusa um commit de `src/` com `projects/` sujo, por isso foram num commit próprio antes do código, como em `9c67a8c`; verify `--rapido` código 0); `986821c` F3 (código e testes; verify `--rapido` no pre-commit código 0); o commit dos docs desta ronda a seguir.

**Ficheiros:**
- Novos: `src/pecas.py` (116 linhas, puro), `src/web/novo/pecas.js`, `src/web/novo/importar.js`, `tests/test_pecas.py` (11), `tests/test_server_pecas.py` (4), `tests/test_gui_novo_f3.py` (11, `slow`, Playwright), `docs/gui/screenshots/2026-11-29d/` (9 capturas).
- Alterados: `src/state.py` (ação `piece_undiscarded`, `Project.undiscard`), `src/confirm.py` (`undiscard=`, `--desfazer-descarte`), `src/server.py` (`pecas_json`, `GET /api/pecas`, `proximo_saco` em `queue_json`, `acao: undiscard`, `same_as` em `lots_json`, `reports_abertos` em `GET /api/pieces/{pid}`), `src/web/novo/{index.html,novo.js,novo.css}`, `src/web/app.js` + `src/web/queue.js` (a GUI antiga usa `proximo_saco`, junto com o cálculo dela), `tools/gui/prova.py` (ecrãs `pecas`, `pecas_solta`, `importar`), `CLAUDE.md`, `docs/{decisoes,HANDOFF,FUNCIONALIDADES}.md`, `docs/gui/redesenho/ESPEC.md` (§7 F3).

**Testes e verificação:**
- Suite `.venv/Scripts/python.exe -m pytest tests/` com `slow`: **1161 passed, 1 skipped** em 1239,6 s, sobre a árvore final do código (nenhum outro agente a editar) [V].
- `python -m tools.gui.prova`: **código 0**, 32 capturas (16 ecrãs × 1366/390), nenhum erro de consola, nenhum HTTP ≥ 500, sem scroll horizontal a 390 px, nenhum ecrã em branco [V]; a prova corre numa cópia (`guarda.copytree`).
- `python -m tools.verify`: início `--rapido` código 0 (53,5 s), fim completo código 0 (265,4 s); vigilância início e fim `scans 40 / pieces 40 / overlays 40` [V]. Nenhuma mudança de CV (segmentação, forma, encaixe intocados).
- Ida e volta do «Descartar» [V]: `tests/test_pecas.py::test_descartar_e_desfazer_da_o_replay_de_antes` (solta, par, guardada à parte com célula e θ, com falso alarme): `_replay_model(log)` depois de `discard` + `undiscard` = o de antes (tabuleiro, `pieces_state`, pares, falsos alarmes), `check_invariants(disk=True)` vazio, reabrir o projeto dá o mesmo; `test_desfazer_respeita_o_que_mudou_entretanto` (célula guardada ocupada entretanto → `solta` sem célula); pela API em `tests/test_server_pecas.py::test_descartar_e_desfazer_pela_api`; na GUI em `tests/test_gui_novo_f3.py::test_descartar_com_confirmacao_e_desfazer` (nada gravado antes de confirmar, faixa «Desfazer» em «Peças», volta a `solta`).
- Playwright F3 (1366 e 390 px): filtros e molduras (borda tracejada no grupo, sólida no tabuleiro), descartadas só em «Todas» e riscadas, painel certo (colocada → painel do lugar com «Voltar às peças»; solta → painel da peça solta; grupo → «Ver o grupo»), scroll reposto (|Δ| ≤ 2 px), alvos ≥ 44 px (chips, mosaicos, − / +, «Importar» ≥ 56 px, «Mais opções», separadores), sem scroll horizontal, nenhum P####/G####/S####/mm/(l, c) no texto visível [V].
- 1500 peças falsas (30 sacos × 50) no browser: desenho < 300 ms (afirmado no teste), PNG pedidos só os da área visível + 300 px (`0 < pedidos ≤ perto < 300`), depois de descer chegam os do sítio novo e nunca as 1500 [V].
- Importar (projeto sintético em `tmp_path`, nunca o real): 2 ficheiros num saco (proposto 5 = 1 + saco 4), segundo saco proposto 6 com o 1.º em fila, Cancelar → `cancelado` → Repetir, «a importar a folha 1 de 2» enquanto a segmentação está presa, `folhas 2/2`, «Encontrei N peças no saco 6», «Ver o saco» abre «Peças» com «Todas» e o bloco do saco [V]. A segmentação do teste espera por um `threading.Event` em vez de dormir (regra das esperas fixas).
- Numa cópia de `projects/alpes` (`guarda.copytree`, servidor na cópia): 1492 peças, contagens Todas 1492 / buscar 0 / grupo 72 / tabuleiro 715 / espera 700 / descartadas 5; voltar a desenhar com os mosaicos já feitos 8,4 ms (1366) e 7,5 ms (390); PNG pedidos ao abrir 72 (1366) / 24 (390), depois de descer 3000 px 252 / 92; sem scroll horizontal; 0 erros de consola [V]. O 1.º desenho do real não foi cronometrado à parte (o teste das 1500 cobre-o).
- **P0980 [V]:** na cópia, `findPiece('P0980')` (saco 4 · nº 22, solta, sem propostas) abre `#painel-solta[data-kind=solta]` com a imagem da peça, a 1366 e a 390 px (capturas `lupa_p0980_*.png`); a caixa da lupa continua por cima (os testes antigos da lupa afirmam-na).

**Inventário (F0_INVENTARIO.md) → GUI nova:**

| Linha | Hoje (GUI antiga) | Na GUI nova depois da F3 |
|---|---|---|
| T6 | Aba «Lotes» | Separador «Peças» [V] |
| T8 | Aba «Importar» | Separador «Importar scan» [V] |
| GU1 | Aviso «Não procurar ainda…» | Frase curta no filtro «À espera» [V] |
| GU2 | «Guardadas com posição…» + cartões | Moldura «À espera» (tracejada: por confirmar) + painel do lugar (Tirar do lugar, etc.) [V] |
| GU3 | Vazio «Nenhuma peça guardada…» | Estado vazio por filtro [V] |
| L1 | «Cada saco tem as suas folhas…» | Removido (R, como no inventário) |
| L2 | `st-key` (estados) | Filtros com o ponto da legenda; descartadas só em «Todas», riscadas, «posta de lado» [V] |
| L3 | `details.lot` + contagens | Bloco por saco «N peças · K para ir buscar»; sem saco → um bloco por folha «Peças antigas · folha N» (decisão do plano em vez de um só bloco) [V] |
| L4 | Folhas (figura + lightbox) | «Ver a folha» / «Folhas (k)» com lightbox [V] |
| L5 | `pgrid`/`ptile` | Grelha com nº e moldura; tocar abre o painel [V]; a célula (linha · coluna) passa para o painel |
| C20 | Peça solta: cabeçalho, imagem rodada/digitalizada, P#### · estado, classe/lados/grupo, folha | Painel da peça solta: saco · nº, imagem rodada como fica (com pose prevista) ou como foi digitalizada, folha marcada, estado em palavras; classe, lados e P#### → Diagnóstico (F5) [V] |
| C21 | «Sem proposta para esta peça…» | «À espera: ainda sem lugar.» [V] |
| C22 | «Descartar» + `confirm()` | «Mais opções › Não é uma peça / está repetida» com confirmação no painel + «Desfazer» (`piece_undiscarded`) [V] |
| I1 | «Importar scans» + resumo | «Junta um saco novo» + 3 passos numerados [V] |
| I2 | Ficheiros | Passo 1: largar ou clicar; vários; imagem ou PDF [V] |
| I3 | Nº do saco (`nextFreeLote`) | Passo 2: − / + e «o seguinte ao último» (`proximo_saco` do servidor; «o saco N já existe…» quando é um saco antigo) [V] |
| I4 | Resolução (dpi) | «Mais opções» do passo 2 [V] |
| I5 | «Pôr na fila» | Passo 3 «Importar» [V] |
| I6 | `#joblog` + ligações | «Encontrei N peças no saco L; K podes ir já buscar» + «Ir montar» / «Ver o saco» [V]; o registo detalhado → Diagnóstico (F5) |
| I7 | Fila: ▲, ▼, Cancelar, Repetir, «ver a fila inteira» | Linha compacta com Cancelar / Repetir [V]; ▲/▼ e a fila inteira ficam na GUI antiga até à F5 |
| I8 | Nota dos ficheiros em `images/pieces/lotes/` | Diagnóstico › Manutenção (F5); continua na GUI antiga |
| I9 | Regras de captura (não existiam) | 3 desenhos simples [V] |
| X6 | Gaveta Atividade / Fila | Diagnóstico › Atividade (F5); o menu «Atividade do programa» abre a antiga |
| (painel antigo) | «Corrigir recorte», «Reportar», cartões das propostas | «Corrigir recorte» (ponte para a GUI antiga, F5), «Algo está errado», propostas com «Ver lugar» / «Ver o cartão» (as ações ficam no Montar e no painel do lugar) [V] |

Nada se perdeu: o que não está na GUI nova continua na antiga com a fase marcada (F5).

**[NT]:** iPhone real, Firefox/Safari; arrastar e largar ficheiros num browser real (o teste usa `set_input_files`, não um `drop`); a importação de um PDF pela GUI nova (o caminho do servidor é o mesmo da GUI antiga, coberto pelos testes de `sheets`/`ingest`); a medida «abrir + 1.º salto» desta fase (a F3 não toca no arranque nem no Montar, por isso não foi repetida).

**Decisões pendentes (técnicas):**
1. A versão das miniaturas de «Peças» fica fixa na sessão (`S.pecasV`): um recorte corrigido só muda a miniatura da grelha depois de recarregar a página (o painel usa a versão de agora). Alternativa: versão por peça no `/api/pecas` (contorno/recorte), um pouco mais de dados.
2. Lupa numa peça solta: a caixa do resultado e o painel da peça ficam os dois (saco e nº repetidos); esconder a caixa quando não há propostas mudaria testes antigos da lupa.
3. Num bloco filtrado, o subtítulo continua a dizer o total do saco/folha (ex.: «39 peças já montadas antes» com 1 peça à vista).
4. «Mudar de saco» e importar montado/blocos ficam só no CLI (decisão por defeito do plano).
5. Guardadas à parte = «À espera» (P13), mas o toque abre o painel do lugar (têm lugar).

# 2026-11-29 — correções dos grupos soltos (GUI nova) e ordem das fases

## Porquê

O Tiago testou os grupos soltos na GUI nova (feedback de 2026-11-28): faltava tirar do tabuleiro um grupo só pré-visualizado, «Tirar o grupo inteiro do lugar» deixava o grupo no tabuleiro, não se distinguia um grupo solto de um fixado sem o escolher, «Mostrar no tabuleiro» num grupo já mostrado não dizia o que fazia, o lugar provável não se via na lista, e a faixa «Desfazer» não aparecia depois de todas as ações. Decidiu também terminar primeiro os ecrãs da GUI nova e passar a F4b/F4c para a fase do céu.

## Decisões

- Ordem: correções dos grupos soltos → F3 → F5 → F6; F4b e F4c → fase do céu (`docs/gui/redesenho/ESPEC.md` §7).
- Fase do céu (registo): lote 10 importado depois da busca das lisas de céu; 90–95 % do céu digitalizado e > metade ainda por montar; sugestões do lote 10 seguidas todas certas; conjuntos do «Testar» (congelados antes do lote 10) ficam válidos e refazem-se nessa fase.
- Q10 a invertida: «Tirar o grupo inteiro do lugar» devolve o grupo à lista.
- C2 invertida: «Pré-visualizar» entra no desfazer (o inverso é «Tirar do tabuleiro»).
- Linha `oculto` no `mesa.jsonl`; visual fixado vs. mostrado (tracejado + «solto»). Pormenor em `docs/decisoes.md` 2026-11-29.

## Prompt verbatim

---
0. Registos (antes do código):
   - Decisão do Tiago 2026-11-29: terminar primeiro os ecrãs da GUI nova (correções dos grupos soltos, F3 Peças e Importar, F5 Corrigir recorte/Ajustar posição/Diagnóstico, F6 GUI nova por omissão e remover a antiga); a F4b (grupos propostos) e a F4c (verificar junções) passam para a fase seguinte, de resolver o problema do céu. Atualiza a ordem em docs/gui/redesenho/ESPEC.md §7, docs/decisoes.md, docs/FUNCIONALIDADES.md e o HANDOFF.
   - Para a fase do céu (HANDOFF, sem fazer nada agora): o Tiago importou o lote 10 depois de procurar na caixa as peças lisas de céu; estima 90–95 % do céu digitalizado e mesmo assim falta mais de metade do céu no tabuleiro; as sugestões que seguiu do lote 10 bateram todas certo. Os conjuntos do «Testar» foram congelados antes do lote 10: ficam como estão (respostas válidas) e serão refeitos nessa fase.
1. Grupos soltos na GUI nova (feedback do Tiago de 2026-11-28):
   a. Um grupo mostrado e não fixado pode sair do tabuleiro: botão X redondo vermelho no canto superior esquerdo do contorno de seleção, e a mesma ação no painel do grupo («Tirar do tabuleiro»). Não aparece em grupos fixados. O grupo volta à lista; desfazível.
   b. «Tirar o grupo inteiro do lugar» num grupo fixado passa a tirá-lo do tabuleiro e a pô-lo de volta na lista dos grupos soltos (inverte a decisão Q10 a; regista em docs/decisoes.md).
   c. Diferença visual clara, sem seleção, entre um grupo fixado e um grupo só mostrado. Propõe e aplica; capturas antes/depois.
   d. Na lista, «Mostrar no tabuleiro» passa a «Pré-visualizar»; se o grupo já está no tabuleiro, o botão passa a «Localizar» com o ícone de localizar do Montar (centra e pisca).
   e. Chip «lugar provável» na lista quando existir; quando nenhum grupo o tem (hoje), uma linha simples na lista a dizê-lo.
   f. «Corrigir recorte» das peças de um grupo: confirma que se chega lá tocando na peça do grupo no tabuleiro e pelo painel, e que depois de gravar o recorte a imagem do grupo se atualiza. Se os espaços transparentes entre peças de um grupo vierem da posição e não do recorte, diz-o no relatório técnico com um exemplo (sem corrigir o motor).
   g. A faixa «Desfazer» aparece com texto claro depois de cada ação de grupo (pré-visualizar, tirar do tabuleiro, mover, rodar, fixar, tirar do lugar); o Ctrl+Z é só atalho.
2. Testes Playwright para a–g (1366 e 390 px), python -m tools.gui.prova, suite com o .venv (com slow), python -m tools.verify. graphify query antes de ler código; graphify update . no fim.
3. Ficheiro da ronda com os dois «Resultado». HANDOFF «Para o Tiago testar / decidir»: lista nova e curta do teste dos grupos soltos (substitui a antiga de 2026-11-24/25).
---

## Resultado para o Tiago

**Consegui**
- Um grupo que está no tabuleiro só para ver pode sair: X vermelho no canto do grupo escolhido, ou «Tirar do tabuleiro» no painel do grupo. Volta à lista e «Desfazer» põe-no outra vez onde estava. Num grupo fixado não aparece.
- «Tirar o grupo inteiro do lugar» num grupo fixado tira-o do tabuleiro e põe-no de volta na lista dos grupos soltos.
- Sem escolher nada, um grupo só pré-visualizado vê-se com contorno tracejado e a etiqueta «solto»; um grupo fixado parece peças normais. A legenda diz «tracejado».
- Na lista, «Mostrar no tabuleiro» passou a «Pré-visualizar»; num grupo que já está no tabuleiro o botão é «Localizar», que leva o tabuleiro até ao grupo e faz o contorno piscar.
- Na lista aparece a etiqueta «lugar provável» nos grupos que o têm; como hoje nenhum o tem, aparece uma linha a dizê-lo.
- «Corrigir recorte» chega-se tocando numa peça do grupo (painel do grupo ou, num grupo fixado, painel da peça); depois de gravar, a imagem do grupo atualiza-se sozinha.
- Depois de cada ação de grupo (pré-visualizar, tirar do tabuleiro, mover, rodar, fixar, tirar do lugar) aparece no topo uma frase a dizer o que fizeste, com «Desfazer».
- A ordem das próximas fases ficou registada: primeiro acabar os ecrãs da interface nova; os grupos propostos e a verificação das junções passam para a fase do céu.

**Não consegui / ficou por fazer**
- Os pequenos espaços transparentes entre as peças da imagem de um grupo vêm da forma como o programa as posiciona, não do recorte; não mexi nisso, como pediste.
- Não testei no iPhone nem no Firefox/Safari; só no Chromium do computador, nos dois tamanhos de ecrã.
- Um grupo que já estava no tabuleiro só porque tinha sido fixado e depois solto passa para a lista (no teu projeto é um grupo de 8 peças).

**Onde verificar**
- `docs/prompts/2026-11-29-grupos-soltos-correcoes.md` (este ficheiro, resultado técnico)
- `docs/decisoes.md` (entrada de 2026-11-29)
- `docs/HANDOFF.md` («Para o Tiago testar / decidir»)
- `docs/gui/screenshots/2026-11-29/` (capturas antes/depois)
- `docs/gui/redesenho/ESPEC.md` §7 e `docs/FUNCIONALIDADES.md`
- `tests/test_gui_novo_f4_correcoes.py`

## Resultado técnico

**Commits:** `ccbbbf7` dados: lote 10 importado (projects/alpes/*.json, log.jsonl, scans/S0040.json, import_queue.jsonl, fetch_7.jpg apagado, imagem do lote 10; como os commits de lotes 3–9 versionaram as imagens; `import_queue.jsonl` nunca tinha sido versionado, entrou porque o pre-commit recusa ficheiros por rastrear em `projects/`); `c8eb7f0` código; commit dos docs a seguir.

**Ficheiros:** `src/mesa.py` (linha `oculto`: `_shape_ok`, `_read`, `read_hidden`, `write_hidden(require_shown=)`; ramo Q10 a removido de `effective_position`), `src/grupos.py` (`auto_positions(hidden=)`), `src/server.py` (`Gui.grupo_tirar`, `POST /api/grupos/{gid}/tirar`, `mover` com `repor`, `_shown_all` com os ocultos, `confirm` escreve `oculto` depois de um `unanchor`), `src/web/novo/grupos.js` (X em `#lyr-grupo-x` com escala inversa `updateGrupoX`, `tirarGrupo`, `localizarGrupo`, `mostrarBtn`, chip, `#grp-sem-provavel`, etiqueta `solto-tag`, mensagens das faixas, desfazer do Fixar sempre com `mover repor`, cartão do Fixar sem `#g-fixado-desfazer`), `src/web/novo/novo.js` (`updateAlvoTag` chama `updateGrupoX` e esconde `.solto-tag`; mensagem/`depois` do «Tirar o grupo inteiro»; botão da faixa desligado com `S.busy`), `src/web/novo/novo.css`, `src/web/novo/index.html` (camada `#lyr-grupo-x`), `tools/gui/prova.py` (ecrã `grupo_mostrado`; corrigido `S.grupos.grupos[0].gid` → `.id`: o ecrã «grupo» nunca escolhia um grupo), testes `tests/test_mesa.py`, `tests/test_server_grupos.py`, `tests/test_gui_novo_f4.py` (11 testes adaptados: textos «Pré-visualizar»/«Localizar», legenda, faixa em vez de `#g-fixado-desfazer`, Q10 a → volta à lista, desfazer do Fixar com `repor`), novo `tests/test_gui_novo_f4_correcoes.py` (21 testes, a–g, 1366 e 390).

**Achado durante o trabalho [V]:** com o X na camada dos grupos, a grelha (`#lyr-grelha`, por cima) apanhava o clique (Playwright: «b-grelha intercepts pointer events»); daí a camada própria por cima de todas.

**Item b e F4b a:** sem mais nada, um grupo com lugar provável voltava sozinho ao tabuleiro depois do `unanchor`; por isso o servidor grava uma linha `oculto` logo a seguir (o desfazer volta a fixar e a linha fica velha). No projeto real (cópia) só G0080 (8 peças) estava no tabuleiro apenas pela Q10 a; os outros 5 com posição têm linha própria no `mesa.jsonl`.

**Item f [V]:** caminhos até «Corrigir recorte» testados (painel do grupo, um link por peça; painel da peça num grupo fixado); depois de `POST /api/pieces/{id}/contorno` o `S.ver` muda, o `data-url` da imagem do grupo muda e o PNG servido é diferente; nada a corrigir na invalidação. Espaços transparentes: vêm da pose. `grupos.group_rgba` põe o centro do corpo de cada peça no centro nominal da célula, com `group_theta`, sem registo pelos cantos. Numa cópia, 45 juntas dos grupos soltos: folga entre os cantos que deviam coincidir mediana −0,18 mm, correlação 0,83 com a largura transparente medida no PNG (240 px/célula, perto dos dois cantos da junta). Exemplo: G0072, P0845 | P0846 (W|E): cantos afastados 1,07 mm, faixa transparente 0,69 / 1,70 mm; G0080 P0882 | P0883: 0,84 mm, 0,39 / 1,54 mm. Motor não mexido.

**Capturas (item c):** `docs/gui/screenshots/2026-11-29/antes_{pecas,grupos}_{1366,390}.png` e `depois_*` (cópia do projeto, grupo mostrado sem seleção ao lado de G0066 fixado; nas «antes» o grupo é G0071, nas «depois» G0080, porque G0080 estava no tabuleiro pela Q10 a e deixou de estar); `grupo_mostrado_{1366,390}.png` (X vermelho, faixa) e `grupos_{1366,390}.png` da prova.

**Verificação:**
- Suite `.venv/Scripts/python.exe -m pytest tests/` (com `slow`): 1123 passed, 1 skipped, 1 failed: `test_gui_novo_f4.py::test_m3_pointerup_perdido_nao_mata_o_tabuleiro` com `net::ERR_NO_BUFFER_SPACE` ao carregar `board.js` (intermitência conhecida de 2026-11-25); repetido isolado: passa [V].
- `python -m tools.verify`: código 0 no início (`--rapido`), nos dois pre-commit (`--rapido`) e completo no fim (261 s) [V].
- `python -m tools.gui.prova`: código 0, 26 capturas (13 ecrãs × 2) [V].
- `graphify update .` feito.
- [NT] iPhone real, Firefox/Safari; teste físico do Tiago.

**Pendentes técnicos:** registar a imagem do grupo pelos cantos (como o tabuleiro) para tirar as folgas; o CLI `src.confirm --unanchor` não escreve a linha `oculto`; `import_queue.jsonl` versionado ou ignorado (hoje versionado).

# 2026-11-29 (5) — F5 parte 1 da GUI nova: «Corrigir recorte», miniaturas vivas, «Ajustar posição»

## Porquê

Ordem das fases de 2026-11-29: depois da F3 vem a F5. Na GUI nova, «Corrigir recorte» ainda abria a GUI antiga (`/?peca=P####&contorno=1`, nos painéis da peça no lugar, da peça solta e do grupo), não havia «Ajustar posição» (a pose manual só existia na GUI antiga) e as miniaturas de «Peças» ficavam presas à versão da sessão (um recorte corrigido só aparecia depois de recarregar). O Tiago só testa quando a GUI nova estiver completa.

## Decisões

- Plano aprovado (`.claude/plans/…-12d46b36…md`) com dois ajustes do Tiago, que mandam sobre o resto: (1) o recorte TEM desfazer: depois de «Guardar» e de «Voltar ao recorte automático», a faixa «Desfazer» repõe o contorno de antes, só pelos caminhos de gravação/reposição que existem, com teste de ida e volta; (2) `projects/alpes` sujo do uso do Tiago não pára a ronda (commit próprio antes do código). Nesta ronda `projects/alpes` estava limpo: não houve commit de dados.
- Um só motor: núcleo do editor em `src/web/editor_core.js` e da pose em `src/web/pose_core.js`, com ganchos do anfitrião; as duas interfaces mandam o mesmo corpo por construção.
- Recorte: «Voltar ao recorte automático» em «Mais opções» do editor (só numa peça com contorno manual ou aresta gravada); desfazer por um endpoint novo fino, `POST /api/pieces/{id}/contorno/repor`, que usa o mesmo código de gravação.
- Pose: ±15° face à rotação automática, limite duro; «Alinhar a 90°» sai da GUI nova; «Ver a posição automática» só pré-visualiza.
- Por defeito (a confirmar): diagnóstico (selos, áreas, atalhos) para a F5 parte 2.
- Pormenor em `docs/decisoes.md` (2026-11-29e).

## Prompt verbatim

---
Agente: implementer. Skills: cv-visual-verification, graphify.

Segue a regra de comunicação do CLAUDE.md («Sessões»). O Tiago só testa quando a GUI nova estiver completa: cada ronda acrescenta a sua lista curta de testes ao HANDOFF «Para o Tiago testar / decidir», sem apagar as das rondas anteriores.

F5, parte 1 (docs/gui/redesenho/ESPEC.md §4.10, §7 F5, §8.7 P8; maquete Editor.dc.html; F0_INVENTARIO.md):
1. «Corrigir recorte» na GUI nova: o editor por traços que hoje abre a GUI antiga (/?peca=P####&contorno=1) passa a ser um ecrã/painel da GUI nova, com as mesmas capacidades (laço, pincel, borracha, marcas peça/fundo, pré-visualização, gravar, repor o automático) e a mesma convenção de gravação. Entrada a partir do painel da peça, do painel do grupo e de Peças. O contorno manual do Tiago é verdade de terreno: nada o altera. A ponte para a GUI antiga sai.
2. Depois de gravar ou repor um recorte, a miniatura da peça em «Peças», no painel e no grupo atualiza-se sem recarregar a página (limite deixado pela F3).
3. «Ajustar posição» (pose manual) na GUI nova, em «Mais opções» do painel da peça (P8): por omissão só a peça e a pega de rotação, contornos atrás de «Mostrar contornos» (desligado), folgas como números no painel; ajuste fino até ±15°; gravar e repor; desfazer.
4. Testes Playwright (1366 e 390 px, toque e rato), tools.gui.prova com os ecrãs novos, suite com o .venv (com slow), tools.verify no início e no fim; contornos gravados numa cópia iguais aos da GUI antiga para os mesmos traços (comparação automática).
5. graphify query antes de ler código; graphify update . no fim. Ficheiro da ronda com os dois «Resultado»; FUNCIONALIDADES; HANDOFF.
Ajustes na aprovação do plano: «1. O recorte também tem desfazer: depois de «Guardar» (e de «Voltar ao recorte automático»), a faixa «Desfazer» repõe o contorno que estava antes (o manual anterior do Tiago, ou o automático), pelos caminhos de gravação/reposição que já existem; teste de ida e volta (contorno e peça iguais ao estado antes). 2. Se projects/alpes estiver sujo do uso do Tiago, não pares: commit próprio antes do código, como em 9c67a8c e 6244f9e (é a cópia de segurança), e diz no relatório. O resto fica como está.»
---

## Resultado para o Tiago

**Consegui**
- «Corrigir recorte» já é um ecrã da interface nova: abre a partir da peça no tabuleiro, da peça solta (também em «Peças») e da peça de um grupo solto, e já não manda para a interface antiga.
- No ecrã: dois pincéis, «Tirar» (sombra, fundo) e «Acrescentar» (peça que ficou cortada), o tamanho do pincel, «Desfazer», «Recomeçar», a imagem «Como fica» com a peça recortada, «Guardar» e «Cancelar». Quando a peça gémea já tem um recorte corrigido, aparece «Usar o recorte da peça gémea». Em «Mais opções» ficam o laço, a borracha, «Incerto», «Refazer», as vistas, afinar os pontos da linha, a nota e «Voltar ao recorte automático».
- Funciona com o rato e com o dedo, no PC e no tamanho de telemóvel (no telemóvel as ferramentas ficam por baixo da imagem).
- Sair com alterações por guardar pergunta antes, dentro do ecrã.
- Depois de guardar (ou de voltar ao automático), «Desfazer» no topo devolve exatamente o recorte que estava antes: o teu recorte anterior ou o automático.
- O recorte que guardas é o mesmo que a interface antiga guardaria com os mesmos traços: experimentei em cópias do projeto com cinco peças (céu, relva, uma com gémea, uma já corrigida e uma solta) e ficou tudo igual.
- Depois de guardar, a imagem da peça em «Peças», no painel e na imagem do grupo muda sozinha, sem recarregar a página.
- «Ajustar posição» na interface nova, em «Mais opções» de uma peça no tabuleiro: arrastar a peça e a bola âmbar para rodar, só a peça e a bola por omissão («Mostrar contornos» mostra os contornos), as folgas com as vizinhas em números, a rotação presa a 15 graus da automática com um aviso, «Gravar», «Repor automática», «Cancelar» e «Desfazer».

**Não consegui / ficou por fazer**
- O ecrã de Diagnóstico (com os pormenores técnicos que a interface antiga mostra) fica para a segunda parte desta fase.
- Não testei num iPhone real nem em Firefox ou Safari.

**Onde verificar**
- `docs/prompts/2026-11-29-f5-recorte-pose.md`
- `docs/decisoes.md` (entrada 2026-11-29e)
- `docs/HANDOFF.md` (secção «Para o Tiago testar / decidir», ponto 1)
- `docs/FUNCIONALIDADES.md`
- `docs/gui/screenshots/2026-11-29e/`

**Precisa de ti**
- Rodar uma peça só até 15 graus no «Ajustar posição»: chega, ou às vezes precisas de mais?
- O duplo clique na imagem do recorte serve para ver a peça inteira; diz se te atrapalha quando pintas.

## Resultado técnico

**Commits:** `f5ae714` código e testes (pre-commit: verify `--rapido` código 0 em 77,7 s); o commit dos docs desta ronda a seguir. `projects/alpes` estava limpo no início (`git status` vazio): não houve commit de dados.

**Ficheiros:**
- Novos: `src/web/editor_core.js` (núcleo do editor por traços, ex-`editor.js`), `src/web/pose_core.js` (núcleo da pose, ex-`pose.js`), `src/web/novo/recorte.js`, `src/web/novo/posicao.js`, `tests/test_gui_novo_f5.py` (9, `slow`, Playwright), `tests/test_contorno_repor.py` (2), `tools/diagnostico/gui/recorte_iguais.py`, `docs/gui/screenshots/2026-11-29e/` (6 capturas da prova + `recorte_iguais_antiga_nova.png`).
- Alterados: `src/server.py` (`_contour_undo`, `_reset_line`, `reset_contour`, `save_contour(_linha=)`, `desfazer` na resposta, rota `POST /api/pieces/{pid}/contorno/repor`), `src/web/editor.js` e `src/web/pose.js` (só o anfitrião da GUI antiga), `src/web/index.html` (carrega os núcleos), `src/web/novo/{index.html,novo.js,novo.css,pecas.js,grupos.js}`, `tools/gui/prova.py` (ecrãs `recorte`, `recorte_mais`, `pose`), testes antigos que afirmavam a ponte (`tests/test_gui_novo_f2.py`, `test_gui_novo_f4.py`, `test_gui_novo_f4_correcoes.py`: agora afirmam que o botão abre o editor novo na peça certa), `CLAUDE.md`, `docs/{decisoes,HANDOFF,FUNCIONALIDADES}.md`.

**Comparação antiga vs nova [V]** (`tools/diagnostico/gui/recorte_iguais.py`, duas cópias de `projects/alpes` com `guarda.copytree`, servidor em processo em cada uma, Chromium): os mesmos traços (um «Tirar» de 10 px perto do canto com maior x + y e um laço «Acrescentar» de 16 px no meio; na peça com gémea, primeiro «Usar o recorte da peça gémea») aplicados pela interface completa na cópia A e pela nova na cópia B, em 5 peças: céu P0001, relva P0021, com sugestão da gémea utilizável P0055, já manual P0045, solta P0096. Resultado: corpo do POST igual 5/5; última linha de `overrides.jsonl` igual em `contour_px`, `aresta_px`, `mascara_rle`, `tracos`, `solver`, `delta_mm`, `base_gemea`, `metodo`, `convencao`, `origem`, `tamanho`, `indice`, `auto_contour_px`, `auto_origem`, `nota` 5/5; estado da peça (contorno do npz, classe, cordas, área, `manual_override`, sha1 do recorte, aresta) igual 5/5; píxeis diferentes entre as máscaras do índice 0 nas 5. Imagem lado a lado (scan | linha da antiga | linha da nova | diferença; cinzento = iguais, magenta/ciano = diferenças: nenhuma) em `docs/gui/screenshots/2026-11-29e/recorte_iguais_antiga_nova.png`, vista: as linhas coincidem, a mordida do traço de teste no canto aparece igual nas duas. Pose: a mesma candidata (θ automática + 1,5°, dx 0,25, dy −0,15) na P0001 pelas duas → evento `pose_set` igual (sem `t`) [V]. No teste sintético (`test_antiga_e_nova_gravam_o_mesmo`, `test_antiga_e_nova_gravam_a_mesma_pose`) o mesmo, com mais o corpo do POST igual.

**Ida e volta do desfazer [V]:**
- Recorte, cópia real: nas 5 peças, gravar → «Desfazer» (`doUndo`) → estado igual ao de antes (contorno do npz, classe, cordas, área, flag manual, sha1 do recorte, aresta) 5/5; na P0045 (já manual), «Voltar ao recorte automático» muda para o automático (`manual` falso) e o «Desfazer» devolve o manual igual.
- Recorte, testes: `tests/test_contorno_repor.py` (API: auto → manual → desfazer = automático exato; 2.º manual → desfazer = 1.º manual exato, linha repetida com `motivo: "desfazer"` e `derivado_de`; «Voltar ao automático» = automático exato e o seu desfazer = manual; desfazer depois de outra escrita recusado com 400 e nada escrito; corpos inválidos 400/404) e `tests/test_gui_novo_f5.py` (o mesmo pela GUI nova, faixa «Desfazer»).
- Pose: gravar (era automática) → desfazer = sem pose manual; gravar m2 → «Repor automática» → desfazer = m2 igual (θ, dx, dy, pivô, nota) [V, teste]; na cópia real P0001 gravada e desfeita [V].
- Nota: no projeto sintético as formas não vinham da segmentação; a 1.ª re-segmentação mudava a P0001 (342,25 → 347,68 mm²) e depois ficava estável. Os testes re-segmentam primeiro (como no projeto real, onde o contorno guardado é o da segmentação: verify passo 1, IoU 1,0 e d_max 0 nas 31 folhas).

**Testes e verificação:**
- Suite `.venv/Scripts/python.exe -m pytest tests/ -m "slow or not slow"` na árvore final: **1171 passed, 1 skipped, 1 failed** em 1525,8 s. A falha é `tests/test_gui_novo_f2.py::test_phone_layout_panels` (o botão da grelha de «Pôr uma peça à mão» foi redesenhado entre o `wait_for_selector` e o `bounding_box`: `None`); é a intermitência conhecida de 2026-11-25 (HANDOFF), não toca no código desta ronda, e passou 3/3 sozinha logo a seguir e na 1.ª corrida completa [V que é intermitente; causa NT]. A 1.ª corrida completa tinha 6 falhas: 5 eram testes antigos que afirmavam a ponte para a GUI antiga (atualizados) e 1 era um erro real a 390 px («S is not defined»: o `resize` de `recorte.js` podia disparar antes de `novo.js` definir `S`; corrigido com a guarda `typeof S`); depois da correção os 5 ficheiros da GUI nova (f2, f3, f4, f4_correcoes, f5) deram 115 passed.
- GUI antiga com o núcleo partilhado: `tests/test_gui_contorno.py`, `tests/test_gui_pose.py`, `tests/test_server.py` 61 passed logo depois da separação [V].
- `python -m tools.gui.prova`: **código 0**, 38 capturas (19 ecrãs × 1366/390), sem erros de consola, sem HTTP ≥ 500, sem scroll horizontal a 390 px, nenhum ecrã em branco [V]. Imagens vistas: editor a 1366 (lado a lado) e 390 (ferramentas por baixo), «Mais opções» a 390, pose a 1366 e 390. A primeira prova mostrou «null» no cabeçalho do painel da pose (um `null` passado a `append`) e «Guardar» meio cortado a 768 px de altura: corrigidos (filtro e «Como fica» com 170 px de altura) e a prova repetida.
- `python -m tools.verify`: início código 6 só porque a árvore mudou durante a corrida (eu estava a editar; todo o resto certo: regras 0 violações, sem regressões, vigilância 40/40/40); fim **código 0** em 391,0 s com a árvore parada; vigilância início e fim `scans 40 / pieces 40 / overlays 40`; E-sym 20/20 nas 3 direções (mediana 0,383 mm), E-real-2 sem `aceite` em negativos, quadrados 40/40, molde top-1 214/226, «alta» 132 sem erradas [V]. Nenhuma mudança de CV (segmentação, forma, encaixe intocados); o único código de servidor novo escreve linhas de `overrides.jsonl` pelos caminhos que já existiam.
- Playwright F5 (1366 e 390 px, rato e toque CDP): entradas pelos três painéis; Tirar/Acrescentar (`aria-pressed`), Desfazer/Refazer, Recomeçar com confirmação em página, sair com alterações (Cancelar, seta, Esc fecha só a pergunta), nenhum `dialog` nativo; Guardar escreve 1 linha `metodo: "tracos"`; alvos ≥ 44 px e sem scroll horizontal no editor e no painel da pose; ferramentas por baixo da imagem a 390; nenhum P####, « mm» nem «mm²» no editor; miniatura de «Peças» e imagem do painel mudam depois de gravar sem recarregar; endereço da imagem do grupo muda só no grupo da peça; pose: sem contornos por omissão, «Mostrar contornos», folgas «mm de folga»/«sobrepõe», «sem peça ao lado», sem «Alinhar», arrastar a pega ≈ 90° fica a 15,000° (±0,002 por causa do arredondamento a 3 casas) com o aviso, Q/E, arrastar desloca, gravar/repor/desfazer, Cancelar com alterações pergunta [V].
- `graphify update .` feito.

**[NT]:** iPhone real, Firefox/Safari; pinça a dois dedos no editor novo (o código é o mesmo da GUI antiga, coberto lá); traços reais do Tiago (os testes usam traços sintéticos); «Voltar ao recorte automático» numa peça cuja folha esteja desatualizada (re-segmentar a folha pode mudar outras peças dessa folha que estivessem desatualizadas: é o caminho de reposição que já existia).

**Decisões pendentes (técnicas):**
1. «Voltar ao recorte automático» também aparece numa peça só com aresta gravada (sem índice manual); aí a reposição só tira a aresta do desenho.
2. O duplo clique na imagem ajusta a vista e apaga os 2 pontos que os cliques pintaram; alternativa: só o botão ⤢.
3. A linha de «desfazer» repete a linha anterior com `motivo: "desfazer"` e `derivado_de` (o `motivo` original, se havia, perde-se nessa cópia; a linha original fica no ficheiro).
4. A faixa «Desfazer» não aparece enquanto se ajusta a posição (evita desfazer outra coisa a meio); volta ao sair.
5. A F5 parte 2 (Diagnóstico) deve levar o resto do que o editor antigo mostra (áreas, índice, selos, atalhos).

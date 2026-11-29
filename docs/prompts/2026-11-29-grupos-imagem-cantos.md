# 2026-11-29 (2) — imagem dos grupos soltos sem riscas transparentes

## Porquê

Na ronda anterior (`2026-11-29-grupos-soltos-correcoes.md`, item f) viu-se que a imagem de um grupo solto tinha faixas transparentes entre as peças (até ≈ 1,7 mm) e atribuiu-se a causa à pose: cada peça posta pelo centro do corpo no centro da célula, sem o registo por cantos do tabuleiro. O Tiago decidiu corrigir isto numa ronda («Sim, numa ronda»).

## Decisões

- A imagem do grupo usa as poses do tabuleiro (regra «cantos») numa célula hipotética e o ciclo de peças do tabuleiro (bleed por baixo, prioridade de profundidade). Uma só lógica: `render.register_at` partilha o corpo de `register_piece`; `render._draw_jobs` ganha um acumulador `alpha=` opcional.
- A causa real das faixas era o desenho (a orla de sombra tirada ao recorte sem a passagem de bleed que a tapa no tabuleiro), não a pose: as duas poses dão as mesmas folgas a 0,01 mm. A conclusão da ronda anterior fica corrigida em `docs/decisoes.md` 2026-11-29b.
- Regra da imagem na URL e na chave da LRU (`grupos.PNG_REGRA` = `cantos-1`).
- Por decidir (Tiago): rotação inicial de um grupo sem lugar provável pela orientação das peças (hoje rot 0, que às vezes é «de lado»).

## Prompt verbatim

---
Agente: implementer. Skills: cv-visual-verification, graphify.

Projeto: D:\DEKSTOP\puzzle_piece_finder (lê CLAUDE.md, docs/HANDOFF.md, docs/decisoes.md entrada 2026-11-29 e docs/prompts/2026-11-29-grupos-soltos-correcoes.md antes de começar). Regra graphify: antes do primeiro grep/leitura de código, corre `graphify query "<pergunta>"`; lê ficheiros só nas linhas que o grafo ou uma leitura anterior localizou. Faz a ronda até ao fim sem perguntar; decisões pendentes numa lista no fim. Exceção: ação irreversível sobre projects/alpes ou images/ → pára e diz.

## Objetivo (decisão do Tiago, 2026-11-29: «Sim, numa ronda»)
Eliminar os espaços transparentes entre as peças na imagem de um grupo solto (o PNG de `GET /api/grupos/{gid}.png`, feito por `group_rgba` em `src/grupos.py`, mostrado na camada `#lyr-grupos` da GUI nova e nas miniaturas da lista).

## O que já se sabe (ronda anterior, medido)
- Hoje `group_rgba` põe cada peça pelo centro do corpo no centro nominal da célula, sem alinhar pelos cantos.
- O tabuleiro já resolve isto: `src/render.py` regista cada peça colocada por cantos (Kabsch, `register_piece`, regra «cantos», `REGISTER_IMAGE = False`), e as juntas ficam com |gap| mediana 0,19 mm.
- Nos 45 lados entre peças dos grupos soltos, o espaço nos cantos e a largura transparente têm correlação 0,83. Exemplo: em G0072, na junta P0845|P0846, o espaço nos cantos é 1,07 mm e as faixas transparentes são 0,69/1,70 mm. Os espaços vêm da pose, não do recorte.

## O que fazer
1. Na imagem do grupo, usar a mesma pose por cantos que o tabuleiro usa, numa célula hipotética: a célula da peça dentro do grupo, no referencial local do grupo, com a rotação do grupo.
   - Reutiliza as funções do render; não dupliques a lógica.
   - Mantém o recorte de display (`piece_rgba_for_display`), a orla e a prioridade de profundidade nas sobreposições.
   - Respeita a pose manual, se existir (como o tabuleiro).
   - Não alteres formas no índice, a segmentação nem o log.
2. Um grupo fixado no tabuleiro não pode mudar: a composição do tabuleiro tem de ficar igual byte a byte. Mostra isto com um guião do tipo `tools/diagnostico/gui/*_iguais.py`.
3. A chave da cache do PNG (LRU 48) deve refletir a regra nova, para não servir PNGs antigos. Mantém o que já funciona: o PNG refaz-se depois de corrigir um recorte, `&v=S.ver`.
4. Medir antes e depois nos 45 lados de todos os grupos soltos do projeto, sempre numa cópia (as cópias e apagamentos passam por `tools/diagnostico/gui/guarda.py`):
   - a largura transparente na junta (mediana, p95, máximo);
   - o espaço nos cantos;
   - o tempo e a memória do PNG do maior grupo, a frio (alvos anteriores: 0,5 s e 50 MB).
   Grava capturas antes/depois de 2 ou 3 grupos (G0072 incluído) em `docs/gui/screenshots/2026-11-29b/` e olha para elas.
5. A ronda anterior mostrou que o desenho do contorno tracejado e do X (ficheiro `grupos.js`) depende da caixa do grupo. Confirma que continua certo com a pose nova; ajusta se for preciso.

## Verificação
- Testes novos ou adaptados em `tests/test_grupos.py` e `tests/test_server_grupos.py`. Um deles tem de provar que a largura transparente desce num grupo sintético desalinhado.
- `.venv/Scripts/python.exe -m pytest tests/` completo, com os testes `slow`. Filtra o output e diz quais falham. `test_m3_pointerup_perdido_nao_mata_o_tabuleiro` é intermitente (net::ERR_NO_BUFFER_SPACE): se falhar, corre-o sozinho.
- `python -m tools.verify` no início e no fim (vigilância pieces/overlays).
- `python -m tools.gui.prova`.
- `graphify update .`.
- Nunca corras a suite enquanto outro agente edita a árvore.

## Fecho
- Escreve `docs/prompts/2026-11-29-grupos-imagem-cantos.md` no formato de `docs/prompts/README.md`: Porquê / Decisões / Prompt (este texto, palavra por palavra) / Resultado técnico / Resultado para o Tiago.
- O «Resultado para o Tiago» segue a regra de comunicação do CLAUDE.md: só os blocos Consegui / Não consegui / Onde verificar (+ Precisa de ti), em linguagem simples, sem números técnicos nem nomes de código.
- Atualiza `docs/decisoes.md`, `docs/FUNCIONALIDADES.md` e `docs/HANDOFF.md`: na lista «Para o Tiago testar / decidir», acrescenta um passo curto («ver um grupo solto: as peças encostam sem riscas transparentes»).
- Atualiza o CLAUDE.md, na linha do `src/grupos.py`, numa frase.
- Commits no fim: mensagens curtas em português, sem co-autor e sem Claude como autor; nunca `--no-verify`, nunca congelar a baseline nem refazer o golden. O pre-commit precisa do stage completo dos caminhos vigiados.
- Devolve: os commits, os ficheiros alterados, os números antes/depois, os resultados de verify, suite e prova, as decisões em aberto e o texto do «Resultado para o Tiago».
---

## Resultado para o Tiago

**Consegui**
- A imagem de um grupo solto (no tabuleiro e na miniatura da lista) já não tem riscas transparentes entre as peças quando o grupo está na rotação certa: as peças encostam como no tabuleiro.
- O grupo é desenhado exatamente da mesma maneira que o tabuleiro desenha as peças postas, por isso o que vês ao pré-visualizar é o que vais ver depois de fixar.
- O tabuleiro não mudou em nada (confirmado comparando imagem a imagem antes e depois).
- Depois de atualizares, o browser não fica com imagens antigas dos grupos.
- A imagem do grupo continua a ficar pronta tão depressa como antes.

**Não consegui / ficou por fazer**
- Num grupo mostrado de lado (rodado um quarto de volta em relação ao sítio certo), ainda pode aparecer uma risca fina entre as peças: as casas do puzzle são um pouco mais largas do que altas, e de lado as peças não encaixam na grelha. Isto acontece, por exemplo, quando um grupo sem lugar provável aparece pela primeira vez.
- A razão das riscas não era a posição das peças, como se pensava na ronda anterior: era uma faixa à volta de cada peça (a sombra) que a imagem do grupo tirava sem a tapar, como o tabuleiro faz.
- A volta de cada peça na imagem do grupo fica com um contorno escuro muito fino, igual ao do tabuleiro.
- Não testei no iPhone nem no Firefox/Safari.

**Onde verificar**
- `docs/prompts/2026-11-29-grupos-imagem-cantos.md` (resultado técnico)
- `docs/decisoes.md` (entrada 2026-11-29b)
- `docs/gui/screenshots/2026-11-29b/` (imagens antes/depois de três grupos, sobre fundo cor-de-rosa para se verem as riscas)
- `docs/HANDOFF.md` («Para o Tiago testar / decidir»)

**Precisa de ti**
- Ver um grupo solto no tabuleiro: as peças devem encostar sem riscas. Se o grupo aparecer de lado, roda-o e diz se as riscas desaparecem.
- Decidir se, quando um grupo aparece pela primeira vez sem lugar provável, o programa o deve mostrar já na orientação em que as peças ficam mais largas do que altas (como no puzzle), em vez de o mostrar como estava no scan.

## Resultado técnico

**Commits:** `b7dd59b` código (render, grupos, servidor, testes, guiões de medição); o commit dos docs a seguir (este ficheiro, `decisoes.md`, `HANDOFF.md`, `FUNCIONALIDADES.md`, `CLAUDE.md`, capturas, `graphify-out/`).

**Ficheiros:**
- `src/render.py`: `corner_register(..., flat=None)` (as direções de borda da célula; `()` = sem regra F); `register_piece` partido em `_register_core` (o corpo, sem mudanças; a ordem das chaves do resultado mantém-se) + `register_at(project, pid, cell, theta0)` (pública, sem imagem, `flat=()`); `_draw_jobs(..., alpha=None)` (acumula a cobertura com os mesmos pesos; None = tabuleiro, nada muda).
- `src/grupos.py`: `group_placements` (entradas de colocação nas células locais, canto superior esquerdo da caixa = (1, 1); pose manual de um grupo fixado rodada por `rot − rot da âncora`), `group_rgba` reescrito sobre `render._draw_jobs` (passes `bleed` + `pieces`, prioridade de profundidade, base transparente, `acc` pré-multiplicado a partir do preto), `PNG_REGRA = "cantos-1"`.
- `src/server.py`: `imagem.url` com `&r={PNG_REGRA}`; chave da LRU dos PNG com `PNG_REGRA`, célula, `offset_mm`, pose manual e rotação da âncora.
- Testes: `tests/test_grupos.py` (+3: `test_group_image_has_no_transparent_seam_in_a_misaligned_group` — duas peças sintéticas digitalizadas a 12° e −31°, com deltas diferentes e o corpo 0,4 mm mais estreito: sem a passagem de bleed ≥ 0,3 mm de faixa, com ela < 0,1 mm; `test_group_poses_are_the_boards_corner_poses` — `group_placements` = `register_piece` depois de fixar o grupo, nas 4 rotações; `test_group_placements_frame_matches_group_frame`), `tests/test_server_grupos.py` (+2: regra na URL e na chave da LRU; PNG servido sem faixa na junta de G2), `tests/test_gui_novo_f4.py` (regex da URL da miniatura com `&r=`).
- Guiões: `tools/diagnostico/gui/grupos_juntas.py` (medição das juntas, `--repo` para o código antigo, `--rot 0|cand`, capturas sobre magenta), `tools/diagnostico/gui/grupos_png_iguais.py` (sha1 do tabuleiro, regiões, grupos fixados, `compose_patch` e `register_piece`; `--comparar`).
- Capturas: `docs/gui/screenshots/2026-11-29b/` (`G0071_*`, `G0072_*`, `G0080_*` antes/depois na rotação do 1.º candidato, `G0072_rot0_*` a 0°; 240 px/célula, sobre magenta).

**Medido [V]** (cópia de `projects/alpes` por `guarda.copytree`, 45 juntas dos grupos soltos, 240 px/célula; antes = `git worktree` de `f8631b2`):

| métrica (mm) | rot 0: antes → depois | rot do candidato: antes → depois |
|---|---|---|
| faixa transparente perto dos cantos, alfa < 128 (med / p95 / máx) | 0 / 1,53 / 1,85 → 0 / 0,76 / 1,00 | 0,08 / 1,28 / 1,77 → 0 / 0,39 / 1,08 |
| idem, alfa = 0 (critério da ronda anterior) | 0 / 1,43 / 1,70 → 0 / 0,68 / 0,93 | 0 / 1,06 / 1,70 → 0 / 0,31 / 0,85 |
| maior faixa fechada, 8–92 % do lado | 1,47 / 2,08 / 2,16 → 0,08 / 1,00 / 1,23 | 1,31 / 2,16 / 2,39 → 0 / 0,66 / 1,39 |
| folga dos cantos, com sinal | −0,18 / 1,04 / 1,24 → igual | −0,18 / 0,74 / 1,24 → igual |
| maior |folga| dos 2 cantos | 0,82 / 1,68 / 2,31 → 0,82 / 1,68 / 2,31 | 0,50 / 1,37 / 1,71 → 0,50 / 1,38 / 1,71 |
| |junta| do tabuleiro (`seam_gaps`) | 0,37 / 1,01 / 1,09 → igual | 0,20 / 0,66 / 1,09 → 0,21 / 0,66 / 1,09 |

- **Decomposição [V]:** o código novo sem a passagem de bleed (`sem_bleed`, monkeypatch de `_draw_jobs`) dá exatamente os números de antes (p95 1,279, máx. 1,850 na rotação do candidato): toda a melhoria vem do ciclo de desenho; a pose por cantos não muda as folgas (iguais a 0,01 mm). A correlação folga × faixa da ronda anterior (0,83; aqui 0,85 antes, 0,65 depois) mede a geometria das peças, não a regra de pose.
- **Grupos «de lado» [V]:** por direção, folga dos cantos nos grupos a 0° W|E mediana +0,37 mm e N|S −0,65 (tabuleiro −0,35 / −0,21); a extensão dos cantos de G0072 a 0° é 17,7 × 19,4 mm e a 90° 19,4 × 17,7 (a célula é 18,5 × 17,9): a 0° o grupo está de lado. Os candidatos guardados dizem 90° (G0072) e 270° (G0080).
- **PNG do maior grupo a frio [V]** (G0080, 8 peças, `f4_medir.py --so p`, 2 corridas alternadas de 5 + 3 de memória): 0,448 / 0,430 s → 0,434 / 0,422 s; pico +43,4 → +41,5 MB; quente ≈ 0,7 ms nos dois.
- **Tabuleiro igual byte a byte [V]:** `grupos_png_iguais.py` antigo vs novo: 826 sha1, 0 diferentes (715 `register_piece` sem imagem, 40 com imagem, tabuleiro a 60 px, céu/vale/relva a 100 px, 66 grupos fixados, um `compose_patch`).
- **Imagens vistas:** as 8 capturas e um zoom de G0072: as faixas magenta das juntas desaparecem na rotação do candidato; a 0° G0072 mantém uma cunha no meio da junta W|E (P0845, cordas 18,2/19,8 mm em lados opostos); o contorno exterior ganha uma linha escura/esverdeada fina (bleed 0,3 mm + orla do recorte limpo, a mesma do tabuleiro). Prova da GUI `grupo_mostrado_1366.png`: imagem alinhada com o tracejado e o X.

**Verificação:**
- `python -m tools.verify --rapido` no início: código 0 (56 s) [V]; `python -m tools.verify` completo no fim: código 0 (268 s) [V]; pre-commit (`--rapido`) no commit do código: código 0 (53 s) [V].
- Suite `.venv/Scripts/python.exe -m pytest tests/` (com `slow`): 1128 passed, 1 skipped, 1 failed (`test_gui_novo_f4.py::test_lista_de_grupos_com_miniaturas_carregadas_em_fundo`: a regex da URL não tinha o `&r=`; adaptada, passa) [V].
- `python -m tools.gui.prova`: código 0, 26 capturas [V].
- `graphify update .` feito.
- [NT] iPhone, Firefox/Safari; a vista do Tiago.

**Pendentes técnicos / decisões:**
1. Rotação inicial de um grupo sem lugar provável (`grupos.initial_position` usa rot 0): escolher a paridade em que as peças ficam mais largas do que altas tiraria as riscas «de lado» (decisão de utilizador, no HANDOFF).
2. Contorno exterior escuro fino (bleed + orla): é o do tabuleiro; tirar o bleed só no exterior da imagem do grupo afastaria a imagem do tabuleiro.
3. Peças com cantos maus (P0845) deixam cunhas; é recorte/cantos, fora desta ronda.

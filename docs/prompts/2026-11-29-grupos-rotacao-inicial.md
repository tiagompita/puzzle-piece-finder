# 2026-11-29 (3) — grupos soltos sem lugar provável aparecem deitados

## Porquê

Na ronda da imagem dos grupos (`2026-11-29-grupos-imagem-cantos.md`) ficou uma risca fina nos grupos mostrados «de lado»: a célula mede 18,5 × 17,9 mm e, numa rotação em que as peças ficam mais altas do que largas, as juntas W|E abrem ≈ 0,7 mm. O «Pré-visualizar» de um grupo sem lugar provável usava sempre a rotação 0 (G0072 e G0080 ficavam de lado). O Tiago decidiu: «Sim, roda logo para ficar deitado.»

## Decisões

- `grupos.initial_position`, no ramo sem posição própria e sem lugar provável, usa a rotação de `grupos.lying_rotation`: cordas médias dos lados horizontais e verticais na pose de rotação 0, contra o aspeto da célula do perfil; roda 90 quando o aspeto está ao contrário por ≥ 0,2 mm; célula quadrada, sem forma ou abaixo do limiar: 0. Se rodado não cabe em lado nenhum, volta à rotação 0.
- Sentido 90 (o «Rodar» para a direita): a forma não distingue 90 de 270, e os candidatos destes grupos também não decidem (270 em 7, 90 em 4, 0/180 em 6 dos 17 rodados).
- Nada mais muda: posição própria no `mesa.jsonl`, lugar provável (com a rotação do candidato), «Rodar»; o `rodado` continua `false` e o «Fixar» grava `rot_fonte: programa`.
- Pormenor e números em `docs/decisoes.md` 2026-11-29c.

## Prompt verbatim

---
Agente: implementer. Skills: graphify.

Projeto D:\DEKSTOP\puzzle_piece_finder. Antes de começar, lê o CLAUDE.md, o docs/HANDOFF.md e as entradas 2026-11-29 e 2026-11-29b do docs/decisoes.md. Antes do primeiro grep ou leitura de código, corre `graphify query "<pergunta>"`. Faz tudo até ao fim sem perguntar. Se uma ação irreversível sobre projects/alpes ou images/ for necessária, pára e diz.

## Decisão do Tiago (2026-11-29, resposta à decisão em aberto 1 da ronda «imagem dos grupos»)
«Sim, roda logo para ficar deitado.»
- Quando um grupo solto aparece pela primeira vez sem lugar provável, o programa escolhe a rotação inicial (0 ou 90) em que as peças ficam mais largas do que altas, como no puzzle.
- Contexto: a célula mede 18,5 × 17,9 mm (larg. × alt.). Numa rotação em que as peças ficam de lado, as juntas W|E abrem cerca de 0,7 mm e aparecem riscas.
- G0072 e G0080 são exemplos: a 0° ficam de lado.
- Hoje o «Pré-visualizar» de um grupo sem lugar provável usa rot 0 (`initial_position` em src/grupos.py, regra Q3).
- Com a mudança, o Tiago tem no máximo de rodar meia volta.

## O que fazer
1. Em `initial_position`, quando não há candidato válido, escolhe a rotação a partir da forma medida das peças do grupo.
   - Sugestão: no referencial local à rot 0, compara a média das cordas dos lados horizontais (N/S) com a dos verticais (E/W); se as peças ficam mais altas do que largas, usa a rotação de um quarto de volta.
   - Decide tu o critério exato e o sentido da rotação (90 ou 270), e regista-o em `docs/decisoes.md`.
   - Antes de escolher, confirma que a pegada do grupo nessa rotação é válida perto do centro da vista; se não for, volta à regra antiga.
   - Mede o critério nos grupos soltos reais, numa cópia (`tools/diagnostico/gui/guarda.py`). Diz em quantos a rotação escolhida coincide com a dos candidatos (0/180 contra 90/270) e em quantos ficam «deitados». Usa o guião `tools/diagnostico/gui/grupos_juntas.py` para mostrar que as riscas desaparecem nesses grupos.
2. Não mexas em nada do resto:
   - posição própria no `mesa.jsonl`;
   - lugar provável (F4b a);
   - «Rodar»;
   - o `rodado` continua `false` numa escolha automática; a rotação escolhida pelo programa não conta como do Tiago.
3. Testes unitários em `tests/test_grupos.py` e `tests/test_server_grupos.py`. Inclui um grupo sintético de peças «de lado» que tem de sair deitado, e um caso em que a rotação deitada não cabe e volta a rot 0. Adapta os testes que afirmavam rot 0.

## Verificação
- `.venv/Scripts/python.exe -m pytest tests/` completo com os slow, output filtrado. Se `test_m3_pointerup_perdido_nao_mata_o_tabuleiro` falhar por ERR_NO_BUFFER_SPACE, corre-o sozinho.
- `python -m tools.verify` no início e no fim, que conta pieces/overlays.
- `python -m tools.gui.prova`.
- `graphify update .`.

## Fecho
- Ficheiro de ronda `docs/prompts/2026-11-29-grupos-rotacao-inicial.md`, no formato de docs/prompts/README.md. Na secção «Prompt» vai este texto, palavra por palavra. O «Resultado para o Tiago» leva só os blocos Consegui / Não consegui / Onde verificar (+ Precisa de ti), em linguagem simples, sem números técnicos nem nomes de código.
- Atualiza:
  - `docs/decisoes.md`;
  - `docs/FUNCIONALIDADES.md`;
  - `docs/HANDOFF.md`: tira a decisão pendente da rotação inicial e acrescenta à lista de testes «Pré-visualizar um grupo: aparece deitado»;
  - o CLAUDE.md, na linha de src/grupos.py, numa frase.
- Commits no fim: em português, curtos, sem co-autor; nunca `--no-verify`; o stage dos caminhos vigiados tem de estar completo.
- Devolve: commits, ficheiros alterados, números medidos, resultados de verify, suite e prova, decisões em aberto e o texto do «Resultado para o Tiago».
---

## Resultado para o Tiago

**Consegui**
- Quando pré-visualizas um grupo solto que o programa ainda não sabe onde vai, ele aparece já deitado: as peças ficam mais largas do que altas, como no puzzle. Com isso desaparecem quase todas as riscas finas entre peças que se viam nos grupos que apareciam de lado (por exemplo nos dois grupos maiores que tinhas visto assim).
- Se o grupo deitado não couber em lado nenhum do tabuleiro, aparece como antes.
- Esta escolha é do programa, não tua: quando fixares o grupo, o programa não a conta como uma rotação confirmada por ti. Mover, rodar, o lugar provável e as posições que já guardaste não mudaram.

**Não consegui / ficou por fazer**
- O programa sabe pôr o grupo deitado, mas não sabe se fica direito ou de pernas para o ar: às vezes vais ter de lhe dar meia volta (rodar duas vezes).
- Em grupos de uma só peça a forma engana-se mais vezes, porque as peças não são todas do mesmo tamanho.
- Numa ou outra junta continua a ver-se uma risca fina, por causa de peças com cantos mal lidos.

**Onde verificar**
- `docs/decisoes.md` (entrada 2026-11-29c)
- `docs/prompts/2026-11-29-grupos-rotacao-inicial.md` (Resultado técnico)
- `docs/gui/screenshots/2026-11-29c/`
- `docs/HANDOFF.md` (lista «Para o Tiago testar / decidir»)

**Precisa de ti**
- Na mesa de montagem, em «Grupos soltos», pré-visualiza alguns grupos: diz se aparecem deitados e quantas vezes ficam de pernas para o ar.

## Resultado técnico

- **Commits:** ver o histórico a seguir a `f3925f5` (código e testes; depois docs).
- **Código:** `src/grupos.py`: `lying_rotation` (cordas médias horizontais/verticais na pose de rotação 0 por `group_theta`, contra o sinal de `cell_mm.w − cell_mm.h`; `LYING_TURN` 90, `LYING_MIN_MM` 0,2), `_nearest` (extraído da busca antiga), `initial_position` usa a rotação deitada e volta à 0 se rodado não cabe; nada mudou em `likely_place`, `auto_positions`, `rotate`, `mesa.py` nem no servidor.
- **Guiões:** `tools/diagnostico/gui/grupos_rotacao.py` (novo; soltos e verdade de terreno dos fixados), `tools/diagnostico/gui/grupos_juntas.py --rot inicial`.
- **Medido [V]** (cópia de `projects/alpes` por `guarda.py`): 29 grupos sem lugar provável → 17 rodados, 0 voltam a 0, 26 deitados (3 na banda morta, 0,11–0,18 mm); paridade = 1.º candidato 18/29 (12/17 com ≥ 2 peças, 6/12 com 1). Verdade de terreno (66 fixados): regra das cordas 53/66 (40/47 com ≥ 2 peças, 13/19 com 1), rotação 0 30/66 (21/47, 9/19), 1.º candidato 59/65 (circular nos `legado_scan`); só os 11 manuais: 6/11, 6/11, 7/11.
- **Juntas [V]** (240 px/célula, código novo, `--rot 0` → `--rot inicial`): 27 juntas dos 13 grupos rodados: transparente perto dos cantos p95 0,83 → 0,22, máx. 1,00 → 0,46 mm; varrimento mediana 0,23 → 0,00, p95 1,06 → 0,52, máx. 1,23 → 1,31 mm [F no máximo: uma junta W|E de G0080]; |junta| mediana 0,46 → 0,22, p95 1,06 → 0,66 mm. G0072 W|E 1,00 → 0. Capturas vistas: `docs/gui/screenshots/2026-11-29c/` (G0072, G0080).
- **Testes [V]:** `tests/test_grupos.py` +5 (fixture `wide`, célula 18,5 × 17,9), `tests/test_server_grupos.py::test_mostrar_lying_rotation_is_the_programs_not_tiagos`; nenhum teste antigo adaptado (perfis sintéticos com célula quadrada ficam na regra antiga). Suite completa com os slow: 1135 passed, 1 skipped (19 min 33 s).
- **Prova da GUI [V]:** código 0, 26 capturas.
- **verify:** início código 6 só por edição da árvore durante a corrida (vigilância 40/40/40, 0 regressões, 0 violações); fim código 0 (288 s; vigilância 40/40/40; E-sym 20/20 nas 3 direções, mediana 0,383 mm; E-real-2 sem aceite em negativos; quadrados 40/40; molde top-1 214/226, «alta» 132 com 0 erradas; 0 violações).
- **Decisão em aberto (técnica):** sentido 90/270 pelo candidato guardado (`docs/decisoes.md` 2026-11-29c), não implementada.


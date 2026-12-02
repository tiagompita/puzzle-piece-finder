# 2026-12-01 — Registo de previsões (avaliação prospetiva)

## Porquê

Ideia do Tiago: o programa já calcula, em cada estado do tabuleiro, que peça vai em cada buraco (com custo, margem, regra e rotação) e pode calcular sinais de «pensar à frente» (fecho de ciclo, cadeia). Hoje essas previsões perdem-se: só ficam no log as decisões dos cartões mostrados, e a avaliação do lookahead da ronda anterior (`2026-12-01-encaixe-rapido-lookahead.md`, ponto B) teve de ser um leave-one-out (3 erros em 675) e as decisões reais (1 rejeição em 133) não chegaram para nada. Guardar as previsões ANTES de saber a resposta e rotulá-las à medida que as células se preenchem, por qualquer via, dá uma avaliação prospetiva honesta e diz quando há dados para decidir se um sinal deve mudar as sugestões.

## Decisões

### Fixado ANTES do código de avaliação (este ficheiro é commitado antes de `src/previsoes.py` e antes de qualquer número)

**1. O que se grava** (`projects/<id>/previsoes.jsonl`, só acrescentar, fora do log, nunca lido pelo motor das sugestões):

- Uma linha por **estado** do tabuleiro (arranque e depois de cada escrita cujo ranking dos buracos foi publicado), calculada em fundo, a ceder à GUI.
- Cada linha leva: `log_n` (n.º de eventos do log no estado da previsão), `log_sig` (sha1 da linha do evento `log_n − 1`, como em `mesa.jsonl`), `codigo` (versão do código: `fit.FIT_VERSION` + sha1 de `src/fit.py` e `src/previsoes.py`), `modo` (`prospetivo` = gravado pelo servidor no momento; `retrospetivo` = recalculado depois sobre o replay do log), `t_abs` e `margin_min` em vigor, a pool (ids das soltas) e, por buraco: célula, m, zona, regra/nível (`sugestao`), confiança, d1, d2, margem, peça atribuída, top-3 (peça, custo, rotação, θ, margem da rotação, rotação ambígua) e os sinais de lookahead da top-1 na rotação mostrada (ΔL fecho de ciclo, C cadeia, ΔL2 profundidade 2, com o n.º de células de cada tipo; cálculo de `tools/diagnostico/ceu/d1201_lookahead.py`, verificado contra `fit.joint_costs`).
- Se crescer demais, guarda-se só o que muda entre estados (linhas `delta` com a base) e diz-se com os números.

**2. Sem informação do futuro.** Uma previsão só pode usar o estado do log nos primeiros `log_n` eventos. No servidor: o cálculo começa quando nenhuma escrita corre e só é gravado se nenhuma escrita começou ou acabou pelo meio (o mesmo seqlock do ranking); senão é deitado fora. Prova: teste que recalcula a linha gravada a partir do replay de `eventos[:log_n]` e obtém a mesma linha; teste de que o rotulador nunca usa uma linha com `log_n` maior do que o índice da decisão. Exceção declarada do retrospetivo: as formas, tiras e recortes são os de hoje (uma re-segmentação posterior entra) e as regras são as do código de hoje, não as que estavam no ecrã; por isso o retrospetivo nunca conta para o critério.

**3. Rotular (derivado do log + `previsoes.jsonl`, nunca escrito no log).**

- **Decisões** (amostras): (a) cada **preenchimento** de uma célula X com uma peça P no evento de índice i, por qualquer via (`placed` de buraco, gémea, à mão, teste; `section_anchored` de um grupo: cada célula do grupo); (b) cada **rejeição** `hole_rejected` / `twin_rejected` de P em X.
- **Fora:** preenchimentos desfeitos (o «desfazer» do «Encaixa»: `unplaced` com `desfaz`; a âncora de grupo desfeita: `section_unanchored` com `desfaz`), rejeições desfeitas (`rejection_undone`), células marcadas à mão sem peça (`cell_occupied_by_user`), «posição conhecida» / «por confirmar» (a célula continua vazia para o motor).
- **Previsão de uma decisão:** a da última linha (estado) com `log_n` ≤ i, **atual** no momento da decisão: entre `log_n` e i não houve nenhum evento que mude o estado (só informativos: `hole_confirmed`, `fetch_listed`, `rejection_noted`, reports, …); se houve, a decisão fica «sem previsão atual» (contada, não rotulada). X tem de ser um buraco nessa linha. Uma linha cujo `log_sig` não bate com o log de hoje (log reescrito) não conta.
- **Verdade:** a peça T que está em X **no fim do log** e a sua rotação final (θ do modelo, que já inclui os `piece_rotated` em vigor; uma rotação desfeita repõe o θ). Um preenchimento conta como **definitivo** quando a colocação de T em X tem depois dela ≥ 3 eventos que mudam o estado ou ≥ 30 min de log; antes disso é «provisório» (contado, fora das métricas).
  - Preenchimento de X que acabou por sair (`unplaced` sem `desfaz`, «Tirar do lugar») e X tem hoje outra peça T: a previsão desse preenchimento rotula-se com T. X vazia hoje: não rotulada («verdade desconhecida»).
  - Rejeição de P em X que não foi desfeita e P não acabou em X: rotula a previsão como **erro de lugar** se a top-1 era P (é a resposta física ao cartão), não rotulada se a top-1 era outra; se X tem hoje T, rotula-se com T (como um preenchimento).
  - Várias decisões sobre a mesma (linha, X): uma amostra só.
- **Certo de lugar** = top-1 == T. **Certo de rotação** (só quando certo de lugar e θ de T conhecido; peças de grupo sem θ próprio ficam sem rotação) = |θ previsto − θ de T| < 45° (módulo 360). Um `piece_rotated` em vigor faz o θ de T ser o corrigido: a previsão com o θ antigo fica «lugar certo, rotação errada». A rotação NÃO entra no critério do ponto 4 (só no relatório).
- **Origem** de cada amostra para o relatório: `buraco` (cartão), `gemea`, `mao` (posta à mão / `manual`), `teste`, `grupo` (fixar um grupo), `rejeicao`.
- **Peça ausente:** a amostra regista se T estava na pool do estado (`na_pool`); quando não estava, a top-1 está necessariamente errada (a peça ainda não fora digitalizada ou estava num grupo): conta como erro (é o que o cartão teria mostrado) e o relatório diz quantos são.

**4. Critério para um sinal poder mudar sugestões** (ponto 4 do prompt):

- **Sinais:** ΔL (fecho de ciclo), C (cadeia), ΔL2 (profundidade 2) e a combinação (média das ordens percentuais de log(margem) e −ΔL na população, sem pesos). Maior = mais provável certo: −ΔL, −C, −ΔL2, combinação; referência: log(margem) da previsão (d2/d1 do buraco).
- **População:** amostras **prospetivas**, definitivas, com d1 da top-1 ≤ `t_abs` gravado na linha, com o sinal e a margem definidos. Erro = top-1 ≠ T (lugar).
- **Pré-condição:** n erros ≥ 20 nessa população (por sinal). Antes disso: «Ainda a juntar dados: N erros de 20».
- **Passa** se AUC(sinal) − AUC(margem) > 0 e o limite inferior do IC 95 % dessa diferença > 0.
- **IC:** bootstrap pareado por estado: reamostrar com reposição os estados (`log_n`) da população, com todas as amostras de cada estado, calcular as duas AUC na mesma reamostra; 2000 réplicas, semente 20261201, percentis 2,5 e 97,5; réplicas sem certos ou sem errados descartadas e contadas. DeLong não: não trata a dependência entre amostras do mesmo estado.
- **Multiplicidade (dita, não corrigida):** 4 sinais testados com 95 % cada; um «passa» isolado pode ser sorte; o relatório mostra os 4 lado a lado.
- **Nada se liga sozinho:** mesmo a passar, o sinal NÃO muda sugestões; o Diagnóstico mostra «Pronto para decidir» e a decisão é do Tiago (com o critério reavaliado sempre que o relatório é pedido). Se n ≥ 20 e não passa: «Não passa (com N erros)».

**5. Relatório no Diagnóstico** («Números das sugestões»): por regra/nível e por origem: n rotuladas, erros de lugar, precisão, rotação errada; por sinal: n, erros, AUC do sinal e da margem na mesma população, diferença e IC, estado do critério. O viés de seleção é dito: as células fáceis rotulam-se primeiro (as que ficam vazias são as difíceis ou as de peças ainda não digitalizadas). Prospetivo e retrospetivo em tabelas separadas; o critério só olha para o prospetivo.

## Prompt verbatim

Ronda: registo de previsões (avaliação prospetiva). Ficheiro: docs/prompts/2026-12-01-registo-previsoes.md.

Ideia do Tiago: o programa calcula as previsões (incluindo «pensar à frente»: fecho de ciclo e continuação em cadeia, em qualquer forma), GUARDA-AS antes de saber a resposta e, à medida que as peças vão sendo postas por qualquer via, compara e mede.
1. Em cada estado novo do tabuleiro (arranque e depois de cada escrita, em fundo, a ceder à GUI), gravar em projects/alpes/previsoes.jsonl (só acrescentar, fora do log): por buraco, top-k com custo, margem, regra/nível, rotação e os sinais de lookahead (ciclo, cadeia), com a versão do código e o seq do log.
2. Quando uma célula fica preenchida e não é desfeita/corrigida (incluindo correções de pose: R0038), rotular as previsões dessa célula com a peça e a rotação reais.
3. Relatório no Diagnóstico: por regra e por sinal, precisão e AUC sobre as previsões rotuladas, com o viés de seleção dito (as células fáceis rotulam-se primeiro) e comparando só previsões feitas no mesmo estado.
4. Nada se liga sozinho: um sinal só passa a mudar sugestões quando, com n erros rotulados ≥ 20, passar um critério fixado agora e escrito no ficheiro da ronda (AUC acima da margem com IC que não inclui 0). Mostrar ao Tiago o estado («ainda a juntar dados: N erros de 20»).
Regras do CLAUDE.md (cópia, esperas/timeouts, verify completo se tocar fit.py, suite uma vez no fim, graphify, commits sem co-author). Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

Cuidados do gestor (resumo): (a) não atrasar a GUI (fundo, a ceder), medir custo por estado (s, MB) e crescimento por dia; (b) escrita concorrente segura, leitura tolerante a linha partida; (c) nenhuma previsão com informação do futuro, com teste; (d) rotular é derivado, não escrito no log; (e) passar o critério não liga nada: «pronto para decidir», decisão do Tiago; (f) backfill retrospetivo sobre o replay do log desde 2026-11-30 20h numa cópia, separado do prospetivo.

## Resultado para o Tiago

**Consegui**
- A partir do próximo arranque do servidor, o programa guarda, sem te atrasar, o que previa para cada lugar vazio (que peça, em que rotação, e se as peças à volta também encaixariam) antes de a peça lá ser posta.
- Quando um lugar fica preenchido, por qualquer via (cartão, à mão, gémea, grupo) e não é desfeito, o programa compara a previsão com o que ficou na mesa, incluindo quando corriges a rotação com «Está no lugar certo, mas rodada».
- Em menu › Diagnóstico › Números das sugestões › «Previsões guardadas» vês quantas previsões acertaram por tipo de sugestão e por maneira de preencher, e o estado da ideia de «pensar à frente»: hoje «ainda a juntar dados: 0 erros de 20».
- Nada disto muda as sugestões. Quando houver erros suficientes e uma ideia se mostrar melhor, aparece «pronto para decidir» e a decisão é tua.
- Para ter já uma primeira leitura, refiz numa cópia o dia de hoje: das 167 previsões que deu para verificar, 149 bateram com a mesa; das sugestões que o Montar mostrava só uma falhou, e os outros erros foram quase todos em lugares sem sugestão (sobretudo uma série de «Não encaixa» no mesmo lugar fora do céu). Esta leitura é só informação: foi feita depois, com o programa de hoje.

**Não consegui / ficou por fazer**
- Ainda não há dados verdadeiros: o registo só começa quando reiniciares o servidor com esta versão.
- «Pensar à frente» continua desligado: na leitura de hoje há sinais de que pode ajudar um pouco, mas são poucos erros, muitos do mesmo lugar, e foi calculado depois; por isso não conta.
- Não medi no browser se o registo se nota ao mexer no tabuleiro; no servidor o trabalho é pequeno e corre em fundo, depois de cada peça posta.

**Onde verificar**
- `docs/prompts/2026-12-01-registo-previsoes.md`
- `docs/decisoes.md` (entrada de 2026-12-01, registo de previsões)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/previsoes/backfill.json` e `docs/diagnostico/previsoes/servidor.json`
- `src/previsoes.py`, `tests/test_previsoes.py`

**Precisa de ti**
- Fecha o servidor (Ctrl+C) e arranca-o de novo, e monta como de costume. De vez em quando espreita Diagnóstico › Números das sugestões › «Previsões guardadas»; quando uma linha disser «pronto para decidir», avisa o Claude.
- O ficheiro onde isto fica guardado não vai para o git (cresce todos os dias); se quiseres não o perder, inclui a pasta do projeto nas tuas cópias de segurança.

## Resultado técnico

**Commits:** `5594271` (critério do ponto 4 e definição de «rotulada», antes de qualquer código); o commit do código, medições e documentação vem a seguir no `git log`.

**sha1 de `projects/alpes/log.jsonl`:** `0717ab6997a634a2b7966fb699632396627d461f` no início e no fim; nenhum `previsoes.jsonl` no projeto real; todas as medições em cópias (`guarda.copytree`).

### O que mudou

- **`src/previsoes.py` (novo, ≈ 735 linhas):** o lookahead de `tools/diagnostico/ceu/d1201_lookahead.py` movido para aqui sem mudar contas (`LookCtx`, `LookWorld`, `lookahead`; o guião importa-os); `predict` (por buraco: célula, m, zona, regra/nível, confiança, d1, d2, margem, atribuída, top-3 com custo/rotação/θ/margem da rotação/ambígua, e `la` = ΔL, C, ΔL2 e contagens da top-1 na rotação mostrada, só com d1 ≤ `t_abs`); `ctx_store` reutiliza os custos por lado entre estados (custos por candidata, a pool é uma máscara; reconstruído se aparece uma peça nova na pool, muda o sigma ou uma forma); `Registo` (linhas `cheio`/`delta` com `base_n`/`base_sig`; `append_line` com fsync e fecho de linha partida, como `mesa.jsonl`); `read_states` (dobra por modo, tolerante); `timeline` (replay do log: preenchimentos com origem, desfeitos por `unplaced`/`section_unanchored` com `desfaz`, rejeições e as desfeitas por `undone_decisions`, eventos que mudam o estado = fora de `INFO_ACTIONS`, verdade final com θ de `render.initial_theta`, «definitivo» ≥ 3 eventos de estado ou ≥ 30 min); `label`, `criterion`, `report`; `auc` vetorizada (igual à antiga em 200 casos com empates [V]).
- **`src/server.py`:** `Gui(previsoes=)` (ligado pelo CLI; `--sem-previsoes` desliga), `_prev_schedule` depois de cada ranking publicado (`_holes_pass` e o especulativo usado em `_after_write`), fio `previsoes` (só o último pendente), `_prev_record` (espera que não haja escrita a correr, só o estado vivo, `pause` = `yield_to_gui` + aborta se o `wlock.seq` mudar; uma leitura rasgada por uma escrita é descartada), `previsoes_json` / `GET /api/previsoes` (cache por tamanho do log e do ficheiro), `/api/status.previsoes`, `stop` acorda e junta o fio.
- **`src/web/novo/diagnostico.js`:** Números das sugestões › «Previsões guardadas» (resumo no título; tabela por sinal com AUC, AUC da margem, diferença e IC, estado «ainda a juntar dados: N erros de 20» / «pronto para decidir» / «não passa»; por tipo de sugestão e por origem; o viés dito; o retrospetivo à parte, «só informação»).
- **`.gitignore`:** `projects/*/previsoes.jsonl` (decisão em `docs/decisoes.md`).
- **Ferramentas:** `tools/diagnostico/previsoes/backfill.py` (retrospetivo numa cópia + custo), `tools/diagnostico/previsoes/servidor.py` (custo no `Gui` real numa cópia).

### Critério fixado (ponto 4)

Ver «Decisões» §4 (commitado em `5594271` antes do código): população prospetiva, definitiva, d1 ≤ `t_abs`, sinal e margem definidos; ≥ 20 erros de lugar; passa se AUC(sinal) − AUC(margem) > 0 com o limite inferior do IC 95 % > 0, bootstrap pareado por estado (2000 réplicas, semente 20261201; DeLong recusado). Passar só mostra «pronto para decidir».

### Custo por estado e crescimento do ficheiro

- **`Gui` real numa cópia** (`servidor.py`, `docs/diagnostico/previsoes/servidor.json`): arranque (contexto frio, linha cheia 96 KB, 219 buracos, 141 com lookahead) 1,8 s; 6 «Encaixa» seguidos 0,22–0,26 s por estado, deltas 2,2–6,1 KB; 7 linhas, 0 descartadas, 0 erros; `log_n` de cada linha = o do estado [V]. Memória: custos por lado guardados 926 entradas = 11,5 MB; working set do processo com o registo 388–409 MB contra 368–390 MB sem ele (uma corrida de cada: +18–21 MB) [V].
- **Backfill** (168 estados): previsões mediana 0,26 s, p90 0,36 s, máximo 3,1 s (frio); pico de memória das previsões (tracemalloc) 60 MB frio, 43 MB quente; custos por lado no fim 1815 entradas = 31,4 MB (crescem com os lados tocados, recomeçam quando entra uma peça nova na pool) [V].
- **Ficheiro:** 1,43 MB em 18,8 h de log (168 estados: 4 cheias de 92–96 KB, deltas mediana 4,4 KB, p90 13,1 KB) → ≈ 1,4–1,8 MB por dia de montagem ao ritmo de hoje (mais uma cheia ≈ 95 KB por arranque do servidor) [V]. Não foi preciso cortar mais: só se guardam os buracos do ranking (≥ 1 vizinha) e, entre estados, só o que muda.
- **Não medido [NT]:** a latência da GUI no browser com o registo ligado (as previsões correm em fundo, a ceder à GUI entre buracos; ≈ 0,25 s de CPU por escrita contra ≈ 1,2 s do ranking; disputam o GIL com a especulação do cartão seguinte).

### Backfill retrospetivo (desde 2026-11-30 20h; `docs/diagnostico/previsoes/backfill.json`, `backfill_amostras.json`)

Replay do log numa cópia a partir do evento 3289 (2026-12-01T00:25, 509 eventos), um estado antes de cada evento que muda o estado com o tabuleiro / pool / rejeições diferentes: 168 estados, 340 s. Reutilização dos custos verificada contra o cálculo do zero em 30/30 estados [V]; duas corridas completas (antes e depois de vetorizar a AUC) deram os mesmos números [V].

- **Rotuladas:** 167 (todas com d1 ≤ `t_abs`), **18 erros de lugar**; 1 rotação errada no lugar certo (P0955 em (9,58), o `piece_rotated` R0038, apanhado pelo rotulador [V]). Não rotuladas: 22 decisões cujo lugar não era buraco no estado (grupos fixados longe de peças), 5 de verdade desconhecida.
- **Por regra no momento:** alta 86/86; 1 vizinha 26/27 (o erro: rejeição de P1291 em (8,24)); a testar 2a 14/14, 1a 4/4, 3 1/1; sem sugestão 18/35.
- **Por origem:** cartão pelo encaixe 121/121; «Não encaixa» 9/21 (11 dos 12 erros são rejeições seguidas da top-1 em (16,59) ×9 e (16,61) ×2, fora do céu); grupo fixado 11/16 (3 das 5 erradas: a peça estava num grupo antigo, fora da pool); testar encaixes 7/8; à mão 1/1.
- **Sinais (só informação, retrospetivo):**

| sinal | n | erros | AUC | AUC margem | diferença [IC 95 %] |
|---|---|---|---|---|---|
| fecho de ciclo ΔL | 133 | 18 | 0,973 | 0,951 | +0,022 [−0,017; +0,082] |
| cadeia C | 130 | 18 | 0,643 | 0,951 | −0,308 [−0,475; −0,143] |
| profundidade 2 ΔL2 | 151 | 18 | 0,944 | 0,952 | −0,008 [−0,061; +0,052] |
| combinação | 133 | 18 | 0,979 | 0,951 | +0,028 [+0,004; +0,066] |

- **Leitura honesta:** a combinação ficaria acima da margem com o IC fora do 0, mas é retrospetiva (não conta), tem 18 erros (< 20) e 11 deles são rejeições seguidas no mesmo lugar (correlacionadas; o bootstrap por estado trata-as como independentes). A cadeia sai invertida outra vez. Prospetivo: 0 linhas (nasce no próximo arranque): **«ainda a juntar dados: 0 erros de 20»** nos 4 sinais.

### Testes que provam

- **(c) sem futuro:** `tests/test_previsoes.py::test_server_records_each_state_and_never_uses_the_future` (a linha gravada pelo servidor tem o `log_n`/`log_sig` do estado e é igual à recalculada a partir do replay de `eventos[:log_n]`, também depois de uma escrita posterior; com lookahead ativo), `::test_a_write_during_the_lookahead_drops_the_line`, `::test_a_state_from_after_the_decision_is_never_used`, `::test_a_stale_state_is_not_the_current_prediction`.
- **Rotulador:** `::test_fill_is_labelled_by_the_current_state_before_it`, `::test_rotation_corrected_afterwards_labels_the_rotation_wrong` (piece_rotated), `::test_undone_fill_and_undone_rejection_are_not_decisions`, `::test_removed_fill_is_labelled_by_the_final_occupant`, `::test_rejection_of_the_top1_is_an_error_even_if_the_cell_stays_empty`, `::test_provisional_fill_and_rewritten_log_are_left_out`, `::test_timeline_rotation_undo_and_desfaz` (no log real de um projeto sintético: rodar, desfazer a rotação, desfazer o «Encaixa», pôr à mão).
- **Ficheiro e critério:** `::test_full_and_delta_lines_fold_back_to_the_states`, `::test_broken_line_and_delta_without_base_are_skipped`, `::test_criterion_states`, `::test_report_never_turns_anything_on_and_retro_is_information_only`, `::test_api_previsoes_and_status`; GUI `tests/test_gui_novo_previsoes.py` (1366 e 390 px, sem scroll horizontal).

### Verificações finais

- verify `--rapido` no início (antes de editar): código 0 (72,1 s) [V]; no fim, com a árvore parada: código 0 (54,6 s) [V] (a ronda não tocou `fit.py`/`shape.py`/`twin.py`/`segmentation.py` nem `projects/`).
- Suite completa uma vez (`timeout 2400`): 1379 passaram, 1 saltado, **1 falhou** (27 min 27 s): `tests/test_gui_novo_f4.py::test_arrastar_com_um_dedo_o_grupo_escolhido_cdp` (a `viewBox` mexeu numa casa decimal: `assert pg.evaluate("S.vb") == vb0`); sozinho passa (1 passed) [V]. Área não tocada nesta ronda (grupos / `board.js`); tratado como instável, não corrigido.
- Depois da suite mudou só o texto do título do bloco em `diagnostico.js` (estado «nenhum sinal passa» quando já não falta dado); `tests/test_gui_novo_previsoes.py` e `tests/test_previsoes.py` de novo: 18 passaram [V].
- Prova da GUI: 1.ª corrida código 1 em `diag_numeros` 1366 (`net::ERR_NO_BUFFER_SPACE` ao carregar um recurso, depois «lsGet is not defined» = `core.js` não carregou, timeout; a 390 px o mesmo ecrã passou e mostra o bloco); logo a seguir à suite de 27 min, com sockets do sistema esgotados. 2.ª corrida: **código 0**, 56 capturas em `%TEMP%/ppf_prova_gui/prova_gui/20261202-010154` (fora do repo) [V].
- `graphify update .` corrido. sha1 do `log.jsonl` real igual no início e no fim [V].

### Decisões pendentes (técnicas)

1. Agrupar o bootstrap por **lugar** em vez de por estado: rejeições seguidas da top-1 no mesmo lugar (como (16,59) ×9) contam como erros independentes; o critério fixado diz «por estado» e ficou assim; mudar exige nova fixação antes de olhar para dados prospetivos.
2. Contar só o céu (zonas com `dE_p90`) na população do critério: fora do céu os erros de hoje são de lugares onde a imagem não decide e nenhuma regra sugere nada; misturá-los pode dar a um sinal mérito onde não há sugestões para mudar.
3. Cópia de segurança do `previsoes.jsonl` (fora do git, não se pode refazer).
4. Memória: os custos por lado guardados chegam a ≈ 31 MB num dia; limitar (LRU) se o servidor ficar aberto vários dias sem peças novas.
5. Quando um sinal chegar a «pronto para decidir»: como o usar (desempate, subir de nível) e com que contador, a decidir com o Tiago nessa altura.

# 2026-12-01 — Três defeitos da mesa (tarde): rotação de P0955, (5,33) sem cartão, saco no «Encaixa»

## Porquê

Log 17:51–18:29 [V]: «alta» todas certas; «uma_vizinha» 9/10 (P1291 (8,24) rejeitada); `testar_2a` 12/12; `testar_1a` 4 «encaixa», mas P0955 (saco 3 nº 47) em (9,58) está no lugar certo com a rotação errada de 180° (R0038). Entrou com 1 vizinha, P1135 (8,58), também `testar_1a`; a sugestão seguinte, P1318 à direita, foi calculada sobre a pose errada. (5,33): a peça certa P1115 estava digitalizada e foi posta à mão às 18:29, contra o que a ronda anterior disse («peça provavelmente não digitalizada»). E o cartão seguinte ao «Encaixa» saltava para outro saco.

## Decisões

### Fixado ANTES de medir (D e E)

**D. Rotação ambígua com 1 vizinha.**

- Medição: leave-one-out das peças de lotes colocadas no céu (zona com `dE_p90`), cada vizinha real sozinha (m = 1), pool atual + a peça (como `tools/diagnostico/ceu/d1201_loo.py`). Para cada amostra em que a 1.ª é a peça certa: a rotação escolhida está certa se |θ escolhido − θ colocado| < 45° (θ colocado = a pose do log / registo: as colocações físicas confirmadas; P0955 entra com a pose corrigida). «Margem de rotação» = custo da 2.ª melhor rotação da MESMA peça / custo da melhor. Conta-se: quantas vezes a margem de rotação < 1,5 / < 1,3 / < 1,15, e quantas vezes a rotação escolhida está errada (no total e por faixa de margem de rotação).
- **Regra R1 (rotação ambígua, só m = 1):** limiar `MRot` = o MENOR de {1,15; 1,30; 1,50} tal que, entre as amostras certas com margem de rotação ≥ `MRot`, a rotação está errada em ≤ 2 % (e o limite superior de Wilson ≤ 5 %). Abaixo de `MRot` o cartão é «rotação ambígua»: se, nessas amostras, a rotação certa está entre as 2 melhores em ≥ 95 %, o cartão mostra as duas orientações lado a lado com «Confirma a orientação: a imagem tem de continuar a das vizinhas»; senão o cartão não é mostrado. Nenhum dos três limiares cumpre → R1 com 1,50 e o cartão abaixo não é mostrado.
- **Regra R2 (cadeia sem fecho):** nenhum cartão novo de m = 1 cuja única vizinha foi posta por uma regra de 1 vizinha (`uma_vizinha`, `testar_1a`, `testar_1b`) e ainda só tem essa ligação (nenhuma outra vizinha colocada além do buraco), a não ser que os números o permitam: permitido só se (i) no log, as decisões de 1 vizinha em cadeia sem fecho são ≥ 10 com ≥ 90 % certas (lugar e rotação), **e** (ii) a rotação errada no LOO de m = 1 (depois de R1) é ≤ 2 %. Faltando (i) ou (ii), R2 fica ligada.

**E. (5,33) e P1115.**

- Replay (código do HEAD de hoje, `tools/diagnostico/ceu/d1201_sem_cartao.py` alargado) em todos os momentos desde 2026-11-30 20h em que (5,33) tinha ≥ 3 vizinhas: rank, d1, margem, camada (`sugestao`/faixa) de P1115 e o motivo de não haver cartão.
- **É defeito** se nalgum momento a regra em vigor mostrava o buraco (faixa ligada, fora de pausa, afetação a favor) e o cartão não apareceu, ou se P1115 não estava no pool/molde quando devia. **Não é defeito** (é regra) se o motivo é a margem numa faixa desligada ou a afetação.
- Frase «provavelmente ainda não foi digitalizada»: medir no replay quantas vezes aparece (`absent_hint`) num buraco cuja peça certa (a que lá ficou no fim do log) estava no pool nesse momento. Critério para manter a frase como está: ≤ 10 % (o da ronda anterior). A afirmação dos relatórios «margem baixa com 3 vizinhas = peça quase sempre por digitalizar» é revista com P(presente | margem baixa, m ≥ 3) medida no replay (buracos que ficaram preenchidos) e no LOO.
- **Buracos com ≥ 3 vizinhas e d1 ≤ `t_abs` nunca sem cartão (regra do Tiago):** faixa nova `testar_3` (m ≥ 3, d1 ≤ `t_abs`, margem abaixo do que as faixas ligadas já mostram), ligada, última camada, contador e pausa próprios, frase honesta («encaixa nas 3 peças ao lado mas há outras perto; se não encaixar, a peça certa pode ainda não ter sido digitalizada»). Mede-se e diz-se: quantos buracos ganham cartão hoje, a precisão estimada (replay + LOO). A afetação pode tirar a 1.ª a um buraco destes; nesse caso o cartão leva a 2.ª se ela ainda tiver d1 ≤ `t_abs` (medir quantos ficam sem cartão por afetação).

### Decididas na ronda (A, B, C, F)

- **A/B:** ação nova `piece_rotated` (não a pose manual: o molde lê o θ do log e ignora a pose manual; não o `por_mao`: tirar e pôr mexe no par e no contador). Desfazível (`piece_rotated` com `desfaz`). Checkouts antigos deixam de ler um log que a tenha (registado em `docs/decisoes.md`). Só em peças colocadas sozinhas (não de grupo) na GUI; o CLI aceita também peças de secção.
- **C:** a confirmação continua a contar como acerto do LUGAR; a rotação errada conta à parte (`rotacao.erradas`) e entra na janela da pausa da regra (soma com as falhas de lugar).
- **D, correção antes de medir de novo:** a definição de «cadeia sem fecho» escrita acima pedia «nenhuma outra vizinha além do buraco», condição vazia (uma peça posta com 1 vizinha tem sempre essa); medida e ligada com «só a vizinha com que foi posta» (≤ 1 além do buraco). Uma peça rodada pelo Tiago com «Está no lugar certo, mas rodada» conta como conferida e não trava a cadeia.
- **F:** a hipótese (a especulação não leva o saco) não se confirmou; a causa era a ordem dos sacos no servidor (ver Resultado técnico).

## Prompt verbatim

Ronda: três defeitos encontrados na mesa em 2026-12-01 à tarde. Ficheiro: docs/prompts/2026-12-01-defeitos-tarde.md. Fechar R0038 só com a correção verificada.

Contexto [V, log 17:51–18:29]: alta todas certas; uma_vizinha 9/10 (P1291 (8,24) rejeitada); testar_2a 12/12; testar_1a 4 «encaixa», mas P0955 (saco 3 nº 47) em (9,58) está no lugar CERTO com a rotação errada de 180° (R0038). Entrou com 1 vizinha, P1135 (8,58), também testar_1a. A sugestão seguinte, P1318 (saco 8 nº 60) à direita, foi calculada sobre a pose errada; na mesa P1318 encaixa à esquerda de P0955 rodada.

A. Corrigir P0955 a partir do R0038 (decisão do Tiago: ele não tira a peça, o programa corrige-se): pela via normal do log (ação desfazível, sem reescrever o log), P0955 fica em (9,58) com θ + 180°, o registo/desenho e o molde passam a usar a pose nova, e a reconsulta corre. Verificar numa cópia antes e no real depois: a sugestão de P1318 passa para a esquerda (9,57) (ou dizer com números porque não). Fechar R0038 com a nota e a evidência.
B. Para o futuro: no painel da peça colocada (GUI nova), «Está no lugar certo, mas rodada» → escolher 90° / 180° / 270° (pré-visualização) → a mesma ação de A, com desfazer. Playwright + capturas 1366×768 e 390×844.
C. Contagem: «lugar certo, rotação errada» é um desfecho próprio: conta como acerto do lugar e falha da rotação, em contadores separados por regra (lugar e rotação), e a pausa por regra passa a considerar também as falhas de rotação. P0955 entra assim no testar_1a. Teste que falha antes.
D. Rotação ambígua com 1 vizinha. Medir no leave-one-out das colocadas do céu com m = 1 quantas vezes outra rotação da MESMA peça tem custo próximo da 1.ª (lados simétricos T/B) e quantas vezes a rotação escolhida está errada. Regra a validar antes de ligar: em m = 1, se a melhor rotação alternativa estiver dentro da margem, o cartão mostra as duas orientações lado a lado e diz em palavras «confirma a orientação: a imagem tem de continuar a das vizinhas», ou não é mostrado; escolher pelos números. Nenhuma sugestão nova em cima de uma peça cuja única vizinha foi posta por testar_1a/uma_vizinha ainda sem 2.ª vizinha (cadeia sem fecho), a não ser que os números mostrem que acerta.
E. (5,33): a peça certa era P1115 (saco 6 nº 7), digitalizada, posta à mão às 18:29 depois de o Tiago a testar a partir da lista de candidatas. Ontem disseste que estes buracos eram «peça provavelmente não digitalizada»: aqui está errado. Fazer o replay e dizer, nos momentos em que (5,33) tinha 3 e 4 vizinhas, o rank, o d1, a margem e a camada de P1115, e porque não houve cartão. Se for defeito: teste e correção. Rever o critério da frase «provavelmente ainda não foi digitalizada» com este contra-exemplo (com que frequência aparece quando a peça existe). Nenhum buraco com ≥ 3 vizinhas pode ficar sem cartão quando a 1.ª tem d1 ≤ t_abs: medir e propor.
F. Saco: o Tiago carrega «Encaixa» e o cartão seguinte é de outro saco, apesar de haver mais sugestões do mesmo saco. Hipótese: o cálculo especulativo não leva o `saco` que o browser está a esgotar. Reproduzir num teste Playwright (2+ sugestões do mesmo saco, «Encaixa» → cartão seguinte do mesmo saco, com e sem especulação), corrigir, e manter a regra «mesmo saco até acabar as sugestões desse saco, em todos os níveis».

Regras do CLAUDE.md (cópia para medir, esperas/timeouts, verify completo, suite uma vez no fim, prova da GUI, graphify, commits sem co-author). Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

## Resultado para o Tiago

**Consegui**
- A peça do saco 3 · nº 47 (linha 9 · coluna 58) já está rodada meia volta no programa, sem a tirares da mesa. O desenho e as sugestões à volta usam a posição nova: a peça do saco 8 · nº 60 passa a ser sugerida à esquerda dela (linha 9 · coluna 57), como viste na mesa. O problema que reportaste ficou fechado.
- No painel de uma peça no lugar há o botão «Está no lugar certo, mas rodada»: escolhes a imagem igual à peça da mesa (90° para a direita, meia volta, 90° para a esquerda), «Rodar assim», e «Desfazer» repõe.
- O contador de cada tipo de sugestão separa «lugar certo» de «rotação errada»; uma rotação errada também conta para a pausa desse tipo.
- Com uma só peça ao lado, quando a peça encaixa quase igual de duas maneiras, o cartão mostra as duas e tem um botão para cada.
- O programa deixou de sugerir em cadeia sobre uma peça que também foi posta com uma só vizinha e ainda não tem outra (foi assim que a sugestão do saco 8 · nº 60 saiu do lado errado). Uma peça que rodaste com o botão novo conta como conferida.
- No lugar linha 5 · coluna 33 a peça certa estava digitalizada e era sempre a 1.ª da lista; não aparecia porque ficava num tipo de sugestão desligado. Errei ontem ao dizer que esses lugares eram quase sempre de peças por digitalizar. Agora todos os lugares com 3 ou 4 peças à volta e uma peça que encaixa têm cartão «a testar» (numa cópia de hoje são 3, todos no céu).
- Depois de «Encaixa», o cartão seguinte fica no mesmo saco enquanto houver sugestões desse saco, também as «a testar».

**Não consegui / ficou por fazer**
- A regra que decide quando mostrar as duas orientações, aplicada como ficou escrita antes de medir, não teria apanhado a peça do saco 3 · nº 47: só a apanharia uma regra um pouco mais larga (ver «Precisa de ti»).
- Ainda não se sabe se os cartões «a testar» com 3 ou 4 peças à volta acertam na mesa: só houve um caso para comparar.
- O botão «Está no lugar certo, mas rodada» não aparece nas peças que vieram de um grupo.

**Onde verificar**
- `docs/prompts/2026-12-01-defeitos-tarde.md`
- `docs/decisoes.md` (entrada de 2026-12-01 tarde)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/ceu/d1201t/` (contas da rotação, do lugar linha 5 · coluna 33 e das sugestões de hoje)

**Precisa de ti**
- Reiniciar o programa e testar na mesa os passos do item novo no topo do HANDOFF (peça do saco 8 · nº 60 à esquerda, o botão de rodar, os lugares com 3 peças à volta, o saco depois de «Encaixa»).
- Decidir se os cartões com as duas orientações devem aparecer um pouco mais vezes: com a regra de agora aparecem em cerca de 1 em cada 4 cartões de uma peça ao lado e escapam 4 rotações erradas em cada 600; com a regra mais larga aparecem em cerca de 2 em cada 7 e escapa 1 em 600 (e a do saco 3 · nº 47 teria sido apanhada).

## Resultado técnico

**sha1 do `projects/alpes/log.jsonl` real no início:** `6391d3e49d2f4b7dd91022cb2c385fced48a868c` (3795 linhas), depois do commit `0c83acf` (trabalho na mesa até 18h30, conteúdo intacto; verify `--rapido` do pre-commit: código 0, 53,4 s).

**Commits:** `0c83acf` (projeto: trabalho na mesa até 18h30, intacto), `69df800` (regras de D e critérios de E fixados antes de medir), `b0a6840` (código; pre-commit verify completo código 0, 265 s; a 1.ª tentativa parou com o código 6 «árvore mudou» porque editei docs durante a corrida, nada de código), `48784c9` (projeto: P0955 rodada e R0038 fechado; verify `--rapido` código 0, 52,8 s); os commits de docs vêm a seguir no `git log`.

**A (P0955) [V].** Ação nova `piece_rotated` (ver Decisões). Primeiro numa cópia (`guarda.copytree`), depois no real, pelo CLI (`python -m src.confirm P0955 --rodar 180 --nota …`). Nenhum servidor do projeto a correr (o porto 8765 não estava à escuta); o CLI não tem bloqueio próprio, por isso só é seguro com o servidor parado.
- Linhas acrescentadas ao log real: `piece_rotated` P0955 (9,58) θ 86,3176° → −93,6824° (`antes` 86,3176, `graus` 180, `ref_t` 18:24:40, `regra` testar_1a, `motivo` rotacao_errada), `fetch_listed` (reconsulta incremental, 1,7 s), `report_closed` R0038 (com a nota). sha1 do log: `6391d3e4…` (3795 linhas) → `906c6482…` (3797, depois da rotação) → `0717ab69…` (3798, depois do fecho do R0038). Invariantes 0, `replay == board` [V].
- Sugestão de P1318 (cópia e real iguais): antes, (9,59) (P0955 a oeste), 1.ª, d1 0,582, margem 2,018 (com o código antigo `uma_vizinha`; com o novo já sem cartão pela regra R2, cadeia sem fecho); (9,57) d1 1,013, margem 1,02, 1.ª P0939. Depois: **(9,57) (P0955 a este), `uma_vizinha`, P1318 1.ª, d1 0,582, margem 2,018, atribuída P1318**; (9,59) passa a d1 1,013 com P0939; (10,58) `testar_1a` com P1396 (P1318 em 2.º).
- R0038 fechado com nota e evidência; fica 1 report aberto (R0037, de antes).
- `tests/test_rotacao.py` (9 testes: ida e volta, replay, invariantes, o molde lê a pose nova, recusas, servidor `rodar`/`rodar_desfazer` com a `inversa`).

**B (GUI) [V em Chromium headless].** `tests/test_gui_novo_rodar.py::test_rodar_peca_no_lugar_e_desfazer` a 1366×768 e 390×844 (pré-visualização carregada, «Rodar assim» grava `piece_rotated` 180, «Desfazer» repõe θ, sem scroll horizontal). Capturas: `%TEMP%\ppf_tarde\capturas\rodar_painel_1366.png`, `rodar_painel_390.png`, `rodar_feito_*.png`, `rotacao_ambigua_cartao_*.png` (fora do repo; vi as do painel a 1366 e 390 e a do cartão a 1366). Telemóvel real [NT].

**C (contadores) [V].** `fit.rule_counter`: `lugar`, `rotacao`, janela com `falhas_lugar` + `falhas_rotacao`, pausa pela soma. Testes que falham antes (com o código do HEAD: erro de importação de `rotation_failures`) e passam depois: `test_rotation_failure_counts_place_hit_and_rotation_miss`, `test_rotation_undone_is_not_a_failure`, `test_pause_sums_place_and_rotation_failures`. No real, `testar_1a`: lugar 4/0, rotação 3 certas / 1 errada (P0955), janela 1 falha em 4.

**D [V como estimativa; `tools/diagnostico/ceu/d1201t_rot.py`, `docs/diagnostico/ceu/d1201t/rot.json`].** LOO das peças de lotes colocadas no céu, m = 1, P0955 com θ + 180 como verdade: 828 amostras com a 1.ª certa; rotação errada 8 (0,97 %, Wilson [0,5; 1,9] %): P0106, P0129 ×2, P0955 (margem de rotação 1,236), P1138, P1282, P1451, P1462. Margem de rotação < 1,15: 217 (errada 4; a certa entre as 2 melhores 217/217); ≥ 1,15: 611 (errada 4, Wilson sup. 1,7 %); < 1,30: 235 (7); ≥ 1,30: 593 (1); < 1,50: 259 (8); ≥ 1,50: 569 (0). Com m = 2 a rotação nunca falhou (0/1252). Regra R1 aplicada como fixada → `MROT_AMBIGUA` = 1,15 (o critério ≤ 2 % é fraco: 0,97 % sem limiar nenhum já passa; decisão pendente 1). R2: no log, 4 decisões em cadeia sem fecho (P1195, P1451, P1473 `uma_vizinha`; P0955 `testar_1a`): lugar 4/4, rotação 3/4; n < 10 → R2 ligada. Hoje: 0 cartões de rotação ambígua, 0 buracos tirados por R2 (P0955 foi rodada pelo Tiago e conta como conferida). Testes: `test_chain_open_rule`, `test_rotation_alt_and_ambiguity_flag`, `tests/test_gui_novo_rodar.py::test_cartao_rotacao_ambigua_mostra_as_duas` (as duas orientações; «Encaixa da 2.ª maneira» grava o θ da 2.ª e `orientacao: alternativa`).

**E [V].** Replay de 286 momentos (`d1201t_replay.py`; a saída de 13,8 MB fica fora do repo; resumo em `docs/diagnostico/ceu/d1201t/e.json`): (5,33) com 3 vizinhas das 00:59:23 às 17:47:07 (108 momentos): P1115 rank 1, d1 1,202, margem 1,198, faixa `testar_2b` (desligada), atribuída P1115, sem cartão; com 4 vizinhas das 17:47:07 às 18:25:21 (129 momentos): rank 1, d1 1,194, margem 1,281, `testar_2b`, sem cartão. Motivo: faixa desligada (regra, não defeito, pelo critério fixado). Frase do painel: 333 (buraco × momento), 2 buracos, 0 com a peça certa no pool, nenhum preenchido (não testável). m ≥ 3 com d1 ≤ `t_abs` e margem < 1,30: 4 buracos, 1 preenchido, 1.ª certa 1/1, afetação 0/519. Faixa `testar_3` ligada (testes `tests/test_fit.py::test_testar_bands`, `tests/test_server_alta.py`); hoje 3 cartões e 0 buracos com m ≥ 3 e d1 ≤ `t_abs` sem cartão (de 5) [V, cópia]. [NT]: precisão na mesa.

**F [V].** Causa: `montar.fila` calculava a ordem dos sacos só com os cartões dos níveis de cima; um saco só com «a testar» saía da ordem, o servidor devolvia outro `saco` e o browser adotava-o, com e sem especulação (a especulação já levava o `saco`: a hipótese estava errada). Correção: ordem sobre todos os níveis, «a testar» no fim do seu saco. Testes que falham antes e passam depois: `tests/test_montar.py::test_fila_saco_atual_continua_com_so_cartoes_a_testar`, `tests/test_gui_novo_saco.py` (Playwright, com e sem especulação; antes: cartão seguinte E do saco 2 em vez de D do saco 1). `test_fila_testar_cards_after_current_levels` mudou a ordem esperada (por saco: Z, W, U, T, a ordem que o browser já mostrava).

**Testes da área durante a ronda:** `tests/test_fit.py tests/test_nivel_testar.py tests/test_rotacao.py tests/test_montar.py tests/test_fit_alta.py tests/test_server_alta.py tests/test_especular.py tests/test_confirm*.py tests/test_state*.py`: 146 passed; GUI/servidor (`test_gui_novo_testar`, `_especular`, `_f5b`, `test_gui_novo`, `_f2`, `test_server_alta`, `test_server`): 96 passed; `test_gui_novo_rodar.py` 4 passed; `test_gui_novo_saco.py` 2 passed.

**Verificações do fim (árvore parada, depois de `ef8f8db`):** verify completo código 0 (266,4 s; regras absolutas 0, E-sym 20/20, E-real-2 sem aceites em negativos, quadrados 40/40, molde LOO sem regressão) [V]. Suite completa uma vez: 1331 passed, 1 skipped, 2 failed (27 min 52 s): `test_gui_novo_f4.py::test_arrastar_com_um_dedo_o_grupo_escolhido_cdp` (passou sozinho e nas 14 repetições seguintes) e `test_gui_novo_f6.py::test_botao_direito_numa_miniatura_copiar_e_guardar`: este falhou 2 em 4 corridas depois do teste da f4 com o código novo e 0 em 4 com o de antes da ronda (worktree em `69df800`) [F, causado pela ronda]: o menu de copiar/guardar saía do DOM antes do clique («element was detached»), com o painel da peça mais alto pelo botão novo e o ranking dos buracos ainda a acabar. Correção no teste (esperar que o ranking e o painel assentem antes do botão direito): 6 em 6. O comportamento de fundo (um redesenho a meio fecha o menu) já existia e fica como decisão pendente 7. Prova da GUI: código 0, 56 capturas em `%TEMP%/ppf_prova_gui/prova_gui/20261201-200310` (vi o Montar e o painel da peça a 1366). `graphify update .` feito.

**Decisões pendentes (técnicas):**
1. `MROT_AMBIGUA` 1,15 → 1,30 (apanha P0955 e mais 2 em 828; +18 cartões com duas orientações em 828). A regra fixada antes era fraca (passava sem limiar); está em «Precisa de ti».
2. R2 isenta peças rodadas pelo Tiago; uma peça conferida na mesa sem rotação não tem como dizer «conferida». Botão «A rotação está certa»?
3. `testar_3` só no céu (zonas com `dE_p90`), como as outras faixas; fora do céu os buracos com ≥ 3 vizinhas e margem baixa continuam sem cartão (hoje 0).
4. «Está no lugar certo, mas rodada» não aparece em peças de grupo (o CLI aceita; a pose de um membro passaria a sobrepor-se à do grupo).
5. `montar.track_record` («quase certo») não conta as falhas de rotação; só o contador por regra e a pausa as contam.
6. Uma rotação de 90 seguida de outra de 270 (sem desfazer) conta 2 correções de pé (falha de rotação) mesmo voltando à pose inicial.
7. O menu de copiar/guardar a imagem fecha-se quando o painel se redesenha por baixo dele (ex.: o ranking dos buracos a acabar); não é desta ronda, mas ficou mais provável com o painel mais alto.

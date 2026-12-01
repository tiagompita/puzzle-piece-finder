# 2026-11-30 — Céu: regra (a) e os dois defeitos

## Porquê

O diagnóstico do céu (`docs/diagnostico/ceu/DIAGNOSTICO.md`, commit `f82018a`) mostrou que o Montar não dava nenhuma sugestão pelo encaixe no céu: 449 lugares sem vizinha, 65 com uma só vizinha (nunca mostrados), e dois defeitos (a afetação conjunta deixava um lugar que nada mostra tirar a peça aos dois únicos «alta»; P0099 colocada sem pose não era vizinha de ninguém). Resposta do Tiago: «(a) e corrigir defeitos». A opção (a) é a variante V1: mostrar também os lugares de 1 vizinha quando a 1.ª se destaca (margem ≥ 1,5 e custo ≤ `t_abs`), rotulados à parte e sempre a confirmar; passar a (b) se as primeiras 20 baterem certo.

## Decisões

- **Defeito 1 (afetação):** `fit.assign` passa a ser por camadas: primeiro os buracos «alta» entre si, depois os buracos de 1 vizinha mostrados pela regra (a), depois todos os outros com as peças que sobram. Escolhido «alta primeiro» em vez de «só os mostráveis, todos juntos»: um buraco de 1 vizinha tem custo de um só lado, mais baixo e mais ruidoso do que a média de 2–4 lados, e é exatamente o mecanismo do defeito; a «alta» tem 70/70 na mesa. Registado em `docs/decisoes.md`.
- **Defeito 2 (P0099):** o molde usa `fit.placed_theta`: a pose do log, ou a da secção, ou (novo) a pose registada que o tabuleiro desenha (`render.registered_theta`, de `render/placements.json` ou do registo pelos cantos). Nenhum dado do projeto mexido.
- **Regra (a):** campo `sugestao` em cada buraco (`alta` | `uma_vizinha` | None, `fit.suggestion_rule`); `uma_vizinha` = m = 1, d1 ≤ `t_abs` (exige `t_abs` calibrado), d2/d1 ≥ `margin_one`, e só em zonas do perfil com `dE_p90` calibrado (`fit.uma_zone_ok`; nos Alpes só o céu). A restrição de zona foi acrescentada DEPOIS da 1.ª medição (dito como tal): a folha de contacto das 20 sugestões mostrou a peça proposta para (42,17) (relva na arte) amarela/laranja, e (19,63) duvidosa; a mesma condição já decide o `aceite` da gémea. A exigência de `t_abs` veio de um teste da GUI (perfil sintético sem calibração mostrava um cartão com custo 7,3). Limiar: `calibration.buraco.margem_uma_vizinha` do perfil se existir, senão o `margin_min` do perfil (1,5, o mesmo do V1); `calibration.buraco.uma_vizinha: false` desliga. Escolhido não editar `puzzle.json` nesta ronda: o limiar já está no perfil (`margin_min`), e mudar o `puzzle.json` invalida todas as caches de tiras e lados (o 1.º ranking depois de reiniciar recalcula tudo) e o commit ficaria bloqueado pelas alterações do Tiago em `projects/alpes`.
- **Contador próprio:** `fit.rule_counter(regra)`; a decisão conta pela `regra` gravada no `hole_confirmed`/`hole_rejected` (campo novo em `HOLE_META`); pausa com a mesma janela (3 rejeições nas últimas 20), independente; reativar com `holes_alta_resumed` + `regra: uma_vizinha` (sem ação nova no log).
- **GUI:** cartões `buraco` com `decision: uma_vizinha` no Montar da GUI nova (depois dos «alta» do mesmo saco, uma vez por peça, nunca «quase certo», nunca fundidos com uma gémea), com a linha «Pelo encaixe, com só uma peça ao lado: experimenta na mesa antes de a deixar.»; Diagnóstico › Rejeições e acertos com um segundo cartão de contador e «Reativar» próprio. A GUI antiga não mostra os novos cartões em «Vai buscar» (caminho não partilhado; a antiga está a sair).

### Critérios fixados antes de medir (cópia de `projects/alpes`, código desta ronda)

- C1: as duas «alta» voltam: (3,51) → P1471 e (6,15) → P1342 mostradas.
- C2: lugares do céu com sugestão «1 vizinha» mostrada hoje: 15–19 (o diagnóstico tinha 17 «média» de 1 vizinha, todas coerentes com a afetação). (Os lugares fora do céu não tinham critério; ver a restrição de zona acima.)
- C3: (6,60) passa a buraco com P0099 como vizinha; (5,59) passa de 1 para 2 vizinhas.
- C4: simulação do avanço V1c com o código novo: +60 a +76 lugares no céu (diagnóstico: 68); V0c: 4 a 8 (diagnóstico: 6).
- C5: precisão LOO da regra a m = 1 (peças de lotes) ≥ 0,95 a π = 0,78 (diagnóstico: 0,989 a π 0,73).

## Prompt verbatim

És o implementer (Opus) no projeto D:\DEKSTOP\puzzle_piece_finder. Agente: implementer. Skills: piece-fit-matching, systematic-debugging, test-driven-development (carrega-as com a Skill tool). Lê CLAUDE.md, docs/HANDOFF.md e, sobretudo, docs/diagnostico/ceu/DIAGNOSTICO.md e docs/prompts/2026-11-30-diagnostico-ceu.md (ronda anterior, commit f82018a), além de tests/test_ceu_afetacao.py e tools/diagnostico/ceu/d1130_*.py. Regra do graphify: antes do primeiro grep/leitura de código para uma pergunta sobre o código, corre `graphify query "<pergunta>"`; lê só as linhas localizadas. Faz a ronda até ao fim sem perguntar; decisões pendentes numa lista no fim. Pára só perante uma ação irreversível sobre dados (projects/alpes, images/): não escrevas no projects/alpes real (trabalha em cópias com tools/diagnostico/gui/guarda.py); o sha1 do projects/alpes/log.jsonl real tem de ficar igual no início e no fim (hoje 0467be060addc9286db20860de54c1d639cd145d).

Ficheiro da ronda: docs/prompts/2026-11-30-ceu-regra-a.md (formato de docs/prompts/README.md).

Decisão do Tiago (texto dele, na resposta ao diagnóstico): «(a) e corrigir defeitos». A opção (a) era: «mostrar só quando uma peça se destaca muito [nos lugares com uma só peça ao lado]: cerca de 70 lugares do céu, praticamente sem erros; arrisca pouco», recomendada «com os dois defeitos corrigidos; passar a (b) se as primeiras 20 baterem certo». No diagnóstico isto é a variante V1 (buraco de 1 vizinha mostrado quando a margem ≥ 1,5, ou seja margin_min / o mesmo limiar de margem medido no LOO: precisão 0,97–0,997).

Trabalho:
1. Defeito 1 (afetação conjunta): `fit.assign` deixa um buraco que nada mostra tirar a 1.ª peça a um buraco «alta» ((3,51) perde P1471 para (7,20); (6,15) perde P1342 para (7,18)). Corrige de modo que a afetação só compita entre lugares que são mostrados (ou «alta» / mostráveis primeiro — decide e regista em docs/decisoes.md). Tira o xfail de `test_alta_nao_perde_a_peca_para_um_buraco_que_nada_mostra`; ajusta/retira `test_afetacao_hoje_da_a_peca_ao_buraco_de_uma_vizinha` conforme o novo comportamento.
2. Defeito 2 (P0099 sem pose): uma peça colocada com `theta_deg` null (P0099 em (5,60)) é ignorada pelo molde (`hole_queries` via `render.initial_theta`). Corrige no CÓDIGO (por ex. o molde usar a pose registada em placements / pose automática quando o log não a tem), sem editar dados do projeto. Tira o xfail de `test_toda_colocada_tem_pose_para_o_molde` ou reescreve-o para testar o comportamento corrigido (o teste atual lê dados; prefere um teste sintético + verificação numa cópia).
3. Regra (a): buracos com 1 vizinha passam a ser mostrados no «Montar» da GUI nova (e em «Vai buscar» da antiga, se o caminho for partilhado) quando a 1.ª tem margem ≥ o limiar do V1 e custo ≤ t_abs. Nível/rótulo próprio, distinto de «alta» (ex. «pelo encaixe · 1 vizinha»), sempre «a confirmar por ti»; contador próprio de acertos/falhas (origem dos eventos distinguível, ex. confianca/regra no hole_confirmed/hole_rejected), com a mesma regra de pausa da «alta» (≥ 3 rejeições nas últimas 20) mas independente. Não muda nada no limiar «alta». Limiar no perfil (calibration.buraco de projects/alpes/puzzle.json) e não no código — editar puzzle.json é aceitável como configuração versionada; se preferires um valor por omissão no código lido do perfil, regista porquê.
4. Medir numa cópia de projects/alpes: quantos lugares do céu passam a ter sugestão hoje (esperado ≈ 17 à partida, ≈ +68 na simulação V1, e as 2 «alta» de volta), confirmar que (6,60)/(5,59) mudam como previsto, e a precisão LOO da regra (reusar d1130_loo.py). Critérios fixados antes de medir. [V]/[NT]/[F] em cada afirmação.
5. Testes da área (tests/test_fit*.py, test_montar*.py, test_server*.py, test_gui_novo*.py, test_ceu_afetacao.py); no fim, com a árvore parada, a suite completa uma vez: `timeout 2400 .venv/Scripts/python.exe -m pytest tests/ 2>&1 | tail -40` em run_in_background. Verify: `timeout 900 python -m tools.verify --rapido` no início antes de editar; no fim o COMPLETO (`timeout 900 python -m tools.verify`) porque tocas src/fit.py. Prova da GUI `timeout 600 python -m tools.gui.prova` uma vez no fim, se mudares a GUI. Nunca ciclos à espera de ficheiros; código 124 = pendurado, pára e diz.
6. Commits em português, curtos, sem co-author. ATENÇÃO: o Tiago tem alterações não commitadas em projects/alpes (log.jsonl, mesa.jsonl, overrides.jsonl, reports.jsonl, reports/R0037.png). Não as ponhas em stage nem lhes mexas. O pre-commit recusa commits quando um caminho vigiado tem alterações fora do stage; se isso bloquear, NÃO uses --no-verify, stash, nem commites os ficheiros dele: deixa o teu trabalho por commitar e diz-me exatamente qual o bloqueio. Se mudares puzzle.json e ele estiver vigiado, idem. `graphify update .` no fim.
7. Atualizar docs/HANDOFF.md (secção «Para o Tiago testar / decidir»: reiniciar o servidor, testar na mesa as primeiras 20 sugestões novas «1 vizinha» com «Encaixa»/«Não encaixa», o que observar), docs/FUNCIONALIDADES.md, docs/decisoes.md, e a linha de src/fit.py/src/montar.py no CLAUDE.md só se mudar algo relevante (sem reescrever o resto).

Devolve-me curto: commits (hash + mensagem) ou o bloqueio exato; sha1 do log real início/fim; códigos do verify (rápido início, completo fim) e da suite; o que mudou por ficheiro; as medições com [V]/[NT]/[F]; decisões pendentes; e o texto exato do «Resultado para o Tiago» (blocos Consegui / Não consegui / Onde verificar / Precisa de ti, sem nomes de código nem números técnicos), já copiado para o ficheiro da ronda.

## Resultado para o Tiago

**Consegui**
- O «Montar» passa a mostrar também lugares com só uma peça ao lado, quando uma peça se destaca claramente das outras. Esses cartões trazem a nota «com só uma peça ao lado» e são sempre para confirmares na mesa. Hoje são 17, todos no céu.
- As duas sugestões «com a certeza» que tinham desaparecido voltam ao «Montar», e aparece uma terceira: uma peça que puseste sem rotação conhecida volta a contar como vizinha.
- As sugestões novas têm o seu próprio contador de acertos e falhas e param sozinhas se três das últimas vinte falharem, sem mexer nas outras. No Diagnóstico vês os dois contadores e podes reativar cada um.
- Pelas contas, se as sugestões baterem certo, o céu pode avançar cerca de setenta lugares, umas a abrir caminho às outras.

**Não consegui / ficou por fazer**
- Não consegui guardar o trabalho numa versão: tens alterações tuas no projeto ainda por guardar (as do trabalho de hoje na mesa) e a verificação automática não deixa guardar o código enquanto elas lá estiverem. Está tudo pronto no disco.
- Ainda não se sabe se acertam na mesa: as contas dizem que quase todas, mas só o teu teste o confirma.
- Fora do céu (montanha, vale e relva) estas sugestões não aparecem: vi que lá a imagem ainda engana (uma peça amarela proposta para um lugar de relva escura), por isso ficam só no céu.
- A interface antiga não mostra estas sugestões novas; só a nova, que é a que fica.

**Onde verificar**
- `docs/prompts/2026-11-30-ceu-regra-a.md`
- `docs/decisoes.md` (entrada de 2026-11-30, «Céu, regra (a)»)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/ceu/d1130/regra_a_mapa_V1c.jpg` (mapa do céu: os lugares que podem encher se as sugestões baterem certo)
- `docs/diagnostico/ceu/d1130/regra_a.json` e `docs/diagnostico/ceu/d1130/regra_a_loo.json`
- `tools/diagnostico/ceu/d1130r_regra_a.py`

**Precisa de ti**
- Guardar (ou dizer ao Claude o que fazer com) as tuas alterações do projeto de hoje, para o código novo poder ser guardado numa versão.
- Reiniciar o programa e testar na mesa as primeiras 20 sugestões com a nota «com só uma peça ao lado» (passo a passo no HANDOFF), dizendo quantas encaixaram. Se baterem certo, passa-se à regra menos exigente.

## Resultado técnico

**Commits:** nenhum. Bloqueio do pre-commit ao tentar `git commit` com `src/fit.py src/state.py src/server.py src/montar.py src/web/novo/novo.js src/web/novo/diagnostico.js` em stage (desfeito com `git restore --staged src/`, nada mais tocado):

```
pre-commit: commit recusado: o verify lê o disco e o stage não é tudo o que está no disco.
  Alterados e fora do stage (git add ou git restore):
    projects/alpes/log.jsonl
    projects/alpes/mesa.jsonl
    projects/alpes/overrides.jsonl
    projects/alpes/reports.jsonl
  Não rastreados (git add, apagar ou pôr no .gitignore):
    projects/alpes/reports/R0037.png
```

Os ficheiros de docs e testes também ficam por commitar (dependem do código). Para commitar: o Tiago commita (ou decide) as suas alterações em `projects/alpes`, e depois `git add` dos ficheiros abaixo + commit (o hook corre o verify completo por tocar `src/fit.py`).

**sha1 de `projects/alpes/log.jsonl` real:** início `0467be060addc9286db20860de54c1d639cd145d`, fim `0467be060addc9286db20860de54c1d639cd145d` [V].

**Verificações:** verify `--rapido` no início: código 0 (53,9 s; a 1.ª tentativa com o `python` do PATH deu 2 = ambiente, refeita com `.venv`) [V]. Verify completo no fim (código final, depois da restrição de zona): código 0 em 294 s (passos 1–3 inteiros; molde em leave-one-out: top-1 214/226, «alta» 132, erradas 0) [V]. Suite completa (uma vez, árvore parada): 1223 passaram, 1 saltado, **1 falhou** (`tests/test_confirm_requery.py::test_placing_next_to_a_free_cell_requeries_it`, determinístico): o teste põe uma peça qualquer E sem pose ao lado da célula gémea; com `placed_theta` E passa a ser vizinha (pose registada, ambígua), e a validação cruzada do `query` despromove a gémea T a «ambigua» (`decision_antes_encaixe` «aceite»). Consequência esperada da correção do defeito 2; o teste foi ajustado para aceitar «aceite» ou «ambigua» com `decision_antes_encaixe == aceite` (o objetivo dele é a reconsulta) e passa sozinho [V]. A suite não foi repetida inteira (regra da ronda: repete-se só o teste). Testes da área (`test_fit*`, `test_montar*`, `test_server*`, `test_gui_novo*`, `test_ceu_afetacao`, `test_state*`), 1.ª corrida: 264 passaram, 1 falhou (`test_gui_novo_f2f.py`: o perfil sintético sem `t_abs` passava a mostrar um cartão «1 vizinha» com custo 7,3 → a regra passou a exigir `t_abs` calibrado); depois da correção: `test_fit*`, `test_montar`, `test_ceu_afetacao`, `test_server_alta`, `test_gui_novo_f2f` 70 passaram; `test_gui_novo`, `_f2`, `_f4`, `_f5b` 105 passaram [V]. Prova da GUI (uma vez, no fim): código 0, 56 capturas em %TEMP%/ppf_prova_gui/prova_gui/20261130-233733 (fora do repo); o Montar a 1366 mostra «Montar 20», 1.º cartão P1471 em (3,51) «quase a certeza», seguintes «a confirmar por ti» [V a olho].

**O que mudou, por ficheiro:**
- `src/fit.py`: `REGRA_ALTA`/`REGRA_UMA_VIZINHA`/`SUGGESTION_RULES`; `FitCalibration.margin_one` (perfil: `buraco.margem_uma_vizinha`, senão `margin_min`; `buraco.uma_vizinha: false` desliga); `suggestion_rule` (exige `t_abs` calibrado) e campo `sugestao` no resultado de `rank_hole`; `uma_zone_ok` aplicado em `rank_all` (só zonas com `dE_p90`); `assign` por camadas (`_assign_tier`: alta 0, uma_vizinha 1, resto 2); `placed_theta` (initial_theta → `render.registered_theta`) usado em `_placed_dirs` e `hole_queries`; `suggestions(holes, regra)` (`alta_suggestions` passa a ser um invólucro); `rule_counter(project, regra)` (`alta_counter` = `rule_counter(..., 'alta')`; `holes_alta_resumed` sem `regra` = alta); `report` e `format_report` com o contador «1 vizinha». `FIT_VERSION` igual (custos iguais; as chaves das caches não mudam).
- `src/state.py`: `regra` em `HOLE_META`/`_HOLE_STR`; `resume_alta(regra=)` (só escreve `regra` quando não é alta).
- `src/server.py`: `ORIGIN_TXT_UMA`; `_alta_counter(regra)` com cache por regra; `alta_json(regra=)` + `uma_json`; `_hole_row.sugestao`; `resumo.uma_vizinha`; `hole_action` grava `regra` e loga a decisão da regra; `resume_alta` com `{regra}` (400 se desconhecida); `/api/fetch.buracos_uma_vizinha`; `GET /api/holes/uma_vizinha`; `montar_json` passa `uma=`.
- `src/montar.py`: `fila(..., uma=)`, `_kind_rank`, `confidence` usa a `decision` do cartão buraco, `origem_txt` no item, `em_pausa_alta`/`em_pausa_uma_vizinha`.
- `src/web/novo/novo.js`: linha `#m-uma` no cartão. `src/web/novo/diagnostico.js`: dois cartões de contador (`#dg-alta`, `#dg-uma`), «Reativar» por regra.
- Testes: `tests/test_ceu_afetacao.py` (xfail fora; mecanismo reescrito para as camadas; +2 casos de camadas; o teste que lia `projects/alpes` passou a sintético, `test_colocada_sem_pose_no_log_e_vizinha_pelo_registo`), `tests/test_fit.py` (+3), `tests/test_fit_alta.py` (+2), `tests/test_montar.py` (+1), `tests/test_server_alta.py` (+2), `tests/test_confirm_requery.py` (asserção da decisão ajustada, ver Verificações).
- Medição: `tools/diagnostico/ceu/d1130r_regra_a.py` (antes/depois na mesma cópia, emulando f82018a); números em `docs/diagnostico/ceu/d1130/regra_a.json` e `regra_a_loo.json`.
- Docs: este ficheiro, `docs/decisoes.md`, `docs/HANDOFF.md`, `docs/FUNCIONALIDADES.md`, linhas de `src/fit.py` e `src/montar.py` no `CLAUDE.md`.

**Medições** (cópia `%TEMP%/ppf_regra_a/alpes` feita com `guarda.copytree`, com as alterações não commitadas do Tiago; 204 buracos × 567 soltas):

| | antes (f82018a emulado) | depois |
|---|---|---|
| buracos | 203 | 204 ((6,60) passa a buraco) |
| «alta» (confiança) | 2 | 3 ((5,59) com 2 vizinhas) |
| «alta» mostradas (coerentes com a afetação) | **0** | **3**: (3,51) P1471, (6,15) P1342, (5,59) P1162 |
| buracos com regra «1 vizinha» | — | 1.ª corrida (sem zona): 24; final (só zonas com `dE_p90`): **17**, todos no céu = os 17 «média» do diagnóstico |
| «1 vizinha» mostradas | — | 1.ª corrida: 20 (17 céu + (42,17) relva, (39,2) vale, (19,63) montanha; 4 conflitos fora do céu); final: **17**, todas no céu, 0 conflitos |

- Montar (servidor sobre a cópia, `Gui.montar_json`) [V]: 20 cartões = 3 «alta» «quase certo» + 17 «1 vizinha» «a confirmar por ti», 0 conflitos, sem pausa; `python -m src.fit --relatorio` imprime as duas linhas de contador (alta 70/0/70; 1 vizinha 0/0/0).
- C1 [V]: (3,51) → P1471 e (6,15) → P1342 mostradas (antes afetadas a P0107 / P1418).
- C2 [V]: 17 lugares do céu com sugestão «1 vizinha» (critério 15–19), nas duas corridas.
- Verificação visual [V a olho]: folha de contacto (arte da célula × peça proposta na pose do ranking, `%TEMP%/ppf_regra_a/out/uma_folha.jpg`, fora do repo): as 17 do céu têm cor e textura coerentes com a célula; (42,17) não (relva escura contra peça amarela/laranja), (19,63) duvidosa, (39,2) plausível. Origem da restrição de zona.
- C3 [V]: (6,60) é buraco com P0099 (m = 1, «sem», 1.ª P1032 margem 1,28: não mostrada); (5,59) passa de m = 1 («sem», margem 1,09) a m = 2 («alta», P1162, margem 1,74, d1 1,08). P0099: `initial_theta` None, `placed_theta` 79,8° (registo pelos cantos, ambíguo: peça TTTT). A mesma 1.ª (P1162) com 1 e com 2 vizinhas e o lado de P0099 com custo ≈ 1,03 (abaixo do da outra vizinha, 1,14) indicam que a rotação está certa [V indireto; NT na mesa].
- C4 [V como simulação, NT fisicamente]: `d1130_funil.py` com o código novo: V1c +70 lugares no céu em 10 rondas (critério 60–76; diagnóstico 68), V1 +70, V0c +8 (critério 4–8), V0 +2 (antes 0: é a (5,59) que o P0099 desbloqueia), V2c +142, V3 +335. A simulação usa a sua afetação («c» = mostráveis juntos), não as camadas do produto. Mapa: `docs/diagnostico/ceu/d1130/regra_a_mapa_V1c.jpg` (enche sobretudo as filas 5–8; pára com 381 sem vizinha, 50 de 1 vizinha, 26 de 2+ com margem baixa).
- C5 [V como estimativa]: LOO (`r1128_pi.py` + `d1130_loo.py` com o código novo), peças de lotes, m = 1, regra V1 = regra (a): n 452 (136 peças), mostra 29,4 % com a peça presente, certa em 100 % das mostradas [0,972; 1,00], mostra 0,9 % com a peça ausente; precisão 0,971 / 0,989 / 0,997 a π 0,5 / 0,73 / 0,9, e 0,991 a π 0,78 (calculado com os mesmos termos; critério ≥ 0,95). π (mistura, m = 1, lotes) 0,78 [0,57; 0,94].
- Não verificado [NT]: nenhuma sugestão «1 vizinha» foi confirmada na mesa; a cascata de um erro aceite não está modelada; a GUI antiga não mostra os novos cartões.

**Decisões pendentes (técnicas):**
1. Regra «1 vizinha» fora do céu: desligada enquanto a zona não tiver `dE_p90` calibrado (decidido nesta ronda pela folha de contacto); ligar uma zona = calibrar o seu `dE_p90` (decisão já pendente desde a ronda 7).
2. Rotação ambígua de peças colocadas sem pose (P0099, TTTT): o molde e a validação cruzada do `query` usam a pose que o tabuleiro desenha; se estiver errada, o molde de (5,59)/(6,60) está errado e uma gémea ao lado pode ser despromovida (é o que o teste sintético de `test_confirm_requery` mostrou com uma peça qualquer). Opção: quando o registo pelos cantos é ambíguo, escolher a rotação pelas vizinhas montadas (`consistency.grade_at`), ou não usar a pose ambígua. Hoje só P0099 está nesse caso em `projects/alpes`.
3. Commit bloqueado pelas alterações do Tiago em `projects/alpes` (acima).
4. «Vai buscar» da GUI antiga sem os cartões «1 vizinha» (a antiga sai no F6 passo 2).

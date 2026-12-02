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

(por preencher)

## Resultado técnico

(por preencher)

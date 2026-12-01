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

- (preenchido no fim)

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

(no fim)

## Resultado técnico

**sha1 do `projects/alpes/log.jsonl` real no início:** `6391d3e49d2f4b7dd91022cb2c385fced48a868c` (3795 linhas), depois do commit `0c83acf` (trabalho na mesa até 18h30, conteúdo intacto; verify `--rapido` do pre-commit: código 0, 53,4 s).

# 2026-12-01 — «Encaixa» mais rápido e pensar à frente (lookahead)

## Porquê

Com o céu a avançar por sugestões («alta», «1 vizinha», «a testar»), cada «Encaixa» espera pelo servidor antes de mostrar o cartão seguinte: gravar, reconsultar, recalcular o ranking dos buracos, suspeitas e a fila do Montar. O Tiago aceita gastar mais CPU e memória para que o cartão seguinte apareça logo (ponto A). Ao mesmo tempo, uma sugestão de margem baixa podia ganhar ou perder confiança olhando um passo à frente: se a peça P for posta em X, os buracos que P abre ou fecha têm uma peça solta que encaixa em P e nas outras vizinhas? (ponto B; fecho de ciclo como em Son, Hays, Cooper, ECCV 2014).

## Decisões

### Fixado ANTES de medir (commitado antes da medição no browser e antes do leave-one-out de B)

Exploração feita antes deste commit, e só esta: as fases do POST «Encaixa» no servidor sem browser, sem concorrência, numa cópia (`tools/diagnostico/gui/encaixe_fases.py`, 6 cliques): POST 0,60–1,16 s (reconsulta 0,33–0,87 s), ranking dos buracos depois da escrita 0,96–1,46 s, `montar_json` 0,31–0,41 s. Serviu para escolher o desenho; não é a medida do alvo.

**A. Alvo e medida**

- **Alvo (dado pelo prompt):** cartão seguinte visível ≤ 1 s em ≥ 90 % dos cliques «Encaixa».
- **«Cartão seguinte visível»** = desde o clique no botão «Encaixa» do cartão do Montar até ao primeiro instante a partir do qual o cartão mostrado (`#tab-montar .card[data-piece]`, peça e lugar) já é o cartão final, isto é, o mesmo que a página mostra depois de o servidor ter o ranking dos buracos da versão nova do log (`/api/montar` com `a_preparar.buracos` falso e `versao` = a versão depois da escrita). Um cartão intermédio que depois muda não conta como visível. Medido no browser real (Chromium por Playwright, `performance.now()` na página, `MutationObserver` no `#tab-montar`), servidor real (`python -m src.server`) sobre uma cópia nova do projeto por corrida.
- **Protocolo:** abrir `/` (1366 × 768), esperar o «pronto» e o ranking dos buracos, separador Montar. Cada clique é no «Encaixa» do cartão mostrado, só cartões de buraco («alta», «1 vizinha», «a testar»: os que hoje são quase todos); o clique é dado **8 s depois de o cartão anterior estar final** (o tempo mínimo realista para ir buscar a peça ao saco e experimentá-la; o Tiago leva mais). Com 2 s de espera mede-se também, como informação, e não conta para o alvo. 10 cliques seguidos por corrida (a fila de hoje tem cerca de 21 cartões); **10 pares** de corridas alternadas antes | depois (cada corrida numa cópia nova do mesmo estado de partida), 100 cliques por versão.
- **Decomposição** por clique: POST (browser), dentro dele a escrita + reconsulta (`segundos` da resposta e a linha `consulta incremental` do registo), o ranking dos buracos (SSE `holes_changed`, `resumo.segundos`), as suspeitas (SSE `suspeitas_changed`), o pedido `/api/montar` que trouxe o cartão final (Resource Timing) e o desenho (do fim desse pedido ao cartão no DOM).
- **Igualdade (regra do prompt):** o cálculo especulativo não escreve no log nem em nenhum ficheiro do projeto (só memória); o que serve tem de ser igual campo a campo ao cálculo normal (teste em `tests/` e verificação em todos os cliques da medição, comparando a fila do Montar servida com a calculada depois da escrita, exceto `versao`); descartado se a versão do log mudou entre o cálculo e o clique.
- **Ordem de implementação (prompt):** (1) especulativo; (2) ranking incremental só dos buracos afetados; (3) processos. Cada um só se o anterior não chegar ao alvo, medido.

**B. Critérios de avaliação do lookahead**

- **Amostras (leave-one-out duplo, céu, peças de lotes; «todas» como informação):** para cada par de peças colocadas vizinhas (X, Y) no céu (zona com `dE_p90`), tirar X e Y do tabuleiro; o buraco H = célula de X fica com as vizinhas reais de X exceto Y (m ≥ 1). Pool = soltas de hoje (`fit.pool_ids`) + X + Y (estrato «Y presente») ou + X só («Y ausente»). Top-1 P em H pelo custo conjunto de hoje (`fit.joint_costs`), com a sua rotação. Rótulo: P = X (certo) ou não. Só amostras com d1 ≤ `t_abs`.
- **Sinais**, para P posta em H com a sua pose; para cada célula vazia N vizinha de H (incluindo a de Y): molde de N = vizinhas colocadas de N + o lado de P virado para N; melhor solta Q (pool sem P):
  - (i) **fecho de ciclo**, células N com ≥ 2 lados incluindo P: ΔL(P) = média sobre essas células de [d1_N(com P) − d1_N(sem P)] (quanto P piora o melhor encaixe em N; menor é melhor);
  - (ii) **continuação em cadeia**, células N só com P: C(P) = média de d1_N(com P) (menor é melhor);
  - profundidade 2, feixe 3: para cada N, as 3 melhores Q; para cada Q, as células M vizinhas de N (M ≠ H) que passam a ter ≥ 2 lados com Q (fecho a 2 passos); ΔL2(P) = média sobre N do mínimo sobre as Q do feixe de [ΔL_N(P) + média_M ΔL_M(Q)];
  - **combinação** fixada sem ajuste: média das ordens percentuais de log(margem) e de −ΔL (sem pesos aprendidos).
- **Comparação**: na população primária (d1 ≤ `t_abs`, com ≥ 1 célula do tipo do sinal, «Y presente»): AUC de separar top-1 certo de errado, de cada sinal, da combinação e da margem de hoje (d2/d1), na MESMA população; IC 95 % da diferença por bootstrap por peça X (2000). Precisão às mesmas coberturas: à cobertura da regra de hoje (fração com margem ≥ `margin_min` para m ≥ 2, ≥ `margin_one` para m = 1) e a 50 % e 80 %, aceitando as amostras de melhor valor de cada sinal.
- **Passa** (cada sinal e a combinação, um a um) se: (a) AUC − AUC da margem ≥ 0,03 com o limite inferior do IC 95 % > 0; e (b) precisão à cobertura da regra de hoje ≥ a da margem; e (c) no estrato «Y ausente» a AUC do sinal ≥ 0,5 (um ciclo que não fecha por a peça faltar não pode castigar mais as certas do que as erradas).
- **Decisões reais do log** (`hole_confirmed`/`hole_rejected` origem `buraco`, rank 1, regras «alta», «uma_vizinha» e faixas «a testar», sem as desfeitas): o sinal calculado no estado do log imediatamente antes de cada decisão; AUC só se houver ≥ 5 rejeições, senão «não avaliável» com as contagens.
- **Se passar:** usar só como desempate / subida de nível, com contador e pausa próprios. **Se não passar:** não se liga; diz-se porquê com os números.

## Prompt verbatim

Ronda: «Encaixa» mais rápido e pensar à frente. Ficheiro: docs/prompts/2026-12-01-encaixe-rapido-lookahead.md.

A. Rapidez (o Tiago aceita usar mais CPU e memória). Medir no servidor sobre uma cópia o tempo do clique «Encaixa» até o cartão seguinte estar visível, decomposto (POST, reconsulta, ranking, suspeitas, montar, desenho). Alvo fixado antes: cartão seguinte ≤ 1 s em 90 % dos cliques. Implementar por ordem de ganho medido: (1) cálculo especulativo em fundo do estado «se Encaixa» (e «se Não encaixa») enquanto o cartão está aberto, servido logo, com teste de que é igual ao cálculo normal; (2) recálculo incremental só dos buracos afetados; (3) processos em paralelo pelos núcleos se o GIL for o limite. 10 pares antes/depois.

B. Pensar à frente (lookahead), em qualquer forma, não só quadrados. Para a sugestão P em X: supor P posta e, para cada buraco que P abre ou completa (esquerda, direita, cima, baixo, em linha, em L, retângulo), procurar a melhor solta compatível com P e com as outras vizinhas; profundidade 1 e 2 com beam pequeno, sem solver global. Dois sinais separados: (i) fecho de ciclo (buraco que fica com ≥ 2 vizinhas incluindo P: prova forte; literatura: Son, Hays, Cooper, «Solving Square Jigsaw Puzzles with Loop Constraints», ECCV 2014); (ii) continuação em cadeia (buraco só com P: prova fraca). Avaliar ANTES de ligar, com critério fixado antes: no leave-one-out das colocadas do céu e nas decisões reais do log (alta, uma_vizinha, faixas «a testar»), cada sinal e a combinação separam top-1 certo de errado melhor do que a margem atual? (AUC e precisão às mesmas coberturas.) Peças ausentes: um ciclo que não fecha não é prova de erro sozinho. Só se passar: usar como desempate/subida de nível, com contador próprio; se não passar, dizer porquê com números. O cálculo especulativo de A pode alimentar B.

Regras do CLAUDE.md (cópia, esperas/timeouts, verify completo, suite uma vez no fim, prova da GUI se mudar a GUI, graphify, commits sem co-author). Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

## Resultado para o Tiago

**Consegui**
- Depois de carregares em «Encaixa» num cartão do «Montar», o cartão seguinte aparece logo, sem esperar. Enquanto vais buscar a peça ao saco, o programa já prepara o que vem a seguir, tanto para «Encaixa» como para «Não encaixa». Nas medições, em 100 cliques o cartão seguinte apareceu sempre de imediato; antes demorava cerca de dois segundos e meio, e às vezes seis.
- O que aparece é exatamente o que apareceria se esperasses: comparei as duas coisas em todos os casos medidos e são iguais. Se entretanto mudar alguma coisa no puzzle, o programa deita fora o que preparou e faz como antes.
- Testei a ideia de «pensar um passo à frente»: supor a peça posta e ver se as peças à volta também encaixam. Com as peças que já puseste no céu, isso não distingue as sugestões certas das erradas melhor do que o programa já faz, por isso não o liguei.

**Não consegui / ficou por fazer**
- Se carregares em «Encaixa» poucos segundos depois de o cartão aparecer, às vezes o cartão seguinte ainda não está pronto e demora como antes (com 2 segundos de espera, 4 em 20 cliques).
- Só os cartões de sugestões pelo encaixe ficam mais rápidos; os cartões de gémea e os de grupos continuam como antes.
- «Pensar à frente» não foi ligado: com quase todas as sugestões já certas, não há erros suficientes para ele mostrar vantagem.

**Onde verificar**
- `docs/prompts/2026-12-01-encaixe-rapido-lookahead.md`
- `docs/decisoes.md` (entrada de 2026-12-01, «Encaixa» mais rápido e pensar à frente)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/gui/dados/r12_encaixe_cartao_resumo.json` e `docs/diagnostico/ceu/d1201/lookahead.json`

**Precisa de ti**
- Reiniciar o programa e montar como de costume: diz ao Claude se o cartão seguinte aparece logo depois de «Encaixa» e se alguma vez apareceu um cartão que depois mudou sozinho.

## Resultado técnico

**Commits:** `593f50b` (alvo e critérios fixados antes de medir); o commit do código e medições vem a seguir no `git log`.

**sha1 de `projects/alpes/log.jsonl`:** `5fe8317604a0f521a39c4a936c353221df387bd0` no início e no fim; todas as medições em cópias (`guarda.copytree`).

### A. «Encaixa» → cartão seguinte

**Passo 0, servidor sem browser** (`encaixe_fases.py`, sem concorrência): POST 0,60–1,16 s (reconsulta 0,33–0,87), ranking depois da escrita 0,96–1,46 s, `montar_json` 0,31–0,41 s [V].

**(1) especulativo, implementado:** `src/especular.py` (`SpecProject`: cópia do modelo por pickle ≈ 9 ms, eventos em memória, `save`/`_write_json` sem efeito, invariantes contra os eventos em memória; `cache_view`: vista da cache do molde que partilha tiras e lados e nunca grava). `src/server.py`: `POST /api/especular {url, body, saco, espera}` (só `/api/holes/{l}/{c}/confirmar|rejeitar`), fio `especular` com fila; o cálculo usa `Gui._hole_apply` (o mesmo código da escrita real, extraído de `hole_action`), regista em memória as peças novas (regra de `_refresh_render_assets`), corre `fit.rank_all` na vista da cache com `pause` que aborta se a versão do log mudar e cede à GUI, e monta a fila com `_SpecGui` (os métodos de `Gui` sobre o projeto especulativo, versão −1). Na escrita real do mesmo pedido sobre a mesma versão, `_after_write(spec=)` publica o ranking especulativo para a versão nova antes dos eventos (sem recalcular) e emite `holes_changed` com `especulativo`. Qualquer escrita apaga as especulações. `/api/status.especulacao` conta calculadas / usadas / sem / descartadas; `PPF_ESPEC_VERIFICAR=1` = calcula mas nunca usa (medição). `src/query.py`: `run_query` num projeto especulativo não escreve e guarda em `spec_fetch` o que iria para `fetch.json` (ida e volta JSON), sem linha de atividade. `src/state.py`: `check_invariants(events=)`. `src/web/novo/novo.js`: `especular()` no fim de cada `renderMontar` (cartão de buraco, fila não especulativa, sem ranking a calcular), `usarEspec()` no clique «Encaixa» / «Não encaixa» (só se a versão é a mesma); `act` devolve sucesso e, se a gravação falhar, a fila anterior volta.

**Igualdade [V]:** `tests/test_especular.py` (7: nada escrito; igual campo a campo em Encaixa e Não encaixa no modo de verificação; usada pela mesma escrita e igual ao recálculo; descartada com outra escrita pelo meio; endpoint; `stop`); `tests/test_gui_novo_especular.py` (`slow`: com a gravação presa pelo bloqueio, o cartão muda antes de a gravação acabar; depois a fila verdadeira); numa cópia real, 16 ações alternadas Encaixa / Não encaixa até a fila de buracos acabar: Montar, ranking (sem `versao`/`segundos`) e eventos (sem `t`) iguais 16/16, nenhum ficheiro da cópia mudou durante as especulações (`especular_iguais.py`, `docs/diagnostico/gui/dados/r12_especular_iguais.json`). Na medição no browser o cartão do clique foi o final em 100/100 (a definição de «visível» exige-o).

**Medição** (protocolo fixado antes; `encaixe_cartao.py`, 10 pares alternados `593f50b` | novo, 10 cliques por corrida, espera 8 s; `docs/diagnostico/gui/dados/r12_encaixe_cartao*.json`). Mediana · p90 · máximo, s, desde o clique:

| medida | antes (`593f50b`) | depois |
|---|---|---|
| **cartão seguinte visível** | 2,59 · 6,01 · 6,23 | **0,002 · 0,004 · 0,006** |
| cliques ≤ 1 s | **0/100** | **100/100** [V] (alvo ≥ 90 %) |
| POST (browser) | 0,78 · 1,37 · 1,41 | 0,86 · 1,40 · 1,64 |
| escrita + reconsulta (`segundos` do servidor) | 0,76 · 1,34 · 1,37 | 0,85 · 1,38 · 1,63 |
| ranking dos buracos (SSE desde o clique) | 4,93 · 5,77 · 6,89 | 0,86 · 1,41 · 1,64 (publicado com a escrita) |
| ranking (`segundos`; depois = calculado em fundo antes do clique) | 4,20 · 4,74 · 5,50 | 1,10 · 2,11 · 2,30 |
| suspeitas (SSE desde o clique) | 3,95 · 4,92 · 6,81 | 3,58 · 4,09 · 4,32 |
| `/api/montar` que trouxe o cartão (duração) | 1,30 · 1,38 · 1,50 | — (cartão já no ecrã) |
| desenho (fim do pedido → cartão no DOM) | 0,00 | 0,002 (desde o clique) |

- Diferença das medianas por par: −2,41 s, IC 95 % [−2,45; −2,37] [V]. Antes, o cartão final chegava com o `/api/montar` do fim da escrita quando a lista antiga já tinha o cartão certo (≈ 2,4 s), ou só depois do ranking (≈ 6 s) quando o ranking novo o mudava.
- A reconsulta por clique não ficou separada no browser nesta medição (o guião alinhava mal as linhas do registo; corrigido depois); a do passo 0 é 0,33–0,87 s, dentro do POST; na corrida de 2 s abaixo, 0,40 s mediana.
- Durante parte dos pares o ponto B correu noutro processo (outro núcleo); afetou as duas versões por igual (alternadas).
- **Informação (não conta para o alvo):** espera de 2 s, só o código novo, 2 corridas: 16/20 ≤ 1 s; os 4 lentos (2,6–3,4 s) são o 1.º clique (página aberta há 2 s, especulação a correr) e o 3.º (a especulação do cartão seguinte disputa o GIL com as suspeitas da escrita anterior) [V].
- **(2) ranking incremental e (3) processos:** não implementados; o alvo ficou cumprido com (1) e a regra era só avançar se não chegasse. Ajudariam no caso de clicar menos de ≈ 3 s depois de o cartão aparecer.
- Memória: até 2 especulações por cartão (modelo copiado + ranking + fila), apagadas na escrita seguinte [NT: pico não medido].

### B. Lookahead (`tools/diagnostico/ceu/d1201_lookahead.py`, `docs/diagnostico/ceu/d1201/lookahead.json`)

- Combinação por lado do guião verificada contra `fit.joint_costs` em 20 buracos reais: 20/20 iguais [V]. 3182 amostras (pares X, Y do céu, 2 estratos), 192 s.
- **Peças de lotes, Y presente** (população primária): 675 amostras com d1 ≤ `t_abs`, só **3 top-1 errados**; AUC da margem 0,996.

| sinal | n (errados) | AUC | AUC margem | diferença [IC 95 %] | precisão à cobertura da regra (sinal / margem) | AUC com Y ausente | passa |
|---|---|---|---|---|---|---|---|
| (i) fecho de ciclo ΔL | 613 (3) | 1,000 | 0,996 | +0,004 [0,000; +0,010] | 1,000 / 1,000 | 0,859 | não (a) |
| (ii) cadeia C | 93 (1) | 0,076 | 0,967 | −0,891 [−0,977; −0,787] | 0,986 / 1,000 | 0,065 | não (a, b, c) |
| (i2) profundidade 2 ΔL2 | 188 (3) | 0,926 | 0,987 | −0,061 [−0,171; +0,011] | 1,000 / 1,000 | 0,768 | não (a) |
| combinação | 613 (3) | 1,000 | 0,996 | +0,004 [0,000; +0,010] | 1,000 / 1,000 | 0,991 | não (a) |

- «Todas as peças»: o mesmo (ΔL +0,004 [+0,001; +0,008]; nenhum passa (a)).
- Só nos buracos abaixo da margem da regra (informação, não é o critério): ΔL AUC 1,000 contra 0,969 (+0,031, IC [0; +0,079], 3 errados em 78); com Y ausente 0,90 contra 0,97.
- **Decisões reais do log:** 133 (alta 115, 1 vizinha 18, «a testar» 0), 1 rejeitada (P0127 em (13,60)): **não avaliável** (< 5 rejeições). Na P0127 o ciclo fechava bem (ΔL +0,003, 2 células de ciclo): o lookahead não a teria apanhado.
- **Decisão: não se liga.** A margem já separa quase tudo (AUC 0,996; 3 erros em 675), não há espaço para ganhar 0,03; o ganho medido do fecho de ciclo é +0,004. Com a peça vizinha ausente o ciclo castiga as certas (AUC 0,86, abaixo da margem). A cadeia sai invertida (com 1 errado não significa nada). Reavaliar quando houver ≥ 20 rejeições reais de «a testar» / «1 vizinha».

### Verificações finais

verify `--rapido` no início: código 0 (53,2 s) [V]. Verify completo no fim, com a árvore parada: código 0 (259,8 s) [V]. Suite completa uma vez: 1303 passaram, 1 saltado, 0 falharam (25 min 35 s) [V]. Prova da GUI: código 0, 56 capturas em %TEMP%/ppf_prova_gui/prova_gui/20261201-065004 (fora do repo) [V]. `graphify update .` corrido. O worktree temporário do código antigo (`593f50b`) foi removido.

**Decisões pendentes (técnicas):**
1. (2) ranking incremental / (3) processos para cliques rápidos (< 3 s depois do cartão): hoje 4/20 lentos com 2 s de espera.
2. Especular também os cartões de gémea / borda (`/api/confirm` `place`) e os de grupo.
3. A especulação disputa o GIL com as suspeitas da escrita anterior; correr as suspeitas depois da especulação, ou noutro processo.
4. Reavaliar o lookahead (B) com ≥ 20 rejeições reais.

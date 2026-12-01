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

(por preencher)

## Resultado técnico

(por preencher)

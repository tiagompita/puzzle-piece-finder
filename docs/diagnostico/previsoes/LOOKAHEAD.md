# Olhar mais longe? Erros prospetivos do registo de previsões (ronda 2026-12-03)

Só análise: nada se liga, nada em `src/` muda. Guiões em `tools/diagnostico/previsoes/` (`comum.py`, `confirmar.py`,
`estado.py`, `erros.py`, `propagar.py`, `potencia.py`, `figuras.py`); tudo corre sobre uma cópia congelada de
`projects/alpes` (`%TEMP%/ppf_lookahead/alpes`, feita com `guarda.copytree`): log sha1 `53d9d1d1…` (4971 linhas),
`previsoes.jsonl` sha1 `dae29e25…` (356 linhas), iguais ao projeto real logo depois da cópia.

## Critérios (fixados e commitados ANTES de medir os pontos 2 e 3)

### Ponto 2 — olhar mais longe (propagação limitada)

Não se mede a profundidade 3: a profundidade 2 (ΔL2) já não acrescenta nada à 1 (+0,005 contra +0,022 sobre a margem)
e o custo cresce ×3 (feixe) por nível. Mede-se a **propagação limitada**, em duas formas, sobre os estados prospetivos
gravados (o estado é refeito do prefixo do log `eventos[:log_n]`, sem futuro; formas e tiras de hoje: retrospetivo no
cálculo, por isso nunca conta para o critério do ponto 4; verificado que a top-1 e o d1 recalculados batem com os
gravados).

Regras comuns da propagação (parâmetros primários fixados aqui): a partir do estado, repetir até **N = 4** passos:
entre as células vazias a distância de Chebyshev ≤ **2** do buraco H (H excluído), com **≥ 2 lados** colocados (reais
ou postos em memória), escolher a de maior margem; se margem ≥ **X = 1,5** (`margin_min`) e d1 ≤ `t_abs`, pôr lá em
memória a melhor peça (com a sua rotação), tirá-la da pool e continuar; senão parar. Pool de cada célula = pool do
estado menos as peças já usadas e menos as recusadas nessa célula (como o ranking).

- **mP «margem depois de preencher à volta»** (sem hipótese em H): propaga-se no estado (H vazio); depois, em H com os
  lados reais + os postos em memória, mP = (menor custo das outras peças) / custo de P (P = top-1 gravada). P usada
  pela propagação noutra célula ou custo infinito → mP = 0,001. Sinal = log(mP) (maior = mais provável certo).
- **ΔT «custo total da propagação, P contra a 2.ª»**: para Z ∈ {P, P2} (top-1 e top-2 gravadas, com a rotação
  gravada): Z posta em H, propagação como acima com pool sem Z; T(Z) = custo de Z em H + Σ d1 das peças postas +
  Σ min(d1, 2·`t_abs`) das células a ≤ 2 de H com ≥ 2 lados, pelo menos um de uma peça em memória, que ficaram por
  preencher. Sinal = T(P2) − T(P). Indefinido sem P2.

**Critério C2 (por sinal S ∈ {mP, ΔT})**, na população do ponto 4 (prospetiva, definitiva, d1 ≤ `t_abs`, margem > 0),
linhas onde S está definido, bootstrap pareado por estado (2000 réplicas, semente 20261201, percentis 2,5 / 97,5):

- (a) AUC(S) − AUC(margem) > 0 com o limite inferior do IC 95 % > 0, **ou** o mesmo para a combinação(margem, S)
  (média das ordens percentuais, como a do ponto 4);
- (b) AUC(combinação(margem, S)) − AUC(combinação(margem, ΔL)) > 0 com o limite inferior do IC 95 % > 0, nas linhas
  onde S e ΔL estão definidos (tem de bater o que já se grava);
- (c) custo acrescentado por estado (todos os buracos com d1 ≤ `t_abs` do estado, ctx já quente, um processo, sem
  servidor a correr), em 40 estados espaçados: mediana ≤ 0,5 s e p90 ≤ 1,0 s.

«Vale a pena gravar S» só com (a), (b) e (c). Senão: «não vale a pena», dizendo o que falhou.
Só informação (multiplicidade dita, não corrigida): grelha X ∈ {1,3; 1,5; 2,0} × N ∈ {2, 4, 8}; o subconjunto
`fim_zona`; o bootstrap por lugar em vez de por estado.

### Ponto 3 — quantos erros faltam para decidir a combinação margem + ciclo

1. Sensibilidade do IC à semente: o critério do ponto 4 para a combinação com as sementes 20261201 … +19 (quantas
   dão limite inferior > 0).
2. Bootstrap por lugar (as rejeições seguidas no mesmo lugar contam uma vez como cacho), só informação.
3. Potência por simulação: dados futuros = estados reamostrados com reposição da população prospetiva de hoje (supõe
   que o futuro se parece com hoje: o efeito verdadeiro = o observado, otimista), k × n estados com k ∈ {1; 1,5; 2;
   3; 4}; 200 conjuntos por k, critério com 500 réplicas; potência = fração com limite inferior > 0. Mais a
   aproximação normal (EP ∝ 1/√erros) para um efeito verdadeiro de metade do observado.
4. «Vale a pena esperar pela próxima zona» decide-se com: potência ≥ 0,8 a menos de 2× os erros de hoje = esperar
   pouco; senão, e se os erros novos vierem de outra zona (outra mistura de regras), dizer que o critério mede outra
   coisa e o que fazer.

## Resultados

### 0. Os números do relatório, confirmados (`confirmar.py`, `confirmar.json`)

Relatório do programa (`src.previsoes.report`, código de `cd50d29`) refeito sobre a cópia congelada [V]: 1408 decisões no
log, 1032 sem previsão atual (anteriores ao registo, ou um evento de estado entre a previsão e a decisão), 16 cujo lugar
não era buraco, 2 provisórias; **358 amostras prospetivas, 45 erros**; por regra: `fim_zona` 82 / **29 erros**, `alta` 118
/ 1, `uma_vizinha` 23 / 1, `testar_2a` 81 / 1, `testar_1a` 27 / 0, `testar_3` 17 / 3, sem regra 10 / 10; por origem:
cartão pelo encaixe 295 / 0, **rejeições 34 / 34**, grupo 26 / 8, à mão 3 / 3. População do critério (d1 ≤ `t_abs`):
353 amostras, 40 erros. Nenhum erro de rotação no lugar certo.

| sinal | n | erros | AUC | AUC margem | diferença | IC 95 % (semente 20261201) | estado |
|---|---|---|---|---|---|---|---|
| fecho de ciclo ΔL | 286 | 38 | 0,927 | 0,905 | +0,022 | [−0,066; +0,105] | não passa |
| cadeia C | 239 | 32 | 0,425 | 0,922 | −0,497 | [−0,635; −0,375] | não passa |
| profundidade 2 ΔL2 | 322 | 34 | 0,908 | 0,903 | +0,005 | [−0,102; +0,091] | não passa |
| **combinação margem + ciclo** | 286 | 38 | 0,963 | 0,905 | **+0,059** | **[+0,006; +0,110]** | **«pronto para decidir»** |

**Correção ao relatório recebido:** as estimativas (AUC e diferenças) batem todas; os **intervalos não**. Com o código do
programa, a semente fixada e o mesmo log (sha1 `53d9d1d1…`, o mesmo da ronda do registo), o limite inferior da
combinação dá **+0,006**, não −0,001, e o critério do ponto 4 diz **«pronto para decidir»**, não «não passa». Corri com o
`.venv` (numpy 2.2.6) e com o Python do sistema (numpy 1.26.4): o mesmo resultado [V]. Não sei de onde vêm os
intervalos de 02:50 (os do ΔL e do ΔL2 também diferem: [−0,071; +0,097] e [−0,116; +0,085]); outra semente ou outro
número de réplicas não explicam a diferença: com 20 sementes (ponto 3) o limite inferior vai de +0,002 a +0,007, sempre > 0.
Leitura: a combinação passa o critério fixado, mas **mesmo no limite** (limite inferior +0,002 a +0,007).

### 1. Os erros prospetivos, um a um (`erros.py`, `erros.json`, figuras em `fig/`)

Cada estado foi refeito a partir do prefixo do log; a top-1 e o d1 recalculados batem com os gravados em **353/353**
amostras [V] (as formas de hoje não mudaram nada nestas amostras).

**Causa principal** (prioridade fixada no guião antes da tabela), 40 erros da população (+5 com d1 > `t_abs`, todos de um
grupo fixado à mão, fora do critério):

| causa | erros | regras | o que é |
|---|---|---|---|
| lugar certo de P ainda não era buraco (ou P ainda por pôr) | **19** | `fim_zona` 17, `uma_vizinha` 1, `alta` 1 | P foi proposta em X porque o lugar dela não tinha vizinhas: o molde não a podia propor lá |
| peça certa fora da pool | 6 | sem regra 5 (o grupo G0069 fixado à mão às 00:06), `fim_zona` 1 (P0836, grupo do legado G0074) | o cartão estava necessariamente errado |
| peça certa mal lida (custo ∞ em X) | 4 | `testar_3` 3, `testar_2a` 1 | todas em (14,56): P1013, corte duro das cordas (ver `registo/RESULTADOS.md` §2) |
| P das filas 15–17 | 4 | `fim_zona` 4 | P1001 ×2, P1095 ×2: céu entre picos a competir no céu de cima |
| P era a 1.ª no seu próprio lugar (afetação) | 4 | `fim_zona` 4 | o lugar dela era buraco mas a afetação conjunta mandou-a para X |
| quase-empate | 1 | `fim_zona` | margem 1,01 |
| outro | 2 | `fim_zona` | P0989 (o seu lugar era buraco, P fora do top-3 lá); P1029 em (14,14): o lugar dela, (8,17), tinha custo ∞ (a mesma peça mal lida do registo) |

- **Rotação: 0 erros** (nenhuma previsão no lugar certo com a rotação errada).
- **Lugares repetidos:** (14,56) ×4, (7,38) ×3, (13,27) ×3, (8,41), (10,50), (10,52), (13,47) ×2: 18 dos 40 erros
  estão em 7 lugares (rejeições seguidas no mesmo lugar).
- **Peças repetidas:** P1001 ×3, P1095 ×2, P1107 ×2, P0913 ×2.
- **O que os sinais diziam:** os erros já estavam quase todos no fundo da margem (33 dos 40 abaixo do percentil 20 da
  margem; 34 dos 38 com ΔL abaixo do percentil 20 do ΔL). Mediana da ordem percentual dos erros (baixa = o sinal
  desconfiava): margem 0,07–0,12 em todas as causas; ΔL 0,05–0,16; combinação 0,05–0,11. O ΔL acrescenta sobretudo em
  três erros com margem «segura»: (11,22) P0975 `uma_vizinha` (margem no percentil 0,74, ΔL 0,01), (15,21) P1076 `alta`
  (0,68 → 0,04) e (15,44) P0919 (0,47 → 0,05). Falha onde a peça certa não está na pool: (14,8) P1293 com ΔL no
  percentil 1,00.
- **Onde o ΔL separa melhor do que a margem (só informação, não é critério):** nas 286 amostras com ΔL, os 20 cartões com
  pior sinal têm 14 erros pela margem, 19 pelo ΔL, 20 pela combinação; só no `fim_zona` (77 com ΔL, 28 erros) os 20 piores
  têm 13 erros pela margem e 19 pelo ΔL (AUC 0,929 contra 0,784, diferença +0,145 [+0,007; +0,272]). No `fim_zona` a
  margem varia pouco (o modo é feito de margens baixas), por isso discrimina mal, e o ΔL é o que sobra.
- **Porque nenhum sinal à volta de X resolve a causa principal:** em 19 erros a peça proposta pertence a um lugar a
  2–35 células (mediana ≈ 10) que ainda não tinha vizinhas; em 6 a peça certa não estava na pool; em 4 estava mal lida.
  Olhar para as células à volta de X diz «isto encaixa mal» (e diz bem), mas não diz «esta peça é de outro sítio» nem
  «a peça certa ainda não está cá».

Tabela completa (ordem percentual dos sinais: baixa = desconfiava; «T em X» = posição e custo da peça certa no lugar no
estado da previsão):

| hora | lugar | origem | regra | m | margem | P (prevista) | T (ficou) | T em X | lugar final de P | causa | margem | ΔL | comb |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01:51 | (14,56) | rejeicao | testar_3 | 3 | 1.18 | P1199 | P1013 | ∞ | (11,39) sem vizinhas | peça certa com custo ∞ (mal lida) | 0.17 | 0.64 | 0.36 |
| 01:57 | (14,56) | rejeicao | testar_3 | 3 | 1.01 | P1223 | P1013 | ∞ | (9,29) sem vizinhas | peça certa com custo ∞ (mal lida) | 0.02 | 0.16 | 0.06 |
| 01:58 | (14,56) | rejeicao | testar_3 | 3 | 1.01 | P1322 | P1013 | ∞ | (11,47) sem vizinhas | peça certa com custo ∞ (mal lida) | 0.02 | 0.06 | 0.02 |
| 22:02 | (7,38) | rejeicao | fim_zona | 1 | 1.05 | P1440 | P1412 | 4.ª (0.90) | (9,51) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.07 | 0.03 | 0.03 |
| 22:05 | (7,38) | rejeicao | fim_zona | 1 | 1.02 | P1060 | P1412 | 3.ª (0.90) | (12,35) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.03 | 0.05 | 0.02 |
| 22:06 | (7,38) | rejeicao | fim_zona | 1 | 1.03 | P1107 | P1412 | 2.ª (0.90) | (13,26) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.04 | 0.11 | 0.05 |
| 22:07 | (7,35) | rejeicao | fim_zona | 1 | 1.00 | P1043 | P1038 | 7.ª (1.17) | (11,23) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.01 | 0.09 | 0.03 |
| 22:09 | (10,16) | rejeicao | fim_zona | 1 | 1.16 | P0989 | P1379 | 3.ª (1.09) | (9,26) buraco, P fora do top-3 | outro | 0.15 | 0.15 | 0.12 |
| 22:10 | (7,28) | rejeicao | fim_zona | 1 | 1.06 | P1001 | P0910 | 3.ª (1.20) | (15,40) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.08 | 0.10 | 0.07 |
| 22:14 | (8,41) | rejeicao | fim_zona | 1 | 1.26 | P1390 | P1121 | 69.ª (2.03) | (7,40) buraco, P 1.ª | P era a 1.ª no seu lugar (afetação) | 0.26 | 0.08 | 0.13 |
| 22:17 | (8,40) | rejeicao | fim_zona | 1 | 1.15 | P1381 | P1087 | 2.ª (0.89) | (11,33) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.15 | 0.37 | 0.18 |
| 22:18 | (10,23) | rejeicao | fim_zona | 1 | 1.11 | P1375 | P1243 | 2.ª (1.10) | (10,26) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.11 | 0.06 | 0.06 |
| 22:19 | (10,50) | rejeicao | fim_zona | 1 | 1.06 | P1411 | P1233 | 3.ª (0.96) | (8,30) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.08 | 0.03 | 0.04 |
| 22:19 | (10,50) | rejeicao | fim_zona | 1 | 1.18 | P1388 | P1233 | 2.ª (0.96) | (10,44) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.17 | 0.13 | 0.12 |
| 22:20 | (10,17) | rejeicao | fim_zona | 1 | 1.04 | P1432 | P0184 | 4.ª (1.22) | por pôr | lugar de P sem vizinhas / P por pôr | 0.06 | 0.04 | 0.04 |
| 22:22 | (14,6) | rejeicao | fim_zona | 1 | 1.00 | P1389 | P1034 | 3.ª (0.99) | (8,35) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.00 | 0.10 | 0.03 |
| 23:05 | (8,41) | rejeicao | fim_zona | 1 | 1.00 | P1469 | P1121 | 37.ª (2.03) | (11,22) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.01 | 0.03 | 0.01 |
| 23:07 | (13,27) | rejeicao | fim_zona | 1 | 1.01 | P0973 | P1084 | 21.ª (1.38) | (9,44) buraco, P 3.ª | quase-empate | 0.02 | 0.07 | 0.02 |
| 23:09 | (8,31) | rejeicao | fim_zona | 2 | 1.18 | P1095 | P1359 | 2.ª (1.59) | (15,39) buraco, P 1.ª | P das filas 15–17 | 0.17 | 0.23 | 0.15 |
| 23:11 | (12,49) | rejeicao | fim_zona | 1 | 1.05 | P1091 | P1228 | 7.ª (1.06) | (9,45) buraco, P 1.ª | P era a 1.ª no seu lugar (afetação) | 0.07 | 0.18 | 0.09 |
| 23:11 | (10,52) | rejeicao | fim_zona | 1 | 1.02 | P1107 | P1167 | 32.ª (1.61) | (13,26) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.03 | 0.05 | 0.01 |
| 23:24 | (13,27) | rejeicao | fim_zona | 1 | 1.13 | P1231 | P1084 | 17.ª (1.38) | (9,28) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.12 | 0.04 | 0.06 |
| 23:27 | (14,8) | rejeicao | fim_zona | 2 | 1.03 | P1293 | P0836 | fora da pool | (12,23) sem vizinhas | peça certa fora da pool | 0.04 | 1.00 | 0.51 |
| 23:31 | (11,22) | rejeicao | uma_vizinha | 1 | 1.63 | P0975 | P1469 | 4.ª (1.07) | (11,26) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.74 | 0.01 | 0.30 |
| 23:32 | (9,44) | rejeicao | fim_zona | 1 | 1.04 | P1001 | P0973 | 2.ª (0.95) | (15,40) buraco, P 1.ª | P das filas 15–17 | 0.06 | 0.15 | 0.07 |
| 23:33 | (10,43) | rejeicao | fim_zona | 2 | 1.19 | P1001 | P1207 | 3.ª (1.19) | (15,40) buraco, P 1.ª | P das filas 15–17 | 0.18 | — | — |
| 23:34 | (14,49) | rejeicao | fim_zona | 1 | 1.01 | P0979 | P1277 | 11.ª (1.39) | por pôr | lugar de P sem vizinhas / P por pôr | 0.02 | 0.01 | 0.00 |
| 23:35 | (10,52) | grupo | fim_zona | 1 | 1.07 | P1302 | P1167 | 24.ª (1.61) | (11,46) buraco, P 1.ª | P era a 1.ª no seu lugar (afetação) | 0.09 | 0.02 | 0.04 |
| 23:36 | (13,27) | rejeicao | fim_zona | 1 | 1.04 | P1053 | P1084 | 13.ª (1.38) | (12,47) buraco, P 1.ª | P era a 1.ª no seu lugar (afetação) | 0.05 | 0.07 | 0.05 |
| 23:37 | (13,47) | rejeicao | fim_zona | 1 | 1.04 | P1095 | P0952 | 7.ª (1.15) | (15,39) buraco, P 1.ª | P das filas 15–17 | 0.05 | 0.01 | 0.01 |
| 23:40 | (14,27) | rejeicao | fim_zona | 1 | 1.04 | P1137 | P1264 | 2.ª (1.29) | (13,24) sem vizinhas | lugar de P sem vizinhas / P por pôr | 0.05 | 0.18 | 0.08 |
| 23:45 | (13,47) | rejeicao | fim_zona | 1 | 1.08 | P0913 | P0952 | 3.ª (1.15) | por pôr | lugar de P sem vizinhas / P por pôr | 0.09 | 0.13 | 0.08 |
| 23:50 | (14,56) | rejeicao | testar_2a | 4 | 1.45 | P0969 | P1013 | ∞ | por pôr | peça certa com custo ∞ (mal lida) | 0.53 | — | — |
| 23:58 | (14,14) | rejeicao | fim_zona | 2 | 1.21 | P1029 | — | — | (8,17) buraco, P fora do top-3 | outro | 0.21 | 0.00 | 0.09 |
| 23:59 | (15,21) | rejeicao | alta | 2 | 1.57 | P1076 | — | — | por pôr | lugar de P sem vizinhas / P por pôr | 0.68 | 0.04 | 0.27 |
| 00:06 | (15,44) | grupo | sem | 1 | 1.41 | P0919 | P0857 | fora da pool | por pôr | peça certa fora da pool | 0.47 | 0.05 | 0.18 |
| 00:06 | (15,45) | grupo | sem | 1 | 1.23 | P1447 | P0858 | fora da pool | por pôr | peça certa fora da pool | 0.22 | 0.06 | 0.11 |
| 00:06 | (15,46) | grupo | sem | 1 | 1.10 | P0913 | P0859 | fora da pool | por pôr | peça certa fora da pool | 0.10 | 0.19 | 0.11 |
| 00:06 | (15,47) | grupo | sem | 1 | 1.11 | P0972 | P0860 | fora da pool | por pôr | peça certa fora da pool | 0.10 | 0.02 | 0.05 |
| 00:06 | (15,48) | grupo | sem | 2 | 1.07 | P1009 | P0861 | fora da pool | (15,43) buraco, P 1.ª | peça certa fora da pool | 0.09 | 0.20 | 0.10 |


**Figuras (vistas)** — em cada uma: arte das 3 × 3 células, vizinhas do estado + a prevista, vizinhas + a que ficou
(peças pelo centro do contorno, vista aproximada):

- `fig/erro_3882_14_56.png` — (14,56) `testar_3`, 3.ª rejeição seguida: as vizinhas estão certas, a peça certa P1013 tem
  custo ∞ (lado S corta nas cordas); margem e ΔL já estavam no fundo (0,02 / 0,06).
- `fig/erro_4013_7_38.png` — (7,38) `fim_zona`, m = 1, margem 1,05: P1440 é de (9,51), lugar ainda sem vizinhas; a certa
  (P1412) estava em 4.º. Visto: a arte tem uma faixa rosada e P1412 é rosada, P1440 amarela pálida (a cor teria ajudado;
  não medido aqui).
- `fig/erro_4660_9_44.png` — (9,44) `fim_zona`, m = 1, margem 1,04: P1001 é de (15,40) (filas 15–17), onde era a 1.ª; a
  certa P0973 em 2.º.
- `fig/erro_4645_11_22.png` — (11,22) `uma_vizinha`, margem 1,63 (percentil 0,74: parecia seguro): ΔL no percentil 0,01
  desconfiava; P0975 é de (11,26), sem vizinhas nesse momento.
- `fig/erro_4916_14_14.png` — (14,14) `fim_zona` m = 2: P1029 proposta aqui porque no seu lugar (8,17), com 4 vizinhas,
  tinha custo ∞ (mal lida); ΔL e cadeia no percentil 0,00.

### 2. Olhar mais longe: propagação limitada (`propagar.py`, `propagar.json`; critério C2 commitado em `095f770`)

353 amostras (40 erros), estados refeitos do prefixo do log. Cobertura da propagação: em 88 das 353 a propagação pôs pelo
menos uma peça em memória, em **35 o buraco ganhou um lado** (nas outras mP = margem); P nunca foi usada noutro lugar; ΔT
definido nas 353.

| sinal (X = 1,5, N = 4) | (a) sinal − margem | (a) comb(margem, S) − margem | (b) comb(margem, S) − comb(margem, ΔL) | (c) tempo por estado (mediana / p90 / máx.) | veredicto |
|---|---|---|---|---|---|
| mP (margem depois de preencher à volta) | +0,009 [+0,002; +0,020] ✔ | +0,007 [+0,001; +0,016] ✔ | **−0,051 [−0,099; +0,001] ✘** | 0,08 / 0,12 / 0,14 s ✔ | **não vale a pena** |
| ΔT (custo total, P contra a 2.ª) | −0,156 [−0,220; −0,088] ✘ | −0,028 [−0,058; +0,001] ✘ | −0,079 [−0,128; −0,027] ✘ | 0,21 / 0,26 / 0,33 s ✔ | **não vale a pena** |

(Referência na mesma população: ΔL − margem +0,022 [−0,066; +0,105]; comb(margem, ΔL) − margem +0,059 [+0,006; +0,110].
Tempos em 40 estados espaçados, 86–142 buracos por estado (mediana 131), ctx quente, pool = união das pools (maior do que
a do servidor: os tempos são por excesso).)

**Só informação (grelha, multiplicidade não corrigida):** nenhuma das 9 combinações X ∈ {1,3; 1,5; 2,0} × N ∈ {2, 4, 8}
bate a combinação margem + ΔL: mP fica entre 0,000 e +0,038 acima da margem (melhor X = 1,3, N = 8: +0,038 [+0,009;
+0,077]) e sempre −0,029 a −0,059 abaixo de comb(margem, ΔL); ΔT fica sempre abaixo da margem (−0,03 a −0,27). Com X = 2,0
a propagação quase nunca dá um lado a H (mP = margem). Bootstrap por lugar em vez de por estado: as mesmas conclusões
(mP +0,009 [+0,003; +0,018]; ΔT −0,156 [−0,223; −0,084]; comb(margem, ΔL) +0,059 [+0,009; +0,114]). Só no `fim_zona`:
mP +0,035 [+0,002; +0,080], ΔT −0,126, ΔL +0,145 [+0,007; +0,272].

**Porquê não vale a pena:** (1) a propagação só muda o buraco quando uma célula vizinha dele tem margem ≥ X **sem**
depender dele, o que é raro (35/353) e só tocou 3 dos 40 erros (os outros 37 ficaram sem lado novo: mP = margem); (2) as causas dos erros
estão fora do alcance de uma propagação local (peça de um lugar sem vizinhas, peça certa fora da pool ou mal lida); (3)
o «custo total» com hipótese mistura o custo de peças que não dependem da hipótese e o ruído de caminhos de propagação
diferentes, e sai pior do que a própria margem. A profundidade 3 não foi medida (critério): a 2 já não acrescentava
nada sobre a 1. O que separa melhor continua a ser o **fecho de ciclo de profundidade 1** combinado com a margem.

### 3. Quantos erros faltam para decidir a combinação margem + ciclo (`potencia.py`, `potencia.json`)

Dados do critério: 286 linhas, 270 estados, **38 erros em só 28 lugares**; por regra `fim_zona` 28, sem regra 5,
`testar_3` 3, `alta` 1, `uma_vizinha` 1; por origem rejeição 32, grupo 6 [V].

- **Semente:** 20 sementes (20261201 … +19), limite inferior **sempre > 0** (+0,002 a +0,007) [V]. O «pronto» não é sorte
  da semente; é a amostra que está no limite.
- **Bootstrap por lugar** (rejeições seguidas no mesmo lugar contam como um cacho; só informação): +0,059 [+0,009;
  +0,114] — não fica pior [V].
- **Potência (simulação, efeito verdadeiro = o observado, otimista):**

| dados | estados | erros (mediana) | fração das repetições que passa |
|---|---|---|---|
| hoje (k = 1) | 270 | 37 | 0,69 |
| k = 1,5 | 405 | 57 | **0,80** |
| k = 2 | 540 | 76 | 0,88 |
| k = 3 | 810 | 115 | 0,955 |
| k = 4 | 1080 | 148 | 0,985 |

- **Aproximação normal** (EP de hoje 0,026): com o efeito observado (+0,059) chegam ≈ **60 erros** para 80 % de potência
  (bate com a simulação); se o efeito verdadeiro for metade (+0,029, o mais provável depois de uma seleção «no limite»),
  são precisos ≈ **240 erros** (hoje 38; com 4× os erros a potência ainda é 0,60).
- **Vale a pena esperar pela próxima zona? Não.** (1) O critério já diz «pronto»: mais erros só confirmam (≈ 20 a mais
  para ficar folgado se o efeito for o de hoje), não mudam a decisão de princípio. (2) Os erros de hoje vêm quase todos
  de uma noite e de um regime (`fim_zona`, m = 1, margem < 1,30): fora dele a precisão é 0,99+ (`alta` 1 erro em 118),
  por isso na próxima zona (sem `dE_p90`: só `alta`) os erros chegam ao ritmo de ≈ 1 em 250 cartões — 20 erros a mais
  são milhares de peças. (3) Erros de outra zona mediriam outra coisa (outra mistura de regras), e o critério junta
  tudo numa AUC só. O que os dados sustentam é estreito: **no `fim_zona`, o ΔL separa muito melhor do que a margem**
  (secção 1; só informação). A decisão útil é sobre esse uso concreto (por exemplo esconder ou pôr no fim os cartões
  `fim_zona` com pior ΔL), com um contador próprio e medido prospetivamente, e não «ligar a combinação» em geral.

## Para APRENDIDO.md

- Quase metade dos erros da noite não eram «a peça errada no lugar certo»: eram peças de lugares que ainda não tinham
  peças ao lado, e noutros a peça certa ainda não estava digitalizada ou estava mal lida. Olhar mais longe à volta do
  lugar não apanha nada disto.
- Olhar uma casa à frente (se as peças à volta ainda encaixariam com esta peça posta) ajuda, sobretudo no «fim do céu»,
  onde as sugestões são todas parecidas e a diferença para a 2.ª peça já não diz muito.
- Olhar mais longe (preencher em memória várias peças à volta e somar) não ajudou e às vezes piorou: o que se acrescenta
  é sobretudo ruído de peças que não dependem da escolha.
- Os erros chegam em cachos (várias recusas no mesmo lugar, numa só noite), por isso as contas parecem mais seguras do
  que são: decidir sobre um uso concreto e medi-lo na mesa, não sobre uma média de tudo.
- Antes de inventar sinais mais espertos, as maiores fontes de erro são de informação: lugares ainda sem vizinhas,
  peças por digitalizar e peças mal lidas.

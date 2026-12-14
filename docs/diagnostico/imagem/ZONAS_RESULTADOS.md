# Teste de imagem por zona (montanha e vale) — resultados (2026-12-06)

_Critérios fixados antes em `ZONAS_CRITERIOS.md` (mesmo commit, escritos antes de correr). Scripts:
`tools/diagnostico/imagem/zonas_rank.py` (discriminação, 1100 s) e `zonas_efeito.py` (efeito na lista). Dados:
`zonas_rank.json`, `zonas_efeito.json`. Tudo numa **cópia** de `projects/alpes` com os ativos refeitos por
`render.rebuild_stale` (40 folhas; 11 eventos `piece_resegmented` motivo `manual`, os contornos manuais lidos como o código
os lê hoje; 0 silhuetas automáticas diferentes fora de P0198/P0754). Etiquetas: **[V]** verificado (n, Wilson 95 %),
**[NT]** não testado, **[F]** testado e falhou._

## 1. Discriminação (critérios 1–2)

`pct` = fração das células da mesma zona (com arte, fora da vizinhança 3×3) onde a peça fica pelo menos tão bem como na
sua. Positivos = peças colocadas (céu e relva: amostra de 120, só controlo; montanha e vale: todas).

| zona | n pos | AUC N1 V1 | AUC N1 V2 (desfocado) | AUC N1 V3 (só cor média) | AUC N2 V1 | posto mediano da própria (V1) |
|---|---|---|---|---|---|---|
| céu | 120 | 0,989 | 0,989 | 0,972 | 0,991 | 0,2 % |
| montanha | 67 | **0,994** | 0,989 | 0,955 | 0,977 | 0 % |
| vale | 26 | **0,998** | 0,993 | 0,965 | 0,995 | 0 % |
| relva | 90 | 0,999 | 0,994 | 0,857 | 0,998 | 0 % |

- Critério 1 (AUC ≥ 0,95 na montanha e no vale) **cumprido [V]**. Critério 2: **V1** (o `cell_scores` que já existe: cor
  e textura píxel a píxel) é a melhor em S_T nas duas zonas; o desfoque não ajuda. A cor média sozinha (V3) perde muito
  na relva (0,86): **é a textura que discrimina**, não a cor. É o contrário do que se receava para a montanha: a textura
  ajuda o teste por posto, só estragava o limiar absoluto.
- Sem pose (mínimo das 4 rotações em todas as células): AUC 0,991 (montanha) e 0,997 (vale).

## 2. Ponto de operação e validação (critérios 3–5), V1

| zona | q escolhido (S_T) | cobertura S_T | cobertura S_V | falsos N1 S_V | falsos N2 S_V |
|---|---|---|---|---|---|
| montanha | **0,02** | 30/33 = 91 % | 33/34 = 97 % (85–99) | 1,8 % (0,8–4,2) | **9,6 % (6,6–13,6)** |
| vale | **0,02** | 13/13 = 100 % | 13/13 = 100 % (77–100) | 3,8 % (1,5–9,5) | 6,7 % (3,3–13,3) |

- Montanha: passa o critério 4 (cobertura ≥ 80 %, N1 ≤ 2q = 4 %, N2 ≤ 10 %) **[V, mas N2 no limite]**. Vale: passa nos
  pontos, mas n = 13 em S_V < 20 → **[NT]** (critério 5).
- **Onde está a fraqueza (N2):** dos 67 positivos da «montanha», **47 são das filas 15–17** (o céu entre os picos), só 20
  são montanha a sério (18–27). Por fila: N2 a q = 0,02 é **10,1 % nas filas 15–17** e **2,5 % nas 18–27** (AUC N2
  0,968 contra 0,993). O teste é mais fraco exatamente no céu entre os picos (peças lisas e parecidas entre si) e forte
  na montanha com textura. As zonas por faixas de filas misturam as duas coisas: é um ponto cego do perfil.
- N2 > q é esperado: N2 são peças da mesma zona, de cor parecida; o teste confirma cor e textura, não identidade. No molde
  do buraco a forma já escolheu a peça; a imagem é um segundo filtro.

## 3. Efeito na lista (critério 7; `zonas_efeito.py`, mesma cópia, 184 buracos, 31 soltas)

- **0 mudanças fora da montanha e do vale**: todas as outras sugestões (buraco, peça atribuída) iguais [V].
- 30 buracos da montanha/vale onde uma regra do céu mostraria cartão foram testados: **16 passam** → cartões novos
  `imagem_zona`; **14 não passam** e continuam sem cartão.
- Os 16 cartões novos são **todos nas filas 15–17** (céu entre os picos): 10 que seriam «1 vizinha», 4 «a testar · só
  uma peça ao lado» e 2 «a testar · m = 2». Uma peça (P0929) é a 1.ª em dois buracos; a afetação dá-a a (16,31).
- Os 14 que não passam são quase todos peças de céu propostas para a coluna 2 ou 63 do vale e da montanha (P1392 em
  (40,63): posto 100 %; P1012 em (17,2): 86 %): exatamente o «céu no vale» que o Tiago recusou a 2026-12-02. O teste
  trava-os [V nestes casos, pela cor; sem resposta na mesa].
- Na montanha a sério e no vale **não há cartões** porque **quase não há peças soltas de lá digitalizadas** (31 soltas no
  total). O limite agora é a digitalização, não a imagem.
- Custo: o 2.º `rank_all` (tiras já calculadas) 11 s com os 30 testes; ≈ 0,3 s por teste a frio, guardado em memória
  por (peça, contorno, pose, célula).

## 4. O que ficou ligado

- `projects/alpes/puzzle.json`: `rank_q` 0,02, `rank_estado` `a_testar` na montanha e no vale. As chaves `rank_*` não
  entram na chave das caches do encaixe (`profile.without_fit_neutral`): ligar não refaz tiras nem lados [V].
- Estado `a_testar`: o cartão é sempre «a confirmar», regra própria (`imagem_zona`, contador e pausa própria a 8 falhas
  em 20); as gémeas nunca passam a `aceite` por isto. Estado `calibrada` (só depois da mesa): as regras do céu valem lá,
  sempre com a peça a passar o teste; as gémeas podem ser `aceite`.

## 5. Plano de calibração na mesa

1. Cada «Encaixa» / «Não encaixa» num cartão `imagem_zona` é uma etiqueta; as desfeitas não contam;
   `python -m src.fit --relatorio` mostra-as por zona com Wilson e o veredicto (`fit.zone_rank_report`).
2. **Calibrar** uma zona com **n ≥ 30 respostas e Wilson inferior ≥ 0,80** (29/30, 37/40, 46/50; recomenda-se juntar 40).
   **Desligar** com n ≥ 30 e Wilson inferior < 0,65 (≤ 24/30, ≤ 32/40) e medir porquê.
3. Hoje os 16 cartões são do céu entre os picos: contam para a «montanha», mas dizem pouco da montanha com textura.
   Para calibrar a montanha a sério e o vale é preciso **digitalizar sacos de peças dessas zonas** (pelo menos ≈ 60–80
   peças por zona, para haver ≈ 30 lugares com vizinha montada e peça certa presente).
4. Recomendação (decisão do Tiago, não feita): separar as filas 15–17 numa zona própria («céu entre os picos») para as
   respostas de lá não decidirem a montanha; o teste por posto é igual, só os contadores se separam.

## 6. Não feito

- Lugar provável dos grupos soltos e traço «imagem» do cartão ainda só olham para o `dE_p90` (zona calibrada) [NT].
- Relva: o teste discrimina tão bem como na montanha (AUC 0,999), mas não foi ligado (fora do pedido).

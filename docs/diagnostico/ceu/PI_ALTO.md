# Ronda 2026-11-28: grupos sem lugar, montanha à volta de (15,59), π do céu (só medição)

Medido numa cópia de `projects/alpes` (`tools/diagnostico/gui/guarda.py`, `copytree` para `%TEMP%/ppf_r1128`), depois do `same_as` P0395 → P0021 (`7ba6146`). Nenhuma regra mudou; `projects/alpes/log.jsonl` com o mesmo sha1 antes e depois das medições [V]. Estado: 1433 peças, 699 colocadas, 524 no pool, 203 buracos (78 no céu), calibração `t_abs` 2,6656, `margin_min` 1,5.

Guiões (raiz do repo, `PYTHONPATH=.`): `tools/diagnostico/ceu/r1128_grupos.py` (a), `r1128_rank.py` (ranking inteiro de todos os buracos, 3,8 s com a cache copiada), `r1128_pagina.py` (páginas b e d), `r1128_pi.py` (c, 96 s). Números em `docs/diagnostico/ceu/r1128/{grupos,pi}.json`. Rótulos: [V] verificado com número, [NT] não testado, [F] testado e falha.

## 0. Resposta curta

1. **Grupos soltos (31):** nenhum tem lugar provável porque a imagem do legado quase não distingue lugares: 16 grupos têm margem 1,00–1,42 (< 1,5), 8 têm os 3 candidatos guardados todos ocupados, 4 perdem a margem por uma regra (o concorrente que a definiu ficou ocupado e não sobra alternativa: G0071 e G0080 tinham 1,91 e 1,64), 2 estão na montanha (sem imagem calibrada), 1 tem uma peça impossível [V].
2. **Montanha à volta de (15,59):** 7 lugares vazios a ≤ 2 células. Nenhum chega a sugestão: 5 têm só 1 vizinha e margem 1,03–1,26 (regra: 1 vizinha nunca dá «alta» e «média» com 1 vizinha não aparece na GUI nova), (13,60) é «média» (P0127, margem 1,69) e não aparece pela mesma razão, (13,61) e (14,59) têm 2 vizinhas e margem 1,17/1,11 [V]. As mesmas 3 peças castanhas (P1056 saco 5 nº 23, P1041 saco 5 nº 8, P1415 saco 9 nº 82) ganham em quase todos: peças genéricas, sem discriminação. Página: `docs/diagnostico/montanha/M15_59/index.html`.
3. **π do céu é alto** [V como estimativa, NT fisicamente]: com o modelo de mistura certo (§3), π = **0,73** [0,53; 0,89] nos 59 buracos do céu de 1 vizinha (0,68 se o «presente» for só de peças de lotes, 0,78 só legado). O CEU.md subestimou π porque comparou os buracos reais com o leave-one-out de **todas** as colocadas (2/3 do legado, margem mediana 3,4); as peças digitalizadas em lotes dão naturalmente margem mediana **1,36** com 1 vizinha e 524 soltas, quase a dos buracos reais (1,27).
4. **Hipóteses separadas** [V]: (i) **forma/tiras das peças dos lotes**: é o efeito principal (top-1 0,85 contra 0,98; P(margem ≥ 1,5 | presente) 0,31 contra 0,66); (ii) **uma vizinha não chega com ~500 soltas**: verdadeiro e cresce com o pool (margem mediana 1,73 com 60 soltas, 1,36 com 524); (iii) **duplicados não marcados**: desprezáveis (2 pares em 524; nenhum buraco com 1.ª e 2.ª de forma igual); (iv) **zona errada**: desprezável no céu (175 de 177 candidatas top-3 têm cor de céu), com a ressalva de o classificador ter só 30 colocadas de montanha.
5. **Opção (b) do CEU.md com π alto:** precisão top-1 0,99 (π 0,75) a 0,999 (π 0,95) [NT fisicamente]; mostra ≈ 15 dos 59 buracos hoje. Top-3 em **todas** as células de 1 vizinha: a certa no top-3 em 0,70 / 0,80 / 0,89 (π 0,75 / 0,85 / 0,95; peças de lotes) — no limiar do critério de 80 %.
6. **Página para medir π:** `docs/diagnostico/ceu/MEDIR_PI/index.html` (15 buracos de 1 vizinha, sorteio estratificado pela margem, semente 1128).

## 1. Grupos soltos: motivo por grupo (a)

Caminho de `grupos.likely_place` + `auto_positions` repetido passo a passo (`r1128_grupos.py`). Contagem [V]: `margem_baixa` 16, `todos_invalidos` 8, `sem_margem` 4, `zona_nao_calibrada` 2, `impossivel_antes` 1 (31 grupos visíveis; G0033 já não conta: era só P0395).

| grupo | peças | mostrado | motivo |
|---|---|---|---|
| G0049 | 1 | | sem margem: os 2 concorrentes estão colocados (margem guardada 0,87) |
| G0069 | 5 | sim | margem 1,03 |
| G0070 | 4 | sim | margem 1,01 |
| G0071 | 4 | | sem margem: a margem guardada 1,91 em (17,35) perde-se porque os concorrentes estão sob outro grupo |
| G0072 | 3 | | margem 1,01 |
| G0073 | 2 | | margem 1,32 |
| G0074 | 2 | | margem 1,07 |
| G0076 | 2 | sim | os 3 candidatos sob outro grupo |
| G0078 | 1 | | sem margem (concorrente colocado) |
| G0079 | 1 | | os 3 candidatos colocados |
| G0080 | 8 | sim | sem margem: 1,64 em (17,25), concorrentes colocados / sob outro grupo |
| G0081 | 7 | sim | margem 1,02 |
| G0082 | 4 | | margem 1,00 |
| G0083 | 3 | | margem 1,00 (recalculada 1,08) |
| G0084 | 2 | sim | os 3 candidatos colocados ou sob outro grupo |
| G0085 | 2 | | margem 1,64, mas o lugar (17,31) é montanha, sem imagem calibrada |
| G0086 | 2 | | margem 1,42 |
| G0087 | 2 | | margem 1,06 |
| G0088 | 2 | | margem 1,87, mas o lugar (17,29) é montanha |
| G0089 | 2 | | margem 1,29 |
| G0090 | 1 | | os 3 candidatos colocados |
| G0091 | 1 | | margem 1,08 |
| G0092 | 2 | | margem 1,07 |
| G0093 | 2 | | os 3 candidatos colocados |
| G0094 | 1 | | candidato 1: peça impossível em todas as rotações |
| G0095–G0096, G0098 | 1 | | os 3 candidatos colocados |
| G0097 | 1 | | margem 1,03 |
| G0099 | 1 | | margem 1,14 |
| G0100 | 1 | | margem 1,07 |

Leitura: (1) a margem é só da **imagem** (solve do legado); a forma contra as vizinhas montadas só entra para eliminar (`rotation_check`), nunca para ordenar nem dar margem; (2) os 3 candidatos guardados envelhecem: 8 grupos ficaram sem nenhum lugar livre e o solve não volta a correr; (3) **regra discutível** [V]: quando o concorrente que definiu a margem deixa de ser válido, a margem passa a «nenhuma» em vez de subir (G0071 1,91, G0080 1,64, G0078, G0049).

## 2. Montanha à volta de (15,59) (b)

`(15,59)` está colocada; os vazios com vizinha a ≤ 2 células [V]:

| lugar | vizinhas | confiança | custo 1.ª | margem | 3 melhores (saco · nº) | porque não é sugestão |
|---|---|---|---|---|---|---|
| (13,60) | 1 | média | 0,61 | 1,69 | P0127 (1·34), P1007 (4·49), P0153 (2·10) | 1 vizinha: «média» só na página Buracos da GUI antiga |
| (13,61) | 2 | média | 1,09 | 1,17 | P1297 (8·39), P1002 (4·44), P0910 (3·2) | margem < 1,5 |
| (14,59) | 2 | média | 1,31 | 1,11 | P1223 (7·40), P0153 (2·10), P1188 (7·5) | margem < 1,5 |
| (15,58) | 1 | sem | 1,56 | 1,03 | P1056 (5·23), P1041 (5·8), P0965 (4·7) | margem < 1,5; afetação dá P0965 |
| (16,59) | 1 | sem | 1,41 | 1,26 | P1056 (5·23), P1041 (5·8), P1094 (5·61) | margem < 1,5 |
| (16,60) | 1 | sem | 1,62 | 1,03 | P1415 (9·82), P1062 (5·29), P1049 (5·16) | margem < 1,5; afetação dá P1062 |
| (16,61) | 1 | sem | 1,75 | 1,04 | P1056 (5·23), P1094 (5·61), P1041 (5·8) | margem < 1,5; afetação dá P1094 |

Mais longe na mesma frente: (15,63) tem **3 vizinhas** e custo 3,26 > `t_abs` (peça ausente, ou custos da montanha fora da calibração do céu [NT]). Os custos da 1.ª na montanha (1,4–1,8) são o dobro dos do céu (mediana 0,95 no leave-one-out): a calibração (`t_abs`, erosão) foi feita no céu e a montanha não tem `dE_p90` [V para os números, causa NT]. A página mostra, por lugar, a arte, as vizinhas e as 10 melhores (3 em grande, na pose prevista), para o Tiago apontar as 2–3 peças certas; essa resposta dá a primeira verdade de terreno da montanha.

## 3. π alto: o que separa as hipóteses (c)

Leave-one-out nas 353 colocadas do céu, com cada vizinha sozinha (m = 1, 1207 amostras) e cada par (m = 2, 1536), pool = 524 soltas + a peça («presente») ou só as soltas («ausente»); `X` = fonte da peça (`log` = digitalizada em lote e colocada; `legado_scan`), `viz` = fonte das vizinhas [V]:

| caso (m = 1) | n | top-1 | P(mostra (b)) | margem mediana | ausente: P(mostra) |
|---|---|---|---|---|---|
| X legado, viz legado | 721 | 0,981 | 0,687 | 3,53 | 0,010 |
| X legado, viz lote | 102 | 0,961 | 0,500 | 2,19 | 0,020 |
| X lote, viz legado | 103 | 0,903 | 0,427 | 1,56 | 0,000 |
| X lote, viz lote | 281 | 0,833 | 0,263 | 1,32 | 0,011 |
| **buracos reais do céu** | 59 | ? | **0,254** | **1,27** | — |

Com m = 2: X lote 0,991 top-1, P(mostra) 0,65; legado 0,997 / 0,80.

**Mistura** (máxima verosimilhança num histograma d1 × margem, buracos reais = π·presente + (1−π)·ausente, IC por razão de verosimilhança) [V como estimativa]:

| buracos | presente de | π | IC 95 % |
|---|---|---|---|
| céu, m = 1 (59) | todas | 0,73 | [0,53; 0,89] |
| céu, m = 1 | lotes | 0,68 | [0,48; 0,86] |
| céu, m = 1 | legado | 0,78 | [0,59; 0,93] |
| céu, m = 2 (13) | todas | 0,26 | [0,03; 0,64] |

O π baixo a m = 2 é esperado: um buraco de 2 vizinhas com a peça no pool dá «alta» e já foi preenchido (o Tiago confirmou 58/58); os que sobram são sobretudo os de peça ausente (viés de sobrevivência, n = 13).

**Tamanho do pool** (m = 1, sub-amostras aleatórias das soltas, 5 repetições) [V]:

| pool | lotes: margem mediana | lotes: P(mostra) presente / ausente | legado: margem mediana |
|---|---|---|---|
| 60 | 1,73 | 0,53 / 0,046 | 4,03 |
| 120 | 1,58 | 0,47 / 0,022 | 3,78 |
| 250 | 1,45 | 0,39 / 0,012 | 3,59 |
| 524 | 1,36 | 0,31 / 0,008 | 3,41 |

**Duplicados** (mesma classe, `free_dist` < 0,40 mm, ΔE do Lab médio < 8; a gémea de uma peça do céu é relva/vale, por isso não entra) [V]: 1 par solta–colocada (P0980 ~ P1113, 0,28 mm: candidato a `same_as`) e 1 solta–solta (P0987 ~ P1110, 0,40 mm); em nenhum dos 59 buracos a 1.ª e a 2.ª têm a mesma forma (distância mediana 2,74 mm).

**Zona** (kNN k = 7 no Lab médio, treinado nas 699 colocadas; leave-one-out: céu 347/353) [V]: 514 soltas com cor de céu e 10 de montanha, contra 543 células vazias no céu; 175 de 177 candidatas top-3 dos buracos do céu têm cor de céu. Se π ≈ 0,7, ~380 das 543 células têm a peça no pool e ~130 das soltas «céu» serão de outra zona (nuvem na montanha): o classificador tem só 30 colocadas de montanha [NT].

**Conclusão:** os buracos reais comportam-se como se a peça faltasse porque o «presente» de referência estava errado (o legado, com vizinha e candidata na mesma folha, dá margens 2,5× maiores). Com o «presente» das peças de lotes, os buracos reais são compatíveis com π ≈ 0,7 (0,5–0,9). O que limita as sugestões no céu é **a margem das peças de lotes com 1 vizinha**, que cai com o tamanho do pool, e não a falta das peças. Ressalva [NT]: o «presente lote» vem de peças que foram colocadas, muitas por sugestão do próprio programa; se essas forem as de forma mais limpa, a margem real das que faltam é ainda menor e π é ainda maior.

### 3.1 Precisão das opções com π alto (peças de lotes como «presente»)

| regra | π 0,5 | 0,75 | 0,85 | 0,95 |
|---|---|---|---|---|
| (b) m = 1, margem ≥ 1,5, d1 ≤ `t_abs`: precisão top-1 | 0,975 | 0,992 | 0,996 | 0,999 |
| (b): buracos mostrados por 100 | 16 | 23 | 26 | 29 |
| top-3 em todas as m = 1: a certa está no top-3 | 0,47 | 0,70 | 0,80 | 0,89 |

Hoje (b) mostra 15 dos 59 (25 %), o que é o esperado com π ≈ 0,8. Parâmetros: P(mostra | presente) 0,307, top-1 quando mostra 1,00, P(mostra | ausente) 0,008, top-3 presente 0,94.

## 4. Página para medir π (d)

`docs/diagnostico/ceu/MEDIR_PI/index.html` + `dados.json`: 15 dos 59 buracos do céu de 1 vizinha, um por cada faixa de margem (semente 1128), cada um com a arte, a vizinha e as 3 candidatas (saco · nº, na pose prevista). Leitura: k encaixes em 15 → π ≥ k/15 (a certa pode estar no pool fora do top-3: 6 % dos casos presentes). Com o top-3 presente a 0,94, π ≈ k / (15 × 0,94).

## 5. Propostas (não implementadas)

Técnicas (decisão entre o Claude do Project e o Claude Code; registadas em `privado/decisoes.md`):

1. **Mostrar a «média» de 1 vizinha (margem ≥ 1,5) na GUI nova como «a verificar»**, com o top-3 no painel do lugar: 15 lugares no céu + (13,60) na montanha hoje; precisão prevista ≥ 0,99 com π ≥ 0,75 [NT]. É a opção (b) do CEU.md, agora com π alto.
2. **Painel do lugar vazio com «Peças a experimentar» (top-3) em todos os lugares de 1 vizinha**, rotulado como lista para experimentar e não como sugestão: a certa está lá em 70–89 % dos casos (π 0,75–0,95). Medir no log antes de alargar.
3. **Reduzir o défice das peças de lotes**: com 1 vizinha, lote–lote dá top-1 0,83 e margem 1,32 contra 0,98 e 3,53 no legado–legado. Próximo passo: medir só a forma (sem tiras de imagem) nas mesmas amostras para saber se a perda é da imagem entre folhas (fotometria por folha, M9) ou do recorte [NT].
4. **Grupos soltos — ordenar os lugares também pela forma**: hoje a margem é só a da imagem do legado (~1,0); usar o custo dos lados contra as vizinhas montadas (o mesmo do molde do buraco) para ordenar e dar margem, e voltar a calcular os candidatos quando os 3 guardados ficam ocupados (8 grupos). Escrever candidatos novos é uma escrita no log (`section_candidates_updated`).
5. **Corrigir a regra da margem perdida** (G0071 1,91, G0080 1,64): quando o concorrente que definiu a margem deixa de ser válido, a margem deve ser recalculada entre os que restam ou ficar a guardada, não desaparecer. Mudança pequena em `grupos.likely_place`, mas muda o que se vê: precisa de critério antes.
6. **Montanha**: calibrar `t_abs` e a imagem por zona (os custos da 1.ª são o dobro dos do céu) com as respostas da página (15,59); até lá, nenhuma sugestão automática na montanha.
7. **Afetação conjunta**: nas listas de 1 vizinha não suprimir a 1.ª por a afetação a dar a outro lugar (P1056/P1041 ganham em vários lugares); mostrar a lista e deixar a mesa decidir.
8. **P0980 ~ P1113** (0,28 mm, cor igual): propor ao Tiago confirmar se é a mesma peça (`same_as`, agora com desfazer).

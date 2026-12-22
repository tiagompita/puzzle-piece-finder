# Onde pertence uma peça, só pela imagem (2026-12-22)

Módulos: `src/imagem/locate.py` (`match_measures`, `match_scores_many`), `src/imagem/cores.py`, `src/imagem/localizar.py`. Rótulos: [V] medido, [NT] por
testar, [F] falhou. Dados: cópia de 2026-12-22 do projeto do Tiago (1422 peças postas, 922 soltas, 125 em grupos soltos).

## 1. A pontuação

Antes, a imagem comparava a cor média (ΔE) da peça com a célula. Uma célula de relva parece-se com centenas de outras: o teste só
servia para recusar. Agora comparam-se duas coisas, na arte inteira e nas 4 rotações:

- `r`: a correlação do desenho (os três canais Lab juntos, cada um à volta da sua média), no melhor desvio de ± `JIT` px;
- `d2`: a diferença da cor média e da inclinação da cor (9 medidas), contra o que as peças certas mostram nessa zona.

`pontuação = exp(5 · ((1 − r) + 0,004 · d2 limitado))`. A razão de duas pontuações é uma diferença de desajustes, por isso somam-se
as provas de várias peças (par de gémeas, grupo inteiro).

## 2. As cores do scanner (`cores.json`)

O ficheiro da arte e o puzzle impresso não têm as mesmas cores (a diferença é do tamanho da que há entre duas células do mesmo
prado). `src/imagem/cores.py` aprende-a com as peças já no sítio: por zona, Lab do scanner = quadrática do Lab da arte + quadrática da
posição (mínimos quadrados robustos). `python -m src.imagem.cores --project projects/alpes [--medir]` refaz o ficheiro; não é automático.

Validação cruzada em 5 partes (as peças medidas nunca entram no ajuste) [V]:

| | antes das cores | com as cores |
|---|---|---|
| postas fora do céu no lugar certo | 377 das 379 com margem ≥ 1,10 | 400/400, todas |
| soltas e de grupos com lugar claro (margem ≥ 1,10) | 728 de 913 | 898 de 913 |

**Experiência recusada [F]: a foto da caixa** (`PuzzleOriginal.jpeg`, 8064 px, muito mais pormenor do que a arte de 1600 px). Registada
por homografia + ajuste local, perde: reflexos, desfoque e cor da foto pesam mais do que o pormenor. A arte limpa fica.

## 3. O que passou a usar a imagem

| Uso | Regra | Medido |
|---|---|---|
| Sugestão «pela imagem» (`locate_pieces`, origem `imagem`) | melhor célula livre com margem ≥ `loc_margem`; a forma da gémea posta confirma ou recusa | com pares e gémeas, 845 das 922 soltas têm lugar, 0 células repetidas [V]; na mesa [NT] |
| Par de gémeas soltas (`locate_pair`) | as duas imagens somadas; X e gémea(X) livres | antes, metade dos pares tinha o lugar errado |
| Molde do buraco (`misfits`, `rotations`) | sai quem fica `loc_razao` vezes pior ali do que no melhor lugar livre dele; a rotação é a da imagem | §4 |
| Rotação de uma peça posta sem pose (`picture_theta`) | onde a zona tem `loc_rotacao` | P1620 e P1648 estavam desenhadas rodadas |
| Grupo solto (`group_places`) | soma das imagens, cada peça no seu lugar livre; só o 1.º, margem ≥ `loc_certa` | 66/66 grupos já fixados certos; os 20 grupos do Tiago ficam com lugar; nos 12 com gémeas postas a forma de todas as peças concorda [V] |
| Peça no sítio errado (`misplaced`, suspeita `outro_sitio`) | margem do outro lugar ≥ 2 e 3× pior onde está; a gémea do outro lugar não desmente e a deste não confirma | 1413 postas: 2, ambas com a forma a confirmar o outro lugar |

As duas peças: P2613 (saco 10, nº 63) em (37,62), pertence a (38,35) (forma 0,42 mm lá, 0,71 aqui); P2655 (saco 10, nº 105) em (36,62),
pertence a (39,35) (0,43 mm). Os dois lugares estão livres. Por confirmar na mesa [NT].

Posto da imagem (`src/imagem/imagerank.py`): nenhuma das 400 peças certas tem célula melhor na zona, por isso `rank_q` 0,02 → 0,005 e o limite
para suprimir uma gémea 5 % → 1 %.

## 4. Molde do buraco com a imagem (deixar uma de fora, fora do céu, 464 lugares e 1427 encaixes de uma vizinha)

| | só forma e cor da junta | com a imagem |
|---|---|---|
| lugar inteiro: 1.ª certa | 461 (99,4 %) | 463 (99,8 %) |
| lugar inteiro: cartões errados com a peça certa ausente | 13 | 2 |
| uma vizinha: 1.ª certa | 1374 (96,3 %) | 1418 (99,4 %) |
| uma vizinha: cartões certos / mostrados | 1043 / 1050 | 1114 / 1114 |
| uma vizinha: cartões errados com a peça certa ausente | 60 | 2 |

O limite absoluto do molde passou a ser por zona (`molde_t_abs` 2,60, `molde_t_abs_1` 2,20): o do céu (1,8) deitava fora 4 em 10 encaixes
certos na folhagem. As recusas de antes de 2026-12-22 não pausam uma regra (`fit.PAUSE_SINCE`), mas contam nos totais.

Forma com 2 ou mais vizinhas (`shape_excess`, 0,8 mm / 10): o que um lado falha acima de 0,8 mm paga à parte. Lugares inteiros e todos os
pares de vizinhas de cada lugar (2019 perguntas, fora do céu, peças soltas como rivais):

| | antes | com o excesso da forma |
|---|---|---|
| com a imagem: 1.ª certa | 2017 | 2019 |
| com a imagem: cartões certos / errados | 1903 / 0 | 1895 / 0 |
| com a imagem: cartões com a peça certa ausente | 1 | 0 |
| sem a imagem: 1.ª certa | 1718 | 1819 |
| sem a imagem: cartões certos / errados | 1142 / 3 | 1398 / 4 |
| sem a imagem: cartões com a peça certa ausente | 22 | 103 |
| peças do golden (`tools.verify`, sem imagem): 1.ª certa | 258 de 266 | 265 de 266 |

Onde a imagem fala fica igual; serve para as células sem arte (fila 47). Experimentados também 0,7/5, 0,8/5, 0,9/10 e 1,0/10: com a imagem
são todos iguais a ± 8 cartões.

## 5. Grupos entre peças soltas (às cegas)

`python tools/diagnostico/soltas/cego_grupos.py --base <projeto>`: numa cópia, as 331 peças postas fora do céu e da borda voltam a soltas; o
programa faz a consulta inteira e as sugestões de grupos com um monte de 1332.

| zona | grupos com peças escondidas | forma do grupo certa | peças no lugar de onde saíram |
|---|---|---|---|
| relva | 35 | 35 | 219 de 219 |
| montanha | 11 | 11 | 47 de 47 |
| vale | 3 | 3 | 6 de 6 |

Mais 75 grupos só de peças que nunca estiveram postas (sem verdade). 272 das 331 escondidas entram num grupo. Nos dados reais são 94 grupos
com 597 peças (antes 3 grupos): 53 do vale, 38 da montanha e 3 da relva.

O vale quase não tem peças postas para comparar. A prova aí é a forma, que não entra na escolha do lugar: duas soltas com lugares vizinhos
têm de ter uma saliência virada para uma reentrância, e de encaixar. «Ao acaso» = as mesmas peças e rotações com os lugares trocados na zona.

| zona | juntas entre soltas | saliência contra reentrância | encaixam bem | ao acaso: contra | ao acaso: encaixam |
|---|---|---|---|---|---|
| vale | 608 | 604 | 473 | 244 | 13 |
| montanha | 395 | 392 | 355 | 185 | 19 |
| relva | 20 | 20 | 13 | 8 | 2 |

## 6. O que fica por resolver

- **Céu:** a imagem quase não tem desenho e o ganho é pequeno. Não interessa neste puzzle: o céu está todo montado.
- 77 soltas sem lugar: 48 são da folha má do saco 2 (S0051, recorte antigo inchado; a leitura já está corrigida, é preciso apagar
  e importar de novo) e 29 têm dois lugares parecidos.
- `MATCH_SD` (o que se usa sem `cores.json`) não foi medido de novo.
- Os cartões «pela imagem» ainda não têm nenhuma resposta na mesa.

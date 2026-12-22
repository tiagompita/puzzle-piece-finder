# Extração: comparação Claude × GPT e o que ficou junto

18 de dezembro de 2026 · base `bec2864` · ronda do Claude `e71ff44` · trabalho do GPT: ramo local
`codex/extracao-contraste` no PC do Tiago, sem commit (relatório dele: [`CONTRASTE.md`](CONTRASTE.md)).

Pedido do Tiago: depois de o Claude acabar, verificar o trabalho do GPT, comparar e juntar o que o GPT fez melhor.
Tudo o que está aqui foi medido de novo na nuvem com as ferramentas da ronda do Claude
(`tools/diagnostico/extracao/`), não copiado do relatório do GPT. [V] medido e confirmado · [F] medido e falhou ·
[NT] não testado.

## 1. Resumo

| O quê | Claude (`e71ff44`) | GPT | Junto (este commit) |
|---|---|---|---|
| Peças que mudam nas 57 folhas (contra `bec2864`) | 8 | 10 | **13** |
| Peças do golden que mudam | 0 | 0 | 0 |
| Sacos 2 e 5, verde e laranja | 80 + 82 nos dois | 80 + 82 nos dois | 80 + 82 nos dois |
| Tempo das 10 folhas dos sacos 2 e 5 (uma de cada vez) | 55,9 s (base 54,3 s) | **27,6 s** | como o GPT |
| Dentes / mesma forma nos dois papéis / borda contra as arestas | não resolvido (índice com sombra) | **resolvido numa face à parte** | face do GPT no código, desligada |

O GPT fez melhor em três coisas, todas confirmadas: (1) recupera 5 mordidas médias que o passo «peça inteira» não
apanha; (2) lê uma folha em metade do tempo com os mesmos contornos; (3) construiu uma face sem sombra, à parte do
índice, que cumpre os critérios de forma que a ronda do Claude deu como falhados. O Claude fez melhor em duas: as
peças encostadas / partidas em bocados (o passo do GPT salta os grupos) e a risca da borda medida contra o papel
(o GPT usa um branco absoluto). Ficou tudo junto.

## 2. Contorno do índice (com sombra), 57 folhas

Área do contorno contra `bec2864`, mm². Imagens: `/mnt/project-files/extracao-2026-12-18/claude-gpt.html`.

| Folha | Peça (posição) | Claude | GPT | Junto | Visto na imagem |
|---|---|---:|---:|---:|---|
| saco 2 verde f1 | 4 (n.º 54) | +112,3 | +112,5 | +112,5 | lóbulo escuro de volta |
| saco 2 verde f1 | 27 (n.º 77) | +118,8 | +119,7 | +119,7 | idem |
| saco 2 verde f1 | 21 (n.º 71) | −20,2 | −21,7 | −20,2 | risca branca fora |
| saco 2 verde f1 | 20 | = | +16,9 | +16,9 | canto do encaixe de cima, real |
| saco 5 laranja f1 | 30 (n.º 105) | +69,0 | +69,1 | +69,1 | arte laranja de volta |
| saco 2 laranja f1 | 32 (n.º 82) | = | +12,5 | +12,5 | mordida do lado esquerdo, real |
| saco 1 folha extra | 7 | = | +10,2 | +10,2 | lado direito comido, real |
| saco 1 folha extra | 8 | = | −4,2 | −4,2 | orla da risca branca fora |
| saco 12 f2 | 26 | = | +14,2 | +14,2 | lado direito comido, real |
| saco 11 f2 | 7 | −4,0 | −5,4 | −4,0 | risca |
| saco 11 f2 | 14 | +0,1 | = | +0,1 | |
| saco 12 f1 | 2 | +175,6 | = | +175,6 | duas peças encostadas, mancha partida |
| saco 13 | 38 | +148,2 | = | +148,2 | metade perdida |

As 5 só do GPT são mordidas de 10 a 17 mm² com raio inscrito entre 1,0 e 1,2 mm, abaixo do corte do passo «peça
inteira» (1,2 mm, escolhido para ficar acima da sombra). O passo do GPT (`_full_scan_regions`) usa a máscara de
antes do fecho, fecha cada componente sozinha e exige um só dono, forma válida e 1,0 mm de raio: é mais fino sem
tocar no golden. As 2 só do Claude são casos que o passo do GPT salta de propósito (`is_cluster`, sobreposição
< 0,94). No código junto corre primeiro o do GPT (a seguir às baías) e no fim o «peça inteira».

Critérios 2–5 no índice junto: como nas duas rondas (13 mordidas > 0,5 mm, 41 > 0,3 mm, média 0,534 mm, p95
1,383 mm; RMS entre papéis 0,478 / 0,540 mm, área −11,8 / −14,7 mm²; entalhes verde 1, laranja 5), porque a sombra
continua dentro do contorno. [F], como já estava dito. Todas as folhas do projeto (53): partidas 1, fundidas 2,
sem 4 cantos 4 (base: 3, 2, 7).

## 3. A face sem sombra do GPT (`src/leitura/scan_face.py`)

Duas florestas (`cv2.ml.RTrees`) sobre perfis normais à borda, treinadas com as 133 arestas pintadas (todas em
papel verde), mais três regras à mão: `_printed_patch` (textura de impressão encostada à peça), `_protect_edge`
(empurra a borda para fora em pontas e tinta escura do lado da sombra) e a regra dos entalhes do `vetor`.
Devolve `face_contour` por peça; não toca no índice.

### 3.1 Contra as 133 arestas pintadas (validação cruzada por FOLHA, feita de novo)

Preparação própria (`tools/diagnostico/extracao/face_verificar.py`): treino e teste sobre as silhuetas novas,
5 grupos de folhas inteiras, nenhuma folha da peça testada no treino.

| Saída | > 0,3 mm | > 0,5 mm | Pior mordida | Média | p95 médio | Falta | Sobra |
|---|---:|---:|---:|---:|---:|---:|---:|
| Índice | 41 | 13 | 1,067 mm | 0,532 mm | 1,359 mm | 1,71 mm² | 57,30 mm² |
| Face do GPT | 57 | **2** | 0,558 mm | **0,097 mm** | **0,269 mm** | 3,15 mm² | 7,63 mm² |
| Face sem `_protect_edge` | 71 | 7 | 0,762 mm | 0,093 mm | 0,253 mm | 3,47 mm² | 6,73 mm² |

O relatório do GPT diz 0 mordidas > 0,5 mm com pior 0,491 mm; com outra divisão dos dados dá 2 (P1859 0,56 e
P0844 0,54). A margem dele era 0,009 mm e as constantes do `_protect_edge` foram escolhidas a olhar para estas
mesmas peças (ele próprio o diz). **Critério 2: [F] por pouco (2 em 133); critério 3: [V]** (média ≤ 0,10 e p95
≤ 0,30). Para comparação, o corte aprendido que o desenho usa hoje (`recorte_aprendido`) tem a mesma média
(≈ 0,09 mm) mas 33 mordidas > 0,5 mm na medição do GPT: a face é melhor onde o Tiago se queixa (cor comida).

Ponto fraco: o `_protect_edge` tem ≈ 20 constantes afinadas (limiares absolutos de luminância incluídos) e só
vale 5 das 7 mordidas; sem ele a face é mais simples e mais coerente entre papéis (ver 3.2).

### 3.2 A mesma peça no verde e no laranja (critério 4), emparelhamento do `medir.py`

| Saída | Saco | Pares | RMS mediana / p90 | Área laranja − verde | Entalhes | Sem 4 cantos |
|---|---|---:|---:|---:|---:|---:|
| Índice (junto) | 2 / 5 | 78 / 80 | 0,478 / 0,540 mm | −11,8 / −14,7 mm² | verde 1, laranja 5 | 0 |
| Face do GPT | 2 | 79 | **0,297** / 0,453 mm | −0,6 mm² | 0 | 0 |
| Face do GPT | 5 | 82 | **0,249** / 0,441 mm | +0,1 mm² | 0 | 0 |
| Face sem `_protect_edge` | 2 / 5 | 79 / 82 | 0,273 / 0,240 mm | −0,5 / +0,1 mm² | 0 + 1 | 0 |

**Critérios 4 e 5: [V]** com a face (o saco 2 passa por 0,003 mm). O par que fica de fora no saco 2 é o da n.º 54
verde, no índice e na face (RMS 1,3 mm): não ficou confirmado se é o emparelhamento ou a peça; a face dela tem
um gancho pequeno no cimo, visível na página. A face foi treinada só
no verde e a mistura das duas florestas foi escolhida a olhar para estes pares: no laranja é uma medição
exploratória, falta um lote reservado e arestas pintadas em laranja [NT].

### 3.3 Gémeas (E-sym) com a face, sem as folhas E-sym no treino (131 arestas)

| Forma | Par | Gémea mediana / máx. | Top-1 | Não gémea mais perto (mediana) | Margem mínima |
|---|---|---:|---:|---:|---:|
| Índice | A1 × B2 | 0,304 / 0,465 mm | 20/20 | 0,881 mm | 0,302 mm |
| Índice | A2 × B2 | 0,383 / 0,609 mm | 20/20 | 0,919 mm | 0,285 mm |
| Face | A1 × B2 | **0,189** / 0,281 mm | 20/20 | 0,854 mm | **0,410 mm** |
| Face | A2 × B2 | **0,186** / 0,275 mm | 20/20 | 0,877 mm | **0,435 mm** |

[V] A face separa melhor a gémea das outras (margem mínima +0,11 a +0,15 mm) e a pose rodada deixa de ser pior
do que a mesma pose. É o argumento mais forte para a usar no encaixe; não está ligada (recalibração por fazer).

### 3.4 O que a face ainda não é

- Não está ligada a nada (importação, desenho, sugestões). Não há caminho de treino no produto: os modelos são
  treinados pelos guiões de diagnóstico.
- É um segundo corte aprendido ao lado do `recorte_aprendido`. Ficar com os dois é dívida; o passo certo é a face
  substituir o outro, com decisão do Tiago.
- Peças em contacto ficam com a silhueta do índice como teto; peças `is_cluster` não têm face.

## 4. Tempo

`segmentar.py`, 10 folhas dos sacos 2 e 5 (verde e laranja), uma de cada vez, no contentor: base 54,3 s, Claude
55,9 s, GPT 27,6 s. O ganho vem de quatro otimizações que não mudam nenhum contorno nas 57 folhas (distância Lab
acumulada por canal, textura só nos candidatos, apêndices dentro da caixa, quadriláteros dos cantos filtrados de
uma vez em `shape._find_corners`) e de levantar as peças em 4 fios em `segment_pieces`. [V]

## 5. O que ficou no código junto

- `src/leitura/segmentation.py`: tudo o que o GPT mudou (`_broken_strip`, `_full_scan_regions`, as otimizações, os
  argumentos `full_regions`, `face_models`, `shadow_shifts_mm`) + tudo da ronda do Claude. Ordem em `segment_scan`:
  contactos → baías → regiões perdidas (GPT) → peça inteira (Claude) → marcas → face (só se pedida).
- `src/leitura/shape.py`: otimização dos cantos do GPT.
- `src/leitura/scan_face.py`, `tests/test_scan_contrast.py`, `tools/diagnostico/segmentacao/contraste/`, `CONTRASTE.md`:
  como o GPT os deixou.
- `src/leitura/ingest.py`: marca `regiao_mm2` guardada nas flags da peça.
- `tools/diagnostico/extracao/face_verificar.py`: a verificação independente desta página.

## 6. Decisões para o Tiago

1. Usar a face sem sombra no desenho das peças (em vez do corte aprendido de hoje). Recomendado como passo
   seguinte: é onde se vê «cor cortada», não mexe nas sugestões, e desliga-se num interruptor.
2. Usar a face também no encaixe (gémeas, molde): ganho medido nas gémeas, mas obriga a recalibrar tudo
   (`calibration.buraco`, cordas, limites das gémeas). Só depois de 1 e com um ensaio numa cópia.
3. Pintar 10 a 15 arestas em papel laranja (incluindo 104, 105, 112, 117): sem isso a face no laranja fica [NT]
   contra verdade de terreno.
4. Voltar a ler no projeto as folhas onde o contorno mudou (sacos 1 extra, 11, 12, 13) e reimportar os sacos 2 e 5.

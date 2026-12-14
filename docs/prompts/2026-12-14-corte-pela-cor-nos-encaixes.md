# 2026-12-14 — Recorte mais agressivo nas curvas dos encaixes e dos buracos viradas para a sombra

## Porquê
O Tiago: nas curvas dos encaixes e dos buracos viradas para baixo (para onde a sombra do scanner cai) o recorte apanha preto que não é peça; quer testar um recorte mais agressivo aí.

## Decisões
- A causa está medida: o corte traçado (a silhueta e a silhueta deslocada) é um limite por cima; no pescoço de um encaixe ou na boca de um buraco virados para a sombra fica um bloco quase preto. Só a cor o distingue.
- A cor não distingue a sombra da impressão escura (relva, rocha, árvores): contra as arestas pintadas pelo Tiago, sem restrição comia 3,3 mm² de peça por 1,3 mm² de sombra. Por isso só peças claras e lisas (céu e nuvens).
- Só à volta das curvas dos encaixes e buracos (o pedido), com interruptor no perfil; os cantos da peça ficam presos aos de antes e, se o desenho novo sair estranho, fica o de hoje.
- Só desenho: nunca o índice, o encaixe nem as sugestões. Removido, nunca pintado.

## Prompt verbatim
Mensagem do Tiago de 2026-12-14 13:45 na thread «Atenuar a sombra do scanner em baixo» (/prompt).

## Resultado para o Tiago
**Consegui:** nas peças claras e lisas (céu e nuvens) o tabuleiro tira agora o preto que ficava agarrado às curvas dos encaixes e dos buracos virados para baixo e para a esquerda. Em 6 de cada 10 peças claras há alguma coisa a tirar, e nessas o preto que sobrava cai para cerca de um oitavo.
**Não consegui / ficou por fazer:** nas peças com desenho escuro (relva, rocha, árvores) não mexi: aí o programa não consegue distinguir a sombra da própria imagem e comia peça. Onde o preto sai fica uma fresta por onde se vê o fundo do tabuleiro (não é pintado). Numa ou noutra peça a curva nova fica com uma pequena ondulação.
**Onde verificar:** `src/sombra.py` (`corte_cor`, `cor_aceite`), `src/vetor.py` (`zona_formas`, `cantos_de`), `src/render.py` (`piece_ready`), `docs/diagnostico/sombra_desenho/corte_cor_antes_depois.jpg`, `docs/decisoes.md` (2026-12-14).

## Resultado técnico
- Medição do que sobra hoje (300 colocadas ao acaso, 265 claras): preto quase cinzento (L* < min(28; 0,55 × interior), croma < 22) a ≤ 2 mm da borda desenhada e ligado a ela: média 4,29 mm² por peça clara, mediana 3,0 [V].
- 1.ª tentativa (`shadow_mask` por cima da face) e 2.ª (referência local de L*) contra as 39 arestas pintadas: distância 0,125 → 0,178 / 0,159 mm, «comido» 7,8 → 14,3 / 12,2 mm² [F]: os píxeis cortados eram 1,3 mm² de sombra e 3,3 mm² de peça (impressão escura na borda). Com a porta «interior sem preto» (≤ 1 % de píxeis quase pretos a mais de 2,5 mm da borda) só 2 das 39 passam (P0844, P1064) e nelas o corte tira o que na imagem é preto mas fica por dentro da linha do Tiago (+1,9 e +5,9 mm² «comidos»): contra a linha dele isto conta como pior [F]; pela cor é sombra. Fica o Tiago a decidir pelo que vê.
- `sombra.corte_cor(rgb, face, mmpp, zona)`: núcleo a ≤ 1,6 mm da borda da face, normal para fora nos setores da sombra (35°–235°), L* < min(28; 0,55 × L* da própria peça 1,5–3 mm para dentro), croma < 22, aberto 3 × 3, ligado à borda; sai o que ele separa da face + transição ≤ 0,3 mm; só peças com L* interior ≥ 45 e ≤ 1 % de preto no interior; mantém ≥ 90 % da face. A borda nova entra no `suporte` como vista.
- `vetor.zona_formas` (≤ 2 mm da curva de um encaixe/buraco do vetor de hoje); `vetor.modelo(cantos=)` + `cantos_de`: os cantos e tipos de lado vêm do contorno antes do corte (sem isto 8 de 265 peças mudavam de cantos e saíam deformadas: P0001, P0342, P0770…). `sombra.cor_aceite`: o desenho novo fica se não passar 0,4 mm para fora do de antes nem tirar nada a mais de 2,0 mm da borda; senão o de antes, inteiro.
- Interruptor `calibration.desenho.corte_cor`: `"formas"` (ligado em `projects/alpes`) | `"tudo"` | ausente = como antes; entra na chave do desenho (`("cor", modo, "cor-1")`), fora da chave do fit.
- Resultado nas 265 claras (modo `formas`): mudam 165; nelas o preto 2,66 → 0,34 mm², área tirada média 3,7 mm² (máx. 12,9), nenhuma cresce (máx. +0,32 mm², tolerância do vetor) [V]. Modo `tudo`: 155 mudam, 2,58 → 0,11 mm² (não ligado: mais recusas do `cor_aceite`, ex. P1046).
- Imagens: `docs/diagnostico/sombra_desenho/corte_cor_antes_depois.jpg` (filas 6–9, colunas 20–25), `corte_cor_pecas.jpg`.
- Testes: `tests/test_sombra.py` (+4), `tests/test_vetor.py` (+1); área sem browser 209 passed. Testes com browser e prova da GUI [NT] nesta ronda.
- Por fazer: ondulação da curva em algumas peças (P1046); peças com impressão escura; o 1.º arranque refaz o desenho das peças e as deslocações (≈ 1 min).

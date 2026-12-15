# 2026-12-15 — Corte aprendido: 2.ª ronda de votos e ronda nova só nas zonas onde perdeu

## Porquê
O Tiago acabou a ronda de «Escolher recortes» com o corte aprendido à escolha («Já terminei os testes. Verifique os resultados.»). Comparados os votos, respondeu ao cartão «Ligar o corte aprendido no tabuleiro, e em que peças?» com «Ainda não: melhorar as escuras» (treinar de novo com as correções novas dele e votar outra ronda só de relva e vale; o tabuleiro fica igual).

## Decisões
- O tabuleiro não muda: o corte aprendido continua só como opção de voto.
- Causa procurada antes de mexer. A hipótese «aprendeu sobretudo com peças claras» estava errada: dos 115 exemplos, 39 são escuros, 38 médios e 38 claros, e na validação cruzada o aprendido ganha também nas escuras. O defeito encontrado está no desenho, não no modelo: a regra de mostrar a orla (`render._display_masks`) cortava a peça antes de o corte aprendido entrar, e essas mordidas, sem suporte para o vetor, saíam como entalhes nos lados. Corrigido: com o aprendido ligado, a face aprendida decide sozinha (o alfa do recorte volta ao original).
- `recorte_aprendido.VERSAO` → `aprendido-2`: o modelo do PC deixa de valer e treina-se de novo sozinho, em fundo, na 1.ª abertura de «Escolher recortes» (com as correções novas: 115 exemplos em vez de 100).
- Ronda nova guiada pelos votos, sem nomes de zonas no código: `recortes_voto.nova_ronda` vê as zonas onde o aprendido foi escolhido em menos de metade das peças votadas (mínimo 5 votos) e faz uma ronda de 40 peças só dessas zonas (as da ronda anterior que continuam sem recorte manual + peças novas). Cada voto leva a `ronda`; os de rondas anteriores ficam no ficheiro e deixam de contar para o progresso.

## Prompt verbatim
«Já terminei os testes. Verifique os resultados.» (2026-12-15 01:54) e, no cartão de decisão (01:57): «Ainda não: melhorar as escuras».

## Resultado para o Tiago
**Consegui:** comparei os teus votos (o corte aprendido ganhou 37 contra 11, mas perdeu na relva e no vale); encontrei e corrigi um defeito de desenho que fazia entalhes nos lados de algumas peças com o corte aprendido; o programa volta a aprender com as tuas correções novas e «Escolher recortes» tem uma ronda nova de 40 peças só de relva e vale.
**Não consegui / ficou por fazer:** não sei ainda se isto chega para as peças escuras: só os teus votos o dizem. Ficam pequenos defeitos (um entalhe num lado liso, uma ponta num canto) que vêm do próprio corte aprendido.
**Onde verificar:** `docs/prompts/2026-12-15-aprendido-pecas-escuras.md`, `docs/decisoes.md` (2026-12-15), `src/recortes_voto.py`, `src/render.py`.

## Resultado técnico
- 2.ª ronda (63 peças, aprendido à escolha): aprendido 37, hoje 10, tudo 1, nenhum 15 (24 %); frente a frente 37 × 11. Por zona (aprendido / votos): céu 14/14, fora do tabuleiro 10/14, montanha 7/10, relva 4/12, vale 2/13. Das 33 já votadas antes: 21 passaram para o aprendido. Das 30 novas: 16 aprendido, 11 «nenhum» (37 % contra 48 % na 1.ª ronda; n pequeno).
- Validação cruzada por peça com 115 exemplos (máscara contra a aresta dele), por claridade do interior: todas 0,138 → 0,096 mm (111/115 melhores); claras (L* ≥ 60, n 38) 0,150 → 0,085; médias (38) 0,137 → 0,100; escuras (L* < 45, n 39) 0,128 → 0,103 (35/39). [V] Viés: são peças que ele escolheu corrigir.
- Peças de relva/vale onde o aprendido perdeu para outro desenho (P0035, P0204, P0209, P0218, P0439, P0565, P0632, P0650, P0667): 8 de 9 são de borda. Vistas uma a uma: entalhes nos lados (P0035) vindos da regra da orla; depois da correção desaparecem [V visual, não medido]. Restam: entalhe no lado liso de P0204 (na máscara), ponta no canto de P0035, saliências no encaixe de P0439. [NT] se a correção muda os votos.
- Numa cópia dos dados do PC: re-treino 18,6 s (115 exemplos); zonas fracas relva (4/12) e vale (2/13); ronda nova 40 peças (27 relva, 13 vale: no vale não há mais peças colocadas sem recorte manual); 0 votadas; 2.ª chamada não faz nada.
- Testes: `tests/test_recorte_aprendido.py::test_modelo_novo_da_uma_ronda_so_das_zonas_onde_o_aprendido_perdeu` (novo); área e verify no commit.

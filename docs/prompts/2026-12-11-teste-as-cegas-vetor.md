# 2026-12-11 — Teste às cegas: o encaixe com o contorno sem sombra e em vetor contra o de hoje

## Porquê
O Tiago pediu um teste numa cópia à parte: dar ao algoritmo o puzzle «desmontado» e ver quantos encaixes já montados ele acerta com o contorno em vetor, comparado com o contorno de hoje.

## Decisões
- Só medição, numa cópia (`/tmp`), nada ligado no programa: o encaixe das sugestões continua a usar o contorno de hoje.
- Três formas da mesma peça: a de hoje (com a sombra), a face sem sombra (o corte do desenho) e o desenho em vetor por cima da face. A face entra para separar «tirar a sombra» de «desenhar em vetor».
- A erosão do molde foi calibrada para a forma de hoje; para não a favorecer, varre-se por forma em 300 peças e mede-se nas outras 987 (nunca vistas na afinação).
- Pool = todas as 1287 peças colocadas (muito mais difícil do que o uso real, onde o pool são as soltas).
- Conta-se também a rotação (em 2026-12-06 tirar a sombra no molde tinha dado rotações erradas a mais).

## Prompt verbatim
Mensagem do Tiago de 2026-12-11 12:36 na thread «Atenuar a sombra do scanner em baixo» (3.ª das três frentes).

## Resultado para o Tiago
**Consegui:** fiz o teste às cegas com as 1287 peças montadas. Cada peça foi tirada do lugar e o programa teve de a encontrar entre todas, sem saber onde estavam. Com todas as vizinhas à volta, o programa de hoje acerta 97 em cada 100 lugares, e com o contorno sem sombra ou em vetor acerta 98: na prática igual. Só com uma peça ao lado (uma ligação sozinha) acerta 58 em 100 hoje e 63 a 64 sem a sombra. A rotação proposta está certa 99 vezes em 100 nos três.
**Não consegui / ficou por fazer:** o ganho vem de tirar a sombra, não do vetor: o vetor ficou igual ou um pouco abaixo do contorno sem sombra simples. Não liguei nada nas sugestões: para ligar é preciso recalibrar os limites de confiança dos cartões para o contorno novo, e isso é outra ronda.
**Onde verificar:** `tools/diagnostico/vetor_cego/cego.py`, `tools/diagnostico/vetor_cego/comparar.py`, `docs/diagnostico/vetor_cego/comparacao.json`, `docs/decisoes.md` (2026-12-11, «teste às cegas»).

## Resultado técnico
- Guião: `python -m tools.diagnostico.vetor_cego.cego <cópia> <saida.json> --afinar 300 --so <forma>` (uma corrida por forma, ≈ 13 min cada) e `python -m tools.diagnostico.vetor_cego.comparar <cópia> <indice.json> <face.json> <vetor.json> <saida.json>`. Leave-one-out com `fit.hole_queries(exclude_piece=)` + `fit.rank_hole` (o molde das sugestões, com o termo de imagem), certo = a peça ou a gémea em 1.º. Formas: `indice` = `Project.shape`; `face` = contorno de `sombra.face_by_shift` (corte (1,0; −1,0) + extra (0,4; −0,9)); `vetor` = `vetor.poligono` sobre a face com `sombra.suporte`; peças com aresta pintada pelo Tiago usam a aresta nas duas últimas.
- Pool 1287 (todas as colocadas têm forma válida nas três). Afinação (300 peças, 1100 ligações), ligações certas por erosão: índice 0,4/0,6/0,8 → 539/609/589; face 0,0/0,2/0,4/0,6 → 682/696/622/515; vetor → 695/676/575/472. Escolhidas: índice 0,6 (a de hoje), face 0,2, vetor 0,0.
- Validação (987 peças, 3586 ligações) [V]:
  - Ligação sozinha (m = 1), 1.ª certa: índice 2071 (57,8 %, IC 95 % 56,1–59,4), face 2293 (63,9 %, 62,4–65,5), vetor 2243 (62,5 %, 61,0–64,1). Pares: índice → face ganha 492 / perde 270 (McNemar p < 10⁻⁵); índice → vetor 483 / 311 (p < 10⁻⁵); face → vetor ganha 244 / perde 294 (p 0,035: o vetor não é melhor do que a face).
  - Lugar inteiro (todas as vizinhas): índice 954 (96,7 %), face 966 (97,9 %), vetor 962 (97,5 %); índice → face 23 / 11 (p 0,058), índice → vetor 20 / 12 (p 0,22): não significativo. Por m (índice/face/vetor): m = 4 698/704/702 de 711; m = 3 184/185/185 de 195; m = 2 71/75/74 de 76.
  - Por zona, ligações: céu 2696: 1720/1918/1855; relva 763: 260/278/291; montanha 85: 57/59/62; vale 42: 34/38/35. O ganho está quase todo no céu (peças claras, onde a sombra se vê e se corta); na relva o encaixe de 1 ligação é fraco nas três (34–38 %).
  - Rotação certa quando a 1.ª é a própria peça (±45°): ligações 2042/2067 (98,8 %), 2274/2292 (99,2 %), 2220/2237 (99,2 %); lugar 950/952, 964/965, 958/959. As rotações erradas a mais de 2026-12-06 não se reproduzem com este corte [V].
- 1.ª passagem (100 afinação + 400 validação) deu o mesmo quadro: 57,4 / 62,2 / 62,4 % nas ligações, 393/395/396 de 400 nos lugares.
- Limites do teste: mede a 1.ª do ranking, não a regra de confiança (alta / uma vizinha / a testar) nem os falsos «alta»; `t_abs` e as margens estão calibrados para a forma de hoje; o termo de imagem é comum às três; a instabilidade dos cantos (1–2 mm) não foi isolada (a face baixa a diferença de cordas entre gémeas em ≈ 40 %, medição de 2026-12-11, o que é coerente com o ganho).
- Não ligado. Se se quiser ligar: é a face (erosão ≈ 0,2), não o vetor; exige recalibrar `calibration.buraco` (erosão, `t_abs`, margens) e medir os falsos «alta» e o LOO das regras de 1 vizinha, com plano (módulo crítico `src/fit.py`).

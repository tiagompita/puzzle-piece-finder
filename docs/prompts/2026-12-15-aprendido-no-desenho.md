# 2026-12-15 — O corte aprendido ligado no desenho do tabuleiro

## Porquê
O Tiago assinalou no browser 21 peças do céu (reports R0046–R0066: 19 `mal_lida`, 2 `outro`) e perguntou se o corte aprendido as corrigia. Desenhadas com o corte aprendido, cerca de 16 das 19 ficam certas a olho. No cartão «Ligar o corte aprendido no desenho do tabuleiro quando?» escolheu «Ligar agora» (2026-12-15 14:04).

## Decisões
- `calibration.desenho.aprendido: true` em `projects/alpes/puzzle.json`: o desenho do tabuleiro (e o que usa `render.piece_ready`: grupos, «Escolher recortes») passa a cortar cada peça pela máscara aprendida. Só tem efeito com o modelo treinado; sem modelo o desenho é o de antes, byte a byte (golden e verify sem mudança). `false` desliga.
- A regra entra nas chaves: `sombra.draw_token` leva `("aprendido", ident do modelo)`, por isso as peças prontas, o encosto (`render/encosto.json`) e as regiões refazem-se quando o interruptor ou o modelo mudam. O bloco `desenho` continua fora da chave do encaixe (sha igual).
- `recorte_aprendido.mascara_desenho`: a máscara lida do contorno guardado em `render/recorte_aprendido_formas.npz` (o mesmo ficheiro das formas do encaixe, agora com a lista das peças cujo contorno veio do modelo, `__aprendidas`; um ficheiro de antes recalcula-se uma vez). O modelo só corre na 1.ª vez de cada peça. `meta` memorizada pelo ficheiro (a chave pede-se por peça).
- Peças com recorte manual do Tiago: iguais (a aresta pintada manda).
- Não é a raiz: a silhueta do índice dessas peças continua com área a mais (buracos cheios); gémeas, Suspeitas e o registo das poses ainda a leem. O molde do buraco já lê o corte aprendido desde a ronda anterior.

## Prompt verbatim
Mensagem do Tiago (2026-12-15 13:53): «Eu neste momento tenho o servidor a correr, mas estive a assinalar peças que no browser o recorte visual está errado. O que eu quero saber é se com estas novas implementações que virá para os recortes, se irá corrigir esses recortes que estão errados na visualização das peças do browser.» Cartão respondido 14:04: «Ligar agora».

## Resultado para o Tiago
**Consegui:** o tabuleiro passa a desenhar as peças com o corte aprendido. As peças que assinalaste hoje com buracos cheios ou encaixes deformados aparecem com a forma certa na maior parte dos casos, e as peças voltam a encostar umas às outras com a forma nova. Há um interruptor para voltar ao de antes.
**Não consegui / ficou por fazer:** duas ou três das peças assinaladas ficam com um bico num canto; os dois encaixes mal posicionados não são problema de recorte e ficam iguais; o programa continua a ler essas peças com área a mais noutros sítios (não é a raiz). O primeiro arranque depois de atualizar demora vários minutos a compor o tabuleiro, uma vez.
**Onde verificar:** `docs/prompts/2026-12-15-aprendido-no-desenho.md`, `docs/decisoes.md` (2026-12-15 tarde, desenho), `src/recorte_aprendido.py` (`mascara_desenho`), `src/sombra.py` (`draw_token`), `tests/test_recorte_aprendido.py`.

## Resultado técnico
- 21 peças assinaladas, nenhuma com recorte manual: avaliação a olho (sem verdade de terreno). 19 `mal_lida`: ≈ 16 certas, 3 com resto (bico no canto P0253, P0812; P0261 quase igual). P0147/P1368 (`outro`, encaixe com a vizinha): forma igual nos dois cortes. «+ textura» dá o mesmo que o modelo atual nestas peças.
- Numa cópia dos dados do PC (1351 colocadas): encosto recalculado com a forma nova, deslocação mediana 0,247 mm, p95 0,58 (hoje 0,245 / 0,587), 5 peças no limite de 1 mm (hoje 3). Fração de píxeis escuros em 6 regiões 3 × 3: 13,7 vs 13,7 % em média (4,21: 14,74 → 14,78; 2,42: 15,83 → 15,36; 6,10: 13,65 → 14,51; 1,28: 14,01 → 13,93; 5,5: 11,52 → 11,33; 2,61: 12,54 → 12,80) [V, medida grosseira]. As juntas não ficam mais largas (a 1.ª imagem que mostrei ao Tiago não tinha encosto em nenhum dos lados).
- Tempo: 1.º encosto do tabuleiro inteiro 392 s com o corte aprendido contra 230 s com o de hoje (contentor, dois processos em paralelo); servidor real numa cópia: «a compor o tabuleiro» ≈ 5 min no 1.º arranque, depois regiões 3 × 3 em 0,16–0,21 s (quente), 0 erros no registo [V]. No PC [NT].
- Testes: `tests/test_recorte_aprendido.py` (7, um novo: interruptor + modelo, chaves, contorno em memória e em disco), área (recortes_voto, sombra, vetor, render, lint, simetria, invariantes, ceder, fit, GUI dos votos) 125 passed. Suite completa não corrida.

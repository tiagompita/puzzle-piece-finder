# 2026-12-14 (noite, 2) — Corte aprendido como opção em «Escolher recortes»

## Porquê
O Tiago respondeu «Sim, como opção para eu votar» ao cartão «Pôr o corte aprendido com os teus recortes como opção em "Escolher recortes"?» (ronda anterior: `docs/prompts/2026-12-14-afinar-com-votos-e-recortes.md`). O voto às cegas é o teste honesto: a medição só existia em peças que ele escolheu corrigir.

## Decisões
- Exceção à regra «ML fora de âmbito» do CLAUDE.md, decidida pelo Tiago: uma floresta aleatória por píxel (`cv2.ml.RTrees`, sem dependência nova), só para o DESENHO de uma opção de voto. Nada no tabuleiro, no índice ou no encaixe a usa.
- `src/recorte_aprendido.py`: exemplos = recortes manuais com aresta pintada + a silhueta automática da altura; treino uma vez (≈ 15 s), em fundo, no 1.º pedido de «Escolher recortes»; modelo em `projects/<id>/render/recorte_aprendido.yml` (+ `.json`), fora do git; só volta a treinar por CLI (`--treinar`), para os desenhos não mudarem a meio da ronda. Um treino falhado não se repete sozinho (a ronda segue sem o nível).
- A face aprendida fica sempre dentro da silhueta lida (o recorte guardado não tem cor real fora dela) e nunca com menos de 80 % dela; uma peça com recorte manual nunca passa por aqui.
- Interruptor `calibration.desenho.aprendido`: só as vistas de `src/recortes_voto.py` o ligam (nível `aprendido`); no perfil está desligado.
- Votos de antes (sem esta opção) voltam a pedir-se: o voto antigo fica no ficheiro e é o par da comparação. A amostra alarga-se uma vez com 30 peças novas (`alargar_amostra`). As peças que ele corrigiu à mão saem da ronda (já são verdade de terreno).

## Prompt verbatim
Cartão de decisão respondido pelo Tiago em 2026-12-14 21:59: «Sim, como opção para eu votar».

## Resultado para o Tiago
**Consegui:** em «Escolher recortes» há agora mais uma letra em cada peça: o corte aprendido com os teus recortes manuais. Continua às cegas. As peças em que já tinhas votado voltam a aparecer (para comparar com a tua escolha de antes) e juntei 30 peças novas. Nada muda no tabuleiro.
**Não consegui / ficou por fazer:** o corte aprendido não está ligado em lado nenhum além deste teste; isso depende dos teus votos.
**Onde verificar:** `docs/prompts/2026-12-14-corte-aprendido-no-voto.md`, `docs/decisoes.md` (2026-12-14 noite 2), `src/recorte_aprendido.py`.

## Resultado técnico
- Validação cruzada por peça (5 partes, 100 recortes manuais do PC, versão do produto: dentro da silhueta + vetor): distância média à aresta 0,140 → 0,097 mm, excesso 6,20 → 3,00 mm², comido 9,30 → 7,76 mm², 96/100 peças melhores [V]. (Protótipo sem o limite da silhueta: 0,090.) Viés de seleção: peças que ele escolheu corrigir [NT em peças ao acaso: é o que o voto mede].
- Sinais 100 peças 8,3 s; treino completo 14,7 s; opções de uma peça (6 níveis) mediana 1,07 s no contentor.
- Numa cópia dos dados do PC: 63 peças por votar (33 de antes + 30 novas); o nível aprendido saiu como opção separada em 14/14 peças vistas.
- Testes: `tests/test_recorte_aprendido.py` (sintético: aprende a tirar a faixa escura, determinista; sem modelo nada muda; com modelo é mais um nível, voto antigo volta a pedir-se, amostra alarga uma vez), `tests/test_recortes_voto.py`.

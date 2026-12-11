# 2026-12-11 — A sombra do scanner cai mais para baixo do que para o lado (2.º deslocamento no corte)

## Porquê
O Tiago propôs (2026-12-11) que o programa aprenda o padrão da sombra: a digitalização vai de cima para baixo e a sombra fica quase sempre por baixo da peça; não é preto puro, é preto misturado com a cor da folha.

## Decisões
- Medir primeiro, em todas as folhas, só pela imagem; depois comparar com as arestas pintadas pelo Tiago (a verdade de terreno).
- O corte continua a ser «a peça deslocada» (`sombra.face_by_shift`); em vez de um deslocamento passa a haver dois, cortados juntos. Nada de limpeza por cor (medida a 2026-12-10: dobra as mordidas).
- Só desenho: índice, log, encaixe e sugestões iguais.

## Prompt verbatim
Mensagem do Tiago de 2026-12-11 12:36 na thread «Atenuar a sombra do scanner em baixo» (1.ª das três frentes).

## Resultado para o Tiago
**Consegui:** confirmei a tua ideia com medições em todas as folhas: a sombra para baixo é sempre igual, a sombra para a esquerda é mais pequena e muda com o sítio da peça na folha. O tabuleiro passou a tirar também a sombra que cai a direito para baixo (nas bordas viradas para baixo e para a direita ficava uma faixa preta fina).
**Não consegui / ficou por fazer:** a melhoria é pequena. O preto dentro dos pescoços dos encaixes continua (aí a sombra é maior do que o modelo); a relva escura continua como estava.
**Onde verificar:** `docs/diagnostico/sombra_desenho/sombra_para_baixo_antes_depois.jpg`, `docs/decisoes.md` (2026-12-11, «sombra para baixo»), `tools/diagnostico/sombra/padrao.py`, `tools/diagnostico/sombra/leque.py`.

## Resultado técnico
- `tools/diagnostico/sombra/padrao.py` (→ `docs/diagnostico/sombra/padrao.json`, 1243 peças, 561 claras sem verde no interior): sombra = escuro (L* < 0,6 × interior) ou papel sombreado (a* 12 abaixo do interior). Largura da faixa pela normal para fora: S 1,61, SO 1,54, O 1,28, SE 0,63, NO 0,37, E 0,12, N 0,03 mm [V]. Vetor por peça: vy mediana −1,19 mm (dp 0,11, sem relação com a posição); vx = 0,78 + 0,0019 × x(mm) (r(x, vx) 0,5–0,85 em quase todas as folhas; dp 0,198 → 0,167) [V]. Só o preto (sem o verde sombreado): quase só a S.
- Contra as 39 arestas do Tiago (`/tmp` → `leque.py`): um vetor constante não melhora ((1,0; −1,0) é o ótimo: 0,149 mm; (0,93; −1,19) 0,155); vetor pela posição na folha 0,147 (nada) [F]. Erro com sinal por lado, corte atual: SE +0,27 mm (p90 +0,65), NO +0,13, S +0,06, O 0,00 [V]: a sombra que fica está nas bordas viradas a SE.
- Dois deslocamentos (1,0; −1,0) e (0,4; −0,9): corte 0,149 → 0,136 mm (melhor em 38, pior em 0 de 39); desenho em vetor 0,130 → 0,125 mm (melhor em 25, pior em 2) [V]. Um 3.º deslocamento (1,0; −0,8): 0,132, não ligado. Pela cor em 250 peças claras ao acaso (sem aresta): sombra que fica 18,7 → 16,9 mm² por peça, peça clara cortada 3,76 → 3,94 mm² [V].
- Código: `sombra.corte_extra` (`calibration.desenho.corte_extra_mm`), `face_by_shift(extra=)`, `suporte(extra=)` (cada ponto da borda vai com o deslocamento que corta mais fundo), `draw_token` (caches e URLs mudam); `render.piece_ready` passa-os. Sem `corte_extra_mm` tudo igual bit a bit. `projects/alpes/puzzle.json`: `[[0.4, -0.9]]`. Teste `tests/test_sombra.py::test_corte_extra_…`.
- [NT] no browser do Tiago. Por fazer: blocos pretos nos pescoços; vx pela posição na folha não ligado (sem ganho contra as arestas).

# Sugestões de lugar vizinhas como grupo (2026-12-17)

Pedido do Tiago: com «Só onde já há peças ao lado» desligado, o Montar mostra 4 ou mais sugestões em lugares vizinhos,
mas «Grupos soltos › Sugestões de grupos» não sugeria nenhum grupo. Se as sugestões estão certas deviam formar um grupo;
se não encaixam entre si, o lugar devia perder confiança.

## Estado medido (cópia do projeto do PC, log de 2026-12-17 00:40, commit 5784c95)

* 101 sugestões na lista (80 gémeas `ambigua`, 12 pares, 9 secções); 92 lugares, nenhum com duas peças nem peça com
  dois lugares. 37 pares de lugares vizinhos (35 medidos: os outros 2 sem pose dos 4 lados), num bloco de 16 lugares
  no vale (linhas 33–36, colunas 48–54), um de 5 (39–40, 25–27), dois de 4 e um de 3.
* As gémeas são `ambigua` não por forma: 65 de 80 têm «forma aceite» (d1 0,18–0,28 mm, margem 5–6) e 76 passam o
  teste de imagem por posto (0 %); ficam `ambigua` porque a zona (vale, relva) ainda está «a testar».
* As juntas entre sugestões vizinhas: rms da forma mediana 0,50 mm (24 de 35 ≤ 0,6), nenhuma impossível (encaixe
  contra encaixe, lado liso), dE da cor na junta mediana 21.

## Causa

Não é um defeito dos grupos soltos nem (na maioria) lugares errados: é o critério da junta. Uma junta entre duas
sugestões contava como ligação só com custo ≤ 2,0 (`CUSTO_PREVISTO`, 2026-12-15). O custo soma forma e cor, e o limite
foi medido no céu. Nas juntas verdadeiras das peças colocadas (`tools/diagnostico/soltas/juntas_regra.py`, falsas =
8 peças ao acaso da mesma zona por junta, lado complementar):

| zona | juntas certas | custo ≤ 2,0 certas / falsas | regra nova certas / falsas |
|---|---|---|---|
| céu | 272 | 100 % / 9 % | 100 % / 9 % (céu fica com o custo) |
| relva | 367 | 63 % / 3 % | 94 % / 7 % |
| montanha | 72 | 83 % / 3 % | 94 % / 5 % |
| vale | 6 | 100 % / 4 % | 100 % / 4 % (n pequeno) |

Na relva a cor muda muito de um lado do corte para o outro (dE certas p50 15,7, p90 25): o custo ≤ 2,0 recusava 37 %
das juntas certas. Um grupo de 4 peças precisa de 3 ou 4 juntas aceites: 0,63³ ≈ 25 % e 0,63⁴ ≈ 16 %. Por isso 0 grupos.

## Regra nova (`soltas.veredito`)

* **encaixam** (ligação, conta para um grupo e confirma as duas sugestões): custo ≤ 2,0; ou, onde a cor não decide
  (zona sem `dE_p90`), forma rms ≤ 0,6 mm sem penalização da corda e cor dE ≤ 30 (só veto);
* **não encaixam** (contradição: uma das duas está errada; as duas descem na fila do Montar): custo infinito, rms > 0,8
  ou dE > 35 (as certas passam 96–100 % por zona);
* **dúvida**: o resto (não conta para nada). Num grupo, duas sugestões que se contradizem nunca ficam lado a lado.

Nos dados do Tiago: 22 juntas «encaixam», 8 «dúvida», 5 «não encaixam» (antes 5 ligações); **3 grupos** (6, 5 e 4
peças: 33–35 × 48–50, 34–36 × 53–54, 39–40 × 25–26), antes 0; 4 cartões descem por contradição (antes 25).

## Limites (ditos ao Tiago)

* As juntas falsas daqui são peças ao acaso, não a 2.ª candidata da gémea (que tem forma parecida): a taxa de falsas é
  otimista para esse caso.
* A forma de duas gémeas vizinhas herda o corte das duas peças colocadas: se as duas sugestões estão certas, a forma
  encaixa por construção. O encaixe confirma pouco por si; a prova é montar o grupo na mesa. O que a regra acrescenta
  de forte é a contradição (não encaixam → pelo menos uma está errada).
* Vale com só 6 juntas certas medidas: a regra do vale vem da relva e da montanha.

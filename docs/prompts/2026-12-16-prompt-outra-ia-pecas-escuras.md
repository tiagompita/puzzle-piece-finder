# Pedido à outra IA: peças escuras (recorte, grupos soltos, cor)

Estou a montar um puzzle físico de 3000 peças (Clementoni «The Alps», grelha 47 × 64) com a ajuda de um programa meu
em Python/OpenCV (repositório github.com/tiagompita/puzzle-piece-finder, ramo main). Digitalizo peças soltas a 300 dpi
sobre papel verde saturado; o programa recorta cada peça, lê a forma (4 lados: reto F, encaixe T, buraco B) e sugere
onde cada peça vai. Outra IA (Claude) está a trabalhar no mesmo problema em paralelo. Quero que trabalhes de forma
INDEPENDENTE: propõe as tuas hipóteses, tenta prová-las ou derrubá-las com números, e responde no formato do fim para
eu comparar as duas respostas e trocar as conclusões até haver consenso.

## Os 3 problemas que vi na mesa (com peças escuras: relva, vale, floresta)

1. **O recorte falha um pouco nas peças escuras.** O contorno lido come ou junta alguns décimos de mm (sobretudo
   do lado da sombra do scanner, a sul e a oeste, e nos «pescoços» dos encaixes).
2. **Sugestões de grupos soltos que não encaixam.** O programa sugere «estas 4–8 peças soltas formam um grupo»;
   vou buscá-las e não encaixam. Num grupo vi um encaixe por cima de outro encaixe (dois «machos» virados um para o
   outro), o que é fisicamente impossível.
3. **Pelo menos 2 sugestões de lugar em que a forma servia (com alguma folga) mas a cor claramente não era dali.**

Nota física: o meu quarto é escuro e o scanner usa luz branca forte; ao vivo as peças parecem bem mais escuras do que
no ecrã, o que me faz demorar a encontrá-las.

## O que o programa faz hoje (para não repetires)

- Recorte: `src/segmentation.py` (`segment_scan`, distância Lab ao fundo verde) dá a silhueta «índice»; por cima,
  `src/recorte_aprendido.py` (floresta aleatória `cv2.ml.RTrees` por píxel numa faixa à volta da borda, 19 sinais:
  distância, normal, cor, cor contra o interior, variação ao longo da normal), treinada com ~120 recortes manuais
  meus; `src/vetor.py` passa a borda a vetor (retas, cantos, B-spline do encaixe; regra «um lado = reto, um buraco
  ou um encaixe», entalhes ≤ 2,0 mm de fundo e ≤ 2,5 mm de comprimento são apagados). `src/sombra.py` trata a
  sombra do scanner (núcleo quase preto a S ≤ 1,6 mm / O ≤ 0,6 mm, só em peças claras).
- Números já medidos: erro do corte aprendido contra os meus recortes ≈ 0,09–0,10 mm (validação cruzada por peça);
  nas votações a olho o aprendido ganha nas claras (céu 14/14) e é mais fraco nas escuras (relva 18/27, vale 7/13,
  ~20 % «nenhum está bom»). Já testado e NÃO ajudou: curva contínua por normais, deslocamento único da sombra,
  vetor por posição na folha, reforço dos pescoços (tira sombra mas come cor: +7 % na relva). Ajudou pouco:
  8 sinais de textura extra (média −0,003 mm).
- Encaixe: `src/fit.py`, `side_costs`: custo de um lado contra outro = RMS do perfil complementar / escala +
  ΔE mediano de uma faixa de cor espelhada / escala + penalização de corda. T↔B é obrigatório (T–T e B–B dão custo
  infinito).
- Grupos soltos: `src/soltas.py`. Uma «ligação» = dois lados que são o melhor um do outro (custo ≤ 0,8, margem
  ≥ 1,1), ou (2.ª fonte) duas peças sugeridas para casas vizinhas cujos lados virados um para o outro custam ≤ 2,0.
  As ligações juntam-se em grupos pela ordem do custo (`agrupar`), e `layout` só verifica que não há duas peças na
  mesma casa nem uma peça em dois sítios.
- Cor no lugar: na montanha e no vale há um teste de imagem por posto (`src/imagerank.py`: a peça tem de ficar no
  melhor 2 % das casas da mesma zona); noutros casos a cor entra só pelo ΔE da faixa junto ao lado, não contra a
  arte da casa.

## O que te peço

Para cada um dos 3 problemas:
1. Propõe 2–4 hipóteses de causa, ordenadas pela probabilidade que lhes dás.
2. Para cada hipótese, diz como a provar ou derrubar: que dados, que métrica, que limiar decide, e o que esperas ver.
   Se tiveres acesso ao repositório, corre a prova e dá os números; se não, desenha o teste com detalhe para eu
   pedir ao Claude que o corra.
3. Propõe a correção que farias se a hipótese se confirmar, e o risco dela (o que pode piorar).
4. Para o recorte das escuras: dá pelo menos uma ideia que NÃO esteja na lista do «já testado», com o porquê.
5. Para a nota física: o ecrã devia mostrar as peças mais escuras para se parecerem com as reais? Como calibrarias
   isso (ex.: um ajuste de brilho/gama por aparelho, ou fotografar uma peça ao lado do ecrã)?

Sê crítico: se achares que alguma coisa do que o programa faz está errada de raiz, diz.

## Formato da resposta (para comparar com a do Claude)

Para cada problema (1, 2, 3, nota física):
- **Hipóteses** (H1, H2…): causa · probabilidade · como provar · o que espero ver.
- **Provado / não provado**: o que correste e os números, ou «não corri».
- **Correção proposta** e risco.
- **Onde discordaria do método atual**, se discordares.
No fim: a tua ordem de prioridade (o que corrigir primeiro) numa lista de 3 a 5 linhas.

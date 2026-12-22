# O que este puzzle ensinou (e o que passa para outro)

Escrito em 2026-12-03, depois de ≈ 1500 peças do Clementoni «The Alps» (3000 peças) postas com ajuda do programa. A
primeira parte é para quem usa o programa; a última secção é técnica. Os números vêm do registo do projeto
(`docs/diagnostico/registo/RESULTADOS.md` e as rondas em `privado/prompts/`).

## 1. O que funcionou

- **Digitalizar as peças soltas num scanner de mesa, a 300 dpi, sobre papel verde forte, com as peças afastadas.** É a
  melhor «câmara» que o projeto teve: escala exata, sem perspetiva, luz sempre igual. As fotos de telemóvel nunca chegaram
  perto (peças encostadas, sombras, escala incerta).
- **Usar a forma das peças à volta de um lugar vazio («molde do buraco»).** Quando um lugar já tem duas ou mais peças à
  volta e a melhor peça fica claramente à frente da segunda, acerta quase sempre: 283 em 284 decisões no registo inteiro.
- **A imagem como desempate, não como guia.** A cor/padrão da arte ajuda a escolher entre duas peças de forma parecida e
  a apanhar propostas de cor claramente errada; sozinha não chega para encontrar o lugar de uma peça de céu liso.
- **Peças gémeas.** Neste puzzle cada peça tem uma gémea com o mesmo corte (rodada meia volta, noutro sítio do
  tabuleiro). Saber isto ajudou muito, mas só a imagem as distingue: o programa nunca decide uma gémea só pela forma.
- **Sacos numerados e cartões por saco.** Guardar cada lote digitalizado num saco numerado e mostrar as sugestões saco a
  saco poupa tempo de procura na mesa.
- **Começar pelos cartões mais seguros e deixar os «a testar» para depois.** Os cartões mais seguros quase não falham; os
  «a testar» têm um aviso e o Tiago experimenta antes de deixar a peça.
- **Desfazer sempre possível e o registo de tudo.** Cada «Encaixa», «Não encaixa», rotação ou grupo fica no registo e pode
  ser desfeito; foi esse registo que permitiu esta análise.

## 2. O que não funcionou (ou funcionou pior do que o esperado)

- **Encontrar o lugar de uma peça só pela imagem da caixa.** Funciona mal em céu e nuvens sem textura; nunca passou de um
  palpite fraco.
- **A sombra do scanner.** O scanner deixa uma sombra fina em dois lados de cada peça (os que ficam em baixo e à esquerda
  na folha). O contorno lido inclui-a, por isso esses lados parecem ≈ 1 mm maiores do que os outros dois. As regras foram
  afinadas com essa sombra lá dentro (por isso funcionam), mas é a causa das juntas escuras no desenho do tabuleiro e de
  algumas rotações erradas com uma só peça ao lado. Uma correção igual para todas as peças piorou as sugestões.
- **Contas feitas em simulação são um teto, não uma previsão.** O modo «fim do céu» foi medido tirando peças já postas e
  pedindo ao programa que as encontrasse outra vez: previa ≈ 86 % de acertos. Na mesa acertou 64 % (51 em 80). Os lugares
  que sobram no fim de uma zona são os difíceis (o programa já pôs os fáceis), e a simulação não os representa.
- **«Todas as peças da zona estão digitalizadas» não quer dizer «só há peças dessa zona».** Na noite de 2026-12-02 nenhuma
  peça recusada era afinal daquele lugar; 22 das 32 eram peças de um lugar que ainda não tinha peças ao lado (ou que ainda
  não foram postas), e algumas eram do céu entre os picos, fora da zona: o programa só compara a peça com os lugares que já
  têm peças ao lado.
- **Um lado que mede diferente esconde a peça certa.** Duas das três peças que o Tiago pôs à mão tinham um lado ≈ 2 mm
  diferente do lado da vizinha (peça irregular ou canto mal lido): o filtro das medidas punha-as fora da lista, mesmo com
  as outras vizinhas a bater bem.
- **Pausas que param por razões locais.** Três recusas no mesmo lugar (um problema daquele lugar) paravam o tipo de
  sugestão inteiro em todo o tabuleiro.
- **Tinta ou correções na folha digitalizada.** Uma folha com verde pintado por cima de um encaixe (saco 7 · nº 1) dá uma
  peça com um encaixe a menos; não há (ainda) maneira de substituir só a digitalização dessa peça.

## 3. O que passa para outro puzzle (qualquer molde)

- O scanner de mesa a 300 dpi, o papel de cor forte e as peças afastadas; o registo de tudo; o desfazer.
- O molde do buraco com duas ou mais vizinhas e uma margem clara para a segunda peça, os cartões «a testar» com aviso, a
  ordem por saco.
- A imagem como desempate e como travão («a cor contradiz claramente»).
- A regra de não confiar em simulações para lugares do fim de uma zona: começar esses modos com uma pausa larga e medir na
  mesa.
- As pausas pensadas por causa: um lugar que recusa várias peças diz alguma coisa sobre esse lugar (vizinhas, contorno),
  não sobre o tipo de sugestão.
- Os números que dependem do scanner (largura da sombra, tolerâncias das medidas dos lados) passam se o scanner e o papel
  forem os mesmos; com outro scanner têm de ser medidos outra vez [NT].

## 4. O que só passa se o molde de corte for o mesmo

- As medidas das peças (lados, cantos), a lista de formas já vistas e as tolerâncias calibradas.
- A regra das gémeas (cada corte repetido duas vezes, rodado meia volta) e tudo o que a usa.
- A grelha (64 × 47) e as peças de borda.

Os fabricantes reutilizam os moldes de corte (são caros de fazer) em vários desenhos com o mesmo número de peças, e
podem usá-los rodados ou virados ao contrário entre tiragens: relatos de quem coleciona e de quem fabrica, não uma
declaração oficial ([gcn.com](https://gcn.com/?p=23175), [lemm.ee](https://lemm.ee/comment/14888250),
[Puzzle Warehouse](https://www.puzzlewarehouse.com/extra-puzzle-pieces-explained/)). Se a Clementoni usa o mesmo molde
noutros puzzles de 3000 peças é **[NT]**.

## 5. Como testar depressa se um puzzle novo usa o mesmo molde

1. Digitalizar **uma folha** com ≈ 30 peças do puzzle novo, como sempre (300 dpi, papel verde, peças afastadas).
2. Ver a medida média dos lados: se for muito diferente de ≈ 18 mm, o molde é outro e pára aqui.
3. Comparar a forma de cada peça nova com as ≈ 1500 deste puzzle, de três maneiras: tal como está (qualquer rotação),
   virada ao contrário (espelhada; o molde pode ter sido usado do avesso), e só a silhueta sem os cantos (se os cantos
   forem lidos de outra maneira).
4. Se a maior parte das peças novas tiver uma peça deste puzzle quase igual (como uma gémea: diferença de forma da ordem
   da repetição do scanner), o molde é o mesmo; se nenhuma tiver, é outro. O caso intermédio (algumas iguais) pode ser um
   molde parecido ou peças de borda; olhar para as imagens.
5. Com o mesmo molde, as peças deste puzzle dizem logo o lugar de cada peça nova (o lugar é o mesmo na grelha; rodado ou
   espelhado se o molde estava rodado ou do avesso). Isto não está feito no programa [NT].

## 5a. Pensar à frente (2026-12-03, `docs/diagnostico/previsoes/LOOKAHEAD.md`)

- Quase metade dos erros da noite não eram «a peça errada no lugar certo»: eram peças de lugares que ainda não tinham
  peças ao lado, e noutros a peça certa ainda não estava digitalizada ou estava mal lida. Olhar mais longe à volta do
  lugar não apanha nada disto.
- Olhar uma casa à frente (se as peças à volta ainda encaixariam com esta peça posta) ajuda, sobretudo no «fim do céu»,
  onde as sugestões são todas parecidas e a diferença para a 2.ª peça já não diz muito.
- Olhar mais longe (preencher em memória várias peças à volta e somar) não ajudou e às vezes piorou: o que se acrescenta
  é sobretudo ruído de peças que não dependem da escolha.
- Os erros chegam em cachos (várias recusas no mesmo lugar, numa só noite), por isso as contas parecem mais seguras do
  que são: decidir sobre um uso concreto e medi-lo na mesa, não sobre uma média de tudo.
- Antes de inventar sinais mais espertos, as maiores fontes de erro são de informação: lugares ainda sem vizinhas,
  peças por digitalizar e peças mal lidas.

## 5b. Juntas pretas: tirar a sombra do desenho (2026-12-03, `docs/diagnostico/juntas/JUNTAS.md`)

- A linha preta entre peças é a sombra do scanner, que fica sempre nos mesmos dois lados da folha e que o recorte inclui.
  Medindo-a peça a peça onde a face se vê e desenhando só a face, o preto quase desaparece em todas as juntas.
- Mas tirar a sombra só no desenho não chega: as peças continuam postas pela silhueta com sombra, por isso onde as faces
  não se tocam aparece o fundo. Desenho e posição têm de usar a mesma medida da peça.
- A largura da sombra medida por direção (um valor por lado da folha) morde a peça nas reentrâncias (encaixes fêmea):
  contra os contornos desenhados à mão pelo Tiago, a face calculada entra ≈ 0,3 mm em 5 % dos pontos. Nas reentrâncias a
  sombra deve ser mais estreita do que nos lados retos (hipótese, não medida).
- Os contornos desenhados à mão serviram de verdade de terreno para medir isto; sem eles a imagem parecia boa.
- 2.ª tentativa (ronda «juntas-posicao»): medida ponto a ponto, a sombra dentro dos encaixes é igual à dos lados retos
  (a hipótese acima estava errada; o defeito era a regra por direção). Com a medida por ponto e as peças postas pela
  face, o preto sai em todos os casos, mas o fundo aparece onde os dois lados iluminados se tocam.
- O que as duas falhas ensinam: a parte da peça reconhecida pela cor é ≈ 0,3 mm mais pequena do que a peça a sério de
  cada lado (o relevo do corte). Quem desenha a peça tem de usar a peça física (cor + relevo), e só tirar a sombra
  projetada; o Tiago, ao corrigir à mão, pinta a borda física.
- Uma verdade de terreno vista numa ronda deixa de servir de validação limpa na seguinte; pedir contornos novos cedo.
- 3.ª ronda: testar a hipótese antes de escrever código poupou uma ronda inteira. A faixa escura não é sombra sobre o
  papel: é a borda da própria peça escurecida no scanner. A peça a sério tem o tamanho da silhueta; tirar a faixa
  encolhe-a. Lição: antes de «tirar» uma coisa de uma imagem, medir se ela está dentro ou fora do objeto.
- **Correção de registo (2026-12-03, ronda `correcao-registo-relevo`):** o parágrafo acima está sobregeneralizado. O que a
  medição mostra é válido só para peças claras (L* ≥ 75), na mediana, medido só em L*: não exclui sombra projetada no
  papel numa fração das peças (a cauda, silhueta − passo p90 +0,56 mm, é compatível com isso; «vem dos cantos» não foi
  verificado) nem diz nada sobre peças escuras ou verdes (o Tiago vê sombra real em muitas peças). A separação
  sombra/borda faz-se pela cor (croma/matiz na direção do papel), que não foi medida; e a interpretação física já estava
  marcada [NT]. Lição corrigida: antes de tirar uma coisa de uma imagem, medir se está dentro ou fora do objeto, em todas
  as classes de peça e com o sinal que as separa (cor, não só brilho).

## 6. Secção técnica

- **Escala e sombra:** 1 px = 0,0847 mm. Contorno do índice com a sombra: lados S/O do scan +1,15–1,30 mm, N/E +0,40–0,55
  mm (`privado/decisoes.md` 2026-12-02 «juntas»); corda mediana 18,6 mm contra 18,2 nominal. Modelo global da sombra:
  assimetria S−N 1,25 → 0,02 mm mas come a face em 7–16 % dos pontos; pior no LOO [F] (`2026-12-02-sombra-medicoes.md`).
- **Gémeas:** RMS free 0,29 mm (mesma pose) / 0,39 mm (pose oposta) contra ≥ 0,60 mm da não-gémea mais próxima; top-1
  20/20 (E-sym). Imagem obrigatória; numa zona sem `dE_p90` a imagem só trava (ΔE > 30 esconde a proposta, 0 de 278
  gémeas verdadeiras escondidas).
- **Molde do buraco (`src/encaixe/fit.py`):** custo por lado = RMS do perfil / 1,1 + ΔE da faixa / 10 + penalização suave das
  cordas; corte duro a 2 × a tolerância (1 mm; 2 mm junto a F). Precisão realizada no log inteiro (`p4_pausas.json`):
  `alta` 0,996 (284), `testar_2a` 0,99 (98), `testar_1a` 0,97 (35), `uma_vizinha` 0,94 (54), `testar_3` 0,83 (18),
  `fim_zona` 0,64 (80; por faixa m = 2 < 1,30: 0,87; m = 1 1,15–1,30: 0,74; m = 1 < 1,15: 0,35).
- **Simulação contra a mesa:** B2 (60 ensaios, 30 peças da fronteira tiradas) deu 1,0 / 0,86 / 0,77 nas três faixas do
  `fim_zona`; a mesa deu 0,87 / 0,74 / 0,35. Viés de seleção: a medição tira peças que o programa já sabia pôr.
- **Mundo fechado (π = 1):** na zona dita completa o pool tem também peças cujo lugar ainda não é buraco (sem vizinhas) ou
  fica fora da zona: 22 das 32 recusas do período (16 sem vizinhas + 6 por pôr); das outras 10, 5 eram peças das filas 15–17. A afetação conjunta só
  vê buracos com m ≥ 1.
- **Corte duro das cordas:** P1029 (corda erodida 15,8 mm contra 17,97 da vizinha) e P1013 (19,6 contra 17,4) ficavam
  infinitas no lugar certo com 4 vizinhas (\|Δ\| 2,14–2,16 > 2,0 mm); os outros lados batiam bem (`p2_mao.json`).
- **Para outro puzzle:** o perfil (`projects/<id>/puzzle.json`: grelha, célula, simetria, zonas, calibração) é por puzzle;
  nada do código de `src/` sabe que é «The Alps» (`tests/test_simetria.py`). O teste do molde (§5) usaria `shape.analyse`
  + `shape.free_dist` (já invariante à rotação) e o contorno espelhado (`shape.transform_contour(..., mirror=True)`), com o
  limiar entre gémea (≤ 0,5 mm) e não-gémea (≥ 0,6 mm) como primeira aproximação [NT].

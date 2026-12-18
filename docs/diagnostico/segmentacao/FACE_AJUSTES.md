# Ajustes da face sem sombra

18 de dezembro de 2026 · ramo `codex/face-ajustes` · referência local `a3e3eac`

## Consegui

Na **54 verde**, fechei o pequeno buraco do canto superior direito e retirei o gancho da parede do encaixe superior. Na ampliação ainda se vê uma ligeira ondulação. A forma exata onde a relva se confunde com o papel é uma estimativa. Nenhum píxel foi pintado.

[Ver a 54 em detalhe](../../../scratch/extracao/face-ajustes/54.png) · [Comparar as 45 peças](../../../scratch/extracao/face-ajustes/assinaladas.html) · [Abrir todas as 550 e os dois controlos](../../../scratch/extracao/face-ajustes/galeria.html)

A regra deixou de assinalar cavidades e espigões estreitos. Das 42 peças com curvas a mais ficaram duas. O índice com sombra manteve os 550 contornos ponto a ponto. A face continua desligada do desenho, da importação e das sugestões.

## Não consegui

* [Há uma curva a mais](../../../scratch/extracao/face-ajustes/pendentes.png) no saco 1 extra, peça 7, e outra no saco 12, folha 2, peça 18. A segunda tem contacto com outra peça. Preferi respeitar a fronteira entre elas.
* [A face laranja da 54](../../../scratch/extracao/face-ajustes/54-laranja.png) ainda corta a zona quase preta. Na P0844 e na P1859 as duas mordidas maiores do que 0,5 mm mantiveram-se. Ambas são mostradas com a pintura a amarelo.
* No saco 2 o viés de área ultrapassa a meta em 0,043 mm². O número muda quando a própria 54 passa a contar. Ver a comparação com os mesmos 80 pares abaixo.
* O verificador continua a reprovar as cinco verificações anteriores. As propostas relativas a elas só foram ensaiadas em cópia. Não houve alteração do projeto real, dos dados de referência ou das calibrações.

## Onde verificar

Na galeria, «Peça 54» mostra os dois papéis. «Curvas restantes» abre os dois casos pendentes. «Arestas pintadas» dá acesso aos dois controlos. A numeração é local à folha, pelo que a 54 é o recorte 4 na primeira folha verde do saco 2 e o 11 na segunda laranja. Os botões permitem retirar as linhas e ampliar as imagens.

Folhas de imagens para consulta rápida — [1](../../../scratch/extracao/face-ajustes/folha-1.jpg), [2](../../../scratch/extracao/face-ajustes/folha-2.jpg), [3](../../../scratch/extracao/face-ajustes/folha-3.jpg), [4](../../../scratch/extracao/face-ajustes/folha-4.jpg). Vermelho à esquerda mostra a face anterior, azul-claro à direita a nova.

## Resultado técnico

A referência local inclui as alterações vivas do PC em cópia. Difere da corrida do contentor. Repeti os testes com a mesma cópia, as mesmas imagens, as mesmas cinco partições por folha e os mesmos programas de medição antes e depois. A referência publicada indicava 8 estreitos e 45 curvas em 36 peças. Aqui eram 10 e 56 em 42 peças. Os conjuntos locais de peças com estreitos e com curvas sobrepõem-se e abrangem 43 peças distintas. Como a lista completa do outro ambiente não acompanhava o pedido, também disponibilizei a galeria integral. [NT] Correspondência individual das listas entre ambientes.

| Critério | Partida neste PC | Resultado | Estado e prova |
|---|---|---|---|
| F1 · 54 verde | 2 estreitos e 2 curvas | 0 e 0 | [V] [Ampliações](../../../scratch/extracao/face-ajustes/54.png) |
| F2 · 550 faces | 3 cavidades e 7 espigões em 9 peças | 0 e 0 | [V] [Régua](../../../scratch/extracao/face-ajustes/compara.log) |
| F3 · Curvas a mais | 56 em 42 peças | 2 em 2 peças, limite de 6 peças | [V] [Casos](../../../scratch/extracao/face-ajustes/compara.json) |
| F4 · Média / média dos p95 | 0,0967 / 0,270 mm | 0,0964 / 0,269 mm | [V] [133 arestas](../../../scratch/extracao/face-ajustes/face_cv.json) |
| F5 · Mordidas > 0,5 / > 0,3 mm | 2 / 54 | 2 / 54, máximo de 0,593 mm | [V] Limites de 2 / 57. [Antes](../../../scratch/extracao/face-ajustes/antes_cv.json) e [depois](../../../scratch/extracao/face-ajustes/cv-final.log) |
| F6 · Sobra média | 7,5856 mm² | 7,5855 mm². Falta média de 3,145 mm² em ambos | [V] Limite de 7,9 mm² |
| F7 · Pares | RMS de 0,303 / 0,240 mm, viés de −0,882 / −0,459 mm², 3 entalhes | RMS de 0,300 / 0,240 mm, viés de −1,043 / −0,459 mm², 0 entalhes e 324/324 formas válidas | [F] Viés no saco 2. [Medições](../../../scratch/extracao/face-ajustes/qualidade.json) |
| F8 · Gémeas | 0,179 / 0,186 mm e margens 0,404 / 0,449 | Idêntico, 20/20 nos dois sentidos em ambas as comparações | [V] [E-sym](../../../scratch/extracao/face-ajustes/cv-final.log) |
| F9 · Índice e verificação completa | Código 4 | Código 4, mesmas cinco falhas. 0 alterações em 550 contornos e nos 227 controlos automáticos | [V] Sem novas falhas. [F] Código 0 original. [Antes](../../../scratch/extracao/face-ajustes/verify-antes.md) e [depois](../../../scratch/extracao/face-ajustes/verify-depois.md) |
| F10 · Tempo por folha | Três rondas | 12/12 dentro dos +10%, máximo de +8,46% | [V] [Leituras](../../../scratch/extracao/face-ajustes/tempos.json) |
| F11 · Par da 54 | 1,213 mm | 1,014 mm. Falta máxima no laranja de 1,506 mm após alinhamento | [V] Medido. [F] O defeito preto persiste. [Pares](../../../scratch/extracao/face-ajustes/pares.jpg) |
| F12 · Inspeção | 43 peças assinaladas, incluindo as duas 54 | 45 comparações com os dois controlos e 552 na versão integral | [V] Imagens e filtros conferidos. [NT] Aprovação visual do Tiago |

### Como funciona

A regra só recebe o contorno automático da face. Usa as escalas físicas de `face_formas.py`, selecionadas nos 133 recortes manuais, que dão zero estreitos e uma única curva a mais. Não houve ajuste por identificador. As três dimensões para distinguir uma cavidade ou um espigão são raio de 0,7 mm, área de 0,5 mm² e profundidade de 0,4 mm. Abertura e fecho localizam onde um disco não cabe. Uma cavidade curta é ligada pelos extremos. Volta a medir-se antes de tratar um possível espigão para preservar o canto. Se houver contacto, testa-se antes se há uma ponta estreita junto à cavidade e limita-se a face à máscara atribuída.

A curvatura é observada a cada 0,1 mm, à escala de 0,3 mm. Contam-se mudanças de direção de pelo menos 50 graus, com uma concavidade por buraco e duas por encaixe. Quando sobram curvas, a regra tenta suavizar o par de viragens opostas mais próximo ou a concavidade mais fraca se o par estiver afastado. A janela tem raio de ação de até dois raios do disco em cada passagem. Reavalia os ombros com as funções de `vetor`. O limite de oito iterações é uma proteção de custo, não uma medida do cortante. Uma correção que perca os quatro cantos ou mude a classe é rejeitada. O cálculo da quantidade de curvas é global à peça, pelo que uma curva fraca legítima pode ser confundida com um defeito. A validação não constitui um lote independente para escolher as escalas.

### O que acontece no laranja

O [programa de medição](../../../tools/diagnostico/extracao/medir.py) exclui pares acima de 1,2 mm. A 54 passou de 1,213 para 1,014 mm e passou a contar. A medida oficial de área desceu de −0,882 para −1,043 mm². Comparando os 80 pares do saco 2 em ambas as versões, a mediana é −1,043 mm² nas duas. Conservo o resultado oficial [F].

[Inspeção dos nove pares acima de 0,6 mm na partida](../../../scratch/extracao/face-ajustes/pares.jpg). Cinco continuam acima desse valor. Só a 54 mostra de forma clara a combinação de perda concentrada, impressão quase preta e sombra no laranja. A área laranja menos verde nesta peça passou de −12,01 para −13,44 mm². A aproximação das duas formas não resolveu a perda de impressão. Não encontrei evidência para ampliar todos os lados escuros sem recuperar sombra noutras peças. [NT] Posição exata do recorte sem pintura no laranja.

### Propostas para as cinco falhas existentes

Nada desta secção foi ativado.

1. **Arestas fora do índice.** [Ver os 16 píxeis nas 11 peças](../../../scratch/extracao/face-ajustes/mascara.png). A união numa máscara auxiliar contém toda a pintura por construção. Não resolve a divergência nos dados guardados e não deve substituir a regra de verificação. Proponho localizar na gravação a origem do arredondamento ou da divergência entre as duas máscaras antes de alterar o fluxo.
2. **P0223.** [Comparação dos lados](../../../scratch/extracao/face-ajustes/lados2.png). O lado reto está à direita e mudou 0,119 mm, dentro do limite. O lado superior tem um encaixe e a distância entre os seus cantos mudou 0,395 mm. A linha amarela liga os dois cantos e não descreve a curva.
3. **P0613.** A distância entre os cantos do lado esquerdo mudou 0,989 mm. Nas duas peças reproduzi as quatro medidas da referência a partir de `auto_contour_px`, a versão automática anterior à intervenção manual. A divergência mede a mudança de origem dos contornos. Proponho distinguir a medição do recorte automático da conferência da anotação guardada, sem repor o automático por cima da pintura nem mudar a referência neste ensaio.
4. **Quadrado 10.** [Numeração da P1255](../../../scratch/extracao/face-ajustes/numeracao.png). Para cada peça testei as quatro rotações dos índices dos cantos e minimizei a soma das distâncias entre os cantos do índice e do recorte usado nas sugestões. Só a P1255 mudou. Os lados físicos 2 e 3 correspondem agora a 1 e 2. O ensaio em memória recuperou 40/40 ligações e 10/10 quadrados sem trocar parceiros físicos. [Prova do ensaio](../../../scratch/extracao/face-ajustes/simulacao.log). Recomendo esta correção à correspondência dos lados, sujeita à aprovação.
5. **Molde.** [Comparação visual](../../../scratch/extracao/face-ajustes/molde-trocas.png). Voltar integralmente à calibração do índice recuperou os quatro acertos mas perdeu dez, de 258 para 252 em 266. Recorrer ao índice só quando a sugestão atual não tem confiança deu 256/266. Exigir pelo menos confiança média na alternativa deu 258/266, com três ganhos e três perdas. Exigir alta manteve os resultados sem recuperar nenhum dos quatro. Recomendo manter o método atual. [Resultados completos](../../../scratch/extracao/face-ajustes/mix.json).

### Tempos

Cada folha foi lida três vezes por versão, alternando a ordem, com modelos em memória. A medição inclui a segmentação completa com a face ativa, sem descodificar novamente o ficheiro dentro do relógio. A coluna final é a razão das medianas menos um. Os contornos repetiram-se nas três rondas.

| Papel | Saco e folha | Antes (s) | Depois (s) | Variação |
|---|---|---:|---:|---:|
| Verde | 1 / 1 | 3,542 | 3,842 | +8,46% |
| Verde | 2 / 1 | 5,126 | 5,250 | +2,42% |
| Verde | 2 / 2 | 1,504 | 1,537 | +2,20% |
| Verde | 5 / 1 | 4,640 | 4,828 | +4,05% |
| Verde | 5 / 2 | 1,947 | 2,000 | +2,73% |
| Verde | 12 / 1 | 5,949 | 6,344 | +6,65% |
| Verde | 12 / 2 | 4,850 | 5,061 | +4,35% |
| Verde | 13 / 1 | 4,013 | 4,198 | +4,63% |
| Laranja | 2 / 1 | 3,508 | 3,786 | +7,90% |
| Laranja | 2 / 2 | 2,409 | 2,485 | +3,17% |
| Laranja | 5 / 1 | 3,929 | 4,072 | +3,62% |
| Laranja | 5 / 2 | 2,441 | 2,509 | +2,76% |

A primeira série coincidiu nas primeiras folhas com a comparação dos métodos de encaixe. No saco 1 extra essa série deu +31,69%. Repeti o bloco inicial completo de cinco folhas sem esse trabalho concorrente e usei todas as cinco repetições, sem escolher as melhores. Guardei a [série inicial](../../../scratch/extracao/face-ajustes/serie-inicial.json), a [repetição](../../../scratch/extracao/face-ajustes/isolado.json) e a [auditoria dos contornos](../../../scratch/extracao/face-ajustes/auditoria.json). O último ficheiro contém os tempos da série inicial. As 43 faces assinaladas mudaram e as restantes 507 ficaram iguais. A comparação pode ser repetida com `python -m tools.diagnostico.extracao.face_comparar base antes depois tempos.json` nas pastas de trabalho indicadas.

### Reprodução e integridade

Segui os comandos da [ronda](../../prompts/2026-12-18-ajustes-face-gpt.md) com uma cópia local de 54 folhas de projeto, preservando a saída inicial de `face_verificar final` como `antes`. A régua, `medir.py` e `face_verificar.py` ficaram intactos. As comparações dos pares e da régua usam os contornos finais. A validação com cinco grupos de folhas usa 27, 27, 27, 26 e 26 peças e o treino de gémeas exclui os scans de teste. O resultado em papel laranja é exploratório.

[V] [53 testes passaram](../../../scratch/extracao/face-ajustes/testes-f.log) com `python -m pytest -q tests/test_scan_contrast.py tests/test_lint.py tests/test_segmentation.py tests/test_shape.py`. Incluem uma cavidade junto a um canto, preservação de um buraco real, mudança do início do polígono, lados limpos e proteção do contacto. [NT] Suite integral de pytest nesta ronda. O `python -m tools.verify` completo manteve as mesmas falhas e as mesmas métricas do golden. A vigilância confirmou 54 folhas, 54 ficheiros de peças e 54 sobreposições no início e no fim. Nenhum dado real foi regravado.

O pre-commit recusou o commit porque o projeto real tem alterações fora do stage. Mantive os dados intactos, sem contornar os hooks. [Alterações desta ronda em patch](../../../scratch/extracao/face-ajustes/ajustes.patch).

### Decisões pendentes

* Avaliar a 54 e os dois casos restantes na galeria antes de decidir se a face pode avançar para o desenho e para o ensaio de sugestões em cópia.
* Decidir se se deve corrigir a numeração no teste do quadrado e separar a referência automática dos contornos manuais.
* Para estudar o recorte da tinta preta, escolher arestas laranja para pintar, incluindo a 54 e uma amostra sem seleção pelos resultados.


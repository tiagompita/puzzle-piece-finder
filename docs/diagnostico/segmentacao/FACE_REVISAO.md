# Revisão dos recortes e do quadrado 10

18 de dezembro de 2026 · `codex/face-ajustes` · comparação com a versão da galeria anotada

## Consegui

A verificação do quadrado 10 passou de 38 para 40 ligações certas em 40 e de 9 para 10 quadrados completos. Na P1255, o primeiro canto da forma usada para pesquisar encaixes mudou. A verificação alinha os quatro cantos da mesma peça pela distância total no scan, mantendo a ordem. Os lados guardados 2 e 3 correspondem aos lados 1 e 2 da pesquisa. O teste continua a exigir o primeiro lugar nos dois sentidos. Só a P1255 precisou da rotação. [Ver as ligações](../../../scratch/extracao/face-revisao/quadrado-10.png).

Na face, a 54 verde tem uma curva mais contínua na parede esquerda do buraco de cima. O canto preto na digitalização laranja recuperou parte da impressão. As duas curvas a mais da ronda anterior desapareceram nos comentários 3 e 4. No 5 recuperaram-se sobretudo os dois cantos à esquerda. O 17 deixou de incluir a ponta da outra peça.

## Não consegui

A discrepância restante entre os dois scans da 54 chega a 1,151 mm no laranja e 0,558 mm no verde. Sem pintura manual dos dois scans não se pode atribuir todo o erro a um deles. A ponta do 14 ficou arredondada, o 30 conserva uma ligeira saliência e o 31 ainda tem uma ponta na margem superior. As mudanças mais pequenas, incluindo 7, 21, 24 e 28, não bastam para dar por resolvidas as 43 marcações.

Restam [duas mordidas acima de 0,5 mm](../../../scratch/extracao/face-revisao/controlos.png). A amarelo vê-se a pintura manual e a azul a face. P0844 passou de 0,593 para 0,593 mm e P1859 de 0,558 para 0,558 mm. O conjunto de peças acima de 0,5 mm manteve-se. Acima de 0,3 mm saiu P0474 e não entrou nenhuma. A sobra média subiu, ainda dentro do limite de 7,9 mm².

## Onde verificar

[Abrir a galeria](../../../scratch/extracao/face-revisao/galeria.html) · [54 verde](../../../scratch/extracao/face-revisao/peca-01.png) · [54 laranja](../../../scratch/extracao/face-revisao/peca-02.png) · [comentário 5](../../../scratch/extracao/face-revisao/peca-05.png) · [margens](../../../scratch/extracao/face-revisao/margens.jpg) · [133 comparações](../../../scratch/extracao/face-revisao/profundidade.json)

As 43 seleções foram localizadas na galeria anterior e agrupadas em 27 peças. Cada comparação usa o scan sem alterações. A contagem de píxeis indica diferenças entre máscaras na seleção aproximada, não acertos. Os números de peça nas folhas são locais.

## Resultado técnico

| Medida | Antes | Depois |
|---|---:|---:|
| 550 peças com estreitos / curvas extra / sem forma | 0 / 2 / 0 | 0 / 0 / 0 |
| Erro médio das 133 arestas em mm | 0,0964 | 0,0963 |
| Média do percentil 95 em mm | 0,269 | 0,263 |
| Falta média em mm² | 3,145 | 3,131 |
| Sobra média em mm² | 7,586 | 7,625 |
| Falta acima de 0,3 / 0,5 mm | 54 / 2 | 53 / 2 |
| RMS mediana dos sacos 2 / 5 em mm | 0,300 / 0,240 | 0,293 / 0,238 |
| Viés de área nos sacos 2 / 5 em mm² | -1,043 / -0,459 | -0,856 / -0,467 |
| Pares com discrepância acima de 0,5 / 1 mm | 61 / 4 | 55 / 2 |
| RMS da 54 em mm | 1,014 | 0,799 |
| Falta máxima no laranja da 54 em mm | 1,506 | 1,151 |
| 324 formas válidas / entalhes | 324 / 0 | 324 / 0 |
| Distância mediana das gémeas em mm | 0,179 / 0,186 | 0,176 / 0,187 |
| Margens mínimas das gémeas | 0,404 / 0,449 | 0,400 / 0,437 |
| Gémeas em primeiro nos dois sentidos, por comparação | 20 / 20 | 20 / 20 |

[Validação por folha](../../../scratch/extracao/face-revisao/validacao.log) · [pares anteriores](../../../scratch/extracao/face-revisao/pares-antes.json) · [pares atuais](../../../scratch/extracao/face-revisao/pares-depois.json) · [auditoria dos contornos](../../../scratch/extracao/face-revisao/auditoria.json)

[Cinco pares acima de 0,6 mm](../../../scratch/extracao/face-revisao/maiores.jpg) · [Três maiores descidas e subidas](../../../scratch/extracao/face-revisao/mudancas.jpg) · [Todos os pares](../../../scratch/extracao/face-revisao/diferencas-pares.json)

Dos 162 pares, 12 melhoraram mais de 0,01 mm, 18 pioraram mais de 0,01 mm e os outros 132 variaram até 0,01 mm. A variação da RMS mede a diferença entre digitalizações, sem indicar qual delas representa melhor a peça. Há casos individuais que pioram. Os valores nas imagens identificam folha e posição local. A 54 do saco 2 corresponde à posição 4 da folha 1 verde e à 11 da folha 2 laranja.

A regra procura textura contínua e tinta escura adjacente, compara a cor com a do papel local e identifica intervalos de papel entre peças ou na margem do scanner. Usa as outras deteções como limites. Num recorte isolado com contacto mantém a fronteira atribuída. A suavização local dá menos peso aos deslocamentos para dentro. Não usa números de peça, ficheiro ou nomes de cores. Os limiares foram ajustados neste conjunto. A avaliação por cinco grupos de folhas separa os dados de treino do modelo, mas a escolha dos parâmetros observou estes resultados. Um lote independente continua a ser necessário para medir a generalização.

Passaram 84 testes. Foram alteradas 208 faces. Não mudou nenhum dos 550 contornos de índice nem das 227 medições automáticas de referência. Os 31 scans de referência mantiveram as contagens. A face é opcional e continua separada do desenho, importação e sugestões. Os dados reais, correções manuais, calibração e referência ficaram intactos.

A verificação completa passou de cinco para quatro falhas, código 4 nas duas execuções. Mantêm-se 11 arestas manuais fora do índice, diferenças de corda de 0,395 mm na P0223 e 0,989 mm na P0613, e quatro perdas de primeiro lugar do molde. [Antes](../../../scratch/extracao/face-revisao/verify-antes.md) · [depois](../../../scratch/extracao/face-revisao/verify-depois.md) · [testes](../../../scratch/extracao/face-revisao/testes.log).

## Tempos

Mediana em segundos de três extrações completas com face por versão em cada folha, alternando a ordem. Não inclui treino. Houve validações em paralelo no PC. O máximo foi 8,73 %. Ficaram 12/12 até +10 % e 12/12 abaixo de +30 %. [Todas as leituras](../../../scratch/extracao/face-revisao/tempos.json).

| Folha | Antes | Depois | Variação |
|---|---:|---:|---:|
| lote01_20261216_222906_lote1_extra | 4,911 | 4,898 | -0,28 % |
| lote02_20261217_194301_lote_2_p1 | 6,720 | 7,047 | 4,86 % |
| lote02_20261217_194301_lote_2_p2 | 1,915 | 2,054 | 7,29 % |
| lote05_20261217_194306_lote_5_p1 | 5,871 | 6,016 | 2,46 % |
| lote05_20261217_194306_lote_5_p2 | 2,343 | 2,480 | 5,84 % |
| lote12_20261215_191018_lote_12_p1 | 7,339 | 7,564 | 3,07 % |
| lote12_20261215_191018_lote_12_p2 | 5,725 | 6,224 | 8,73 % |
| lote13_20261215_191006_lote_13 | 4,749 | 5,076 | 6,88 % |
| lote2_laranja_p1 | 4,472 | 4,702 | 5,15 % |
| lote2_laranja_p2 | 2,704 | 2,575 | -4,78 % |
| lote5_laranja_p1 | 4,023 | 4,220 | 4,88 % |
| lote5_laranja_p2 | 2,507 | 2,573 | 2,67 % |

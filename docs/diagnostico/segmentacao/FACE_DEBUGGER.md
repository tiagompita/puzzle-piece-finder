# Debugger interativo da face sem sombra

18 de dezembro de 2026 · pedido: `privado/prompts/2026-12-18-claude-debugger-face.md` · código: `tools/diagnostico/extracao/face_debugger/`

Ferramenta local de diagnóstico para mexer nos valores da face sem sombra (`src/leitura/scan_face.py`) e ver logo no scan o que entra e o que sai do recorte. Não liga a face à importação, ao desenho nem às sugestões; não escreve no projeto nem na pasta de dados; não muda os valores do programa.

## Arrancar

PowerShell, na raiz do repositório (`D:\DEKSTOP\puzzle_piece_finder`):

```powershell
.\.venv\Scripts\python.exe -m tools.diagnostico.extracao.face_debugger --dados D:\DEKSTOP\ppf-ajustes-1218
```

Abre sozinho `http://127.0.0.1:8791/` (só nesta máquina: o servidor escuta em 127.0.0.1). `Ctrl+C` fecha.

- `--dados`: pasta só de leitura com `<chave da folha>.jpg` e `alpes/` (cópia do projeto: `puzzle.json`, `overrides.jsonl`, `scans/`). É a mesma disposição da pasta de trabalho da última ronda.
- `--trabalho` (por omissão `scratch\face_debugger`, fora do git): caches `.npz` sem pickle, modelos `.yml`, experiências `.json`, imagens `.png`. Apagar a pasta volta ao arranque a frio.
- `--porta` (8791), `--sem-browser`.

A primeira abertura lê as 12 folhas de trabalho e as 41 folhas com arestas pintadas e treina o modelo uma vez (a barra diz o passo). Depois disso o modelo e as folhas vêm da pasta de trabalho. Mexer nos controlos nunca treina nada: os valores da faixa de treino ficam fixos.

## O que tem

- **Esquerda**: procura por saco, papel, folha e posição; anterior/seguinte (`,` e `.`); as 43 marcações (as 8 prioritárias com ★), as 550 peças por folha, as 133 arestas pintadas e as favoritas (`F`).
- **Centro**: antes | depois com zoom e arrasto sincronizados (roda, arrastar, duplo clique = peça inteira), modo A/B (`B`), sobreposto e scan sem linhas (`H` enquanto premido); contorno vetorial fino; camadas ligáveis; «Zona marcada» com contexto; escala em mm; posição do cursor em px do scan; «Outro papel» sobrepõe a mesma peça física do outro papel, alinhada, com o erro.
- **Direita**: 11 controlos principais e os restantes 48 por etapa. Cada um com cursor, caixa numérica (aceita vírgula), passo fino (− / +), unidade, valor inicial, diferença, ajuda e reposição individual. «Repor tudo» volta à referência.
- **Inspetor** (clicar no contorno): perfis ao longo da normal (luminância, distância à cor do papel, textura, as duas florestas e a mistura com o limiar), sombra estimada, limites de contacto e de outras peças, termos da proteção da tinta e, numa mancha de tinta, os valores medidos, os limiares e a condição que a aceitou ou rejeitou.
- **Ganho/perda** (verde/magenta) é alteração face à referência congelada. **Erro comprovado** só existe onde há pintura manual; sem ela a página escreve «sem referência manual».
- **Experiências**: anular/refazer, guardar com nome e notas, exportar/importar JSON validado, exportar PNG (scan, antes, depois, escala, valores alterados). Cada registo guarda a chave da folha, o hash do scan, a peça, a resolução, a versão do código, a configuração e o modelo. NaN, infinitos, intervalos incoerentes, versões incompatíveis e campos desconhecidos são recusados.
- **Em muitas peças**: «Nas marcadas», «Nas 550», «Nas 133 arestas» (cada aresta vista por um modelo treinado sem a folha dela), com progresso, cancelar, resumo das falhas que aparecem e desaparecem por peça e tabela ordenável (clicar abre a peça); «Favoritas lado a lado».

## Como está feito

- `src/leitura/scan_face.py`: os 59 valores estão em `FaceParams` (imutável, com etapa, intervalo, passo, unidade e ajuda em cada campo); `PARAMS` é a única fonte dos valores iniciais para o algoritmo, a página e os testes. Todas as funções recebem `params=` por chamada: nenhum global muda durante um pedido. `_raw_face` ficou composta por `_probabilities` (florestas) e `_face_from` (limiar e proteção), para a cache por etapas.
- `motor.py`: a mesma janela, origem, fundo Lab, resolução e ordem do scan que `segment_scan(face_models=…)`; quatro etapas (`probabilidade → limiar → reparo → refino`) guardadas por sessão e peça; um valor alterado refaz só a partir da primeira etapa que toca (`FaceParams.stage`).
- `servidor.py`: FastAPI só em loopback; a API aceita apenas folhas, peças e nomes de experiência conhecidos (nunca caminhos); os lotes cedem aos pedidos da interface.
- `pagina/`: HTML/JS/CSS sem dependências nem pedidos externos; um pedido em voo de cada vez, o último valor ganha, respostas de uma peça já fechada são descartadas.

## Provas

| O quê | Resultado | Estado |
|---|---|---|
| Configuração única não muda nenhum recorte | 550 peças nas 12 folhas contra o código de `5c1c84f`: 0 diferenças em contorno (ponto a ponto), motivos de revisão, classe e índice (`equivalencia.py`) | [V] |
| A referência do GPT reproduz-se na nuvem | código original `5c1c84f` contra `final7/face` do PC: diferença máxima 1,6e-12 px, 0 diferenças em motivos, classe e índice | [V] |
| Pré-visualização = execução direta | browser: face final igual à de um cálculo de raiz com a mesma configuração; teste: igual a `segment_scan(face_models=…)` na folha sintética | [V] |
| «Nas 133 arestas» com os valores iniciais | média 0,0963 mm, p95 0,263 mm, falta 3,13 mm², sobra 7,62 mm², 53 > 0,3 mm e 2 > 0,5 mm (os números da referência) | [V] |
| «Nas 550» com os valores iniciais | 0 estreitos, 0 curvas a mais, 0 peças mudam | [V] |
| P0844 fora do treino | peça comida até 0,59 mm (referência 0,593) | [V] |
| Par da 54 (verde n.º 4 ↔ laranja n.º 11) | falta até 1,15 mm no laranja e 0,56 mm no verde depois de alinhar (referência 1,151 / 0,558) | [V] |
| Browser real (Chromium) | arrasto rápido, troca de peça a meio de pedidos, zoom, repor exato, reabrir sessão, duas sessões isoladas, cancelar, importar inválidos recusados | [V] |
| Índice | não tocado: a ferramenta só lê `contour` | [V] |

### Tempos (contentor da nuvem, poucos núcleos; no PC [NT])

Do gesto no cursor até ao desenho, a quente, na 54 verde:

| Controlo (etapa refeita) | mediana | p95 |
|---|---:|---:|
| Probabilidade da face (limiar) | 68 ms | 104 ms |
| Peso da 1.ª floresta (limiar) | 68 ms | 85 ms |
| Raio do reparo (reparo) | 51 ms | 57 ms |
| Textura de recuperação (refino) | 19 ms | 35 ms |
| Suavização livre (refino) | 18 ms | 30 ms |
| Probabilidade, com «Nas 550» a correr | 94 ms | 241 ms |

Meta do pedido: mediana ≤ 100 ms e p95 ≤ 250 ms a quente [V nestas medições]. «Nas marcadas» 6 s, «Nas 133 arestas» 23 s, «Nas 550» 54 s.

Arranque a frio (pasta de trabalho vazia): 211 s até poder usar (12 folhas ≈ 40 s, 41 folhas das arestas ≈ 150 s, treino ≈ 15 s) e 392 s até a referência das 550 peças e os cinco modelos da validação estarem prontos. Arranque a quente ≈ 10 s. As folhas lidas ficam guardadas pela assinatura do código da segmentação e o modelo pela das amostras e do treino: mexer numa regra da face não obriga a ler as folhas nem a treinar outra vez.

## Primeira comparação de candidatos (feita com a ferramenta)

Um valor mexido de cada vez, pelos lotes «Nas marcadas» e «Nas 133 arestas»; limites históricos: média ≤ 0,100 mm, p95 ≤ 0,275 mm, sobra ≤ 7,9 mm². «Marcadas» = área ganha / perdida nas peças verdes marcadas face à referência (alteração, não erro).

| Variante | média mm | p95 mm | falta mm² | sobra mm² | comida > 0,3 / > 0,5 | aparecem / desaparecem | marcadas +/− mm² |
|---|---:|---:|---:|---:|---:|---|---:|
| referência | 0,0963 | 0,2626 | 3,131 | 7,625 | 53 / 2 | | |
| probabilidade 0,41 | 0,0989 | 0,2698 | 2,821 | **8,228** | 52 / 2 | +2 / −3 | +32,5 / −16,6 |
| probabilidade 0,45 | 0,0949 | 0,2582 | 3,459 | 7,130 | **59 / 4** | +7 / −1 | +22,0 / −38,7 |
| ponta 5,0 | 0,0974 | 0,2675 | 3,104 | 7,788 | **51** / 2 | 0 / −2 (P0315, P0649) | +9,8 / −11,2 |
| canto 2,6 | 0,0973 | 0,2658 | 3,086 | 7,815 | 52 / 2 | 0 / −1 (P0856) | +14,9 / −13,5 |
| ponta 5,0 + canto 2,6 | 0,0984 | 0,2699 | 3,059 | **7,979** | 50 / 2 | 0 / −3 | +17,0 / −18,3 |
| suavização livre 0,50 | 0,0963 | 0,2624 | 3,132 | 7,627 | 54 / 2 | +1 (P0474) / 0 | +0,3 / −0,3 |
| suavização livre 0,70 | 0,0963 | 0,2620 | 3,128 | 7,620 | 52 / 2 | 0 / −1 | +0,8 / −0,9 |
| suavização após ganho 0,35 | 0,0963 | 0,2625 | 3,132 | 7,627 | 53 / 2 | | +3,1 / −3,0 |
| textura 2,8 | 0,0978 | 0,2706 | 3,129 | 7,795 | 54 / 2 | +1 / 0 | +17,9 / −9,3 |
| textura 3,6 | 0,0956 | 0,2589 | 3,134 | 7,545 | 53 / 2 | | +5,4 / −20,2 |
| raio do reparo 0,8 | 0,0963 | 0,2626 | 3,130 | 7,625 | 53 / 2 | | +5,8 / −10,5 |
| projeção do papel 0,60 | 0,0963 | 0,2626 | 3,131 | 7,628 | 53 / 2 | 1 curva a mais nova | +6,9 / −2,2 |
| peso 0,45 | 0,0960 | 0,2615 | 3,119 | 7,598 | 56 / 2 | +3 / 0 | +21,4 / −17,4 |
| peso 0,65 | 0,0975 | 0,2672 | 3,160 | 7,720 | **58 / 4** | +5 / 0 | +15,9 / −22,7 |

Leitura [V nas medições, NT a olho pelo Tiago]:

- Nenhum controlo global resolve sozinho as pontas e os cantos em falta das marcações prioritárias: mexer na probabilidade troca peça comida por sombra a mais quase um para um, e passa o limite da sobra (0,41) ou cria mordidas novas (0,45).
- O único candidato dentro dos três limites e sem falhas novas é **ponta 5,0** (`face_ajustes/candidato-pontas-5.json`, importável pela página): duas mordidas > 0,3 mm desaparecem, nenhuma aparece; nas 550 peças mudam 498 (+83 / −30 mm² no total), 0 estreitos, 0 curvas a mais, 0 motivos e 0 classes mudam. O ganho é pequeno e a média sobe 0,001 mm. Não é o valor do programa: fica como candidato até o Tiago aprovar.
- Juntar ponta e canto passa o limite da sobra (7,979 > 7,9): recusado.
- Pequenas mexidas dão ganhos e perdas ao mesmo tempo nas mesmas peças: as etapas a seguir (reparo, recuperação de tinta) reagem em cadeia. É o sinal de que o que falta é local (pontas junto à sombra, impressão preta contra sombra no laranja) e pede uma regra nova, não um número diferente.

## Ajuste local do limiar: levar um recorte até perto de perfeito (2026-12-18, 2.ª ronda)

Pedido do Tiago (15:09): «O debugger não está pronto enquanto não conseguir ajustar um recorte até ficar perto de perfeito».

**Onde se perdem as pontas e os cantos** (133 arestas pintadas, fora do treino, mordidas > 0,3 mm): 80 de 103 já faltam no
limiar da probabilidade (o modelo hesita, probabilidade média 0,21 contra o limiar 0,43); 23 estão fora da semente (o modelo
nem é consultado ali). Nenhuma se perde na proteção, no reparo ou no refino. Mudar um valor global não chega: com o melhor de
30 combinações escolhido peça a peça (oráculo), o erro médio só desce de 0,096 para 0,088 mm e nenhuma peça fica perto da
pintura.

**O que funciona**: o mapa de probabilidade já tem a borda certa, mas não no mesmo nível em toda a volta. Escolhendo o nível
por troço de 2 mm, as 133 arestas ficam no limite da própria medição (distância média 0,096 mm, chão ≈ 0,085; pontos a mais
de 0,3 mm 8,3 % → 0,4 %). O nível certo de cada troço não se adivinha por sinais simples (lado da sombra, luminância dentro e
fora, croma: correlação ≤ 0,17), por isso ainda não há regra automática.

**No código** (desligado por omissão, sem ajustes a face é a mesma: 550 peças, 0 diferenças):
- `scan_face.local_threshold` e `_face_from(..., local=)`: cada ajuste `(x, y, delta, raio_mm)` soma uma gaussiana ao limiar
  só à volta do ponto; a borda continua a ser a linha onde a probabilidade cruza o limiar (segue a imagem, não é um traço à
  mão). Onde o limiar sobe, a proteção da tinta não volta a empurrar a borda para fora (`_protect_edge(hold=)`).
- `motor.calcular(locais=)` (refaz a partir do limiar; as florestas ficam em cache), `motor.ajustar_a_pintura` (como uma
  pessoa com o pincel: um ponto por mm da aresta, 6 passagens), `POST /api/ajustar`; ajustes validados (até 3000, delta até
  ±0,55, raio 0,2–3 mm) e guardados nas experiências (`locais`).
- Página: «Inspecionar | + peça | − peça» (teclas 1/2/3; Alt inverte; Ctrl+arrastar move a vista), raio e força, «Limpar
  ajustes», «Ajustar à pintura» (só com pintura), pontos verdes/magenta na camada «Ajustes locais»; anular/refazer, sessão e
  experiências incluem os ajustes da peça.

**Medido** (`ajustar_a_pintura` nas 132 arestas com face, valores iniciais): erro médio 0,096 → 0,057 mm, p95 0,261 → 0,150 mm,
peças com p95 ≤ 0,15 mm e nenhum ponto a mais de 0,25 mm: 0 → 78; mordidas > 0,3 mm 52 → 11 peças; sobra > 0,3 mm 126 → 29
peças; 36 s para as 132. As que ficam são sobretudo onde o modelo não vê a peça (fora da semente) e cantos que o refino
arredonda. Imagem: `/mnt/project-files/face-debugger/pincel_pontas.jpg` (marcações 7, 14, 21, 29 com 4–9 toques do pincel).

**Tentado e deitado fora**: «zonas onde o modelo hesita, largas e com grão de impressão» como regra automática. Nas 133
arestas quase todas essas zonas são sombra (6 de peça contra 178 de sombra); o pó no vidro dentro da sombra parece grão de
impressão. Ganho nulo (média 0,0963 → 0,0969).

**O que isto não é**: um ajuste local vale para uma peça; não muda o programa. Serve para mostrar até onde a imagem deixa
chegar e para recolher, peça a peça, o limiar certo de cada troço (ficam nas experiências), que é o material para treinar uma
regra automática.

## Um lado de cada vez (2026-12-18, 3.ª ronda, ideia do Tiago)

Pedido: tratar cada lado como independente, ajustar a lateral e a curva do encaixe/buraco à parte, com os cantos no
cruzamento das retas. Duas perguntas, medidas nas 133 arestas pintadas (erro médio por ponto da pintura; guiões
descartáveis `lados.py`/`lados_an.py`):

| variante | média mm | p95 mm | peças com > 0,3 mm | perto de perfeito |
|---|---|---|---|---|
| hoje | 0,104 | 0,278 | 127 | 0 |
| melhor valor por peça (com a pintura: batota) | 0,093 | 0,247 | 113 | 4 |
| melhor valor por lado (batota) | 0,087 | 0,236 | 113 | 4 |
| melhor valor por lado, lateral e encaixe/buraco à parte (batota) | 0,080 | 0,217 | 108 | 6 |
| regra geral por lado (sem batota: classe do lado × virado à sombra, deixando a peça de fora) | 0,101 | 0,274 | 119 | 0 |
| pincel / «Ajustar à pintura» (2.ª ronda) | 0,057 | 0,150 | — | 78 |

- **Manual, por lado: ajuda mas não chega sozinho.** Um valor por troço tira ≈ um quarto do erro; o resto está
  dentro do troço (uma ponta comida não se corrige subindo o lado todo). Complementa o pincel, não o substitui.
- **Automático: não.** O melhor valor por lado é quase sempre 0 ou +0,06 (423 de 532 lados) e não se prevê: correlação
  com o lado virado à sombra 0,16, com a claridade 0,01, com a cor 0,03. A regra geral por lado ganha 3 %.
- Os cantos no cruzamento das retas são o que o vetor já faz (`src/desenho/vetor.py`); desenhar a face em vetor não muda
  o erro (0,0963 → 0,0966, estudo anterior).

Na página: ferramenta «Um lado» (tecla 4). O servidor (`POST /api/trocos`, `Motor.trocos`) lê o vetor da face atual e
devolve 12 troços numa peça com 4 encaixes/buracos (por lado: canto, lateral = as duas retas do ombro, curva), com
nomes pela posição no scan («Encaixe do lado da direita»). Mexer na barra põe o mesmo ajuste do limiar em pontos a
cada mm do troço (raio `TROCO_RAIO_MM` 1,05 mm, para os distinguir do pincel); o troço escolhido guarda as âncoras e
o valor lê-se dos ajustes locais, por isso anular, refazer, experiências e sessão funcionam como no pincel. Testado:
`tests/test_face_debugger.py::test_trocos_dividem_a_face_e_mexer_num_so_muda_esse_lado` (longe do troço nada muda)
e no browser (Chromium: escolher, barra, anular/refazer, «Repor este», trocar de peça; 0 erros de consola).

## Limites conhecidos

- A troca de papel só existe nos sacos 2 e 5 (os únicos com as duas digitalizações) e precisa de a referência das folhas estar pronta (uns minutos depois do primeiro arranque).
- Nas arestas pintadas a peça é vista numa janela isolada, com o modelo sem a folha dela; pode diferir do que a folha inteira dá (a página diz qual das duas vistas está aberta).
- Os tempos são do contentor; no PC do Tiago não foram medidos.
- Firefox/Safari e ecrãs abaixo de 1100 px [NT].
- Numa peça encostada a outra, um ajuste «+ peça» que bata no limite de contacto deixa o contorno em escada (o corte pelo
  limite devolve o contorno em píxeis), por exemplo na marcação 14.
- Os ajustes locais não entram nos testes em lote (são de uma peça só).

# Debugger interativo da face sem sombra

18 de dezembro de 2026 · pedido: `docs/prompts/2026-12-18-claude-debugger-face.md` · código: `tools/diagnostico/extracao/face_debugger/`

Ferramenta local de diagnóstico para mexer nos valores da face sem sombra (`src/scan_face.py`) e ver logo no scan o que entra e o que sai do recorte. Não liga a face à importação, ao desenho nem às sugestões; não escreve no projeto nem na pasta de dados; não muda os valores do programa.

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

- `src/scan_face.py`: os 59 valores estão em `FaceParams` (imutável, com etapa, intervalo, passo, unidade e ajuda em cada campo); `PARAMS` é a única fonte dos valores iniciais para o algoritmo, a página e os testes. Todas as funções recebem `params=` por chamada: nenhum global muda durante um pedido. `_raw_face` ficou composta por `_probabilities` (florestas) e `_face_from` (limiar e proteção), para a cache por etapas.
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

## Limites conhecidos

- A troca de papel só existe nos sacos 2 e 5 (os únicos com as duas digitalizações) e precisa de a referência das folhas estar pronta (uns minutos depois do primeiro arranque).
- Nas arestas pintadas a peça é vista numa janela isolada, com o modelo sem a folha dela; pode diferir do que a folha inteira dá (a página diz qual das duas vistas está aberta).
- Os tempos são do contentor; no PC do Tiago não foram medidos.
- Firefox/Safari e ecrãs abaixo de 1100 px [NT].

# 2026-12-14 (noite) — Afinar o recorte com os votos e com os recortes manuais; curvas do vetor mais redondas

## Porquê
O Tiago acabou de votar em «Escolher recortes» (64 peças) e pediu: comparar os votos; analisar o histórico dos recortes manuais dele (o que pintou como peça e como fundo) para afinar o algoritmo; saber se as peças pixelizadas no teste são do scan ou do ecrã; arredondar a passagem do lado para o encaixe/buraco no vetor (faz quase 90°, difícil de corrigir à mão). O fundo com padrão ficou com o coordenador, fora desta ronda.

## Decisões
- Uma mudança só entra se ficar mais perto dos recortes manuais (a verdade de terreno): entrou o arredondamento das junções do vetor; o corte aprendido ficou como protótipo medido, à espera da decisão do Tiago (o `CLAUDE.md` põe classificação por ML fora do âmbito; aqui é um classificador por píxel da faixa da borda, treinado só com os recortes dele).
- Vetor (`vetor-9`): o ombro acaba `JUNTA_RECUO_MM` = 0,6 mm antes do último ponto colado à reta e a curva leva os pontos desse troço. `N_CABECA` fica em 12 (16 é um pouco melhor contra as arestas, igual no automático; uma mudança de cada vez).
- A imagem do teste de votação: tudo ampliado primeiro (Lanczos, alfa suave) e a linha desenhada no tamanho final; 900 px.

## Prompt verbatim
Mensagem do Tiago de 2026-12-14 19:08 (pela conversa do projeto, com 4 imagens), tratada com /prompt.

## Resultado para o Tiago
**Consegui:** as curvas onde o lado passa para o encaixe ou buraco ficaram redondas na linha do vetor (no tabuleiro e no «Corrigir recorte»). As imagens de «Escolher recortes» ficaram nítidas. Comparei os teus votos e medi onde o recorte automático falha contra os teus 100 recortes manuais. Um teste em que o programa aprende o corte com os teus recortes ficou bem mais perto deles do que o corte de hoje.
**Não consegui / ficou por fazer:** o corte aprendido ainda não está no programa: é um teste fora dele, à espera da tua decisão. O recorte automático de hoje continua igual, tirando as curvas.
**Onde verificar:** `src/vetor.py` (`JUNTA_RECUO_MM`), `src/validacao_recortes.py` (`imagem_de`), `tools/diagnostico/recorte_aprendido/`, `docs/diagnostico/recorte_aprendido/`.
**Precisa de ti:** decidir se o corte aprendido entra no programa como mais uma opção no teste «Escolher recortes».

## Resultado técnico
- **Votos** (64 peças, `votos2.py`): «nenhum está bom» 31 (48 %; montanha 10/14), e o Tiago corrigiu à mão as 31; «com sombra» 0/64; frente a frente (só peças em que os dois eram opções diferentes): hoje 17 × leve 7; tudo 7 × hoje 4; tudo 6 × curvas 2; nas 26 peças em que a cor mudava o desenho: 13 nenhum, 9 com cor, 4 hoje. Leitura: o nível não é o problema em metade das peças; onde a cor atua ganha mais vezes do que perde, mas falha metade.
- **Onde o desenho de hoje falha** contra 100 arestas pintadas (`onde.py`; + sobra, − come; fração da borda com erro > 0,25 mm): come a O (19 %) e SO (16 %), nos lados lisos virados para a sombra (35 %) e nos cantos (16 %); deixa sobra a S (27 %) e SE (26 %), nos pescoços dos encaixes (36 %) e nas cabeças dos buracos (22 %). Áreas médias: sobra 6,2 mm², come 9,3 mm² [V].
- **Limite do modelo «sombra = peça deslocada»** (`larg.py`, `orac.py`): largura da sombra por peça O 1,02 ± 0,19 mm, S 1,10 ± 0,14; a posição na folha explica pouco (O: dp 0,185 → 0,165); mesmo com o deslocamento certo de cada peça (oráculo) a distância só desce 0,144 → 0,136 mm [F]. Afinar deslocamentos não resolve.
- **Corte aprendido** (`aprende.py`): `cv2.ml.RTrees` (25 árvores, prof. 10) por píxel da faixa −0,4…2,6 mm da borda do índice, 19 atributos (distâncias ao índice e ao corte traçado, normal, Lab, Lab relativo ao interior, variação de L* ao longo da normal para dentro/fora), 1200 píxeis por peça; 5 partes por peça. Distância média de fronteira 0,140 → 0,083 mm (com vetor 0,090); sobra 6,20 → 4,74 (3,09 com vetor); come 9,30 → 4,48 (6,90 com vetor) mm²; 96 de 100 peças melhores [V]. Reservas: as 100 peças são as que o Tiago achou mal recortadas (viés de seleção); não testado no tabuleiro nem em peças que ele deixou como estavam [NT].
- **Junções do vetor** (`junta.py`, vetor ajustado à própria aresta): erro médio a ≤ 1,5 mm das junções 0,071 → 0,045 mm, p95 0,195 → 0,111, dobra máxima em 0,3 mm 67° → 33°, erro em toda a peça 0,051 → 0,045, falhas 1 → 0 em 100; no automático contra as arestas igual (0,141 → 0,140) e falhas 2 → 0 [V]. `tests/test_vetor.py::test_passagem_do_lado_para_o_encaixe_e_uma_volta`.
- **Pixelização**: as 41 folhas são de 300 dpi (1 px = 0,085 mm; uma peça tem ≈ 220 px); o programa lê o scan inteiro. A imagem do teste ampliava a linha e o alfa depois de desenhados (quadradinhos): corrigido. O editor mostra os píxeis reais ampliados [V].
- Pull no PC por bundle; os dados do PC (votos, overrides, scans) foram lidos de uma cópia.

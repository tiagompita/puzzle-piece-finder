# 2026-12-18 — Extração das peças em qualquer papel com contraste

## Porquê

O Tiago redigitalizou os sacos 2 e 5 em papel laranja e não quis importar: acha a extração irrealista (cor cortada,
dentes, peças comidas) no verde e no laranja. Pediu um prompt para rever a extração de raiz, com critérios fixados
antes, e mandou arrancar uma thread com esse prompt («Arranca aqui com esse exato prompt gerado»).

## Decisões

- A silhueta do índice continua a incluir a sombra (convenção do encaixe): mudar isso é decisão do Tiago, com
  recalibração. Por isso os critérios 3 e 4 (forma) não são atingíveis nesta ronda; ficou medido porquê.
- O passo novo («peça inteira») corre no fim, depois dos contactos e das baías, para as folhas do golden ficarem
  iguais ponto a ponto. Não se refez o golden nem se congelou a baseline.
- Mordidas pequenas: implementadas e medidas, **desligadas** (mudam 6 peças do golden).
- Nenhum número por papel: o limiar 22 que resolve o laranja não entrou (não há regra que o tire da folha).
- Recusado: dependências novas, ML na extração.

## Prompt verbatim

# Prompt: extração das peças de um scan, para qualquer papel com contraste

> Prompt autónomo para outra IA (GPT) e para uma thread nova (Fable 5.2, esforço alto). Escrito em 2026-12-18
> pelo Claude Code, a pedido do Tiago, a partir do código no `main` (commit `bec2864`) e das medições desta semana.
> Lê tudo antes de começar. Trabalha até ao fim sem parar para perguntar. Escreve as perguntas e as decisões que
> ficarem em aberto numa lista no fim do relatório.

---

## 1. Quem és e o que se pede

És um engenheiro de visão computacional. Vais rever e reescrever, onde for preciso, a **extração das peças** de um
scan plano de peças de puzzle soltas. A extração é o passo que, a partir da imagem da folha, decide:

- que peças existem;
- qual é a silhueta exata de cada uma.

Hoje a extração falha de maneiras que o utilizador (o Tiago) vê a olho e não aceita:

- **peças comidas:** falta-lhes um bocado de cor ou um lóbulo inteiro;
- **silhuetas irrealistas:** lados com dentes e entalhes, que nenhuma peça de puzzle real tem;
- **coisas que não são peça dentro do contorno:** a tira branca da borda do scan, a sombra.

O Tiago diz, e tem razão no princípio, que **desde que o papel tenha contraste com a peça, a peça tem de sair inteira
e com a forma certa**. A extração não pode depender de uma cor de papel em particular. A cor do papel serve só para
dar contraste.

Quero de ti:

1. Um **diagnóstico** de onde e porquê o código atual perde ou estraga as peças, com provas: imagens e números.
2. Uma **extração nova ou corrigida** que funcione no papel verde e no papel laranja (e em qualquer papel saturado),
   com uma silhueta que respeite a forma de uma peça do puzzle (secção 5).
3. As **medições** antes e depois contra a verdade de terreno que existe (secção 6), com os critérios da secção 7.

---

## 2. O projeto em poucas linhas

Repositório: `github.com/tiagompita/puzzle-piece-finder`. Python 3.13, OpenCV 4.11 (fixo), numpy, Pillow.
O código está em `src/` (indentação com tabs, `__all__` em cada módulo, docstrings).

- **Puzzle:** Clementoni 3000 «The Alps» (ref. 33545), grelha 64 × 47 = 3008 peças. Célula nominal ≈ 18,5 × 17,9 mm.
- **Captura:** o Tiago espalha ≈ 30–80 peças soltas numa folha de papel colorido, com pelo menos 5 mm entre elas, e
  digitaliza num scanner plano a **300 dpi** (1 px = 0,0847 mm). Cada saco físico é um «lote». A folha chega como JPG
  ou como PDF (o JPEG embutido é extraído sem recompressão em `src/sheets.py`).
- **Para que serve a silhueta:** é o centro do programa.
  - **Gémea:** o corte é simétrico por 180°. A peça (l, c) tem o mesmo corte que a (48 − l, 65 − c), o que dá 1504
    pares. Encontra-se a gémea pela forma.
  - **Molde do buraco:** que peça solta encaixa num buraco do tabuleiro, pelos lados das vizinhas.
  - **Grupos entre soltas:** que peças soltas encaixam umas nas outras.
  - **Desenho do tabuleiro:** a imagem da peça recortada, colocada no lugar.

  Uma silhueta comida 0,5 mm num lado já muda as sugestões. A forma é medida em mm.
- **Estado atual:** 2489 peças no índice, 1382 já colocadas no tabuleiro físico, 62 folhas importadas.

Lê antes de mexer: `CLAUDE.md` (regras do projeto e o mapa de módulos), `ARCHITECTURE.md`, `docs/estado-e-plano.md`,
`docs/decisoes.md` (sobretudo as entradas de 2026-12-17 e 2026-12-18), `docs/diagnostico/segmentacao/` (CONTACTOS.md,
COMIDO.md, PRADO.md) e `docs/diagnostico/fundo/`.

---

## 3. Como funciona hoje a extração (o que vais rever)

Tudo em `src/segmentation.py` (≈ 3360 linhas). O caminho dos scans é `segment_scan` (linha ≈ 3114), chamado por
`src/ingest.py::segment_sheet`:

1. **`segment_pieces`** (≈ 2868) corre numa **resolução de trabalho reduzida** e decide **que peças existem**.
   - O primeiro plano é a distância Lab ao fundo, dominada pela croma (`luma_weight` 0,075); o fundo vem de
     `_border_background`.
   - Depois vêm um limiar (Otsu centrado no planalto + histerese), limpeza morfológica, separação de peças que se tocam
     (seam-carve / watershed) e componentes ligadas.
   - **Um bocado da peça que aqui se separa do resto e é pequeno é deitado fora, e nunca mais volta.**
2. **Limiar fino em resolução total:** `_rim_background` mede o fundo numa faixa a 8,5–21 mm da borda da folha (mediana
   + moda robusta). Desde 2026-12-17, se a faixa estiver tapada por peças, a moda recomeça do pico do histograma.
   - Distância híbrida `sqrt(0,5·dL² + da² + db²) > 28` (unidades Lab de 8 bits), em `_scan_open_mask`.
   - Esse limiar só vale numa **banda de 1,5 mm à volta do contorno do passo 1** e dentro da célula de Voronoi da peça.
     Por isso, **o que o passo 1 perdeu a mais de 1,5 mm não se recupera.**
3. `_scan_texture_gain` (2026-12-17/18): a impressão tem textura de pontos e o papel é liso. Manchas texturadas que o
   limiar de cor perdeu voltam a entrar se estiverem perto do limiar (D ≥ 0,8 × 28).
4. `_frame_strip_mask`: tira a faixa de papel branco na borda do scan (problema S3).
5. `_recover_scan_bays`: recupera baías e encaixes inteiros que ficaram fora (`_BAY_TABS`).
6. Separação de peças em contacto por conectividade aos núcleos e, sem folga visível, por watershed com marcadores
   (black-hat(L*) + gradiente Lab).
7. `_flag_suspect_cuts`: marca suspeitas (`apendice`, `corte_de_contacto`, `baia`). É só uma marca: o contorno não muda.
8. `src/shape.py::analyse` tira da silhueta os cantos, os 4 lados (corda, tipo F/T/B, perfil), a classe e o vetor
   livre. Não corrige a silhueta.

**A sombra do scanner:** a lâmpada do scanner deixa uma faixa escura de 0,6 a 1,6 mm nos lados S e O de cada peça
(a sombra é a peça deslocada ≈ (1,0; −1,0) mm, mais um 2.º deslocamento (0,4; −0,9)). Hoje **o índice inclui a
sombra** de propósito: a silhueta fica ≈ 0,48 mm maior do que o corte real, e as calibrações do encaixe foram medidas
assim. A sombra só sai no desenho (`src/sombra.py`, `src/vetor.py`, `src/recorte_aprendido.py`). Decide e diz se a
nova extração mantém esta convenção, ou propõe outra com o custo de recalibrar.

**Regra do Tiago:** a sombra é removida, nunca pintada com a cor da peça.

**Depois da extração, só no desenho** (não mexe no índice):

- `src/vetor.py` redesenha a borda como retas, cantos em arco e uma curva B-spline por encaixe ou buraco, e já aplica a
  regra «um lado = reto, buraco ou encaixe» (`_sem_entalhes`, `ENTALHE_MAX_MM` 2,0).
- `src/recorte_aprendido.py` corta por píxel com `cv2.ml.RTrees`, treinado nas arestas pintadas pelo Tiago (só no
  papel do perfil, verde).
- O molde do buraco lê também esta forma aprendida.

Ou seja, **a regra da forma existe para o desenho, mas não na extração**: a silhueta do índice pode ter dentes.

---

## 4. Os problemas medidos (factos, com onde ver)

### 4.1 Papel verde (`background_lab` do perfil = Lab 79,2 / −50 / 47)

- **Saco 2, folha 1 (2026-12-17):** a folha estava cheia e as peças tapavam a faixa da borda. O fundo foi medido como
  Lab 54/−30/34, todas as peças incharam e 2 perderam-se. Corrigido (`_rim_background`).
- Depois da correção continuam por resolver:
  - **n.º 54 do saco 2:** o lóbulo escuro de cima perde-se logo no passo 1. A componente parte-se na relva verde-clara
    do meio e o bocado pequeno é deitado fora.
  - **n.º 71:** o contorno apanha a tira branca da borda do scan.
  - **Saco 5:** contorno aos dentes nas zonas de relva verde-clara impressa quase na cor do papel (n.º 111 e outras).
- O Tiago apontou como mal recortadas, nos números da importação original:
  - saco 2: 51, 52, 54, 56, 57, 58, 64, 65, 69, 71, 73, 75, 76, 78–83, 88, 91, 94, 100, 111, 115, 116;
  - saco 5: 100, 105–111, 124.

### 4.2 Papel laranja (novo, 2026-12-18; fundo medido Lab ≈ 73 / 35 / 32)

O Tiago digitalizou **as mesmas peças** dos sacos 2 e 5 em laranja:

- **Deteção:** saco 2 = 54 + 26 = 80 peças, saco 5 = 57 + 25 = 82, as mesmas contagens do verde. 0 fragmentos
  rejeitados.
- **Separação da cor:** fração do interior das peças a menos do limiar do papel.
  - laranja: saco 2 0,0 %, saco 5 0,3–0,7 %;
  - verde: saco 2 0,01 %, saco 5 0,26 %;
  - uma peça de arte laranja/castanha tem 12,8 % do interior perto do papel laranja.

  **O contraste médio é bom nos dois papéis. Os erros estão nos sítios onde a arte se aproxima do papel e nos lados da
  sombra.**
- **Falhas no laranja:** arte laranja/amarela (árvores de outono) comida, e mordidas junto a arte escura na borda.
  Exemplos na numeração laranja: saco 5 n.º 105, 117 e 104 (topo), saco 2 n.º 112 (encaixe de cima comido).
- **Mesma peça física nos dois papéis** (emparelhada pela forma, Hungarian sobre `shape.free_dist`):
  - RMS mediana 0,50 / 0,55 mm (saco 2 / 5), p90 ≈ 0,8 mm;
  - área do laranja − área do verde: mediana −9 a −15 mm², ou seja, o contorno laranja é ≈ 0,1–0,15 mm mais justo;
  - a referência de um re-scan no mesmo papel é 0,27 mm.

  **A forma depende do papel. Não devia.**
- O Tiago acha a extração do laranja «super irrealista» e com cor cortada, apesar do «contraste incrível». Não quer
  importar o laranja enquanto não estiver bem.

### 4.3 O que o Tiago espera, em palavras dele

«Desde que exista contraste, a peça tem que ser visível.» «O programa não devia depender de uma só cor para detectar a
peça.» «Existe ou um buraco, ou um encaixe, ou um lado reto, e não essas detecções mal formadas.» «Já existem 1000 e
tal peças digitalizadas: como é que o programa ainda não percebe padrões?»

Nota honesta para ti: o contraste peça/papel é alto, mas não é o único contraste na folha.

- **Sombra:** é escura e cola-se às peças nos lados S/O. Numa peça escura, a sombra e a arte não se separam pela cor.
- **Tira branca** na borda do scan.
- **Arte da cor do papel:** relva verde-clara no verde, árvores laranja no laranja.
- **Peças encostadas** umas às outras.

Uma solução «só contraste» tem de tratar estes quatro casos e dizer como.

---

## 5. A forma de uma peça (o modelo que a silhueta tem de respeitar)

- 4 cantos, aproximadamente nos vértices de um retângulo de ≈ 18,5 × 17,9 mm (as peças variam um pouco).
- Cada lado é **exatamente um de três**: reto (F, só na borda do puzzle), encaixe (T, um lóbulo para fora) ou buraco
  (B, um lóbulo para dentro). Fora do lóbulo, o lado é uma linha quase reta (o «ombro»). Um entalhe ou um dente pequeno
  num ombro nunca é real.
- **Exceção:** uma peça danificada fisicamente (rara). A silhueta deve então seguir a imagem, e a peça deve ficar
  marcada para revisão, não alisada à força.
- **A simetria dá verdade de forma de graça:** a gémea de uma peça colocada (célula conhecida) tem o mesmo corte por
  180°. Twin RMS medido 0,29 mm. Há centenas de pares de gémeas no índice.
- **As vizinhas também dão verdade:** o encaixe de uma peça colocada casa com o buraco da vizinha.

Usa isto como modelo de forma («shape prior»), mas o resultado tem de continuar a ser medido contra a imagem. Um
modelo que desenha sempre uma peça bonita, mesmo onde a imagem diz outra coisa, é pior do que o de hoje.

---

## 6. Dados e verdade de terreno disponíveis

- **Folhas:**
  - `images/pieces/lotes/` (sacos recentes; estas imagens não estão no git, pede-as ao Tiago);
  - `images/pieces/legado/` (montado_p01–p15, blocos_p01–p03);
  - os scans E-sym (`coluna5-24_*`, `colunas5-24_*`, ver `images/pieces/gemeos_2026-10-30.md`);
  - as 11 digitalizações em fundos diferentes (`images/pieces/digitalização_*.jpg`, as mesmas ≈ 64 peças).
- **Verde vs laranja, as mesmas peças:**
  - verde: `lote02_20261217_194301_lote_2_p1/p2.jpg`, `lote05_20261217_194306_lote_5_p1/p2.jpg`;
  - laranja: `lote2_folha_laranja.pdf` e `lote 5 - folha laranja.pdf` (na pasta Transferências do Tiago; extrair com
    `src/sheets.py::expand_sources`).

  São 162 pares para medir a independência do papel.
- **Arestas pintadas pelo Tiago:** 133 peças, `projects/alpes/overrides.jsonl`, linhas com `aresta_px`
  (`src/overrides.py::latest_arestas`). Guardam a borda real da peça, sem sombra. É a melhor verdade de terreno de
  borda que existe.
- **Contornos manuais:** 106 peças (`overrides.latest_overrides`). São exatos por regra do projeto, mas estão na
  convenção do índice, com a sombra.
- **Gémeas colocadas:** pares (peça colocada, gémea colocada) com células conhecidas, a tirar de `projects/alpes` com
  `PuzzleProfile.twin`.
- **Ferramentas que já existem:**
  - `src/maskcmp.py` (IoU, área em falta/a mais em mm², profundidade máxima de uma mordida, distâncias de fronteira);
  - `src/shape.py` (`analyse`, `free_dist`, `register_rigid`);
  - `tools/diagnostico/vetor_cego/` (testes às cegas do encaixe);
  - `python -m tools.verify` (golden de 31 folhas, E-sym, E-real-2, quadrados 2×2, molde em leave-one-out; `--rapido`
    ≈ 1 min, completo ≈ 5–8 min).

  Na nuvem o verify já falha antes de qualquer mudança: falta o `core.hooksPath`, `manual_aresta_no_indice` tem 11,
  P0223 e P0613 mudam, os quadrados dão 38/40 e o molde em leave-one-out perde 4. Essa é a linha de base: não pode
  piorar.
- **Atenção à numeração:** os números de peça das listas da secção 4.1 são os da importação original. Numa
  reimportação mudam. Identifica as peças pela posição na folha ou pela forma, não pelo número.

---

## 7. Critérios de sucesso (fixa-os antes de medir; não os mudes depois)

Mede sempre, separadamente, no **verde** e no **laranja**:

1. **Deteção:** 100 % das peças em todas as folhas de teste (80 + 82 nos sacos 2 e 5 laranja, as mesmas no verde, e as
   contagens atuais do golden). 0 peças partidas em duas, 0 pares fundidos.
2. **Mordidas:** contra as 133 arestas pintadas, nenhuma peça com mordida (profundidade máxima de área em falta,
   `maskcmp`) > 0,5 mm. Diz quantas passam de 0,3 mm, antes e depois.
3. **Borda:** contra as arestas pintadas, distância média de fronteira ≤ 0,10 mm e p95 ≤ 0,30 mm (hoje: corte
   aprendido 0,097 mm médio, corte traçado 0,140 mm).
4. **Independência do papel:** nos 162 pares verde/laranja, RMS mediana da forma ≤ 0,30 mm (hoje 0,50–0,55) e viés de
   área |mediana| ≤ 3 mm² (hoje −9 a −15).
5. **Regra da forma:** 0 entalhes (troço fora da reta do ombro e de volta antes do meio do lado, fundo ≤ 2 mm,
   comprimento ≤ 2,5 mm) nas peças não danificadas. Cada lado é F, T ou B, com 4 cantos (`shape.analyse(...).ok`).
6. **Sem regressão no encaixe:** E-sym 20/20 e gémea ≤ 0,5 mm; molde do buraco em leave-one-out e quadrados 2×2 iguais
   ou melhores (`tools.verify`); nenhuma falha nova no verify completo.
7. **Tempo:** por folha, não mais do que +30 % do atual (diz o atual).
8. **A olho:** uma página de imagens antes/depois das peças das listas da secção 4.1, e das laranja 104, 105, 112 e 117.
   O Tiago decide pelo que vê.

Para cada critério, marca **[V]** (verificado, com o número e o comando), **[NT]** (não testado) ou **[F]** (testado e
falhou). Um critério falhado diz-se. Não se esconde atrás de outro número.

---

## 8. Regras do projeto que não podes partir

- **Contorno manual do Tiago = verdade de terreno.** Nenhum código o rejeita, alisa, erode ou troca pelo automático.
- A regra da gémea só existe em `PuzzleProfile.twin`. Nada específico do puzzle no código: grelha, célula, fundo e dpi
  vivem em `projects/<id>/puzzle.json`. **Um papel novo não pode precisar de código novo.** Se precisares do fundo,
  mede-o na folha.
- Dependências fixas: `opencv-python==4.11.0.86`, `numpy<2.3`, `Pillow<12`. Uma dependência nova (scipy, scikit-image,
  torch…) é uma decisão do Tiago: propõe-a com o ganho medido, não a metas.
- **ML:** o projeto tem «ML fora de âmbito», com uma exceção já aberta (`cv2.ml.RTrees` no corte aprendido). Um
  modelo aprendido na extração é permitido se:
  - treinar com os dados deste projeto;
  - correr em CPU em segundos por folha;
  - generalizar a um papel em que não treinou (prova-o: treina só no verde e mede no laranja).
- Não alteres dados reais (`projects/alpes`, `images/`) sem pedir. Mede sempre numa cópia
  (`tools/diagnostico/gui/guarda.py` recusa apagar o projeto real).
- Testes: `pytest tests/` verde, sem esperas fixas novas. O verify antes de cada commit que toque `src/`. Nunca
  `--no-verify`, nunca congelar a baseline nem refazer o golden para passar.
- Commits em português, autor `Tiago Pita`, sem linhas Co-Authored-By.
- Uma mudança de forma muda as calibrações do encaixe (erosão do molde 0,60 mm, `t_abs`, tolerâncias de corda por
  tipo de lado, `t95` das gémeas, todas medidas na convenção atual com a sombra). Se a convenção mudar, entrega o plano
  de recalibração e os números, e não ligues nada sem a decisão do Tiago.

---

## 9. Como trabalhar (ordem sugerida)

1. **Linha de base:** corre o verify e os critérios da secção 7 no código atual. Escreve os números.
2. **Diagnóstico por peça:** para as peças das listas e para as 4 laranja, mostra em que passo da secção 3 a peça se
   perde e porquê (imagem do passo 1 na resolução de trabalho, banda de 1,5 mm, limiar, textura, sombra).
3. **Proposta:** escolhe uma arquitetura. Pensa pelo menos nestas, e diz porque escolhes ou rejeitas cada uma:
   - (a) contraste local em vez de distância a uma cor de papel (gradiente, bordas, fundo estimado localmente,
     papel = região lisa e grande);
   - (b) deteção à resolução total ou passo 1 sem deitar fora bocados (fundir componentes pela proximidade e pela forma);
   - (c) modelo de sombra explícito (sombra = peça deslocada, só lados S/O);
   - (d) ajuste de um modelo de forma (4 cantos + 4 lados F/T/B paramétricos, ou o vocabulário de lados das peças já
     medidas, ou a gémea quando conhecida) com a imagem como dado e a forma como restrição;
   - (e) aprendido por píxel ou por patch, treinado nas arestas pintadas.
4. **Implementação** num ramo, com testes sintéticos para cada caso da secção 4.3 (arte da cor do papel, sombra em peça
   escura, tira branca, peças encostadas) e um teste de papel de outra cor.
5. **Medição** antes/depois com os critérios da secção 7, imagens incluídas.
6. **Relatório:**
   - consegui / não consegui;
   - números [V]/[NT]/[F];
   - imagens;
   - o que fica para decisão do Tiago, em palavras de quem usa o programa (ele não lê pormenores de código);
   - e à parte, o resultado técnico para quem vai rever.

Se concluíres que algum critério da secção 7 é impossível com estes scans, diz qual, porquê, e qual é o melhor número
alcançável, com a prova. Não troques o critério em silêncio.

## Resultado para o Tiago

**Consegui**
- As peças que perdiam um bocado grande saem inteiras, em papel verde e em papel laranja: saco 2 verde n.º 54 e 77, saco 5 laranja n.º 105, e três peças de folhas que já tens (saco 12 folha 1, saco 13, saco 11 folha 2).
- A risca branca da borda do papel já não entra na peça (saco 2 verde n.º 71).
- Duas peças encostadas por uma ponta ficam duas peças inteiras (saco 12).
- Contagens certas nos dois papéis (80 e 82 peças), nenhuma partida nem colada, todas com forma de peça.
- Nenhuma peça das folhas antigas mudou (em 57 folhas só mudam 8 peças, todas de 15 de dezembro para cá); os testes de encaixe ficaram iguais; ler uma folha demora praticamente o mesmo.
- Também recupera peças nas tuas digitalizações antigas noutros papéis (rosa, amarelo, preto).

**Não consegui / ficou por fazer**
- Os «dentes» na relva da cor do papel verde (saco 5 verde n.º 111): na borda dessas peças não há contraste com o papel. No laranja a mesma peça sai bem.
- Os dentes pequenos no laranja (saco 5 n.º 104 e 117, saco 2 n.º 112) continuam. Desaparecem quando a sensibilidade é afinada ao papel, mas ainda não tenho uma regra que a tire sozinha da folha.
- A mesma peça não sai com a mesma forma no verde e no laranja. A causa principal não é o papel: o contorno guardado inclui a sombra, e a sombra cai noutros lados quando a peça fica rodada de outra maneira. Só se resolve guardando a peça sem sombra, o que obriga a reafinar as sugestões.
- Contra os teus recortes à mão o contorno automático fica como estava, pela mesma razão (a sombra).
- Das 39 peças das tuas listas, o código de hoje só muda 3. A maior parte das do saco 2 verde está mal no teu programa por causa da 1.ª importação (fundo mal medido): o código de ontem já as lê bem, falta reimportar.

**Onde verificar**
- `docs/diagnostico/segmentacao/EXTRACAO.md` (diagnóstico, critérios, números)
- `docs/prompts/2026-12-18-extracao-pecas.md` (resultado técnico)
- `docs/decisoes.md` (2026-12-18 — extração: peça inteira)
- `/mnt/project-files/extracao-2026-12-18/antes-depois.html` e `mordidas-pequenas.html` (imagens)
- `tests/test_extracao_inteira.py`, `tools/diagnostico/extracao/`

**Precisa de ti**
- Qual é o passo seguinte: afinar a sensibilidade ao papel em cada folha (recomendado), ligar o enchimento das mordidas pequenas (muda 6 peças das folhas de referência), ou parar aqui.
- Se queres que eu volte a ler as folhas dos sacos 12, 13 e 11 no teu projeto (mudam 3 peças), ou se as corriges à mão.
- Guardar as peças sem sombra (mudança grande, as sugestões têm de ser afinadas de novo): só se quiseres a mesma forma em qualquer papel e posição.

## Resultado técnico

- Ramo `claude/project-thread-vzricx`, juntado ao main. Ficheiros: `src/segmentation.py` (`_adopt_whole_components`,
  `_thick_gain`, `_neck_split`, `_grow_by_width`, `_shadow_direction`, `_paper_shadow_fraction`, `_frame_line_mask`;
  interruptores `_SCAN_WHOLE` ligado, `_SCAN_LINES` ligado, `_WHOLE_BITES` desligado), `src/ingest.py` (flag
  `inteira_mm2`), `tests/synth.py` (`paper_sheet`, `paint_lab`, `PAPERS`), `tests/test_extracao_inteira.py` (27),
  `tools/diagnostico/extracao/` (`segmentar.py`, `medir.py`, `pagina.py`), `docs/diagnostico/segmentacao/EXTRACAO.md`.
- Critérios (pormenor em `EXTRACAO.md` §4): 1 [V] nos dois papéis; 2 [F] no verde (13 mordidas > 0,5 mm, 41 > 0,3 mm,
  iguais), [NT] no laranja (sem arestas pintadas); 3 [F], impossível para a silhueta do índice (inclui a sombra:
  média 0,534 mm, p95 1,383 mm); 4 [F] (RMS 0,502 / 0,540 mm, área −12,3 / −14,7 mm²; com limiar 22 no laranja a
  área fica −0,5 / −2,6 e os pares na mesma rotação têm RMS 0,28 mm, os rodados 0,49–0,52); 5 [F] nos entalhes
  (verde 0 / 1, laranja 2 / 3, iguais), [V] na forma (sem 4 cantos 2 → 0); 6 [V]; 7 [V] (+4,7 %); 8 [V].
- 57 folhas do projeto: 8 peças mudam (tabela em `EXTRACAO.md` §3); 0 nas 31 folhas do golden.
- `python -m tools.verify` completo: 250 peças do golden com IoU 1,000 e d_max 0,000, E-sym 0,383 mm e 20/20 ×3,
  E-real-2 sem `aceite` em negativos, quadrados 40/40, molde LOO 254/266 (as 12 falhas da baseline), regras com 0
  violações; única falha na 1.ª corrida: ambiente (`core.hooksPath` por definir no contentor), depois definido.
- O `--rapido` antes de editar NÃO foi corrido (falha de processo desta ronda); a comparação com o código de antes
  foi feita folha a folha (57 folhas, `bec2864` contra o ramo).
- Testes: a suite completa não acabou em 40 min na nuvem (código 124; a saída perdeu-se por ter ido por um `tail`,
  erro meu). Corrida depois sem os testes de browser (`--ignore-glob tests/test_gui_*`, sem `test_prova_gui`):
  1182 passam, 3 saltados, 5 falham, nenhuma desta ronda: `test_guarda` (ligação), 2 × `test_server_ligacao_fechada`
  (já conhecidas no Linux), `test_net_log::test_secao_entra_no_relatorio_da_falha` (passa sozinho com o Chromium
  do contentor configurado) e `test_rotacao::test_orient_by_image_orders_the_two_orientations` (falha igual em
  `bec2864`: a memória de `_orient_de` de 2026-12-15 não aceita os objetos de faz de conta do teste; por corrigir,
  fora desta ronda). Os testes de browser (`tests/test_gui_*`) NÃO correram nesta ronda [NT]; nada na GUI mudou.
- Dois testes da área falharam com o passo novo e foram ajustados, com razão: `test_segment_scan_recovers_eaten_
  meadow_corner` e `test_meadow_peca_mark_recovers_eaten_corner` usavam `recover_bays=False` para ter uma peça
  comida; o passo «peça inteira» devolve sozinho a mesma parte (13,28 mm², o mesmo contorno do passo das baías).
  O controlo passou a `tests/synth.segment_eaten` (sem baías e sem «peça inteira») e o 1.º teste afirma também que
  o passo novo sozinho recupera a peça (`inteira_mm2`). Com as baías ligadas (o caminho do produto) nada muda.
- `graphify update .` não correu: o graphify não está instalado no contentor da nuvem.
- Decisões técnicas pendentes: (a) calibrar o limiar em cada folha (22 no laranja resolve área e entalhes; falta a
  regra); (b) `_WHOLE_BITES` (19 peças, 6 no golden: refazer o golden é decisão do Tiago); (c) silhueta sem sombra
  no índice (recalibrar `calibration.buraco`, cordas, gémeas); (d) barras escuras da moldura do scanner (mudam 3
  peças do golden); (e) re-segmentar S0044, S0045, S0048 no projeto do Tiago (`render.rebuild_assets(force_scans)`).

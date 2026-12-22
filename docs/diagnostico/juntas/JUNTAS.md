# Juntas pretas no tabuleiro (2026-12-02, frente C2, só diagnóstico)

Critérios fixados antes de medir em `privado/prompts/2026-12-02-juntas.md` (commits `335e9b4`, C4 em `a7b85a7`). Medido numa cópia de `projects/alpes` (log 3979 linhas, sha1 `fee49233…`; 940 colocadas, 1629 juntas). Guiões: `tools/diagnostico/juntas/juntas.py` (`dados`, `render`, `rebuild`), `analise.py`, `prova.py`. Números: `analise_todas.json` / `analise_todas.txt` (tabelas por zona × grupo × k × variante), `rebuild.json`. Etiquetas [V] verificado, [NT] não testado, [F] testado e falha.

## Resumo

**Causa [V]:** o preto das juntas é a **sombra do scanner desenhada como parte da peça**, não buraco: em 1075 juntas do céu a fração de fundo à vista é 0,000 e o «preto» é todo píxel de peça escura. O contorno de `segment_scan` inclui a sombra nos lados S e O **do scan** (≈ 1,15–1,30 mm, contra 0,4–0,55 nos N/E, medido por peça em 584 peças do céu, igual em todas as origens), e nenhuma regra de desenho a tira (é negra e pouco saturada; `DISPLAY_SHADOW` só tira papel esverdeado, a\* < −30). Quanto se vê depende de **k** = quantos dos dois lados virados para a junta são S/O no scan:

| juntas do céu, desenho de hoje | n | preto (mediana / p90) | largura preta mediana |
|---|---|---|---|
| peças soltas, k = 0 | 117 | 0,034 / 0,087 | 0,11 mm |
| peças soltas, k = 1 | 256 | 0,105 / 0,233 | 0,33 mm |
| peças soltas, k = 2 | 111 | **0,226** / 0,363 | **0,70 mm** |
| secção do legado (mesma secção), sempre k = 1 | 297 | 0,097 / 0,202 | 0,30 mm |

**Porque o legado fica justo [V]:** as páginas do legado são vistas explodidas digitalizadas na pose do tabuleiro, por isso numa junta interior a uma secção um lado é sempre S/O no scan e o outro N/E: **642/642 juntas de secção têm k = 1** (todas as zonas). A linha escura é fina e igual em todas (0,30 mm). Nas peças soltas a pose no scan é ao acaso: 23 % das juntas do céu entre soltas têm k = 2 (duas sombras viradas para a junta, 0,70 mm de preto) e 24 % k = 0 (quase nada). A origem da colocação não conta: com k = 1, legado 0,097, soltas 0,105, legado × outra 0,139, outras 0,129 (amplitude 0,042, C2 [V]).

**Porque a métrica do RENDER não o via [V]:** `seam_gap` mede silhuetas, que incluem a sombra dos dois lados: |gap| mediana 0,194 / p95 0,602 mm hoje (igual ao RENDER §1.2), e nas juntas k = 2 até é −0,03 mm (sobreposição). A folga entre **faces** prevista (`gap_sil + e_A + e_B`) dá −0,13 / +0,62 / +1,31 mm para k = 0/1/2 e ordena o preto (Spearman 0,64 no céu, C3 [V]).

## Hipóteses

- **H1 — sombra S/O no contorno + registo por cantos:** confirmada na forma e no mecanismo. C1 **[F] no limiar fixado**: k = 2 é 2,1 × k = 1 (0,226 contra 0,105), não ≥ 3 ×; ≥ 0,15 [V]; k = 0 ≤ k = 1 [V]. C2 [V] (k = 1 em 100 % das juntas de secção; amplitude por origem com k = 1: 0,042 ≤ 0,05). C3 [V] (0,64 ≥ 0,5). O limiar 3 × foi mal escolhido: com k = 1 também se vê a sombra de um lado (no legado igual), por isso a razão não podia ir tão alto; o mecanismo está confirmado por C2, C3 e pela simulação (C4).
- **H2 — o desenho (regra da orla de sombra, banda de 1,2 mm das claras) abre ou escurece a junta:** **refutada [V]**. Nas juntas k = 2 do céu: `BOARD_SHADOW` desligado 0,226 → 0,226 (queda 0 %); banda das claras a 0,7 mm 0,226 → 0,231 (+2 %). Essas regras não tocam na sombra negra; não a criam nem a tiram.
- **H3 — colocações incrementais com poses diferentes de uma reconstrução:** **refutada [V]**. `register_piece` feito agora nas 940 colocadas contra `render/placements.json` (escrito peça a peça): 0 diferentes, 0 chaves diferentes, |Δθ| máx. 0, |Δd| máx. 0 (`rebuild.json`). A relaxação não correria num rebuild: |gap| > 0,8 mm em 1,4 % das juntas (porta 10 %).

## Simulação da correção da translação (C4)

Variante `corrigida`: a translação põe o centro da **face** (centro dos cantos + (−(e_E − e_O)/2, −(e_S − e_N)/2) no scan, medianas do céu) no centro da célula; rotação e desenho iguais.

| juntas do céu, soltas | hoje | corrigida |
|---|---|---|
| k = 0 | 0,034 | 0,041 |
| k = 1 | 0,105 | 0,103 |
| k = 2 | 0,226 (0,70 mm) | **0,129** (0,40 mm) |
| todas (mediana / p90) | 0,103 / 0,277 | 0,088 / 0,213 |
| secção do legado k = 1 | 0,097 | 0,096 |

C4: k = 2 desce 43 % (**[F]**, critério ≥ 50 %); nenhum k fica acima do legado + 0,05 (máx. 0,129 ≤ 0,147) [V]; legado muda 0,001 ≤ 0,02 [V]. A translação tira a maior parte da diferença entre soltas e legado (k = 2 passa a parecer k = 1), mas a linha escura de ≈ 0,3 mm que o legado também tem fica, porque a sombra continua desenhada.

## Imagens vistas

- `zonas.jpg` (300 dpi, × 0,75): em cima hoje, em baixo com a translação corrigida; à esquerda a secção do topo do céu (legado, filas 3–5, colunas 3–6), à direita peças do «Encaixa» (filas 8–10, colunas 9–12). Legado: linhas escuras finas e regulares nas juntas e nos encaixes, sobre azul. Encaixa hoje: crescentes negros grossos ao longo dos tabs e encaixes, sobretudo nas juntas onde as duas peças têm a sombra virada para a junta; uma barra cinzento-acastanhada na junta da célula (10,12) (não é fundo à vista: buraco = 0 nessa junta; provavelmente a sangria, [NT]). Corrigida: os crescentes mais grossos ficam mais finos, mas continua uma linha negra ao longo de quase todas as juntas; o legado não muda.
- `k012.jpg` (juntas à volta da mediana de cada k, hoje | corrigida): k = 0 quase limpo (fica sombra dentro dos encaixes); k = 1 linha fina de um lado; k = 2 linha negra larga dos dois lados do corte. Na corrigida a linha k = 2 fica com a largura da k = 1.

## Fora do céu [NT]

Nas outras zonas quase todas as juntas têm k = 1 (secções do legado, ou peças na pose da secção): relva 436/489, montanha 35/39, vale 26/26. A métrica de «preto» relativo não serve na relva (a arte tem relva escura: 0,21 até nas juntas de secção), por isso fora do céu não se tira conclusão; a translação corrigida não muda a relva (0,217 → 0,214).

## Correção proposta (para uma ronda com `/plan`, mexe nas poses e no desenho de `src/desenho/render.py`)

1. **Translação pela face** (`_register_core`): o pivô passa a ser o centro da face e não o dos cantos da silhueta; o deslocamento sai do modelo da sombra por direção do scan. Efeito medido na simulação acima (k = 2 0,226 → 0,129). Barato, sem re-segmentar; muda todas as poses (o legado desloca-se em bloco ≈ 0,5 mm), por isso `placements.json` refaz-se, a cache do tabuleiro também, e o verify/RENDER (juntas, buracos, moldura) mede-se de novo.
2. **Tirar a sombra do desenho** (`piece_ready`/`compose_board` e miniaturas): o alfa do desenho passa a ser a face (contorno sem a faixa de sombra dos lados S/O do scan), com a prioridade por profundidade medida a partir da face. É o que tira a linha de ≈ 0,3 mm que também está no legado; a regra de cor de hoje não chega (H2).
3. A métrica de juntas do RENDER (`seam_gaps`) passa a medir faces, ou ganha a fração de preto desta ronda; com as silhuetas não vê o defeito.

**Depende da frente A** (`privado/prompts/2026-12-02-sombra-plano.md`): o passo 1 pode correr com um vetor global (as medianas usadas aqui), mas a largura certa por folha/família (legado vs lotes, posição na folha) e o `outside_ok` (contactos, faixa, bordo) são exatamente o modelo da F1 da frente A; o passo 2 precisa do contorno sem sombra (`shape.deshadow` da frente A). Recomendação: esperar pela F1 da frente A e usar o mesmo modelo nas poses e no desenho (a frente A decidiu não mexer em poses nem render; este diagnóstico pede que a mesma função sirva os dois). As peças com contorno manual (aresta pintada) já não desenham sombra e ficam como estão.

## Resultado da correção (2026-12-03, ronda «juntas-desenho»): interruptor fica DESLIGADO

Critérios fixados antes de medir em `privado/prompts/2026-12-03-juntas-desenho.md` (commit `33e0e5b`). Implementação: `src/desenho/face.py` (face por peça, largura medida onde a face se vê, prudente nas escuras, 0 sem papel fora; deslocamento `s` do centro da face) e `render.piece_ready(face=)` / `_job_geom` (pivô + `s`), atrás de `calibration.desenho.face`. Medido numa cópia (log sha1 `53d9d1d1…`, 1268 colocadas, 2309 juntas). Guiões: `face_calibrar.py`, `juntas.py render --variantes gui,face`, `face_criterios.py`, `face_c3.py`, `face_prova.py`; imagens em `face/`.

| céu, preto (mediana / p90) | n | desligado | ligado |
|---|---|---|---|
| soltas k = 0 | 247 | 0,032 / 0,081 | 0,024 / **0,089** |
| soltas k = 1 | 541 | 0,113 / 0,225 | 0,030 / 0,090 |
| soltas k = 2 | 240 | 0,247 / 0,364 | 0,040 / 0,102 |
| legado (mesma secção) k = 1 | 294 | 0,097 / 0,203 | 0,050 / 0,116 |
| nuvens do «Encaixa» (filas 7–12) k = 0/1/2 | 129/289/134 | 0,030 / 0,126 / 0,242 | 0,023 / 0,029 / 0,040 |

- **C1** (a) medianas ≤ 0,054 [V]; (b) p90 ligado ≤ desligado **[F]** só em soltas k = 0 (0,089 > 0,081); (c) nenhum grupo zona × grupo × k com n ≥ 20 piora > 0,01 [V]; (d) nuvens [V], 279 das 323 peças com largura medida, 44 prudente.
- **C2 [F]:** fundo à vista em 15,6 % das juntas com buraco > 0,01 (desligado 3,6 %); p99 0,095 (0,042), máx. 0,268 (0,136). Tirar a sombra abre folgas reais entre faces: a posição por cantos da silhueta não chega.
- **C3** (a) **[F]**: contra as 37 arestas pintadas, a face automática entra p95 0,291 mm (limite 0,15), máximo por peça até 1,12 mm (P1114); pior nas reentrâncias (encaixes fêmea: 19,5 % dos pontos > 0,15 mm) e nos sectores S/SE; (b) [V] claras do céu: 0,9 % de píxeis de face na faixa retirada (p95 3,1 %); (c) `w_prud` = p10 − 0,1 onde p10 ≥ 0,1, 0 nos 6 sectores N/E com p10 < 0,1 (não pode ser negativo), prova visual `face/escuras.jpg` sem mordidas visíveis a esta escala (juízo).
- **C4 [V]** no preto (legado 0,097 → 0,050), mas o buraco segue o C2 [F].
- O que se vê (`face/nuvens_encaixa.jpg`, `topo_ceu.jpg`, `k012.jpg`, `relva.jpg`, `contacto.jpg`, `contorno_manual.jpg`): ligado, os crescentes negros desaparecem e a junta fica uma linha clara fina (relevo do corte); aparecem barras cinzento-acastanhadas onde as faces não se tocam (fundo à vista, C2) e alguns píxeis arroxeados na orla de peças claras (há alguns também desligado; não medido).

## Resultado da 2.ª tentativa (2026-12-03, ronda «juntas-posicao»): interruptor continua DESLIGADO

Critérios fixados antes de medir em `privado/prompts/2026-12-03-juntas-posicao.md` (`0acf2cf`); código `face-2` (`6c182f2`): largura ponto a ponto (também nos encaixes), posição pelos cantos da face (`render.draw_pose`), sangria a cobrir a silhueta na cor de dentro da face. Mesma cópia (log `53d9d1d1…`), 2309 juntas. Números e JSON em `face/v2/`.

- **C1 [V] todo** (incl. o p90 das soltas k = 0, 0,081 → 0,079): céu soltas k0/k1/k2 0,030→0,020 / 0,115→0,034 / 0,246→0,049; legado k1 0,097→0,053; nuvens 7–12 k2 0,242→0,048 (279 das 323 peças com largura medida).
- **C2 [F]** (limite novo: não pior do que desligado): juntas com fundo > 0,01 3,6 % → 7,2 %, p99 0,042 → 0,061, máx. 0,136 → 0,199. O fundo está nas juntas **k = 0** (soltas 1,6 → 23 %); nas k = 2 desce (6,0 → 1,6 %). Centrar a face afasta as duas peças de uma junta k = 0; a folga entre faces fica ≈ 0,6 mm em todas as juntas.
- **C3a [F] («visto»)**: p95 0,227 mm (0,291 na 1.ª tentativa; limite 0,15). Os encaixes já não são o problema (encaixe 0,204, reto 0,223); nas claras medidas o Tiago pinta ≈ 0,2 mm fora da face por cor (mediana).
- **Leitura:** a «face por cor» é ≈ 0,3 mm mais pequena do que a peça física de cada lado (o relevo do corte). Desenhá-la centrada deixa ≈ 0,6 mm entre faces; e a aresta do Tiago é a borda física. Próximo passo (não testado): desenhar face + relevo (largura medida nos lados iluminados), ou seja tirar só a sombra projetada.
- Defeito visual novo: riscas escuras finas no fundo de alguns blanks (fiapos da faixa de sombra que ficam no polígono da face, replicados pela sangria): `face/v2/estrias_blank.png`, `face/v2/escuras.jpg`.

## Teste do relevo (2026-12-03, ronda «juntas-relevo»): a hipótese cai, sem código

Hipótese testada antes de mexer no código (`privado/prompts/2026-12-03-juntas-relevo.md`): «a face por cor é ≈ 0,3 mm menor do que a peça física de cada lado (relevo do corte)». `relevo_hipotese.py`, `relevo/hipotese.json`, `relevo/perfis.png`.
- ρ = (passo − largura da face por cor)/2: mediana **0,535 mm** (porta 0,15–0,45) [F]; igual nos dois eixos.
- Lados iluminados (N/E do scan): silhueta − face por cor, mediana **0,05 mm** (porta ≥ 0,15) [F]. Não há banda de relevo.
- Silhueta − passo por lado: mediana **+0,09 mm**. Os perfis S/O escurecem ≈ 0,7–1,0 mm por dentro da silhueta.
- **Leitura:** a faixa escura S/O está quase toda em cima da peça (a borda fica escura no scanner); a peça física ≈ a silhueta. Tirar a faixa encolhe a peça ≈ 1 mm num eixo, e foi isso que abriu o fundo nas duas tentativas. A única variante coerente com isto é recolorir a faixa mantendo a silhueta e a pose (não testada). Recomendação: aceitar o desenho atual.

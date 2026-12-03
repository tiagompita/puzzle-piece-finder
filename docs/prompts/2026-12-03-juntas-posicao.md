# 2026-12-03 — Juntas: pôr as peças pela face e medir a sombra ponto a ponto nos encaixes

## Porquê

A ronda anterior (`docs/prompts/2026-12-03-juntas-desenho.md`) tirou a sombra do scanner do desenho e o preto das juntas desceu para ≈ 0,03–0,05 [V], mas ficou desligada: abria fundo à vista em 15,6 % das juntas (C2 [F]), a face automática mordia as arestas pintadas pelo Tiago (C3a [F], p95 0,29 mm, pior nos encaixes fêmea e nos sectores S/SE) e o p90 das soltas k = 0 subia um pouco (C1b [F]). O Tiago decidiu (2026-12-03, «Sim, avança») uma ronda para pôr cada peça no lugar pela parte visível e medir a sombra ponto a ponto dentro dos encaixes.

## Decisões

### Do gestor / Tiago

- Só desenho e posição de desenho. Encaixe, sugestões, ranking, índice, contornos manuais, overrides, log e `render/placements.json` não mudam (sha256 antes/depois).
- A pose de desenho pela face vive num artefacto derivado só de desenho (`render/face/…`), com a versão na chave; quem lê poses fora do desenho continua a ler `placements.json`.
- O mesmo interruptor `calibration.desenho.face`, versão nova `FACE_VERSION = "face-2"`; desligado = byte a byte igual ao HEAD `d3f021c`.
- Critérios commitados aqui antes de qualquer medição; nunca ajustados depois. Se todos passarem: confirmar pela lista de processos que não há servidor do projeto a correr, pré-calcular as faces, ligar no `puzzle.json` real e provar por sha256 que índice e log não mudaram. Se algum falhar: não ligar e explicar com imagens.

### Do implementer (antes de medir, 2026-12-03)

1. **Posição de desenho pela face.** Por peça, os 4 cantos da face `F4` (scan mm) = interseções das retas dos 4 lados da silhueta (corda canto-a-canto) deslocadas para dentro, ao longo da normal interior da corda, pelo recuo mediano `r_i` da face nesse lado (`recess_on_ray`, como o `s` da ronda anterior). Pose de desenho a partir da entrada de `placements.json` (que não muda): pivô de desenho = centróide de `F4` (+ o mesmo `d` da entrada); rotação de desenho = a da entrada + Δθ, com Δθ = θ_Kabsch(`F4` → célula, mesma atribuição `k`) − θ_Kabsch(cantos da silhueta → célula, mesmo `k`) **só** quando a entrada vem dos cantos (`rotation == "corners"`, `method == "corners"`); rotação pelo lado F (`rotation == "F"`), pose manual e as outras ficam com a rotação da entrada (Δθ = 0: as retas F e as da face são paralelas; a pose manual manda na rotação). `F4` e os cantos da silhueta guardam-se em `render/face/S####.npz` (chave com `FACE_VERSION`); a pose calcula-se na hora do desenho (`render.draw_pose`), sempre igual para o tabuleiro, as regiões, o remendo e os PNG de grupo.
2. **Pose manual:** a rotação é a do Tiago; a translação do Tiago (`dx`, `dy`) fica como desvio sobre a posição automática pela face (pivô de desenho = centróide de `F4`, como nas outras peças). Razão: o Tiago corrigiu um desvio sobre a pose automática que via; a pose automática passa a ser a da face, e o desvio dele mantém-se relativo a ela (é a regra que deixa as juntas entre uma peça manual e as vizinhas iguais às das peças automáticas). Registado em `docs/decisoes.md`.
3. **Secções do legado e contactos:** a mesma regra (as suas entradas vêm do mesmo `register_piece`); num lado em contacto na folha a largura é 0 (`outside_ok`), por isso `r_i` desse lado é 0 e a face não se desloca para ele.
4. **Largura ponto a ponto.** Para cada ponto do contorno do índice, por esta ordem: (1) peça clara e pelo menos `FACE_PT_MIN` = 5 pontos medidos numa janela de ±`FACE_WIN_MM` = 0,5 mm ao longo do contorno → mediana desses − `FACE_MARGEM_MM`, nunca acima da medição do próprio ponto quando ele é medido − `FACE_MARGEM_MM`; (2) ponto fora de um encaixe (distância ao quadrilátero dos 4 cantos da silhueta ≤ `FACE_ENC_MM` = 1,0 mm), peça clara e sector medido → a mediana do sector − margem (como a ronda anterior); (3) senão a largura prudente da direção, `FACE_W_PRUD` fora dos encaixes e `FACE_W_PRUD_ENC` dentro deles, limitada, numa peça clara com ≥ 5 pontos medidos numa janela de ±`FACE_WIN2_MM` = 2,0 mm, à mediana desses − margem. Depois a suavização ao longo do contorno (σ 3 amostras, como antes) e o mínimo entre o valor suavizado e o do próprio ponto (a suavização nunca faz recuar mais do que o ponto pede). Largura 0 onde o exterior não é papel (como antes). Nas peças escuras não se mede nada (prudente em todo o lado, como antes).
5. **Calibração das larguras prudentes (antes de medir os critérios):** `FACE_W_PRUD` (fora dos encaixes) e `FACE_W_PRUD_ENC` (dentro) = p10, por sector, das medianas por peça das peças claras SEM contorno manual de todas as folhas da cópia, só com os pontos fora/dentro dos encaixes respetivamente, − `FACE_MARGEM_MM`, cortado a 0; um sector de encaixes com menos de 30 peças medidas usa `FACE_W_PRUD`; `FACE_W_PRUD_ENC` nunca acima de `FACE_W_PRUD`. As 37 peças com aresta pintada não entram em nenhuma calibração. Os números ficam gravados em código e commitados antes de correr qualquer critério.
6. **Sangria a partir da silhueta.** A face é o que se desenha por cima (prioridade por profundidade a partir da face); por baixo, a sangria passa a cobrir a silhueta (limpa, como hoje) + `BLEED_MM`, pintada com a cor de dentro da face (não a sombra). É a regra que já existe para a orla de sombra (`BOARD_SHADOW`, `piece_ready`: «where the shadow rim is dropped, the gap it leaves at a seam … is filled with the piece's own deep colour»); a ronda anterior fazia a sangria partir da face, e por isso abriam-se folgas que hoje a silhueta tapa (C2). Numa fronteira com um lugar vazio a peça ocupa o mesmo espaço que hoje (silhueta + sangria), só que com a cor da peça em vez da faixa negra.

### Leitura dos critérios (fixada aqui, antes de medir)

Notação e métricas: as da ronda anterior (k, «preto», «buraco», grupos de `analise.py`, `juntas.py render`, `face_criterios.py`, `face_c3.py`). «Desligado» = a variante `gui` medida agora, na mesma cópia (log sha1 `53d9d1d1…`, o mesmo estado da ronda anterior) e com o código novo; «ligado» = a variante `face` (face-2). Os números da ronda anterior para o desligado (C2: 3,6 % das juntas com buraco > 0,01, p99 0,042, máx. 0,136) têm de se reproduzir no desligado de agora (verificação do guião, não critério).

**C1 — preto nas juntas (céu)** (igual à ronda anterior). (a) `soltas` k = 0, 1, 2 e `legado_mesma_secao` k = 1, no céu: mediana ligada ≤ 0,054. (b) Nos mesmos grupos p90 ligado ≤ p90 desligado. (c) Nenhum grupo zona × grupo × k com n ≥ 20 fica com mediana ligada > mediana desligada + 0,01. (d) À parte, nuvens do «Encaixa» (soltas, filas 7–12): limites (a)(b), e quantas peças caíram na largura medida e quantas na prudente (se a maioria for prudente, diz-se antes de concluir).

**C2 — fundo à vista** (limite novo). Todas as juntas medidas: (i) mediana ligada = 0; (ii) fração das juntas com buraco > 0,01 ligada ≤ desligada; (iii) p99 ligado ≤ p99 desligado; (iv) máximo ligado ≤ máximo desligado; (v) (ii)–(iv) também só no céu. **Justificação (só pelo estado de referência já medido):** o desenho de hoje (desligado) tem fundo à vista em 3,6 % das juntas (p99 0,042, máx. 0,136; ronda anterior, esta mesma cópia) e o Tiago monta com ele sem se queixar de fundo à vista; o limite de 1 % da ronda anterior foi fixado sem saber que o próprio desligado o falha. «Sem aparecer o fundo» lê-se como: não mais fundo do que hoje, em fração, em cauda e em máximo, no todo e no céu.

**C3 — não come a face.** (a) As 37 peças com aresta pintada em vigor, como na ronda anterior (face automática a partir do índice contra a aresta; p95 de todos os pontos ≤ 0,15 mm e máximo por peça ≤ 0,30 mm). **Marcado «visto»:** estas 37 foram vistas na ronda anterior; nada se afina sobre elas (não entram na calibração do ponto 5 e o C3a só corre depois de as constantes estarem commitadas). Conta como porta; não há outra verdade de terreno honesta (nenhum contorno manual novo desde 2026-11-30), por isso a validação limpa fica para contornos novos pedidos ao Tiago. (b) Igual (claras do céu sem contorno manual: mediana ≤ 3 %, p95 ≤ 10 % de píxeis «de face» na faixa retirada). (c) Igual, para as duas tabelas: `FACE_W_PRUD` e `FACE_W_PRUD_ENC` ≤ p10 das claras − 0,1 mm em todos os sectores (por construção, verificado nos números), e prova visual de ≥ 12 peças escuras (relva/vale) sem mordidas, incluindo encaixes (juízo, com a imagem).

**C4 — legado não piora** (igual). `legado_mesma_secao` k = 1 no céu: mediana ligada ≤ desligada; o buraco segue o C2.

**C5 — iguais** (igual, contra o HEAD `d3f021c`). Desligado: tabuleiro (ppc 60), regiões (ppc 100), caixas dos grupos fixados (`grupos_png_iguais.py`), 6 regiões a 300 dpi, PNG de um grupo solto, de uma secção e de peças (`face_iguais.py`): sha1 iguais ao `d3f021c`. Ligado: `/api/montar`, ranking dos buracos e `fetch.json` iguais aos de desligado. Sempre: sha256 do conjunto do índice igual antes e depois; `fit._profile_sha` igual.

**C6 — tempo** (igual). Detalhe quente a 300 dpi e tabuleiro inteiro (ppc 60): mediana ligado ≤ 1,10 × desligado em 10 pares alternados. Faces: ≤ 10 s por folha (máximo) e ≤ 5 min para todas.

**C7 — posição pela face (teste sintético, `tests/test_face.py`).** Peça sintética (corpo com um tab e um blank, faixa de sombra de 1,2 mm nos lados S e O do scan), digitalizada nas 4 rotações (0/90/180/270°) e posta numa célula com a regra de desenho: o centróide dos cantos da face no centro da célula ≤ 0,02 mm; a rotação de desenho a ≤ 0,05° da rotação verdadeira; a folga entre a face e a linha da célula igual dos dois lados opostos (|esq − dir| e |cima − baixo| ≤ 0,04 mm). Sem a regra (só os cantos da silhueta) o erro do centróide tem de ser ≥ 0,4 mm (o teste mede o defeito).

**C8 — largura ponto a ponto nos encaixes (teste sintético).** Peça clara sintética com a sombra de 1,2 mm nos lados retos S/O e uma sombra mais estreita (0,5 mm) dentro do blank: a fronteira da face derivada nunca entra na face verdadeira mais de 0,05 mm em nenhum ponto (incluindo o blank), e fica a ≤ `FACE_MARGEM_MM` + 0,15 mm dela fora do blank; com a regra por sector (ronda anterior) o mesmo blank entra ≥ 0,3 mm (o teste mede o defeito).

## Prompt verbatim

«Sim, avança» (Tiago, 2026-12-03), e o pedido do gestor:

> Agente: implementer. Skills: cv-visual-verification, systematic-debugging, verification-before-completion.
>
> Projeto: D:\DEKSTOP\puzzle_piece_finder (Windows, Git Bash/PowerShell). Lê primeiro CLAUDE.md, docs/HANDOFF.md, e a ronda anterior docs/prompts/2026-12-03-juntas-desenho.md (critérios C1–C6 e resultados), docs/diagnostico/juntas/JUNTAS.md («Resultado da correção»), docs/diagnostico/render/RENDER.md §10 e a entrada de 2026-12-03 em docs/decisoes.md. Regra graphify: antes do primeiro grep/leitura de código para uma pergunta sobre o código, corre `graphify query "<pergunta>"`; lê ficheiros só nas linhas que o grafo ou uma leitura anterior já localizou.
>
> ## Contexto (ronda anterior, commits 33e0e5b, 9337990, 04e6363, d3f021c em main)
> Desenho pela face (sem a sombra do scanner) atrás de `calibration.desenho.face` (desligado). `src/face.py` mede a sombra por peça/sector (claras L* ≥ 75: mediana − 0,10 mm; escuras/sem medição: w_prud = p10 das claras − 0,1; sem papel fora: 0). O desenho usa pivot_mm + s (s = ½ Σ r_i n_i, referencial do scan, rodado pelo warp). Resultado: preto nas juntas resolvido (C1a [V], nuvens 279/323 medidas), mas NÃO ligado porque:
> - C2 [F]: 15,6 % das juntas com buraco > 0,01 (limite 1 %); com o interruptor desligado já era 3,6 % (a sombra tapava folgas). Causa: as peças continuam registadas pelos cantos da silhueta (com sombra); tirar a sombra abre folgas que o deslocamento s médio não fecha.
> - C3a [F]: contra as 37 arestas pintadas (contornos manuais), p95 0,291 mm (limite 0,15), máx. 1,12 (P1114), concentrado nos encaixes fêmea (blanks) e sectores S/SE: a largura por sector come face dentro dos blanks.
> - C1b [F] por pouco: p90 de k0 0,081 → 0,089.
>
> ## Pedido do Tiago (decisão 2026-12-03: «Sim, avança»)
> Ronda seguinte: pôr cada peça no lugar pela parte visível (face) e medir a sombra ponto a ponto dentro dos encaixes, para as juntas ficarem limpas sem aparecer o fundo. Ficheiro da ronda: docs/prompts/2026-12-03-juntas-posicao.md (Porquê / Decisões / Prompt verbatim = «Sim, avança» + este pedido / Resultado para o Tiago / Resultado técnico).
>
> Âmbito: só desenho e posição de desenho. Encaixe, sugestões, ranking, índice, contornos manuais, overrides, log e render/placements.json NÃO mudam (sha256 antes/depois). A pose de desenho pela face vive num artefacto derivado só de desenho (ex. render/face/…), com chave que inclua a versão; quem lê poses fora do desenho continua a ler placements.json.
>
> ## O que fazer
> 1. **Critérios antes de medir**, commitados no ficheiro da ronda antes de qualquer medição, nunca ajustados depois. Mantém C1 (incl. nuvens filas 7–12 à parte com contagem clara/prudente), C3b/c, C4, C5, C6 da ronda anterior. Para C2 podes fixar um limite novo, mas justificado só pelo estado de referência já medido (desligado 3,6 %) e não por resultados novos; o objetivo é ficar ≤ o desligado e com os máximos limitados — escreve a justificação. Para C3a: as 37 arestas já foram vistas; não afines nada sobre elas. Se houver outra verdade de terreno honesta (ex. contornos manuais criados depois, ou divisão afinação/teste fixada antes), usa-a; senão reporta C3a nas 37 marcado como «visto» e propõe ao Tiago desenhar N contornos novos (vai para «Precisa de ti»).
> 2. **Posição de desenho pela face**: registo das peças colocadas pelos cantos/lados da face (o mesmo Kabsch por cantos de `render._register_core`/registo rígido, mas sobre a face), incluindo poses manuais (a pose manual do Tiago manda na rotação; decide e regista em decisoes.md como tratar a translação), secções do legado e contactos. Teste sintético com tolerância fixada antes (4 rotações, faixa de sombra S/O).
> 3. **Largura ponto a ponto nos encaixes**: dentro dos blanks/tabs não usar a mediana do sector; medir por ponto onde a face se vê, senão prudente; nunca recuar mais do que o medido. Testes sintéticos.
> 4. Interruptor: o mesmo `calibration.desenho.face` (ou versão nova FACE_VERSION) — desligado = byte a byte igual ao HEAD; caches com o token de desenho atualizado.
> 5. Medir na cópia (tools/diagnostico/gui/guarda.py), imagens de prova antes/depois à mesma escala em docs/diagnostico/juntas/face/ (topo do céu legado, nuvens do «Encaixa», relva escura, k = 0/1/2, contorno manual, contacto, pose manual) — abre-as e descreve-as antes de concluir, em especial se aparecem barras de fundo ou franjas roxas (vistas na ronda anterior).
> 6. Se TODOS os critérios passarem: imediatamente antes de escrever em projects/alpes, confirma pela lista de processos que não há servidor do projeto a correr (python com src.server/uvicorn); se houver, pára e diz. Depois pré-calcula as faces, liga o interruptor no puzzle.json real e confirma por sha256 que índice e log não mudaram. Se algum falhar: não ligar, explicar com imagens.
>
> ## Regras
> - Trabalhar em cópias via tools/diagnostico/gui/guarda.py; `python -m tools.verify --rapido` no início antes de editar; verify completo no fim (a ronda toca projects/ só se ligar; usa o completo de qualquer forma). Suite completa `.venv/Scripts/python.exe -m pytest tests/` uma vez no fim com a árvore parada (`timeout 2400`); durante a ronda só os testes da área. `python -m tools.gui.prova` uma vez no fim. `graphify update .` no fim.
> - Comandos longos com run_in_background e `timeout` dentro do comando (verify 900, prova 600); nunca ciclos à espera de um ficheiro; output filtrado.
> - Nunca --no-verify, nunca congelar baseline nem refazer golden. Commits em português, curtos, sem co-author nem Claude como autor.
> - Rótulos [V]/[NT]/[F] em cada resultado.
> - Docs no fim: decisoes.md, HANDOFF.md («Para o Tiago testar / decidir»: onde olhar e o que observar, tirar o que já não se aplica), FUNCIONALIDADES.md, APRENDIDO.md, RENDER.md (secção nova), JUNTAS.md (resultado).
> - Não pares para perguntar; decisões pendentes numa lista no fim.
>
> ## Devolve
> Commits, ficheiros alterados, tabela de critérios com [V]/[F]/[NT] e números, se ligou ou não (com a prova sha256 e a verificação de processos), o que viste nas imagens, decisões pendentes, e o texto «Resultado para o Tiago» (Consegui / Não consegui / Onde verificar / Precisa de ti, sem nomes de código nem números técnicos).

## Resultado para o Tiago

(por preencher no fim da ronda)

## Resultado técnico

(por preencher no fim da ronda)

# 2026-12-03 — Juntas: desenhar a peça física (face + relevo do corte), tirando só a sombra projetada

## Porquê

A 2.ª tentativa (`docs/prompts/2026-12-03-juntas-posicao.md`) tirou o preto das juntas (C1 [V]) mas falhou o fundo à vista (C2 [F], juntas k = 0) e a aresta pintada (C3a [F], «visto»). O diagnóstico depois de falhar sugeriu uma causa comum: a face reconhecida pela cor seria ≈ 0,3 mm mais pequena do que a peça física de cada lado (o relevo do corte). O Tiago respondeu «Sim, avança» a uma tentativa que desenha a peça física inteira e tira só a sombra projetada. O gestor pediu que a hipótese seja testada ANTES de mudar código de produto.

## Decisões

### Do gestor / Tiago

- Mesmo âmbito: só desenho e posição de desenho; `placements.json`, índice, log, overrides, fit e sugestões inalterados (sha256).
- Primeiro o teste da hipótese; se cair, não há código de produto, escreve-se o diagnóstico e não se liga.
- Corrigir os «pelos»/riscas no fundo dos blanks e a barra de fundo junto de P0133 (causa primeiro).
- Ligar só se TODOS os critérios passarem, com verificação de processos imediatamente antes de escrever em `projects/alpes` e sha256 antes/depois.
- Se falhar outra vez: não ligar, e dizer com franqueza ao Tiago se se recomenda parar e aceitar o desenho atual.

### Do implementer (antes de medir, 2026-12-03)

**Teste da hipótese H (porta da parte de código), fixado antes de medir.** Na cópia (log `53d9d1d1…`), peças claras (L\* interior ≥ 75), sem contorno manual, com 4 cantos e medição da face (`src.face`, medição de face-2: normal da corda nos troços retos):

- **H-a (a peça desenhável é mais pequena do que o passo da grelha):** por peça e por eixo do tabuleiro, largura da face por cor = distância entre as retas dos dois lados opostos recuadas pela mediana da medida (silhueta − face, sem margem); ρ = (passo da célula nesse eixo − largura da face por cor) / 2. Porta: mediana de ρ entre 0,15 e 0,45 mm.
- **H-b (o relevo vê-se de cada lado, também nos lados iluminados):** mediana por peça da medida silhueta − face por cor nos pontos medidos dos troços retos virados a N e a E do scan (sem sombra projetada). Porta: mediana das peças ≥ 0,15 mm (com ρ ≈ 0,3 de cada lado, o relevo nos lados iluminados tem de ocupar boa parte da faixa entre a face e o papel). Aviso honesto: as medianas por sector desta medida já estão publicadas (`face_calibracao2.json`: E 0,10, N 0,05) — o teste recalcula-as por peça, mas o resultado provável já é conhecido.
- **H-c (só reportado, «visto»):** a diferença aresta pintada − face por cor nas 37 peças com aresta (a ronda anterior: mediana 0,21 mm).
- **Perfis transversais (prova visual):** L\* ao longo da normal em lados N/E e S/O de peças claras, com a face por cor e a silhueta marcadas.
- **Regra:** H passa se H-a E H-b passam. Se H falhar: nenhum código de produto nesta ronda; diagnóstico escrito; os critérios C1–C9 não se medem (não há variante nova); não se liga.

**Se H passar (modelo «peça física», `FACE_VERSION = "face-3"`):** largura retirada em cada ponto = medida − ρ (ρ = mediana do H-a, constante fixada a partir do H-a antes de medir os critérios), nunca negativa; prudente − (ρ − margem); posição pelos cantos do polígono assim obtido (a mesma `draw_pose`); «pelos»: corrigidos na causa encontrada antes de medir.

### Critérios (fixados aqui, antes de medir; só se medem se H passar)

C1, C3b, C3c, C4, C5, C6, C7, C8: iguais aos de `2026-12-03-juntas-posicao.md`. C2: igual ao dessa ronda (não pior do que desligado em fração > 0,01, p99 e máximo, no todo e no céu; mediana 0). C3a: as mesmas 37 peças e limites, marcado «visto» (nada afinado nelas).

**C9 — defeitos visuais (novo).**
- (a) Fiapos: por peça colocada, componentes de (máscara da face − abertura dela por um disco de 0,1 mm), na grelha de 0,02 mm, com área ≥ 0,02 mm² e comprimento (eixo maior) ≥ 0,3 mm. Porta: ≤ 1 % das peças colocadas com algum fiapo (medido também em face-2 como referência).
- (b) Barras de fundo novas: juntas com buraco ligado > 0,01 e desligado ≤ 0,01: ≤ 0,5 % das juntas; e a junta por baixo de P0133 sem barra na imagem (juízo).
- (c) Juízo com as imagens: sem riscas escuras no fundo dos blanks (como `face/v2/estrias_blank.png`).

## Prompt verbatim

«Sim, avança» (Tiago, 2026-12-03), e o pedido do gestor:

> O Tiago respondeu «Sim, avança» à próxima tentativa: desenhar a peça física inteira (face + borda em relevo do corte), tirando só a sombra projetada. Nova ronda, ficheiro docs/prompts/2026-12-03-juntas-relevo.md (Prompt verbatim: «Sim, avança» + este pedido).
>
> Mesmas regras e âmbito da ronda anterior (só desenho/posição de desenho; placements.json, índice, log, overrides, fit, sugestões inalterados por sha256; cópias via guarda.py; verify --rapido no início e completo no fim; suite completa uma vez no fim com a árvore parada; prova da GUI uma vez; graphify update; commits PT sem co-author; run_in_background + timeout; nunca esperar por ficheiro; [V]/[NT]/[F]).
>
> Específico:
> 1. Critérios antes de medir, commitados antes de qualquer medição e nunca ajustados. Mantém C1, C3b/c, C4–C8. C2 fica «não pior do que desligado» (o mesmo da ronda anterior). C3a nas 37 está «visto»: não afines nada nelas; reporta-o marcado como visto. Acrescenta um critério visual explícito: sem riscas escuras no fundo dos blanks (estrias_blank) e sem barras de fundo novas (P0133), com contagem objetiva se conseguires defini-la antes.
> 2. Primeiro testa a hipótese, antes de mudar código de produto: o relevo existe e mede ≈ 0,3 mm de cada lado? (ex. perfis transversais nos lados N/E, sem sombra, em peças claras; e a diferença face-por-cor vs aresta pintada). Se a hipótese cair, pára a parte de código, escreve o diagnóstico e não ligues.
> 3. Corrige os «pelos»/riscas nos blanks e a barra de P0133 (pose manual) — causa primeiro (systematic-debugging).
> 4. Ligar só se TODOS os critérios passarem, com verificação de processos imediatamente antes de escrever em projects/alpes (servidor do projeto a correr = pára e diz), sha256 antes/depois.
> 5. Se falhar outra vez: não ligar; no «Resultado para o Tiago» diz com franqueza se recomendas parar e aceitar o desenho atual.
>
> Devolve como da última vez (commits, ficheiros, tabela de critérios, ligou ou não com provas, imagens vistas, pendentes, «Resultado para o Tiago» em Consegui / Não consegui / Onde verificar / Precisa de ti sem nomes de código nem números técnicos).

## Resultado para o Tiago

(por preencher)

## Resultado técnico

(por preencher)

# 2026-12-03 — Juntas: desenhar a face, sem a sombra do scanner

## Porquê

As juntas pretas no tabuleiro são a sombra do scanner (lados S/O no scan, ≈ 1,3 / 1,15 mm) desenhada como peça (`docs/diagnostico/juntas/JUNTAS.md` [V]). Corrigir só a translação deixa uma linha de ≈ 0,3 mm em todo o lado, e um modelo global da largura come a face (lado O 15,9 % dos pontos, `2026-12-02-sombra-medicoes.md`). O Tiago decidiu (2026-12-03) corrigir a posição de desenho e o desenho de uma vez, com a largura medida peça a peça onde a face se vê, atrás de um interruptor no perfil.

## Decisões

### Do Tiago (plano aprovado, 2026-12-03)

- Só o desenho e a posição de desenho. O encaixe, as sugestões, o índice, os contornos manuais, os overrides, o log e `render/placements.json` não mudam.
- Interruptor `calibration.desenho.face` em `puzzle.json`, desligado por omissão; ligado no projeto real só no fim e só se todos os critérios passarem (sem perguntar, mas confirmando pela lista de processos, imediatamente antes de escrever, que não há servidor do projeto a correr; se houver, parar e dizer).
- Translação de desenho por peça: o centro da face cai no centro da célula; teste nas 4 rotações com tolerância 0,02 mm.
- Critérios escritos e commitados aqui ANTES de medir; não se ajustam depois. Se algum falhar: não ligar e dizer porquê com imagens.
- C1 reportado à parte nas nuvens do «Encaixa» (filas 7–12), com quantas peças caíram na largura medida e quantas na prudente.
- Miniaturas e folhas «Ir buscar» não mudam (mostram a peça como no scan).

### Leitura dos critérios (fixada aqui, antes de medir)

Notação: k = nº de lados virados para a junta que são S/O no scan (JUNTAS.md). Métrica de «preto», «buraco» e grupos (`soltas`, `legado_mesma_secao`, `legado_x_outra`, `outras`) exatamente as de `tools/diagnostico/juntas/juntas.py` + `analise.py`. «Hoje» = a variante desligada medida agora, na mesma cópia e com o mesmo código (o log cresceu desde 2026-12-02: os números de JUNTAS.md ficam só como referência), exceto o limiar absoluto 0,054 do C1, que é fixo. «Céu» = as duas células da junta nas filas 1–14.

**C1 — preto nas juntas (céu).**
- (a) Grupos `soltas` k = 0, 1, 2 e `legado_mesma_secao` k = 1, no céu: com o interruptor ligado a mediana do preto ≤ 0,054 em cada um.
- (b) Nos mesmos grupos, p90 ligado ≤ p90 desligado.
- (c) Todas as zonas: nenhum grupo zona × grupo × k (as chaves `zona|grupo|kN` de `analise.py`, sem `todas` nem `k*`) com n ≥ 20 fica com mediana ligada > mediana desligada + 0,01.
- (d) Reportado à parte, mesmos limites (a)(b): nuvens do «Encaixa» = juntas do grupo `soltas` com as duas células nas filas 7–12; e quantas das peças dessas juntas caíram na largura medida (peça clara, L\* da face ≥ 75) e quantas na prudente; se a maioria for prudente, diz-se antes de qualquer conclusão.

**C2 — fundo à vista (todas as zonas, todas as juntas medidas, ligado).** Fração de buraco por junta: mediana = 0, p99 ≤ 0,01, máximo ≤ 0,05; e ≤ 1 % das juntas com buraco > 0,01.

**C3 — não come a face.**
- (a) Peças com contorno manual em vigor com aresta pintada: face automática calculada a partir do índice como se não fossem manuais, contra a aresta pintada. «Entrada na face» de um ponto da fronteira da face automática = a distância até à fronteira da aresta quando o ponto está DENTRO da aresta, 0 fora. p95 de todos os pontos de todas as peças ≤ 0,15 mm, e o máximo dos pontos de cada peça ≤ 0,30 mm (em todas as peças).
- (b) Peças claras (L\* da face ≥ 75), colocadas no céu, sem contorno manual: na faixa retirada (alfa do recorte ∧ ¬ face, no scan), fração de píxeis «de face» = ΔE76 ≤ 10 à referência interior da peça (mediana Lab dos píxeis da face a ≥ 2 mm da fronteira) e L\* ≥ L\*ref − 8. Mediana das peças ≤ 3 %, p95 ≤ 10 %.
- (c) Escuras: `w_prud(φ)` ≤ p10 das claras − 0,1 mm em todos os sectores (por construção, verificado nos números) e uma prova visual de ≥ 12 peças escuras (relva/vale) sem mordidas (juízo, com a imagem).

**C4 — legado não piora.** `legado_mesma_secao` k = 1 no céu: mediana ligada ≤ mediana desligada; o buraco segue o C2.

**C5 — iguais.**
- Desligado: tabuleiro (ppc 60), regiões céu/vale/relva (ppc 100) e as caixas dos grupos fixados (`grupos_png_iguais.py`), mais 6 regiões a 300 dpi, o PNG de um grupo solto, de uma proposta/secção e de uma peça: sha1 iguais ao HEAD `95b066d`.
- Ligado: `/api/montar`, ranking dos buracos (`rank_iguais.py`) e `fetch.json` iguais byte a byte aos de desligado.
- Sempre: sha256 do conjunto do índice (log, overrides, `render/placements.json`, `pieces/*.npz`, `scans/*.json`, `render/clean/*`) igual antes e depois; `fit._profile_sha` do `puzzle.json` de hoje igual antes e depois da mudança.

**C6 — tempo.** Detalhe quente (região a 300 dpi já com as peças prontas) e tabuleiro inteiro (ppc 60): mediana ligado ≤ 1,10 × desligado, em 10 pares alternados. Cálculo das faces: ≤ 10 s por folha (máximo) e ≤ 5 min para todas. 1.º salto depois de arrancar, com as faces já calculadas: ≤ +0,5 s contra desligado.

### Do implementer (antes de medir)

- `s` (deslocamento do centro da face, scan mm) somado ao pivô dentro do warp (`_job_geom`), não ao `d`: o pivô está em mm do scan e o warp roda-o por θ.
- `s = ½ Σ_i r_i n_i` com i = os 4 lados da forma, r_i = mediana, nos pontos do índice desse lado, da distância ao longo da normal interior até à face (`recuo_no_raio`), n_i = normal interior da corda do lado. A mesma regra serve as peças com aresta pintada (face = aresta).
- Constantes `FACE_*` e `w_prud` (p10 por sector das medianas por peça das claras de todas as folhas da cópia, menos 0,10 mm) gravadas em código antes de medir os critérios.

## Prompt verbatim

Agente: implementer. Skills: cv-visual-verification, systematic-debugging, verification-before-completion (invoca-as com a ferramenta Skill antes de começar).

Repositório: D:\DEKSTOP\puzzle_piece_finder (árvore principal, ramo main; és o único agente a editar). Python: `.venv/Scripts/python.exe`.

## A tarefa
Executa o plano APROVADO pelo Tiago, palavra por palavra, que está em:
C:\Users\tiago\.claude\plans\agente-implementer-skills-cv-v-glittery-brook-of-9dc0fa00-db9c-4abe-b137-6dd6dd4aef7a.md
Lê-o inteiro primeiro. Inclui os três ajustes do Tiago (referencial do deslocamento s com teste nas 4 rotações; C1 reportado à parte nas nuvens do «Encaixa» filas 7–12 com contagem clara/prudente; passo 7 sem pergunta, mas confirmar pela lista de processos imediatamente antes de escrever em projects/alpes, e parar e dizer se houver servidor a correr).

Pedido original do Tiago (resumo fiel): ronda para tirar a linha preta entre as peças no tabuleiro (a sombra do scanner desenhada como peça). Só o desenho e a posição de desenho; nada de encaixe, sugestões, contornos guardados nem log. Corrigir posição e desenho de uma vez, atrás de interruptor no perfil (desligado por omissão), ligar no projeto real só no fim. Critérios escritos e commitados ANTES de medir, nunca ajustados depois. Se falharem: não ligar, dizer porquê com imagens.

(O resto do prompt — ler primeiro, regras da ronda, o que devolver — está no pedido do gestor e no plano.)

## Resultado para o Tiago

(por preencher)

## Resultado técnico

(por preencher)

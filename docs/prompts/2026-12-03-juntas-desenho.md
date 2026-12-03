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

**Consegui**
- O programa já sabe desenhar as peças no tabuleiro sem a sombra do scanner e pô-las pela parte visível da peça. Numa cópia do teu projeto a linha preta entre peças quase desaparece, no céu do «Encaixa», no topo do céu e na relva.
- Fica guardado mas desligado: o teu tabuleiro, as sugestões, as peças e o registo não mudaram em nada.

**Não consegui / ficou por fazer**
- Não liguei no teu projeto, porque falhou em duas das regras que combinámos antes de medir: entre algumas peças passa a ver-se o fundo (as peças continuam postas pela silhueta com a sombra, e sem ela deixam de se tocar), e nas peças cujo recorte corrigiste à mão a parte desenhada ficava um pouco mais pequena do que a peça, sobretudo nos encaixes fêmea.
- Para resolver falta pôr cada peça no lugar pela parte visível dela e não pela silhueta, e medir a sombra ponto a ponto nos encaixes. Isso é outra ronda.

**Onde verificar**
- `docs/prompts/2026-12-03-juntas-desenho.md` (este ficheiro, «Resultado técnico»)
- `docs/diagnostico/juntas/JUNTAS.md` (secção «Resultado da correção») e as imagens em `docs/diagnostico/juntas/face/`
- `docs/diagnostico/render/RENDER.md` §10, `docs/decisoes.md` (2026-12-03, juntas)
- `src/face.py`, `tests/test_face.py`, `tools/diagnostico/juntas/`

**Precisa de ti**
- Nada na mesa. Só dizer se queres uma ronda para pôr as peças pela parte visível (é o que falta para as juntas ficarem limpas sem se ver o fundo).

## Resultado técnico

Commits: `33e0e5b` critérios C1–C6 antes de medir; `9337990` código (`src/face.py`, `render`, `server`, `grupos`, `profile`, `fit._profile_sha`, `pose_core.js`, `tests/test_face.py`, guiões em `tools/diagnostico/juntas/`); mais o commit dos documentos e imagens.

**Cópia** (`guarda.copytree`, sem `logs`/`reports`): log real sha1 `53d9d1d11981687214fa4364e9078bf6156b1c6e` (5 118 783 bytes), sha256 do conjunto do índice (672 ficheiros) `004616ef3ca5a9c911b7ed57624be9ac2c005455bbed76fe53d546f0f5d43926`, iguais no real e na cópia no início.

**Calibração antes de medir** (`face_calibracao.json`): 602 claras de 1492 peças, p10 por sector 0,05 0,10 0,525 0,95 1,20 1,30 1,40 1,10 0,80 0,50 0,15 0,00 0,00 0,05 0,05 0,05 → `FACE_W_PRUD` = p10 − 0,10, cortado a 0.

**Testes** `tests/test_face.py` 14 [V]: faixa S/O sai (meio dos lados ±0,12 mm), sem papel fora não recua, sem laços, escura = prudente, aresta = face, `s` = ½ faixa, **4 rotações: centro da face no centro da célula ≤ 0,02 mm, e sem `s` erro ≈ ½ faixa × √2** [V]; desligado = mesmos bytes; `fit._profile_sha` igual com o bloco; chave do `ReadyCache` muda.

**Critérios** (cópia, 1268 colocadas, 2309 juntas; `face_criterios.py`, `face_c3.py`):
- C1 (a) [V]: céu soltas k0/k1/k2 0,032→0,024 / 0,113→0,030 / 0,247→0,040; legado k1 0,097→0,050 (≤ 0,054). (b) **[F]**: soltas k0 p90 0,081→0,089 (os outros descem: k1 0,225→0,090, k2 0,364→0,102, legado 0,203→0,116). (c) [V]: nenhum grupo n ≥ 20 piora > 0,01. (d) nuvens filas 7–12 [V]: k0 0,030→0,023, k1 0,126→0,029, k2 0,242→0,040, p90 todos descem; 323 peças, 279 com largura medida (claras), 44 prudente (maioria medida).
- C2 **[F]**: buraco por junta mediana 0, p99 0,095 (limite 0,01), máx. 0,268 (0,05), 15,6 % das juntas > 0,01 (1 %); desligado 3,6 %, p99 0,042, máx. 0,136 (o desligado também não passaria o C2).
- C3 (a) **[F]**: 37 peças com aresta, 241 233 pontos, p95 0,291 mm (0,15), máx. por peça até 1,119 (P1114; 0,30). Diagnóstico depois de falhar (não decide): fração > 0,15 mm 19,5 % em reentrâncias, 9,8 % convexo, 14,0 % reto; sectores S/SE (2–4) 0,26–0,27. (b) [V]: 518 claras do céu, mediana 0,9 %, p95 3,1 %. (c) w_prud = p10 − 0,1 onde p10 ≥ 0,1; 0 nos sectores 0, 11–15 (p10 < 0,1: largura não pode ser negativa); `face/escuras.jpg` (16 peças) sem mordidas visíveis a esta escala (juízo, linhas finas).
- C4 [V] no preto (0,097 → 0,050); buraco segue C2 [F].
- C5 [V]: desligado contra `95b066d` (worktree): `grupos_png_iguais.py` 1396 chaves, 0 diferentes (tabuleiro ppc 60, regiões, 83 caixas de grupos, remendo); `face_iguais.py` 12 itens, 0 diferentes (6 regiões a 300 dpi, grupo solto G0015, 3 peças, secção G0001); PNG de proposta [NT] (erro do guião). Ligado contra desligado (`face_ligado_iguais.py`): `fetch.json`, ranking (184 buracos) e `/api/montar` iguais [V]. `fit._profile_sha` igual com e sem o bloco (`036662ab…`) [V]. Índice: nada escrito no real (sha256 no fim abaixo).
- C6: faces 84,8 s as 40 folhas, pior 3,0 s [V]; composição com peças prontas, 10 pares alternados: detalhe 300 dpi 0,271→0,270 s, tabuleiro ppc 60 7,22→7,20 s [V]; 1.º salto depois de arrancar [NT] (não medido: não se liga).

**Imagens vistas** (`docs/diagnostico/juntas/face/`): `nuvens_encaixa.jpg` e `k012.jpg` — os crescentes negros desaparecem, a junta fica uma linha clara fina; barras cinzento-acastanhadas onde as faces não se tocam (C2); alguns píxeis arroxeados na orla de peças claras. `topo_ceu.jpg` — as linhas escuras finas do legado ficam mais claras. `relva.jpg`, `contacto.jpg` — linhas negras substituídas por linhas claras finas; uma barra de fundo visível. `contorno_manual.jpg` (P0045) — quase igual. `pose_manual.jpg` (P0133) — a fenda escura em cima de P0133 desaparece, mas abrem-se duas fendas de fundo à vista noutras juntas da zona (C2). `escuras.jpg` — índice magenta e face ciano coladas nas escuras.

**Ligar no real: NÃO** (C1b, C2, C3a [F]); por isso não houve escrita em `projects/alpes` nem verificação de processos.

**Decisões pendentes (técnicas):** posição pela face (centro + lados) para fechar as folgas; largura por ponto nas reentrâncias; C3a precisa de conjunto novo (este já foi visto); C2 desligado também falha (3,6 %), o limite pode precisar de revisão.

**Fecho:** verify `--rapido` no início código 0 (53,6 s; vigilância 40/40/40); pre-commit do `9337990` verify completo código 0 (270,9 s); verify completo final código 0 (270,2 s) [V]. Suite completa uma vez: 1450 passed, 1 skipped (29 min) [V]. Prova da GUI código 0, 56 capturas [V]. Projeto real no fim: sha256 do índice `004616ef…`, log sha1 `53d9d1d1…` iguais aos do início, `render/face` não existe lá, pieces/overlays 40/40 [V].

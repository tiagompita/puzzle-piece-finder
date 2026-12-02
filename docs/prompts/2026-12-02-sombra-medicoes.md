# 2026-12-02 — Sombra do scanner no encaixe: medições F0–F3 (frente A)

## Porquê

O plano `docs/prompts/2026-12-02-sombra-plano.md` (critérios C1–C10 fixados em `a519045`) propõe um «contorno de encaixe» derivado, sem a faixa de sombra que o scanner deixa nos lados S e O de cada peça, só para o molde do buraco. O Tiago disse para avançar com as medições (2026-12-02); esta ronda faz F0–F3 e para na regra de decisão (V1 / V2 / abandonar). A F5 (ligar) não começa.

## Decisões

### Do Tiago (2026-12-02, no pedido)

- Variante (b): contorno de encaixe derivado; índice, desenho, poses, log, scans e overrides não mudam (C8 por sha256).
- Peças com recorte manual: no cálculo do encaixe tratadas como as outras (derivado a partir do índice delas); desenho e contorno nunca mudam; ficam fora da afinação e entram só na validação, numa linha própria.
- Separação afinação/validação do §3 do plano; validação UMA vez, na F3. V1 falha → V2 (só claras); V2 falha → abandonar com números.
- Imagens de prova: índice magenta, encaixe ciano, face vermelha, em claras do céu, escuras da relva e contactos.
- A frente A não mede nada sobre as juntas do tabuleiro (frente C2).

### Do implementer (durante a ronda, antes de abrir a validação)

1. **Faixa interior de §2.1 relativa à face** (não ao contorno): primeiro a face com a faixa a 2–3 mm dentro do contorno, depois a faixa a 0,5–1,5 mm dessa face. Motivo: nos lados S/O a faixa relativa ao contorno cairia dentro da sombra (≈ 1,3 mm) e os pontos com sombra seriam excluídos pela uniformidade.
2. **Recuo sem laços.** O recuo ponto a ponto ao longo da normal (o de `fit.eroded_sides`) dava laços nos cantos convexos S/O (recuo ≈ 1,3–1,6 mm maior do que o raio do canto), vistos nas imagens. Implementação: região da silhueta menos a região varrida pelos recuos (quadriláteros entre pontos consecutivos e as pontas dos recuos), grelha de 0,02 mm. Uma 1.ª versão com discos recuava a mais onde o recuo varia (O −0,11 mm de mediana na afinação) e foi trocada antes da F2. Não muda o modelo; é a geometria do recuo que o plano descreve, sem auto-interseções.
3. **Medição do C1 no mesmo raio** da medição da face (`comum.recuo_no_raio`).
4. **`RMS_SCALE` à letra da regra §4** (mediana do RMS do perfil das adjacências verdadeiras na afinação), apesar de a mesma definição dar 0,577 mm com os lados de hoje (o 1,1 atual vem do LEGADO.md, outra medição): a mudança de escala mistura-se com o efeito da sombra. Diagnóstico só na afinação («hoje com RMS 0,577») para separar os dois efeitos; não decide nada.
5. **Contornos manuais**: as 11 peças em vigor são todas da convenção `aresta+indice`; os 17 registos sem convenção não estão em vigor. Tratadas como as outras, fora da afinação.
6. **«m ≥ 2» do leave-one-out** = o buraco real com todas as vizinhas montadas (não todos os pares), «m = 1» = cada vizinha sozinha. Todas as zonas, todas as colocadas.
7. **C7 e C10 com o molde «ligado» por substituição em memória** (`tools/diagnostico/sombra/ligado.py`: `fit._Cache.eroded`, `fit.RMS_SCALE`, `t_abs`), sem código em `src/`; o `outside_ok` e as normais vêm da medição da F1.

## Prompt verbatim

Agente: implementer. Skills: cv-visual-verification, piece-fit-matching, verification-before-completion. Frente A de uma ronda com 4 frentes em paralelo: medições F0–F3 da sombra, seguindo o plano já commitado.

## Onde trabalhas
- O teu worktree é `D:\DEKSTOP\ppf_wt\wt-sombra` (ramo `ronda/2026-12-02-sombra`, a partir de `fb824b2`). Edita, corre e commita SÓ aí. Nunca toques nos outros worktrees (`wt-ceu`, `wt-juntas`, `wt-montar` em `D:\DEKSTOP\ppf_wt\`) nem no checkout principal `D:\DEKSTOP\puzzle_piece_finder` (excepto LER dados de lá).
- Python: `D:\DEKSTOP\puzzle_piece_finder\.venv\Scripts\python.exe`.
- Os dados ignorados pelo git (`projects/alpes/` com pieces/overlays/render/scans, `images/`) só existem no checkout principal. O Tiago está a usar o servidor real sobre `D:\DEKSTOP\puzzle_piece_finder\projects\alpes`: NÃO o reinicies, NÃO escrevas lá. No início tira uma cópia com `tools/diagnostico/gui/guarda.py` e mede só na cópia (imagens de `images/` só se leem). Guarda o sha1 do `log.jsonl` real no início; no fim confirma que o prefixo inicial tem o mesmo sha1. Se o `tools.verify` precisar de dados que o worktree não tem, resolve sem escrever no projeto real e diz como.
- Ação irreversível sobre projects/alpes ou images/ → pára e diz.

## Ler primeiro
`docs/HANDOFF.md`, `CLAUDE.md`, `docs/prompts/2026-12-02-sombra-plano.md` (critérios C1–C10 fixados no commit a519045: NÃO se alteram; no fim, `git diff a519045 -- docs/prompts/2026-12-02-sombra-plano.md` só pode mostrar acréscimos de resultados), `docs/prompts/2026-12-01-rotacao-recorte.md` e `docs/diagnostico/ceu/d1201t/rotacao/`. Regra de exploração: `graphify query "<pergunta>"` antes do primeiro grep/leitura de código.

## Regras comuns
- `python -m tools.verify --rapido` no início (antes de editar) e no fim.
- Comandos longos com run_in_background e timeout dentro do comando (verify `timeout 900`); nunca ciclos à espera de um ficheiro.
- Não corras a suite completa. Rótulos [V]/[NT]/[F].
- Só guiões em `tools/diagnostico/sombra/`, resultados em `docs/diagnostico/sombra/`; nada em src/.
- Commits em português, sem co-author, um por passo lógico; `graphify update .` no fim.
- Até ao fim sem parar para perguntar; decisões pendentes no fim.

## A frente A (inalterada)
Decisões do Tiago (2026-12-02): variante (b), contorno de encaixe derivado; índice, desenho, poses, log, scans e overrides não mudam (C8 por sha256). Peças com recorte manual: no cálculo do encaixe tratadas como as outras (derivado a partir do índice delas); desenho e contorno nunca mudam; ficam fora da afinação e entram só na validação, numa linha própria. Separação afinação/validação do §3; validação UMA vez, na F3. V1 falha → V2 (só claras); V2 falha → abandonar com números.
Imagens de prova: índice magenta, encaixe ciano, face vermelha, em claras do céu, escuras da relva e contactos.
Paragem: fim da F3, relatório e decisão V1 / V2 / abandonar pela regra do plano. F5 não começa. A frente A não mede nada sobre as juntas do tabuleiro (é a frente C2); se a F1 mostrar algo relevante para as juntas pretas entre peças, anota-o no relatório para eu passar à C2.
Ficheiro da ronda: `docs/prompts/2026-12-02-sombra-medicoes.md` (formato `docs/prompts/README.md`: Porquê / Decisões / Prompt verbatim / Resultado para o Tiago / Resultado técnico).

## O que me devolves (curto)
Commits (hash + 1 linha); resultado de cada C1–C10 com [V]/[F]; decisão V1/V2/abandonar pela regra; saída de `git diff a519045 -- docs/prompts/2026-12-02-sombra-plano.md --stat` e confirmação de que só tem acréscimos; C8 por sha256; verify início/fim; sha1 do prefixo do log real; notas para a C2; decisões pendentes.

## Resultado para o Tiago

**Consegui**
- Medi a sombra do scanner em todas as folhas digitalizadas: é igual em todas (lotes, folhas antigas, blocos), sempre nos lados que ficam em baixo e à esquerda na folha, e é por causa dela que duas peças gémeas digitalizadas em posições diferentes parecem menos iguais do que são.
- Construí a versão do recorte sem a sombra, só para comparar encaixes, e vi-a nas imagens: nas peças claras do céu fica em cima da borda verdadeira da peça.
- Experimentei-a nas sugestões com as peças reservadas para afinar. Resultado: piora. Acerta menos vezes a peça certa, nas duas versões experimentadas (com todas as peças ou só com as claras). Pela regra combinada antes de medir, parei aqui e não usei as peças reservadas para confirmar: a correção da sombra fica de fora das sugestões. Nada mudou no teu projeto nem no programa.
- Achado à parte: as rotações erradas com uma só peça ao lado baixam muito só por mudar o peso que o programa dá à forma em relação à imagem, sem tirar a sombra. Isso é outra decisão, para outra ronda.

**Não consegui / ficou por fazer**
- A confirmação com as peças reservadas não se fez, de propósito: a regra mandava parar antes, porque a afinação já piorava. Essas peças continuam por usar, por isso servem para uma tentativa futura.

**Onde verificar**
- `docs/prompts/2026-12-02-sombra-medicoes.md` (este ficheiro, «Resultado técnico»)
- `docs/prompts/2026-12-02-sombra-plano.md` (secção acrescentada no fim)
- `docs/diagnostico/sombra/` (`modelo.json`, `f0.json`, `f0_verdades.json`, `afinacao.json`, imagens em `figs/`)
- `tools/diagnostico/sombra/`

**Precisa de ti**
- Nada para testar na mesa. Só dizer se queres que, numa ronda à parte, se experimente mudar o peso da forma contra a imagem nas sugestões de uma só peça ao lado (é o que mais baixou as rotações erradas nesta medição).

## Resultado técnico

Commits (ramo `ronda/2026-12-02-sombra`): `508f2c4` F0/F1 (medição, modelo, inventário, «antes», imagens); `41304aa` F2 (afinação, paragem P2); `b7b42ad` guiões da F3 preparados e não corridos; mais o commit deste ficheiro e da secção acrescentada ao plano.

**Ambiente.** O worktree não tinha `.venv`: criado `wt-sombra/.venv` (venv do Python 3.12.6 base com um `.pth` para o `site-packages` do `.venv` principal; ignorado pelo git) para o passo `ambiente` do verify aceitar o Python. O verify correu com `--project D:/DEKSTOP/puzzle_piece_finder/projects/alpes` (só lê; copia para o temporário). Cópia de medição: `guarda.copytree` para `$PPF_SCRATCH/copia/alpes` (sem `logs`, `reports`, `overlays`). Verify `--rapido`: início código 0 (71,0 s), fim código 0 (82,6 s) [V]. sha1 do `log.jsonl` real no início `fee49233df18ab35891e86ff59a3436abc0a4c00` (3 697 381 bytes); no fim o mesmo tamanho e o prefixo dá o mesmo sha1 [V].

**F0 [V]** (`f0.json`, `f0_verdades.json`). Afinação: 21 folhas, 429 colocadas (céu 276, relva 121, montanha 19, vale 13); validação 19 folhas, 511 colocadas. 11 contornos manuais em vigor, todos `aresta+indice` (83 registos no `overrides.jsonl`). LOO «antes» na afinação (todas as zonas): m = 1 1.ª certa 1344/1483, rotação errada 30; m ≥ 2 (buraco real) 425/426, rotação errada 2; 0 «alta» erradas. Gémeas colocadas (373 pares, erosão 0,60): mediana `free_dist` 0,25 mm com a mesma pose de scan (0°) contra 0,41–0,48 mm nas poses 90/180/270 (+0,17 a +0,23; igual nos pares com uma escura): a sombra vê-se diretamente nas gémeas. C3 antes: p95 da mordida 1,20 mm (444 linhas). E-sym: índice A1B2 0,302 / A2B2 0,383, hoje 0,320 / 0,417, top-1 20/20 ×3. Quadrados 40/40.

**F1 [V]** (`medir.py`, `modelo.py`, `modelo.json`). Medição da face em todas as 40 folhas (167 s). Modelo **global** (desvio-padrão entre as 12 folhas de afinação com curva ≤ 0,112 mm por sector, direção dominante ≤ 3,8° da global 127,5°), sem termo de posição (variação máx. 0,296 mm no lado O, limiar 0,30); soltas/montado/blocos com a mesma direção (≤ 2,3°); `gt` sem folha com curva. Curva global (mm, sectores de 22,5° a partir de E, 90° = S): 0,10 0,20 0,65 1,10 1,30 1,50 1,60 1,35 1,00 0,70 0,30 0,05 0,05 0,10 0,10 0,10. P1 (afinação, sem δ, no mesmo raio da medição): assimetria S−N 1,25 → 0,02, O−E 0,85 → −0,03 mm → passa. **Mas «não come a face» já falha na afinação**: pontos < −0,30 mm E 1,4 %, S 7,2 %, **O 15,9 %**, N 0,5 % (limite 5 %): a largura da sombra no lado O varia de peça para peça (antes p10–p90 0,40–1,60 mm) e um modelo global não a segue. Imagens vistas (`figs/claras_ceu.jpg`, `escuras_relva.jpg`, `contactos.jpg`, `faixa_bordo.jpg`, `legado.jpg`; painel da direita = zoom de 6 mm no canto SO): nas claras o ciano fica sobre a face vermelha nos lados S/O; nas escuras recua até à orla interior da faixa escura (P0670 com um entalhe no canto SO); em contactos e junto à faixa recua menos onde não há papel. Correções de engenharia antes da F2 (Decisões 2).

**F2** (`afinacao.py`, `p2.py`, `afinacao.json`), sem as 11 manuais. Grelha de δ (RMS_SCALE 1,1), pontuação = 1.ª certa m≥2 + m=1 − 2 × rotações erradas: hoje 1686; V1 δ 0,0…0,6 = 1639, **1642**, 1613, 1594, 1569, 1546, 1533; V2 = 1674, **1675**, 1657, 1643, 1627, 1596, 1587. δ = 0,1 nos dois; RMS_SCALE pela definição V1 0,6246 / V2 0,6129 (hoje 0,5774 pela mesma definição, contra a constante 1,1); t_abs (q = 0,90) V1 2,926 / V2 2,890. Parâmetros congelados sha256 `ee3ea8ed5014c5f1606b68959de8dbb5713673a88b2cbb3aae8917410ba673a2`. Quedas C9 na afinação: V1 4, V2 3 peças (de ≈ 1260).

**P2 [F]: paragem, a validação NÃO foi aberta.** C5(a–c) na afinação, emparelhado contra hoje: V1 final m = 1 1.ª certa 1329 → 1277 (88 perdas, 36 ganhos), m ≥ 2 419 → 414, rotação errada m = 1 30 → 26, m ≥ 2 2 → 4 → (a) F, (b) F, (c) V. V2 final m = 1 1330 → 1293 (71/34), m ≥ 2 420 → 417, rotação errada m = 1 30 → **18**, m ≥ 2 2 → 2 → (a) F, (b) V, (c) V. Com RMS_SCALE 1,1 e o mesmo δ: V1 (a)(b) F; V2 m = 1 1330 → 1318, m ≥ 2 420 → 417 → (a) F. Sugestões mostradas na afinação: certas 937 → 850 (V1) / 855 (V2), erradas 2 → 4. **Diagnóstico (não decide):** hoje com RMS_SCALE 0,577 e os lados de hoje: m = 1 1.ª certa 1330 → 1305, rotação errada 30 → **17**: a descida das rotações erradas do V2 vem da escala do RMS, não da sombra.

**Critérios C1–C10 (validação nunca aberta):**
- C1 [F na afinação; validação não medida]: assimetria passa (0,02 / −0,03), «não come a face» falha (O 15,9 %, S 7,2 % > 5 %).
- C2 [NT]: só o «antes» (efeito da pose +0,17 a +0,23 mm).
- C3 [NT]: só o «antes» (p95 1,20 mm).
- C4 [NT]: só o «antes» (A1B2 = mesma pose 0,320, A2B2 = oposta 0,417 com a erosão de hoje).
- C5 [F na afinação] (P2); C6 [F na afinação]: V1 ganhos − perdas −57, V2 −40.
- C7 [NT]: verify com o molde ligado não corrido (`ligado.py` preparado).
- C8 [V, sem ligar]: os 344 ficheiros do índice da cópia (`overrides.jsonl`, `log.jsonl`, `render/placements.json`, `pieces/*.npz`, `scans/*.json`, `render/clean/*`) iguais aos do projeto real por sha256 no fim de todas as medições (sha256 do conjunto sem o log `6d74acc0a39713c550ee1843ec283cedc2fff6b7bec693b3e1216b4bc983d6d0` nos dois; o log também igual); nada se escreveu no projeto real.
- C9 [V na afinação]: contorno de encaixe com 4 cantos, a mesma classe e simples em ≥ 99,5 % (quedas 4 e 3 em ≈ 1260).
- C10 [NT]: `rank_all` não cronometrado; a medição da face nas 40 folhas levou 167 s (com o modelo global não é precisa por folha em produção).

**Regra de decisão:** P2 parou antes da F3 → **não se liga** no molde (nem V1 nem V2). A validação fica intacta (nunca vista).

**Notas para a frente C2 (juntas pretas):** a faixa de sombra incluída no índice tem ≈ 1,3 mm no lado S do scan e ≈ 1,0 mm no O (até 1,6 mm a SO), igual em todas as famílias de folhas, incluindo montadas/blocos do legado; nas peças escuras da relva a faixa é preta e fica dentro do recorte (`figs/escuras_relva.jpg`, `figs/legado.jpg`). A regra `DISPLAY_SHADOW` (0,4 mm) tira só parte: candidata direta às juntas pretas nos lados que estavam a S/O no scan. A curva global de `modelo.json` pode servir à C2 como largura por direção. Não medi juntas.

**Decisões pendentes (técnicas):**
1. Peso forma/imagem do molde (`RMS_SCALE` 1,1 → ≈ 0,58 pela definição) nas regras de 1 vizinha: rotações erradas 30 → 17 na afinação, mas −25 primeiras certas; precisa de critérios próprios fixados antes.
2. Outra tentativa da sombra só com um modelo por peça (largura medida na própria peça clara) em vez de global, porque o lado O varia de peça para peça; usar a validação intacta ou o conjunto prospetivo (lotes ≥ 11).
3. `HANDOFF.md` e `FUNCIONALIDADES.md` não tocados neste worktree (4 frentes em paralelo); ficam para o gestor.

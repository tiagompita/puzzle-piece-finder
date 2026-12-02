# 2026-12-02 — Plano: tirar a sombra do scanner do contorno usado no encaixe (SÓ PLANO)

## Porquê

Na ronda `2026-12-01-rotacao-recorte.md` (2a) ficou medido que o contorno guardado das peças claras do céu fica fora da face da peça nos lados do scan virados a S e O (sombra que `segment_scan` inclui de propósito) e justo nos N e E: medianas contorno − face N 0,10 / E 0,15 / S 1,25 / O 1,02 mm em 104 peças claras; nas 264 (claras e escuras do céu) S 1,30 (p10 1,18, p90 1,40) e O 1,15 (p10 0,80, p90 1,35) [V, `docs/diagnostico/ceu/d1201t/rotacao/sombra.json`]. A P0955 rodou mal por isso (com os lados crus a rotação certa ganhava; a erosão isotrópica de 0,60 mm do molde trocou a ordem). O protótipo de erosão dependente da direção no molde (`d1201r_aniso.py`) piorou o leave-one-out do céu [F]: m = 1 1.ª certa 829 → 817 / 936, rotação errada 8 → 10; m = 2 1252 → 1244 / 1256, rotação errada 0 → 4. O Tiago pediu um plano para uma ronda própria, com critérios fixados antes de medir e sem tocar nos contornos manuais.

## Decisões

### Do Tiago (no pedido)

- Só plano nesta ronda: nada em `src/`, `tools/`, `tests/` nem em `projects/alpes`.
- Contornos manuais do Tiago não se tocam.
- Critérios de sucesso fixados antes de medir (secção «Critérios fixados» abaixo; este commit é a data deles).

### Do implementer (argumentadas no «Plano»)

1. **Onde corrigir: (b), um «contorno de encaixe» derivado, puro, calculado a partir do contorno do índice, usado primeiro só pelo encaixe (`src/fit.py`).** O índice, a classe F/T/B, os cantos, a numeração dos lados, as poses, o `placements.json` e o render ficam exatamente como estão. As gémeas (`src/twin.py`) só numa fase posterior separada, com decisão própria.
2. **O modelo da sombra é geométrico (largura por direção da normal no referencial do scan), não uma classificação de cor por píxel.** A largura mede-se só onde a face é visível (pontos de peças claras) e aplica-se a todas as peças da mesma família de folhas, escuras incluídas. Motivo: a classificação por cor é exatamente o que falhou nas peças escuras (E-fundo: 0,77 mm, 15/20 no E-sym; passe de sombra do render desligado porque come relva escura, RENDER §2.4).
3. **Afinação e validação separadas por folha**, regra fixada aqui; a validação abre-se uma vez só.
4. **Dois variantes pré-registados** avaliados na mesma corrida de validação (V1 todas as peças, V2 só peças claras); não há terceira tentativa sobre a mesma validação.
5. **Nenhuma re-segmentação, nenhum evento novo no log, nenhuma baseline/golden recongelada.**

## Prompt verbatim

Pedido do Tiago (verbatim): «Sim: faz primeiro o plano (só plano, sem mexer no código nem no projeto) para tirar a sombra do scanner do contorno usado no encaixe. Contornos manuais do Tiago não se tocam. Critérios de sucesso fixados antes de medir.»

Tarefa do gestor (resumo; o prompt completo está na conversa da sessão): só plano em `docs/prompts/2026-12-02-sombra-plano.md`; cobrir (1) onde corrigir — segmentação / contorno de encaixe derivado / só o molde — e o que muda a jusante; (2) como detetar a sombra por peça e por lado (direção por folha estimada dos dados, peças escuras, contactos, borda/faixa, 600 dpi, legado, contornos manuais); (3) verdade de terreno com afinação e validação separadas; (4) critérios numéricos fixados antes, incluindo não-regressão e o que fazer se falharem; (5) fases com pontos de paragem, `/plan`, impacto no projeto, custo, riscos, reversão e decisões do Tiago.

## Plano

### 0. O que já se sabe e uma correção de leitura do histórico

- **Porque o E-real disse «não é sombra» (EREAL.md §1, assimetria baixo − cima 0,09 mm).** Uma sombra uniforme em S e O equivale a uma dilatação + translação para SO. Qualquer comparação que alinha as silhuetas por translação (E-real, `register_rigid`, `free_dist`) absorve a parte da translação: com N 0,10 / S 1,25, depois de centrar os dois lados ficam ambos a ≈ +0,68 mm, e a «assimetria» medida dá ≈ 0. O E-real só podia ver o desvio isotrópico (+0,48 mm), não a direção. A medição de 2a (contorno contra a face no próprio scan, sem alinhamento) é a que vê a direção. Consequência para o plano: nenhuma métrica com alinhamento rígido serve para medir a assimetria; servem a face no scan (claras) e as métricas de forma que comparam peças digitalizadas em poses diferentes (gémeas, E-sym A2↔B2).
- **Porque a sombra estraga o encaixe apesar de ser «quase uma translação».** Não é uma translação: é uma soma de Minkowski só para S e O. Num lado qualquer, os flancos de um tab ou de um vazio virados a O crescem ≈ 1 mm e os virados a E ≈ 0,15 mm: o tab fica mais largo e deslocado, o vazio mais estreito; a deformação depende da orientação da peça no scan, que é aleatória. A erosão isotrópica de 0,60 mm come 0,45–0,5 mm de face nos lados N/E e deixa 0,6–0,7 mm de sombra nos S/O.
- **O protótipo que falhou (2c) tinha três limitações que este plano corrige:** (i) manteve a erosão total igual às medianas (o contorno ia exatamente à face) sem reafinar a erosão residual, o `RMS_SCALE` nem o `t_abs`, que foram afinados com a sombra lá dentro; (ii) usou um modelo cosseno global de 4 números medido só em peças claras do céu, aplicado a todas as folhas (incluindo as 18 páginas do legado, cuja direção nunca foi medida) e a pontos sem papel do lado de fora (contactos, faixa, bordo); (iii) foi medido no mesmo conjunto que deu as medianas (sem validação separada). Pode, ainda assim, não haver ganho: a sombra explica só 4 dos 8 erros de rotação (`d1201r_lados.py`). O plano admite esse desfecho (abandonar).
- Inventário (lido agora, só leitura): 40 folhas, todas a 300 dpi: 18 `soltas` (lotes 1–10), 15 `montado` (legado p01–p15), 3 `blocos`, 4 `gt` (E-sym A/B, cantos BE/BD). Não há folhas de peças a 600 dpi no projeto: o modelo fica em mm por folha e a 600 dpi só se testa se aparecer uma (critério C9 aplica-se então). `overrides.jsonl`: 83 registos (44 `tracos` convenção `aresta+indice`, 5 `tracos` `indice`, 17 `tracos` sem convenção — anteriores à ronda 9 —, 17 `reposicao`). `verify --rapido` no início desta ronda: código 0 (54,6 s).

### 1. Onde corrigir — recomendação: (b) contorno de encaixe derivado

| | (a) na segmentação | **(b) contorno de encaixe derivado** | (c) só no molde |
|---|---|---|---|
| Índice (`contour_px`, npz, recortes) | muda em todas as peças | igual | igual |
| Re-segmentação / `piece_resegmented` | ≈ 1500 eventos, `rebuild_stale`, poses manuais apagadas nas folhas refeitas (pendente 1 do CLAUDE.md) | nenhuma | nenhuma |
| Contornos manuais | a convenção do índice (halo, `limitar_indice`, regras `manual_*` do verify) passa a contradizer o índice novo | intocados; o derivado calcula-se a partir deles como hoje a erosão de 0,60 | intocados |
| Classe, cantos, lados, `f_por_celula`, borda | podem mudar (verify exit 5/7, golden) | iguais (vêm do índice) | iguais |
| `placements.json`, render, juntas | refazer e remedir (RENDER) | iguais | iguais |
| E-sym / gémeas / `register_rigid` | mudam já, todos de uma vez | só se e quando uma fase própria o decidir | nunca beneficiam |
| Peças escuras | precisa de separar sombra de relva por cor: o que já falhou 2 vezes | modelo geométrico, sem cor nas escuras | igual a (b) |
| Reversão | re-segmentar outra vez | um interruptor no perfil | um interruptor |

**Recomendo (b).** A sombra é um defeito da *forma usada para comparar*, não do *recorte para mostrar e registar*: o render já tem a sua regra de visualização (`DISPLAY_SHADOW`), as poses e as juntas estão medidas e boas com o índice atual (|gap| 0,20 / 0,50 mm), e a regra «contorno manual = verdade de terreno» está escrita sobre o índice. Mexer no índice (a) paga tudo isso para ganhar o mesmo no encaixe e obriga a resolver por cor a sombra nas escuras. (c) é (b) com um único consumidor: a diferença de código é pequena, mas pôr a função em `src/shape.py` (pura, junto de `analyse`) e não dentro do `fit.py` deixa o mesmo contorno disponível para as gémeas e para as medições de gémeas/E-sym sem duplicar código. Na prática a fase de ligar começa como (c) — só o `fit.py` consome — e as gémeas ficam para uma fase com decisão própria.

**Desenho técnico de (b).**
- `shape.deshadow(contour_mm, model, outside_ok) -> contour_mm` (pura): cada ponto recua ao longo da normal para dentro `w(φ)` mm, com φ a direção da normal para fora no referencial do scan e `w` o modelo da família da folha; `outside_ok[i]` = False onde do lado de fora não há papel (outra peça a ≤ 1,5 mm, faixa branca, bordo do scan): aí `w = 0`. Suavização das normais igual à de `fit.eroded_sides` (`ERODE_SMOOTH_SIGMA`).
- Os lados do contorno derivado alinham-se aos índices dos lados do índice por `corner_dist`, exatamente como `fit.eroded_sides` já faz. Classe, cantos, F/T/B e numeração dos lados vêm sempre do `Shape` do índice. Se o contorno derivado não der 4 cantos ou não for simples, a peça usa os lados de hoje (erosão isotrópica) e fica contada (critério C9).
- A erosão do molde passa a ser `w(φ)` (tira a sombra) + `δ` isotrópico residual afinado (hoje 0,60 faz as duas coisas mal ao mesmo tempo).
- **O que muda a jusante quando o `fit.py` consome:** cordas e perfis dos lados no molde, no `side_costs` (quadrados 2×2, validação cruzada do `query`, «verificar», regras de 1 vizinha), na ordem das rotações; `side_key` ganha a assinatura do modelo da folha (a cache `render/fit/sides.npz` recalcula-se uma vez, ≈ 40 s a frio, como depois de uma atualização); `RMS_SCALE`, `t_abs` e `δ` reafinados pela regra de §4; `chord_cut`, `margin_min`, `margin_one`, `testar_cuts` ficam (são razões e multiplicadores) e são verificados em C5(d). **Não muda:** índice, classe, cantos, `register_rigid`, `placements.json`, E-sym e E-real-2 do verify (usam o índice), Suspeitas/consistência, `find_twin` e as suas calibrações `t95`/`tmax`/tolerâncias de corda.

### 2. Como detetar a sombra

**2.1 Medição por ponto (só onde a face se vê).** Generaliza `d1201r_sombra.py` a todas as folhas: em cada ponto do contorno do índice, perfil Lab ao longo da normal de −1,5 a +1,0 mm; a «face» é o último ponto, vindo de dentro, com ΔE ≤ 18 à cor mediana da faixa interior local (não da peça inteira: peças com arte variada); o ponto só conta se a faixa interior de 0,5–1,5 mm for clara (L\* ≥ 75) e uniforme (desvio de ΔE ≤ 6) e se o lado de fora (+1,0 a +1,5 mm) for papel (distância ao `scan_background_lab` < limiar do `segment_scan`). Agrega-se a largura em 16 sectores de φ (22,5°).

**2.2 Direção por folha, estimada dos dados.** Por folha com ≥ 5 peças com pontos válidos em ≥ 12 dos 16 sectores: curva `w_s(φ)` (mediana por sector). Direção dominante = argmax da curva suavizada. Regras fixadas agora (decididas na F1 só com as folhas de afinação):
- se o desvio-padrão entre folhas de cada sector for ≤ 0,15 mm e nenhuma folha tiver direção dominante a > 30° da global → **um modelo global** (por dpi) para todas as folhas, incluindo as sem peças claras;
- senão → **modelo por folha** onde há dados, e o global nas folhas sem dados; uma folha sem dados cuja família (ver abaixo) mostre direção diferente → `w = 0` nessa folha (fica com a erosão de hoje) e entra na lista de folhas «sem modelo».
- Família = tipo de folha (`soltas`, `montado`, `blocos`, `gt`): as 18 páginas do legado foram digitalizadas noutra sessão; se as do legado com peças claras (céu dos montados) derem a mesma curva que os lotes, a família junta-se ao global.
- **Posição na folha:** num scanner de lente (CCD) a parede da peça vê-se de lado conforme a posição na largura do vidro. Testa-se na F1 a regressão da largura E e O contra x (e N e S contra y); se a variação ao longo da folha passar 0,3 mm, o modelo ganha esse termo; senão não.

**2.3 Peças escuras.** Não se mede a face; aplica-se o modelo geométrico da família (a sombra é do cartão e do scanner, não da cor da arte: as 264 peças do céu, claras e escuras, dão S 1,30 com p10–p90 1,18–1,40). A verificação nas escuras é sem cor: pares gémeos (uma peça escura contra a gémea clara do céu, poses de scan diferentes), E-sym (linha 47 relva contra linha 1 céu) e o critério de mordida C3.

**2.4 Contactos, faixa, bordo.** O `outside_ok` vem dos contornos das outras peças da mesma folha (`scans/*.json`), do tamanho da imagem e da faixa branca (`scan_frame_strip`), sem reler a imagem: puro e barato. Nos pontos em contacto o `_split_scan_contacts` já apara as línguas de sombra (CONTACTOS.md §6); recuar mais lá comeria peça. Peças `contacto`, `touches_frame`, `touches_strip` aparecem em separado em todos os números.

**2.5 Contornos manuais.** Nunca se escrevem nem se reescrevem: `overrides.jsonl`, `contour_px` e o npz dessas peças ficam iguais byte a byte (C8). O contorno de encaixe deriva-se deles como hoje a erosão de 0,60 se deriva:
- convenção `indice` / `aresta+indice` (gravada com o halo da peça, sombra incluída por construção, `strokes.normalizar`): mesmo modelo que as automáticas;
- sem convenção (17 registos anteriores à ronda 9): na F0 vê-se, por peça com o contorno manual em vigor, se inclui a sombra (método 2.1 nas claras: mediana S/O − N/E ≥ 0,6 mm → trata-se como `indice`; senão só `δ`); nas escuras sem medição possível → só `δ` (não se recua o que pode já ser a face).
- As peças com contorno manual ficam fora de toda a afinação e aparecem numa linha própria nos resultados. Se o Tiago preferir que nem o derivado as use, ficam com os lados de hoje (ver «Precisa de ti»).

### 3. Verdade de terreno e separação afinação / validação

**Divisão fixada agora (por folha):**
- `soltas`: lotes ímpares (1, 3, 5, 7, 9) → **afinação** (S0005, S0006, S0027, S0030, S0031, S0034, S0035, S0038, S0039: 350 peças); lotes pares (2, 4, 6, 8, 10) → **validação** (S0007, S0008, S0028, S0029, S0032, S0033, S0036, S0037, S0040: 334 peças).
- `montado`: p01, p03, …, p15 (S0009, S0011, S0013, S0015, S0017, S0019, S0021, S0023) → afinação; p02, …, p14 (S0010, S0012, S0014, S0016, S0018, S0020, S0022) → validação.
- `blocos`: p01, p03 (S0024, S0026) → afinação; p02 (S0025) → validação.
- `gt`: S0001, S0003 → afinação; S0002, S0004 → validação.
- Uma consulta do leave-one-out pertence ao conjunto da folha da peça retirada (as vizinhas e o pool são os de verdade, de qualquer folha).
- Lotes digitalizados depois de 2026-12-02 (11 em diante) e as confirmações do registo de previsões ficam como terceiro conjunto, prospetivo, para depois de ligar.

**O que usa cada fase:**
- Afinação (F1–F2): só a medição da face (2.1) e o leave-one-out do molde nas peças das folhas de afinação.
- **Nunca usados para afinar** (só F0 «antes» e F3): os pares gémeos colocados (todos, com qualquer folha), o E-sym, os quadrados 2×2, o molde do golden (verify), as peças com contorno manual, e tudo o que for da validação.
- O modelo por folha (2.2) estima-se em todas as folhas a partir da própria imagem, sem células nem respostas: é auto-calibração, não afinação com a verdade. Os seus hiperparâmetros (limiares de 2.1, nº mínimo de peças, sectores, termo de posição) decidem-se só com as folhas de afinação.

**Verdades usadas:**
1. Face visível nas claras (assimetria N/E vs S/O por direção do scan).
2. Pares gémeos colocados (≈ 268, `register_rigid` mediana 0,13 mm): `free_dist` entre os contornos de encaixe, separado pela diferença de pose de scan entre as duas peças quando colocadas (0°, 90°, 180°, 270°, arredondado); a sombra faz crescer o resíduo com a diferença de pose.
3. E-sym (S0001/S0002/…): mediana gémea, top-1 nas 3 direções, diferença pose oposta − mesma pose.
4. Quadrados 2×2 (40 ligações).
5. Molde em leave-one-out por zona (céu, montanha, vale, relva; m = 1 e m ≥ 2): 1.ª certa, rotação certa, «alta» errada, sugestões mostradas certas/erradas por regra.
6. Rotações corretas das colocadas (θ do log; P0955 com a correção +180 já usada em `d1201t_rot.py`).
7. Contornos manuais do Tiago: só para medir (distância entre o contorno de encaixe e o do automático nas mesmas peças), nunca alterados nem usados para afinar.

### 4. Afinação (só nas folhas de afinação) — regras fixadas agora

- **Modelo:** forma (global / por folha / com termo de posição) pelas regras de 2.2.
- **`δ` residual:** grelha {0,0; 0,1; 0,2; 0,3; 0,4; 0,5; 0,6} mm; escolhe-se o que maximiza (1.ª certa m ≥ 2) + (1.ª certa m = 1) − 2 × (rotações erradas) no LOO de afinação; empate → o menor `δ`.
- **`RMS_SCALE`:** pela definição de hoje (mediana do RMS do perfil das adjacências verdadeiras), recalculada nas adjacências das peças de afinação com o contorno de encaixe e o `δ` escolhido.
- **`t_abs`:** a regra do M11 (M11_CRITERIOS §4: quantil q ∈ {0,90; 0,95; 0,99} do J da peça certa, escolhido pela precisão a π = 10 % com cobertura ≥ 30 %) aplicada aos buracos de afinação.
- **Nada mais se afina.** Os parâmetros ficam gravados num JSON com hash, commitado antes de abrir a validação (`docs/diagnostico/sombra/afinacao.json`).

### 5. Fases e pontos de paragem

| Fase | O quê | Escreve em | Paragem |
|---|---|---|---|
| **F0 inventário e «antes»** (≈ 1 h, ≈ 10 min de cálculo) | numa cópia (`guarda.copytree`): peças claras por folha, contornos manuais em vigor por convenção (e a regra de 2.5 para os sem convenção), contactos; «antes» só na afinação (LOO por zona) e nas verdades nunca afinadas (gémeos por pose, E-sym, quadrados); tempos do `rank_all` | `docs/diagnostico/sombra/`, `tools/diagnostico/sombra/` | não |
| **F1 modelo da sombra** (≈ 3 h) | medição por ponto em todas as folhas; forma do modelo (2.2) decidida nas de afinação; `outside_ok`; imagens de prova (índice magenta, encaixe ciano, face vermelha) em 6 claras do céu, 6 escuras de relva, 3 contactos, 2 junto à faixa/bordo, 2 do legado, e as 2 piores de cada critério — vistas antes de concluir | idem | **P1:** se na afinação a assimetria residual for > 0,20 mm (C1 aplicado à afinação), o modelo não explica a sombra → parar e reportar |
| **F2 consumo no molde, protótipo** (≈ 3 h; cada LOO de todas as zonas ≈ 3–5 min) | `eroded_sides` substituído por monkeypatch (como `d1201r_aniso.py`), grelha de `δ`, `RMS_SCALE`, `t_abs` (§4); só afinação; variantes V1 (todas as peças) e V2 (só peças com L\* mediano ≥ 70; as outras com os lados de hoje) | idem + `afinacao.json` commitado | **P2:** se na afinação V1 e V2 não cumprirem C5(a–c), parar (não se abre a validação) |
| **F3 validação, uma vez** (≈ 1 h) | os dois variantes contra a calibração atual, emparelhados, em todos os critérios C1–C10; prova visual | idem | **P3:** relatório com a regra de decisão de §«Critérios» (V1, V2 ou abandonar) |
| **F4 decisão do Tiago** | ligar ou não, com o resultado em palavras simples | — | sim |
| **F5 ligar** (≈ 4–6 h com verify completo e suite) | **com `/plan` antes do código** (módulo crítico `src/fit.py`, função nova em `src/shape.py`, calibração em `projects/alpes/puzzle.json`): `shape.deshadow` pura + testes sintéticos (quadrado com faixa em S/O → volta ao quadrado ±0,05 mm; `outside_ok` False não recua; interruptor desligado = lados iguais bit a bit aos de hoje; contorno manual: npz e `overrides.jsonl` iguais), `eroded_sides`/`side_key` com o modelo, `calibration.buraco.sombra` (`ativa`, modelo, `delta_mm`, `so_claras_L` se V2) e os novos `t_abs`/`RMS_SCALE`; modelo por folha (se for o caso) em `render/fit/sombra.json`, derivado e regenerável (chave sha256 da folha + versão), calculado na importação de uma folha nova; verify completo código 0 | código, perfil | o verify e C7 têm de passar; senão não se liga |
| **F6 gémeas (opcional, depois)** | só se C2/C4 mostrarem ganho e o Tiago quiser: `find_twin` com o contorno de encaixe, recalibrar `t95`/`tmax` e tolerâncias de corda com a mesma divisão, E-real-2 sem `aceite` em negativos | — | decisão própria |

**Impacto no projeto real (F5):** nenhuma re-segmentação, nenhum `piece_resegmented`, nenhum `rebuild_stale` provocado (o índice não muda), `placements.json` e o render iguais, nenhum evento novo no log. Muda: o bloco `calibration.buraco` do `puzzle.json` (interruptor + parâmetros), a cache `render/fit/sides.npz` (entradas novas; o 1.º ranking depois de ligar ≈ 40 s a frio), possivelmente `render/fit/sombra.json`. Reiniciar o servidor. As sugestões mostradas podem mudar de ordem; o contador de acertos e a pausa (≥ 3 rejeições em 20) continuam a vigiar, e o registo de previsões dá a verificação prospetiva.

**Reverter:** `calibration.buraco.sombra.ativa = false` (as chaves dos lados voltam às de hoje; nada no log a desfazer) e, se for preciso, `git revert` do commit de código. Os parâmetros antigos (`erosion_mm` 0,60, `t_abs` 2,6656) ficam no perfil ao lado dos novos para o interruptor repor tudo.

**Custo total:** ≈ 1,5–2 dias de trabalho de agente até F3 (cálculo dominado pelos LOO, ≈ 1 h somado), F5 ≈ meio dia mais o verify completo (≈ 5,5 min) e a suite (≈ 26 min). Sem GUI: sem prova da GUI.

### 6. Riscos

1. **Morder peças escuras** onde a sombra é mais estreita do que o modelo (C3 vigia; V2 é a saída pré-registada).
2. **Ganho nulo no molde:** a sombra explica 4 dos 8 erros de rotação; o molde com m ≥ 2 já está perto do teto (1252/1256). Saída: abandonar a ligação no molde e ficar só com o diagnóstico (ou F6 se as gémeas ganharem).
3. **Folhas do legado com outra direção de sombra** e só peças escuras: sem modelo próprio; regra de 2.2 (`w = 0` se a família divergir).
4. **Sobre-afinação:** mitigada pela divisão por folha, pelos parâmetros congelados antes da validação e pela proibição de uma segunda tentativa sobre a mesma validação (uma nova tentativa só com o conjunto prospetivo, lotes ≥ 11).
5. **Contorno derivado sem 4 cantos ou com auto-interseção** em vazios apertados (recuo de ≈ 1,2 mm num vazio de raio ≈ 2,5 mm): queda para os lados de hoje, contada (C9).
6. **Golden do verify:** o molde do golden exige que nenhuma peça certa deixe de o ser; um método globalmente melhor pode trocar uma. Não se recongela a baseline neste plano; se só isso falhar, é uma decisão à parte do Tiago com as peças mostradas.
7. **Desempenho:** recálculo dos lados uma vez; `outside_ok` e o modelo são baratos (contornos, sem imagem) exceto a estimativa por folha (≈ 1–2 s por folha, uma vez).

## Critérios fixados

Fixados neste commit, antes de qualquer medição nova. «Antes» = método atual (erosão isotrópica 0,60, `RMS_SCALE` 1,1, `t_abs` 2,6656) no mesmo conjunto; «depois» = variante (V1 ou V2) com os parâmetros congelados na F2. Todos medidos numa cópia, na validação (salvo onde diz «todos»).

**Geometria**
- **C1 — assimetria nas claras (validação, método 2.1, contorno de encaixe sem `δ`):** |med(S) − med(N)| ≤ 0,20 mm e |med(O) − med(E)| ≤ 0,20 mm no conjunto (antes ≈ 1,15 e ≈ 0,87 nas claras do céu); em cada folha da validação com ≥ 5 peças claras, ≤ 0,35 mm. **Não come a face:** em cada direção, mediana do desvio contorno de encaixe − face ≥ −0,15 mm e ≤ 5 % dos pontos com desvio < −0,30 mm.
- **C2 — gémeas colocadas (todos os pares; nunca usados para afinar):** (a) mediana de `free_dist` nos pares com diferença de pose de scan 180° − mediana nos pares com 0° ≤ 0,05 mm (e o mesmo para 90°/270° contra 0°), só calculado em bins com ≥ 15 pares (senão reportado e não decide); (b) mediana global ≤ antes; (c) (a) e (b) também nos pares com uma peça escura (L\* mediano < 60).
- **C3 — mordida (pares gémeos com uma peça escura, `maskcmp.mask_metrics` depois de `best_shift`):** profundidade máxima em falta da peça escura contra a gémea: p95 ≤ antes + 0,10 mm, e nenhum par com aumento > 0,50 mm sem ser visto e explicado (um par visto com mordida real = C3 falha).
- **C4 — E-sym com o contorno de encaixe (medição; o verify continua a usar o índice):** mediana gémea ≤ 0,383 mm (baseline do verify), top-1 20/20 nas 3 direções (A1→B2, A2→B2, B2→A2), e mediana em pose oposta − mediana na mesma pose ≤ metade da diferença de antes.

**Molde (leave-one-out, validação, emparelhado, todas as zonas; m = 1 e m ≥ 2 separados)**
- **C5 — não-regressão:** (a) 1.ª certa: perdas (certa → errada) − ganhos ≤ 0 no total de cada m; em cada zona com n ≥ 30, perdas − ganhos ≤ max(2, 2 % de n); (b) rotações erradas entre as 1.ª certas ≤ antes, em cada m; (c) 0 «alta» erradas novas; (d) sugestões mostradas (rank 1 que passa a regra `alta`, `uma_vizinha` ou `testar_*` na zona onde a regra está ligada): erradas ≤ antes e certas ≥ 95 % das de antes.
- **C6 — ganho (sem ele não se liga no molde, mesmo passando o resto):** (i) rotações erradas com m = 1 descem ≥ 30 % (só conta se antes houver ≥ 3), **ou** (ii) 1.ª certa (m = 1 e m ≥ 2 somados): ganhos − perdas ≥ 1 % de n com McNemar exato unilateral p < 0,05.

**Invariantes e engenharia**
- **C7 — verify completo código 0** com o código ligado (cópia): regras absolutas 0, quadrados 40/40, molde do golden sem peça certa que deixe de o ser e sem «alta» errada nova, E-sym e E-real-2 iguais. Proibido `--congelar-baseline`/`--refresh-golden`.
- **C8 — nada do índice muda (todos):** `overrides.jsonl`, `pieces/*.npz`, `scans/*.json`, `log.jsonl`, `placements.json`, `render/clean/` iguais byte a byte (sha256) antes e depois de ligar na cópia; peças com contorno manual: 0 px mudados no `contour_px`.
- **C9 — robustez (todos):** contorno de encaixe com 4 cantos, simples e com o mesmo alinhamento de lados em ≥ 99,5 % das peças; as restantes usam os lados de hoje e ficam listadas. Uma folha a 600 dpi, se aparecer, entra só depois de C1 nessa folha.
- **C10 — tempo:** `rank_all` quente ≤ +10 %, a frio (lados recalculados) ≤ +30 %; estimativa do modelo nas 40 folhas ≤ 60 s, uma vez.

**Regra de decisão (F3)**
- Liga-se **V1** se cumprir C1–C10. Senão liga-se **V2** se cumprir C1 (nas claras), C2–C10. Senão **não se liga** no molde.
- C1 falha → o modelo está errado: abandonar a fase de ligar; fica o diagnóstico.
- C3 falha só em V1 → V2 (se passar o resto). C3 falha em V2 também → abandonar.
- C5 passa mas C6 falha → não ligar no molde; se C2 e C4 melhorarem, propor F6 (gémeas) ao Tiago como decisão separada; senão abandonar.
- C7 falha → não ligar; mostrar as peças do golden em causa; recongelar a baseline só por decisão explícita do Tiago, fora deste plano.
- C8 falha → erro de código (o índice nunca pode mudar): corrigir e repetir só a verificação C8 (não é reafinação).
- C9/C10 falham → correção de engenharia; repete-se F3 apenas se a correção não mudar o contorno de encaixe das peças que já passavam (só mexe nas quedas/tempo); senão conta como nova tentativa.
- **Nunca uma segunda afinação depois de ver a validação.** Uma tentativa nova usa o conjunto prospetivo (lotes ≥ 11 e as confirmações do registo de previsões).

## Resultado para o Tiago

**Consegui**
- Fiz o plano para tirar a sombra do scanner do recorte que o programa usa para comparar encaixes. A ideia: o recorte guardado de cada peça fica igual (o que vês no tabuleiro, as posições e os teus recortes à mão não mudam); o programa passa a calcular, só para comparar encaixes, uma versão do recorte sem a faixa de sombra dos dois lados onde ela aparece.
- Deixei escrito, antes de medir, o que tem de acontecer para a mudança valer a pena e o que a faz ser abandonada: tem de tirar a diferença entre os lados com e sem sombra, não pode «comer» as peças escuras da relva, não pode piorar as sugestões em nenhuma zona e tem de melhorar alguma coisa a sério. As peças usadas para afinar e as usadas para confirmar são de sacos diferentes, para o resultado ser honesto.

**Não consegui / ficou por fazer**
- Nada foi medido nem mudado ainda: era só o plano.

**Onde verificar**
- `docs/prompts/2026-12-02-sombra-plano.md`
- `docs/prompts/2026-12-01-rotacao-recorte.md` e `docs/decisoes.md` (entrada de 2026-12-01 noite), para o contexto
- `docs/diagnostico/ceu/d1201t/rotacao/` (as imagens da sombra na peça do saco 3 · nº 47)

**Precisa de ti**
- Dizer se avanço com as medições (não mexem no teu projeto; no fim trago o resultado e tu decides se se liga).
- Nas peças cujo recorte corrigiste à mão: o teu desenho fica exatamente como está. Para comparar encaixes, o programa já hoje lhe desconta uma margem fixa; a minha proposta é descontar também a sombra nelas, como nas outras (só no cálculo, nunca no desenho). Se preferires que nem no cálculo se lhes mexa, diz-me e ficam como hoje.

## Resultado técnico

- Ficheiro único desta ronda (só plano); nenhum código, nenhum ficheiro do projeto, nenhuma medição nova. Leituras: `docs/decisoes.md`, `docs/prompts/2026-12-01-rotacao-recorte.md`, `EREAL.md`, `RENDER.md`, `M11_CRITERIOS.md`, `src/segmentation.py` (`segment_scan`), `src/fit.py` (`eroded_sides`, `side_key`, calibração), `d1201r_aniso.py`, `d1201r_sombra.py`, `projects/alpes/scans/*.json` e `overrides.jsonl` (contagens, só leitura), `tests/golden/baseline.json`.
- `python -m tools.verify --rapido` no início: código 0 em 54,6 s [V]. Não corrido no fim (só docs).
- Leitura nova do histórico [V por raciocínio, a confirmar na F0]: o «não é sombra» do E-real vem do alinhamento por translação, que absorve uma sombra uniforme em S/O; a assimetria só se vê sem alinhamento (face no scan) ou entre peças digitalizadas em poses diferentes.
- Decisões pendentes técnicas: forma do modelo (global vs por folha vs termo de posição) decide-se na F1 pelas regras de 2.2; F6 (gémeas) só depois de F3.

## Resultados das medições (acrescentado em 2026-12-02, ronda `2026-12-02-sombra-medicoes.md`)

Nada acima foi alterado. F0–F2 feitas numa cópia; modelo global (F1; P1 passa: assimetria residual 0,02 / −0,03 mm, mas «não come a face» já falha na afinação no lado O, 15,9 % dos pontos < −0,30 mm). **P2 parou a ronda:** na afinação nem V1 nem V2 cumprem C5(a–c) (V1 m = 1 1.ª certa 1329 → 1277, V2 1330 → 1293), por isso a validação não foi aberta e não se liga. Números, imagens e decisões pendentes em `docs/prompts/2026-12-02-sombra-medicoes.md` e `docs/diagnostico/sombra/`.

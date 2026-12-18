# Decisões

Registo curto de decisões e hipóteses refutadas, com os números que as sustentam.

## 2026-11-05 — trim de 0,48 mm no desenho do tabuleiro: refutado

**Decisão:** o trim de `calibration.celula_silhueta.offset_mm` (0,48 mm) aplicado às silhuetas no desenho do tabuleiro e nas miniaturas fica fora. O código foi removido do working tree (nunca foi commitado; guardado no bundle `D:\DEKSTOP\ppf-branches-teste.bundle`).

**Evidência:** trim 0,48 mm refutado: piora 44 células, melhora 0; causa dos buracos é pose/recorte, não escala. Medido em `projects/alpes` (589 peças colocadas, `compose_board` a 120 px/célula, fundo magenta, buraco = fração da célula, inset 0,4 mm):

| variante | células com buraco > 5 % | > 10 % | média |
|---|---|---|---|
| sem trim (referência) | 131 | 39 | 0,0309 |
| trim 0,48 mm | 179 | 73 | 0,0464 |
| trim 0,24 mm | 137 | 45 | 0,0335 |
| sem trim + lado reto alinhado (208 peças de borda) | 132 | 38 | 0,0312 |
| trim 0,48 mm + lado reto alinhado | 183 | 74 | 0,0470 |

O trim expõe o fundo nos tabs/blanks porque a pose tem erro de cerca de 1 mm; alinhar a rotação do lado reto das peças de moldura não melhora nada. Rotação dos 588 colocados face a múltiplos de 90°: 363 com desvio > 1,5° (mediana 2,1°); nas 215 de borda a inclinação mediana do lado reto é 0,9°. Folgas entre vizinhas (917 junções): 23 com |folga| > 0,8 mm, mediana 0,19 mm.

**Pendente (não corrigido):** melhorar a pose/recorte; baseline acima.

## 2026-11-06 — verde na borda no tabuleiro: regra do papel escurecido também no `compose_board`, encaixes de papel tirados

**Decisão:** `BOARD_SHADOW = True`: o tabuleiro aplica a regra das miniaturas (`shadow_paper_mask`, 0,4 mm, RENDER §6.1), e a sangria mantém a silhueta limpa com a orla pintada da cor funda, para os buracos não mudarem. `PAPER_POCKETS = True`: as componentes da própria cor do papel (d < 15) que chegam à banda de 0,7 mm saem das miniaturas e do tabuleiro, com um limite de 10 % da peça. Nada muda no índice, em `clean_crop` nem em `render/clean/`.

**Evidência** (RENDER §7):
- **6 peças reportadas:** contorno desenhado com verde 10–53 % → 0,5–21 %.
- **Amostra de 100:** nenhuma piora; esverdeado −80 %.
- **Buracos:** 70/10 iguais com e sem a regra.
- **Encaixe de P0778:** 1694 → 0 píxeis da cor do papel.

**Falha registada [F]:** a porta do §6.1 falha em 7/100 (5 de relva, perda nos lados iluminados 1,55–1,84 % contra 1,5 %, vistas: só sai a orla; P0199 com 62 px; P0555, onde B tira 0,09 mm² de papel do interior).

**Pendente:** as meias-luas a 0,4–0,8 mm dentro dos encaixes (alargar a faixa é outra decisão) e o prado de P0198 com a cor do papel (o «comido» do R0019, [NT]).

## 2026-11-07 — decisões do Tiago (ronda 3): porta §6.1, moldura, P0395, c32|c33

Registo das decisões comunicadas pelo Tiago no prompt da ronda 3 (`docs/prompts/2026-11-07c-r0011-r0012-gt-editor-tracos.md`). Nada destas quatro foi implementado.

1. **Porta §6.1 (perda nos lados iluminados ≤ 1,5 %): fica como está.** Os recortes estão bons no geral; **não** se implementam as opções A (medir só na faixa de 0,4 mm) nem B (limite 2,0 % + bolsas interiores ≤ 0,1 mm²) de TRIAGEM-2026-11-07 §4. As **49/607** peças colocadas que falham 1,5 % (todas relva, filas 42–47; mediana da relva 1,12 %, p90 1,68 %; 13 falham 2,0 %; máximo 5,65 % em P0462; bolsas interiores ≤ 0,093 mm²) ficam registadas como **exceção aceite** da porta, não como defeito a corrigir.
2. **Moldura (R0022, P0240/P0590): não incomoda.** `F_TRANSLATION` continua desligado (RENDER §9: porta [F], 60 juntas pioram > 0,2 mm, buracos 67/9 → 71/11); o arranjo global proposto não avança.
3. **P0395 (S0013 #50):** o Tiago concorda que a flag `suspeita_recorte` (apêndice 14,5 mm) apanhou uma linha escura **real** da peça; nada a corrigir no recorte.
4. **R0002/R0003 ((3,32)/(3,33) = P0294/P0291): dados certos.** O corte vertical c32|c33 não simétrico nas filas 1–3/45–47 (ORIENTACOES §D: `free_dist` 2,36–3,08 mm nos 6 pares gémeos, contra mediana 0,31 nos outros 249) **continua por confirmar fisicamente**; a exceção no perfil fica adiada até essa confirmação.

## 2026-11-07 — editor de contorno por traços: solver GrabCut em Lab só croma (2 iterações)

**Decisão:** a zona «incerta» do editor de traços é resolvida no servidor por `cv2.grabCut` sobre a imagem Lab sem o canal L\* (`peso_l = 0`), 2 iterações, faixa automática de ±1,0 mm à volta do contorno atual e alcance de 1,0 mm, limpeza de 0,3 mm (`src/strokes.py`, `SOLVER_OMISSAO`). O watershed com marcadores e o limiar do segmentador ficam disponíveis como alternativas (`solvers`), não por omissão. Sem scikit-image/scipy (random walker fora): nenhuma dependência nova.

**Evidência** (`docs/diagnostico/editor/TRACOS.md`; GT = as 2 máscaras manuais de P0651/P0657, traços sintéticos; média das 2 peças; índice atual IoU 0,846, p95 1,35 mm):

| solver | trimap automático + 1 laço «incerto» na mordida: IoU / p95 mm / ms | só um laço largo do utilizador: IoU / p95 / ms | faixa do utilizador deslocada para dentro: IoU / p95 |
|---|---|---|---|
| **GrabCut Lab só croma, 2 it.** | **0,943 / 0,63 / 236** | **0,939 / 0,67 / 245** | **0,936 / 0,68** |
| GrabCut RGB, 3 it. | 0,909 / 0,74 / 325 | 0,905 / 0,80 / 351 | 0,893 / 0,99 |
| watershed cor (Lab só croma) | 0,940 / 0,69 / 17 | 0,934 / 0,81 / 18 | 0,721 / 5,72 (perde meia peça em P0657) |
| limiar do segmentador | 0,842 / 1,36 / 15 | 0,829 / 1,51 / 15 | 0,841 / 1,40 |

- Porquê só croma: a sombra projetada tem o a\* do papel (91 contra 79 do papel e 106–113 da peça) e a orla iluminada tem o a\* da peça; em RGB o GrabCut perde a orla e o limiar fica com a sombra **[V]**.
- 2 iterações ficam a ≤ 0,006 de IoU das 5, com metade do tempo; banda 0,5/1,0/1,5 mm × limpeza 0/0,3/0,5 mm dão IoU 0,941–0,944 (não decidem) **[V]**.
- Determinismo: `cv2.setRNGSeed(0)` antes do `grabCut` (sem isso varia até 0,005 de IoU entre corridas iguais); desfazer por prefixo reproduz exatamente o resultado anterior **[V]**.
- **Falha registada [F]:** a meta p95 < 0,3 mm não é atingida por nenhum solver (0,63–0,68): o núcleo negro da sombra tem croma neutro e fica colado à peça (~27 mm² a mais), e uma orla fina de P0651 fica de fora (~10 mm²). Tem de ser a marca do utilizador a decidir: «fundo» sobre a linha negra, «peca» sobre arte clara cor do papel (no prado sintético: só «incerto» 0,925, com «peca» 0,996).
- **Refutado [F]:** forçar como fundo o que o limiar diz ser fundo piora sempre (IoU 0,76–0,86).
- **Âmbito [NT]:** 2 peças de relva escura do mesmo scan; traços humanos reais e peças claras/céu não medidos.

## 2026-11-07 — falso alarme nas Suspeitas preso a uma assinatura

**Decisão:** marcar uma suspeita como falso alarme (`suspect_dismissed`, desfeito por `suspect_restored`) guarda a `consistency.suspect_signature` do item: sha1 de 12 hex de {célula, classe de 90° `k0`, grau, classe e cordas a 0,1 mm, contorno manual, pose manual, vizinhas N/E/S/W colocadas, gémea + `nn_max_mm` no recorte}. A suspeita fica escondida só enquanto a assinatura bater certo; quando deixa de bater, a marca fica `obsoleto` e a suspeita volta. Não usei o θ exato porque o registo por cantos o corrige; uma marca sem assinatura ficaria a esconder uma suspeita que entretanto mudou.

**Evidência** (`docs/diagnostico/reports/FALSOS_ALARMES.md`, cópia de `projects/alpes`):
- **P0289 (borda):** tirar e voltar a pôr com θ + 90° mantém k = 2 (o lado F volta à borda), por isso a marca continua escondida. Está correto.
- **P0290 (interior):** k passa de 2 para 3 e a marca fica `obsoleto`.
- **Custo:** a junção com os reports custa 0,33 ms; `/api/suspeitas` a frio fica em 5,65 s, contra 5,62 s no HEAD.

## 2026-11-07 — pose manual: sem encaixe automático; métricas com `manual=False`

**Decisão:** a pose manual (`pose_set` / `pose_cleared`, `Piece.pose_manual`) é desenhada exatamente como foi gravada: não há encaixe automático na borda nem nas vizinhas, e a relaxação não a move. As métricas de pose, de juntas e de arte (`artreg.render_board` e as ferramentas de `tools/diagnostico/{arte,render,reports,segmentacao}`) usam `register_piece(manual=False)` / `register_all(manual=False)` e dizem quantas peças com pose manual mediram com a pose automática. As Suspeitas de orientação deixam essas peças de fora por omissão (`n_pose_manual`). *(Substituído em 2026-11-18, «F3½: a pose manual nunca esconde a orientação»: estas peças passam a ser avaliadas com o `k` da pose manual.)* Uma pose dada à mão é uma correção do Tiago, não uma medição: se entrasse nas métricas, os números do registo deixavam de medir o registo.

**Evidência** (`docs/diagnostico/render/POSE_MANUAL.md`, cópia de `projects/alpes`):
- **Tempo do «avaliar»:** 13–19 ms no servidor, sem encaixe nem redução de pontos.
- **P0240:** pôr o F na borda (0,26 mm) piora as juntas W/E de −0,615/−0,078 para −0,702/−0,088. É a conclusão do RENDER §9 (a grelha nominal reparte o erro), por isso um encaixe «F na borda» automático também pioraria.

## 2026-11-08 — buracos `alta` entram em «Vai buscar»; média/baixa/sem numa página própria

**Decisão do Tiago:** em uso real os 10 buracos de confiança `alta` que o M11 propôs foram todos confirmados fisicamente (10 `hole_confirmed`, rank 1, 0 `hole_rejected`; Wilson 95 % inferior 0,72; todos céu). As sugestões `alta` (≥ 2 vizinhas por definição) passam a aparecer em «Vai buscar» com chip «por buraco · alta»; as de confiança média, «baixa» (vizinha única) e «sem candidata fiável» ficam na página «Buracos» com as 3 melhores por buraco. Rejeição em um clique em toda a candidata (`hole_rejected` com rank, custo, margem, confiança e versão do fit), para a precisão se medir. Isto reverte a decisão da ronda 5 («nada entra em Vai buscar», tomada pelos números de peça ausente: precisão 49 % a π = 10 %): o uso real deu 10/10 onde o modelo de peça ausente previa pior, porque as soltas no índice **estão** no tabuleiro por montar (π real alto), e não 10 % ao acaso.

**Rede de segurança (critério fixado antes do código, `M11_CRITERIOS.md` §8):** contador acertos / falhas / total das decisões `alta` com IC de Wilson 95 %; se nas últimas 20 decisões `alta` (desde a última reativação) houver ≥ 3 rejeições, aviso e as `alta` saem de «Vai buscar» até o Tiago as reativar (`holes_alta_resumed`). Sensibilidade do 3/20: dispara em 7,5 % das janelas a 95 % de precisão verdadeira, 32 % a 90 %, 79 % a 80 %. O Tiago pode ajustar `ALTA_JANELA` / `ALTA_MAX_FALHAS` em `src/fit.py`.

**Por medir [NT]:** fora do céu não há nenhuma decisão; `T_abs` único fica de reserva até haver GT de relva/vale.

**Rótulo «baixa» (decisão de GUI, não de métrica):** `fit.confidence` só tem `alta` / `media` / `sem`; na GUI, `media` com m = 1 mostra-se como «baixa (1 vizinha)», `media` com m ≥ 2 como «média».

## 2026-11-08 — ronda 7: 6 propostas que não encaixam (primeira GT fora do céu)

**Decisões (com os critérios fixados antes em `docs/diagnostico/gemeos/R7_CRITERIOS.md`, resultados em `R7_RESULTADOS.md`):**

1. **Validação cruzada gémea/par × encaixe entra no produto** (`query._cross_check`): uma proposta cuja célula tem ≥ 1 vizinha montada é testada com `fit.side_costs` na pose prevista; lado impossível ou custo conjunto > `calibration.buraco.t_abs` (2,666) → `encaixe incompatível`, `aceite` → `ambigua`, razão legível, nunca apagada. Evidência: as 2 gémeas falsas dão custo 9,14 e 4,56 (dominado pela tira de imagem das vizinhas); as 42 aceites com vizinha ficam todas `ok` (máximo 2,08); 0/44 perdem `aceite` à data.
2. **Zonas passam para o perfil** (`image_zones` com `rows`), a zona verdadeira é passada e mostrada, e **zona sem p90 calibrado → a imagem não decide → nunca `aceite`**. Montanha, vale e relva ficam sem p90 até haver GT lá. O 50 do céu não muda.
3. **Os p90 por zona medidos NÃO se ativam** (céu 10,6, relva 16,1, calibrados em S_T e validados em S_V com cobertura 85,5 % / 95,1 % e 4,7 % / 3,5 % de negativos a passar): despromoveriam 6 das 34 aceites reproduzidas, acima do critério fixado (≤ 2). Fica para o Tiago decidir se aceita ≈ 15 % de gémeas certas rotuladas `ambigua` no céu em troca de rejeitar casos como P1238 sem vizinha.
4. **Limite de forma não muda** (H2 [F]): 0 não-gémeos da mesma classe abaixo de t95 em 59 100 pares de peças colocadas; na relva o t95 é apertado (p95 dos gémeos verdadeiros 0,89 mm), não largo.
5. **Pares:** só células X com X e twin(X) livres; `pair_locate` com forma e 4 rotações (top-1 30/66 → 64/66 nos pares gémeos colocados). A relação de gémeas de T0003/T0004 não foi refutada pelos reports: o estado «par certo, célula errada» é decisão do Tiago.
6. **Percentil `pctl` sai do caminho de produto** (`find_twin(pctl=False)`): era a causa dos 202–320 s (pool ≤ 300 soltas: 341,5 s → 6,5 s no passo «gémeas» na cópia, propostas idênticas). Não é cache; nada a persistir.
7. **`ambigua` continua a ser cartão em «Vai buscar»** (10 das 43 colocações certas estavam `ambigua`; 1 errada): mudar isto é decisão de produto do Tiago.

**Achado lateral:** os 17 contornos manuais feitos hoje inflam a silhueta ≈ 1,3 mm (p95) / 52–68 mm²; as gémeas dessas âncoras deixam de ser encontradas pela forma (9/9 medido). Decisão do Tiago: refazer, retirar, ou o editor passar a avisar.

## 2026-11-08 — ronda 8: ventoinhas, importação PDF/multi-ficheiro, fila de importação

1. **Causa das ventoinhas em repouso [V]:** um `python.exe -` órfão de um comando `bash` de uma sessão anterior do Claude Code (heredoc mal fechado às 03:23 de 2026-11-08) a 100 % de um núcleo durante ≈ 17 h (9 584 s de CPU); terminado por PID depois de listado e justificado. O servidor em repouso custava 0,18 % sem separador e 0,47–1,07 % com 1–3 separadores (gerador SSE por polling de 0,4 s); passou a entrega por espera (`asyncio.Event` por cliente). Detalhe: `docs/diagnostico/servidor/REPOUSO.md`.
2. **PDF sem dependência nova:** extração do JPEG `DCTDecode` tal como está (`src/sheets.py`); página vetorial ou com outro filtro dá erro claro na folha; rasterizar exigiria PyMuPDF (não instalado): decisão do Tiago.
3. **dpi** pelo MediaBox (arredondado a 300/600 se a < 2 %), senão JFIF, senão o argumento; validação pela **corda mediana dos lados não-F** contra `√(w·h)` da célula: aviso fora de [0,95, 1,05] (as 11 folhas reais ficam em 0,99–1,03); **fundo**: aviso se ΔE76 > 15 ao `background_lab` do perfil. Nenhum aviso recusa.
4. **Idempotência por sha256:** a 2.ª importação do mesmo ficheiro (ou da mesma página de PDF) é ignorada («já importada como S00xx»). Dois testes existentes mudaram por isso (declarado): `test_ingest_synthetic` espera a repetição ignorada; `test_relot_cli_rewrites_overlays` gera 3 folhas com bytes diferentes.
5. **Fila** em `projects/<id>/import_queue.jsonl` só-acrescentar com replay (a disciplina do `log.jsonl`); trabalhador único por `threading.Condition` (sem polling); segmentação fora do `wlock`, commit por folha e **uma** consulta completa por trabalho sob o lock; as escritas da GUI esperam até 90 s em vez de falhar com 409 (medido: 4,8 s e 1,6 s por commit de folha, 79 s na consulta final com 551 soltas).
6. **Risco declarado, por decidir:** não há lock entre processos; `python -m src.confirm` em simultâneo com o servidor não está protegido (pré-existente). Mitigação possível: ficheiro de lock em `state.py`.
7. **GUI:** «por buraco» → «pelo encaixe» (valores guardados intactos); «Ver no tabuleiro» nos cartões pelo encaixe só localiza; «Pré-visualizar encaixe» desenha; gaveta do fundo com separadores «Atividade» | «Fila de importação» (sem botão novo na barra).
8. **Achado lateral corrigido:** `/api/fetch` escrevia `Infinity` (margem com d1 = 0) e o browser não fazia o `JSON.parse`, deixando a página sem lista; inf/NaN passam a `null` nas respostas JSON.

## 2026-11-09 — ronda 9: o editor grava na convenção do índice; os 17 contornos manuais eram mais apertados, não mais largos

**Achado que inverte o R7 §1.3 [V]:** os 17 contornos manuais de 2026-11-07/08 estão **dentro** do automático (desvio assinado da fronteira mediano −0,24…−0,51 mm; o «a mais 52–68 mm²» do `--pares` é o excesso do automático, porque a tabela toma o manual como verdade). Os traços são quase só `pincel/fundo` r = 8 px sobre a linha negra da sombra, 0,1–0,4 mm dentro da aresta automática: a ajuda do editor mandava fazer exatamente isso. O índice (`segment_scan`) inclui a sombra/penumbra (+0,36/+0,54 mm mediano contra a GT do Photoshop, até +1,4 nos lados da sombra), e os limiares de gémea, a erosão do buraco e `celula_silhueta.offset_mm` estão calibrados sobre ela; o editor encontrava a aresta verdadeira (solver sem traços: −0,17…−0,54 mm conforme a zona e o lado; não há δ constante). Daí a gémea deixar de ser encontrada (d1 0,69–0,85 mm). `docs/diagnostico/editor/CONVENCAO.md`.

**Decisões:**
1. **O que o editor grava segue a convenção do índice** (`src/strokes.py`, `normalizar_indice=True` só no servidor; o caminho bruto não muda): halo da própria peça H = (automático ∧ ¬S0) ∪ núcleo negro da sombra (S0 = solver sem traços semeado como fundo; núcleo = L\* < 60, croma < 40 em 8 bits, até 2 mm da aresta, ligado à orla ou à penumbra), traços «fundo» que só marcam a sombra (≥ 60 % da pegada dentro da peça sobre H, ou < 1,5 mm² dentro da peça) **ignorados por inteiro** e devolvidos à GUI (cinzento), região de influência = pegada dos traços restantes + 2,2–2,4 mm, automático **bit a bit** fora dela, dentro `bruto ∪ H` e zonas ganhas dilatadas pelo δ escalar da peça (zona morta 1 px, clamp 0,8 mm). **Sem traços efetivos, gravar devolve o contorno atual exato** (C1). Consequência declarada: um «fundo» a menos de ≈ 0,5 mm da aresta, ou sobre material escuro e neutro a < 2 mm da aresta, é inócuo; um corte em cor de peça continua a cortar; a sombra sai só no desenho (`DISPLAY_SHADOW`).
2. **Refutado: δ constante ou por zona.** O desvio do solver ao índice é por lado (0 nos lados iluminados, 1,0–1,5 mm nos da sombra) e por cor (céu −0,24, relva −0,34, P0651/P0657 −0,49/−0,51): a decomposição «uniforme + local» classificava 17/17 como correção local, todas nos lados da sombra. A primeira versão da normalização (só ∧ ¬S0, corte píxel a píxel) deixava 12/17 com 7–21 mm² em falta a 1,1 mm (o núcleo negro e a lasca de orla iluminada que um pincel de 0,68 mm apanha).
3. **Os 17 registos: 17 «reposição».** Com os traços originais e o pipeline novo, 14 são identidade (todos os traços eram de sombra) e 3 (P1064, P0071, P0045) ficam a ≤ 0,08–0,49 mm do automático. Na 1.ª aplicação P0045 ficou «renormalizado» com 4,2 mm² a mais: era papel fabricado pela dilatação por δ de uma lasca de 0,75 mm² do solver (os traços «é peça» do Tiago estão dentro do automático) e criava uma suspeita nova em P0046; corrigido com `GANHO_MIN_MM2` = 2 mm² (limiar fixado **depois** de ver o caso, declarado) e refeito (`CONVENCAO.md` §3.2). Registo `metodo: "reposicao"` (contorno automático exato; `latest_overrides` ignora-o, a folha é re-segmentada com `force_scans` e motivo `reposicao`, `manual_override` sai e as flags de segmentação voltam), com `derivado_de`, `motivo: "renormalizacao"`, `convencao: "indice"`, só-acrescentar. `tools/diagnostico/editor/renormalizar.py` (dry-run com guarda: a re-segmentação só pode mudar as peças repostas da folha; `--refazer`). **Verificado na cópia [V]:** reprodução R7 34/43 → **43/43**; `fetch.json` idêntico antes/depois (17 + 1 suprimida); invariantes OK (`CONVENCAO.md` §4).
4. **Contorno sugerido pela gémea** (`shape.register_rigid`: cantos + ICP, correspondência de cantos escolhida pelo contorno inteiro porque numa peça quase quadrada as 4 ajustam os cantos a 0,03 mm; `overrides.twin_suggestion`; `GET /contorno.sugestao_gemea`; `base {tipo: gemea}` no `/resolver` e na gravação, reconstruída no servidor). Só de registos `convencao: "indice"`. Medido [V]: 268 pares gémeos colocados com silhueta automática, d_mean mediana 0,131 mm (p95 0,236), p95 das d_p95 0,60 mm, RMS mediano 0,17; 20 pares E-sym 0,129 / 0,30 / 0,16. **Os únicos 6 pares acima de 0,6 mm são P0289–P0294 ↔ P0492–P0498: o corte c32|c33** (ORIENTACOES §D), confirmação independente da exceção à simetria. Em P0651/P0657 a sugestão vinda de uma gémea automática vale o mesmo que o próprio automático (IoU 0,863/0,828 vs 0,869/0,824): o ganho só existe quando a gémea tem contorno manual.
5. **O teste `test_gui_guardadas::test_real_board_cells_without_orthogonal_neighbour_are_not_in_vai_buscar` não tem a ver com os contornos [F, critério da ronda não cumprido]:** compara o `fetch.json` vivo com o log cortado em 2045 eventos; 5 das 7 células foram preenchidas nas linhas 2669–2738. Fica a falhar; corrigir a fixture (fixar o `fetch.json` ao mesmo corte) é decisão do Tiago.
6. **Achado lateral:** nesta máquina `projects/alpes` não tem `pieces/*.npz` nem recortes das folhas S0028–S0037 (375 peças, lotes 4–8; ativos git-ignorados feitos no portátil). Qualquer consulta aqui sem `rebuild_stale` antes corre sem a forma dessas peças; as medições desta ronda refazem os ativos na cópia antes das linhas de base.

## 2026-11-09 — ronda 10 (A2): limiares por validar [NT]

Os limiares abaixo estão no código ou nos testes da ronda 10, mas nenhum foi validado fora do caso de onde veio. Ficam [NT] até haver as medições indicadas.

1. **`GANHO_MIN_MM2` = 2 mm²** (`src/strokes.py`, ronda 9). Uma componente ganha além do automático com menos de 2 mm² é tratada como ruído da aresta: é descartada, não dilatada por δ. **Origem:** foi fixado **depois** de ver P0045 (43,5), onde a normalização transformava uma lasca de 0,75 mm² do solver em 4,2 mm² de papel (`CONVENCAO.md` §3.2). Referências: as mordidas reais têm ≥ 30 mm² (`COMIDO.md`); o canto sintético dos testes ≈ 20 mm². **Falta para validar:** contar falsos negativos, ou seja, recuperações reais de mordida entre 2 e 30 mm² descartadas. Isso pede traços humanos novos em peças com mordida pequena, com GT (máscaras do Photoshop).
2. **«Índice igual ao automático» = regra única bit a bit** (decisão do Tiago, 2026-11-09; substitui a tolerância de 0,5 mm de profundidade que `reaplicar_aresta.py` herdou de `renormalizar.py`, ronda 9: P1064 0,49 mm, P0071 0,01 mm). A ferramenta usa agora `indice_automatico` de `strokes.resolver`, a mesma comparação exata que o servidor faz em `Gui._solve_a2`; deixa de haver duas regras. **Verificado numa cópia limpa do estado `b23d449` [V]:**
   - 14 das 19 peças ficam com índice = automático (só visualização). 5 passam a contorno manual do índice: P0045 (prof. 0,08 mm, +0,06 / −0,07 mm²), P0071 (0,08; +0,01 / −0,01), P0198 (0,42; +0,57 / −0,02), P0620 (0,08; +0,04 / −0,01) e P1064 (0,08; +0,02 / −0,02).
   - P0198 e P0620 já tinham esse mesmo índice (IoU 1,000 com o gravado pelo Tiago), por isso não há evento. Há 4 `piece_resegmented`: 3 `manual` (P0045, P0071, P1064) e P1203 `reposicao` (bit a bit).
   - `fetch.json` idêntico (15/15 entradas, suprimidas iguais, tolerância 1e-6; nenhuma entrada tem peça editada). Reprodução R7 43/43. `check_invariants(disk=True)` = []. Suspeitas iguais (0 impossível, 1 melhor rotação, 14 recorte).
   - **Efeito nas gémeas:** as 5 peças estão colocadas e as 5 gémeas também (P0099, P0825, P0630, P1203, P0063). Não há consulta `find_twin` e nunca são candidatas. A distância livre ao par muda ≤ 0,003 mm nas 4 sem pose de gémea manual. Em P0620↔P1203 passa de 0,068 para 0,140 mm, porque P1203 deixa o contorno vindo da gémea.
   - **Efeito nos buracos vizinhos:** em 6 células, ordem e confiança iguais (todas `sem`); em 3, só o custo muda (≤ 0,028 de J).
   - **Falta (fica [NT]):** o efeito destas diferenças sub-milimétricas em peças com GT; a regra bit a bit põe 3 peças fora das métricas de CV (`manual_override`) por diferenças ≤ 0,08 mm.
3. **0,5 mm (2 × `GEMEA_RUIDO_MM` = 0,25 mm) de ruído na sugestão pela gémea** (`src/strokes.py`, `indice_de_aresta(..., ruido_mm=)`, usado no servidor quando a base é a gémea). As diferenças entre a aresta da gémea registada e a aresta própria sem traços mais finas do que 0,5 mm (abertura morfológica) não passam para o índice. **Origem:** o p95 de d_mean = 0,24 mm em 268 pares gémeos colocados (ronda 9, `CONVENCAO.md` §5). **Não estava no plano:** foi acrescentado nesta ronda porque, sem ele, o teste sintético mostrava lascas do registo a cortar o índice. **Falta para validar:** pares gémeos com aresta pintada dos dois lados (hoje nenhum) e medir o índice derivado contra o índice da própria peça.
4. **3 mm² em `tests/test_server.py::test_contorno_sugestao_gemea`** (laço `_tip_lasso` sobre o ponto mais à direita da peça sintética `placed`, levado à gémea `tw`). Há três asserções:
   - a saliência da sugestão fora do automático é > 3 mm²;
   - o ganho do índice derivado é > 3 mm²;
   - a perda do índice é < 3 mm².

   **Origem real:** escolhido por mim nesta ronda, sem medição que o justifique. O «> 3» é só «acima de `GANHO_MIN_MM2` = 2 com folga». O «< 3» da perda foi fixado **depois** de ver o valor do próprio caso: perda 319 px ≈ 2,3 mm² (lascas do registo nos blanks), ganho 640 px ≈ 4,6 mm². A margem da perda é pequena (2,3 contra 3).

   O outro «> 3,0 mm²» dos testes (`tests/test_strokes.py::test_deep_fundo_cut_survives_normalisation`, corte de um «fundo» profundo) é anterior a esta ronda e não é o do laço.

## 2026-11-09 — ronda 10: o contorno é só a peça (A2: aresta oficial, índice derivado)

**Decisão: A2.** Cada peça editada passa a ter duas silhuetas.
- `aresta_px`: o que o Tiago pinta, só a peça, sem a sombra. É o contorno oficial do desenho e da sugestão pela gémea.
- `contour_px`: a silhueta do índice, derivada da aresta com o halo de sombra da convenção (`strokes.normalizar`/`delta_peca`, ronda 9). Tudo o que lê o índice (npz, shape, twin, fit, border, consistency, registo do render) continua a ler só esta.

**Porquê A2 e não A1.**
- **A1** era recalibrar tudo para a aresta: re-segmentar ≈ 1300 peças e refazer E-sym, t95/tmax, as tolerâncias de corda, a erosão do buraco (0,60 mm), `t_abs`, `celula_silhueta.offset_mm` (0,48), o registo do render, a borda e a consistência. Seriam dias de trabalho, e «Vai buscar» mudaria por definição, sem forma de garantir que fica igual nas peças sem edição. Além disso, o solver sem traços tem um erro por cor e por zona que não está medido fora do céu.
- **A2** custa pouco e não exige recalibração. Fica garantido por construção que as peças sem edição não mudam.

**Provado [V]:** `fetch.json` idêntico na cópia e no projeto real, R7 43/43, invariantes [], Suspeitas iguais (`CONVENCAO.md` §6.4).

**Regra única bit a bit [V].** Uma linha só muda o desenho (`indice: "automatico"`, sem `manual_override` nem evento) quando o índice derivado é o automático **bit a bit**. É a mesma regra no servidor e no `reaplicar_aresta.py`; a tolerância de 0,5 mm saiu (decisão do Tiago, `03e3af5`). Consequência [NT]: P0045, P0071 e P1064 ficam índice manual por 1 píxel (0,08 mm; 0,01–0,07 mm²) e por isso fora das métricas de CV.

**Fase 2: condicional e por zona, por correr.**
- É o recorte de todas as peças pela aresta S0 (A1 parcial), só depois de a provar zona a zona.
- Candidatas medidas contra as máscaras do Photoshop: (a) o solver sem traços puro; (b) S0 com deslocamento direcional nos lados W/S, estimado em leave-one-out.
- Critério por zona: desvio mediano por lado ≤ 0,3 mm, p95 ≤ 0,6 mm, IoU ≥ 0,93. A zona que passa ativa; a que falha fica com a regra atual e o [F] é registado.
- **A tolerância foi fixada vendo só P0651/P0657: não está validada.** O n por zona é de 1 a 2 peças, e o relatório tem de o dizer.
- À espera das máscaras de P1203, P0045, P1245 e P0198 (P0229 opcional) em `docs/diagnostico/editor/gt_photoshop/`.

## 2026-11-11 — grupos propostos entre peças soltas: os 10 quadrados de 2026-11-10 encaixam

**Evidência [V, Tiago, 2026-11-11]:** Tiago testou fisicamente os 10 quadrados 2×2 propostos em 2026-11-10 (ligações melhor-mútuas entre os lados T/B das soltas, custo de lado do molde do buraco, 4 ligações coerentes por quadrado; todos com zona provável céu). **Encaixam os 10**, incluindo os 3 com margem abaixo de 1,05 (#8 1,044, #9 1,030, #10 1,021).

**Atenção: são 10 casos.** Chegam para abrir a fase F4b do redesenho da GUI (grupos propostos pelo programa), não para calibrar uma precisão.
- O limite inferior de Wilson de 10/10 é 0,72, abaixo do 0,80 da regra do «quase certo».
- Os 10 são os 10 melhores da lista e são todos do céu.

**Seguinte:** os quadrados 11–17 (margens 1,021–1,008, também céu; três partilham peças com os 10) estão listados em `docs/diagnostico/grupos_soltos/QUADRADOS.md`, para o Tiago testar onde o método começa a falhar.

## 2026-11-11 — redesenho da GUI: plano aprovado (fases, interruptor, «quase certo»)

**Decisão do Tiago:** aprovado o plano da F0 (`docs/gui/redesenho/F0_INVENTARIO.md`); as respostas às perguntas estão em `docs/gui/redesenho/ESPEC.md` §8.

**Fases.**
- F1 parte-se em F1a (extrair o tabuleiro para `core.js`/`board.js`/`board.css` sem mudar comportamento) e F1b (casca nova e Montar).
- Desfazer a rejeição e o motivo vêm para a F1b.
- F2: a verificação de uma peça posta à mão não bloqueia.
- F4b nova: grupos propostos pelo programa, cada um confirmado fisicamente antes de passar a grupo, com contador de acertos e falhas.
- F5: o Diagnóstico lista as rejeições, cada uma com «anular».
- Cada fase fecha com a suite verde, capturas a 1366 e a 390 px e o OK do Tiago.

**Interruptor.** A GUI nova vive em `/novo/` (atalhos `/?ui=novo` e `python -m src.server --ui novo`); a antiga fica em `/` até à F6.

**Regra do «quase certo».**
- Só por origem × zona com n ≥ 10 decisões físicas e limite inferior de Wilson (95 %) ≥ 0,80; tudo o resto diz «a confirmar por ti».
- **Uma ação desfeita não conta**, nem como acerto nem como falha.
- «Tirar do lugar» é neutro; passa a falha da sugestão se outra peça acabar nesse lugar.
- No «Porquê», «não testado» tem aspeto próprio (traços vazios, «não verificado»), distinto de «falha».

## 2026-11-11 — test_sheets a falhar: é o interpretador, não um commit

**Diagnóstico [V].** `test_sheets::test_pdf_page_without_image_or_with_flate_is_an_error` não falha por nenhum commit: `src/sheets.py` e `tests/test_sheets.py` não mudam desde `32fc4dc`. Falha quando a suite corre com o Python do sistema (`C:\Users\tiago\AppData\Local\Programs\Python\Python312`, 3.12.6), que tem o **PyMuPDF 1.28.0** instalado desde 2026-06-29. Com o PyMuPDF presente, `sheets._rasterise` rasteriza as páginas sem JPEG único em vez de as dar como erro, que é o que o teste espera. O `.venv` do projeto (3.12.6, sem PyMuPDF) dá `8 passed` em `test_sheets.py` e a suite completa dá **460 passed, 1 skipped, 0 failed** em `8fedf87`. A F1a correu a suite com `python` do PATH (o do sistema).

**Correção:** correr a suite com `.venv/Scripts/python.exe -m pytest tests/` (como a 2026-11-09). Não se mudou código nem o teste.

**Por decidir pelo Tiago:** o teste depende de o PyMuPDF não estar instalado. Torná-lo independente do ambiente exige mudar o teste (por exemplo, substituir `_rasterise` por um que devolve `None` dentro do teste, e um teste à parte para o caminho com PyMuPDF). Não foi feito sem OK.

## 2026-11-11 — F1b do redesenho: regras do ecrã «Montar» que não estavam no ESPEC

Decididas pelo implementer ao fazer a F1b; todas mudáveis sem mexer no motor.

- **Traços do «Porquê» (§8.4).** «Passa com folga» = metade do limite (forma: `d1 ≤ t95/2` ou custo do encaixe `≤ t_abs/2`; imagem: `ΔE ≤ p90/2`) ou margem `≥ 2 × margin_min`. Os fatores ½ e 2× não estão calibrados: só mudam 2 ↔ 3 traços. A imagem de uma sugestão pelo encaixe aparece como «não verificado» (o custo do encaixe já mistura forma e imagem, sem teste de imagem à parte). Numa zona sem `dE_p90` (hoje montanha, vale, relva) a imagem também é «não verificado».
- **«quase certo» (§8.3)** exige também **nenhum traço a falhar** e encaixe não incompatível, além de decisão do motor `aceite`/`colocavel`/`alta` e do histórico origem × zona (n ≥ 10, Wilson ≥ 0,80). Um cartão fundido (gémea + buraco) é «quase certo» se uma das duas origens o for. O histórico do buraco conta só as decisões `alta` de rank 1 (as mesmas do contador `alta`); o da gémea conta `twin_confirmed`/`twin_rejected` por `origin`; o dos pares não tem zona.
- **Fila por saco (§8.2).** «Importação recente» = o saco do último `scan_added` ainda tem peças na fila. O saco que o browser está a esgotar vai no pedido (`/api/montar?saco=N`) e fica primeiro enquanto tiver peças; se entrar um scan novo, a fila passa para o saco dele. «Saltar» guarda-se em `sessionStorage` (sobrevive a recarregar a página, não a fechar o browser).
- **Desfazer.** «Encaixa» desfaz-se com `unplaced` + `desfaz: true`; «Não encaixa» com `rejection_undone` (gémea/borda/buraco) ou `pair_unrejected` (par). O motivo é `rejection_noted` (informativo, `ref_t` = o `t` da rejeição). `state.undone_decisions` diz que decisões foram desfeitas; `fit.alta_counter`, `fit.report` e o histórico do Montar ignoram-nas. Três ações novas no log: checkouts anteriores a este deixam de o ler (o custo já previsto no inventário da F0).
- **Limite conhecido [NT]:** desfazer «Encaixa» de um par não desfaz o `pair_confirmed` nem a posição conhecida dada à outra peça do par.
- **Provisórios até às fases seguintes:** «Peças» mostra uma ligação para a interface completa (F3); «⋯ › Atividade do programa» abre a interface antiga noutro separador com a gaveta aberta (F5); «Ver números» do «Porquê» abre as razões técnicas no próprio painel (F5 leva-as para o Diagnóstico); tocar num lugar do tabuleiro só escolhe a peça da fila desse lugar (F2: painel da célula e do lugar vazio).

## 2026-11-12 — grupos propostos entre soltas: os quadrados 11 a 17 também encaixam (17/17)

**Evidência [V, Tiago, 2026-11-11]:** o Tiago testou fisicamente os quadrados 11 a 17 (margens 1,021 a 1,008, todos céu) e **encaixam os 7**. Somados aos 10 de 2026-11-11: **17/17**, todos no céu; limite inferior de Wilson 95 % **0,82** (calculado com `src.fit.wilson`: 17/17 → 0,816–1,000, que fica acima do 0,80 da regra do «quase certo» do ESPEC §8.3 só por 0,016, e só para a origem «quadrado entre soltas» no céu).

- **A margem não discriminou:** encaixou até 1,008, o último quadrado da lista (o corte de 1,05 do teste anterior não separava nada).
- **O método dos quadrados está esgotado nas soltas atuais:** a lista tinha 17 quadrados e os 17 já foram testados. Para saber onde o método falha é preciso mais soltas (mais scans), margens que baixem de 1,0 ou outra forma de grupo (6 e 9 peças, ver abaixo).
- Continuam só do céu: a precisão fora do céu **não está medida** (nenhum quadrado dessas zonas).

**Verificação das junções de um grupo largado junto ao montado (F4c, medição de 2026-11-12, `docs/diagnostico/fit/GRUPOS_JUNCOES.md`).** Medido sobre blocos de peças colocadas (115 blocos de 4, 6 e 9 peças, 63 do céu e 52 da relva; montanha e vale sem dados) tratados como grupos soltos, em 86 840 posições erradas ao longo da fronteira do montado e nas 4 rotações:
- com **1 junção** não se afirma nada (falso «encaixa» 14 % nas posições deslocadas, falso «não encaixa» 10 %, 20 % na relva);
- com **≥ 4 junções** o «encaixa» (todas as junções testadas, máximo do custo ≤ `t_abs`) teve 0 falsos em 4 733 posições, 0 em 115 blocos;
- na **relva** as junções custam o dobro das do céu (`t_abs` foi afinado no céu): falso «não encaixa» 9–20 % com 1 a 4 junções;
- a **posição gémea** encaixa por forma (custo de forma 0,54, igual ao das junções certas 0,53) e só a imagem a separa; nas zonas do meio (montanha, vale) a imagem não a separa em 15 % dos casos.
Nenhum limiar novo no código; a proposta de mínimo de junções está no relatório (§3) e é uma proposta para o Tiago aceitar ou mudar.

## 2026-11-12 — test_sheets: os dois caminhos do PyMuPDF forçados no teste (OK do Tiago)

- **OK do Tiago** para alterar o teste existente `test_pdf_page_without_image_or_with_flate_is_an_error`. Agora força o caminho «PyMuPDF ausente» (`sys.modules['fitz'] = None`, o `import fitz` dá `ImportError`) e mantém as asserções de antes, literalmente.
- Teste novo para o caminho «presente»: um substituto do `fitz` com as 3 chamadas que `sheets._rasterise` faz (`open`, `get_pixmap(dpi=)`, `save`). Grava um PNG verdadeiro, e o teste verifica nome, 300 dpi, aviso, sha256, página k → índice k − 1 e documentos fechados.
- Teste com o PyMuPDF real (página vazia → 2550 × 3300): só corre onde está instalado (`importorskip`); no `.venv` fica `skipped`.
- **[V]** `.venv`: 9 passed, 1 skipped; `python` do PATH (3.12.6 com PyMuPDF 1.28): 10 passed.
- A suite corre sempre com `.venv/Scripts/python.exe -m pytest tests/` (registado no `CLAUDE.md`).

## 2026-11-12 — F4c só no céu, ordem das fases, desfazer «Encaixa» de um par (Tiago)

- **F4c:** só afirma («encaixa» ou «não encaixa») no **céu** e com **≥ 4 junções**. Fora do céu, e com menos de 4 junções, responde «não sei» até haver calibração por zona. Base: `docs/diagnostico/fit/GRUPOS_JUNCOES.md` §2–§3. No céu, com ≥ 4 junções, o critério B deu 0 falsos «encaixa» e 1,6 % de falsos «não encaixa».
- **Ordem das fases do redesenho:** F2, F4, F4b, F3, F5, F6. A F4c fica a seguir à F4b.
- **F2:** desfazer «Encaixa» numa peça de um par desfaz também a confirmação do par e a posição da outra peça.
- Registado no ESPEC (§4.9 e §7). Nada implementado; a F2 não arrancou.

## 2026-11-14 — F1c: gémeas sem vizinha montada no Montar (Tiago aprovou (a), (b), (c) com ajustes)

- **(a) «Guardar à parte» (Tiago):** as propostas com peça e sem vizinha montada (`grupo == 'guarda_posicao'`; origem gémea, borda ou par; peça `solta`/`emparelhada`) entram na fila do Montar **só depois de todas as «coloca agora»**. Sempre «a confirmar por ti», sem «Encaixa», alvo tracejado com «lugar provável» (linha `alvo_guardar` da legenda curta, que passa a ter as 3 entradas do ESPEC §4.1). «Não é esta» = `reject`, desfaz-se como as outras rejeições (aviso «Enganei-me, desfazer» e Ctrl+Z: `rejection_undone`).
- **Decisão minha (coerente com a F1b):** «Guardei à parte» também se desfaz (aviso «Desfazer» e Ctrl+Z), senão um clique errado deixava a peça presa em `posicao_conhecida` sem saída na GUI nova. Ação nova no log **`position_cleared`** `{piece, cell, to, desfaz}` (estado: a peça volta a `solta`/`emparelhada`, perde a célula e a pose); `Project.clear_position_known`, `confirm(clear_position=True)`, `/api/confirm acao: position_clear`. Não é uma decisão física (não entra em `undone_decisions` nem nos contadores). Custo conhecido: checkouts anteriores deixam de ler um log que a tenha.
- **Decisões minhas de ecrã:** Enter não faz nada num cartão «Guardar à parte» (não há «Encaixa»; «Guardei à parte» só por clique); uma «coloca agora» saltada duas vezes vai para depois dos «guardar» («fim de tudo», §8.2); uma peça que já está na fila como «coloca agora» não aparece também como «guardar»; posições conhecidas (`origin == 'posicao_conhecida'`) nunca são cartões «guardar» (já estão guardadas).
- **(b) Ecrã vazio (Tiago):** diz o que ficou de fora (`montar.resumo`, `fora_da_fila` em `/api/montar`): peças para guardar à parte, peças já guardadas à parte à espera de vizinha, grupos sem lugar; com «Abrir a interface completa» (até à F4). «Nada para ir buscar» só quando as três contagens são 0. Leitura minha: como os cartões «guardar» estão na fila, no vazio a contagem útil é a das já guardadas.
- **(c) Lupa (Tiago):** procurar uma peça ou um lugar abre uma caixa no topo do painel com as propostas (lugar, «pôr agora» / «guardar à parte», confiança em palavras) e «Ver o cartão» quando a proposta está na fila. `/api/pieces/{id}` e `/api/cell/{l}/{c}` passam a levar `grupo` em cada proposta.

## 2026-11-14 — F1d: correções à GUI nova depois do teste do Tiago no PC

- **Desfazer depois de «Guardei à parte» (Tiago, ponto 1).** Causa [V numa cópia, com o registo do servidor do Tiago de 2026-11-14 02:04:48]: o desfazer era só um aviso de 9 s em baixo, ao centro do tabuleiro, que aparecia ≈ 3 s depois do clique (o `POST /api/confirm` demora 3,4 s no projeto real e a recarga por SSE já mostrava o cartão seguinte antes da resposta, sem nenhuma confirmação). Depois dos 9 s não havia nenhum desfazer à vista (só Ctrl+Z). Correção (minha): faixa «última ação» no topo do painel do Montar com «Desfazer» (≥ 44 px), que fica até à ação seguinte ou até desfazer; enquanto o servidor grava, a faixa diz «A pôr … no lugar…» / «A gravar…». O aviso continua a 1366; a 390 não aparece (tapava «Colocar aqui») porque a faixa já o diz.
- **Cartões sem vizinha montada (Tiago, ponto 2): «Colocar aqui» / «Não pertence aqui».** Verificado no código antes de mudar [V]: `position_known` não mexe no tabuleiro (a célula fica `vazia`, `state.py` replay), `Board.occupied` só conta `colocada` e `ocupada_legado` não-foto, `query.mounted_neighbours` só `colocada`/`tiago`, `fit.hole_queries` só usa vizinhas `colocada` (nunca molde), `consistency` usa só `colocada` como vizinha, e `montar.progress` conta `colocada` + marcadas pelo Tiago. Logo o pedido não contradiz o código: por dentro continua `position_known`; a peça desenha-se no lugar, ténue (imagem rodada a 50 %) e com o contorno tracejado da própria peça (`query.ghost_contour(..., rot_deg=0)`, o mesmo pivô da imagem), linha de legenda `por_confirmar` (só na GUI nova, só entra na legenda curta quando há peças assim), e o menu «Mostrar as peças por confirmar» (ligado por omissão) esconde-as. Quando uma vizinha é montada, a proposta passa a «coloca agora» e o cartão normal pede «Encaixa» como antes (sem mudança). Nota: a verificação de recorte das Suspeitas (`consistency`, grau `recorte`) compara uma peça colocada com a gémea também quando a gémea está `posicao_conhecida` (comparação de forma, não molde); fica como estava.
- **«Não pertence aqui» não pergunta «Porquê?» (Tiago, ponto 3).** Grava a rejeição e segue para o cartão seguinte; desfaz-se pela faixa e por Ctrl+Z. «Não encaixa» (cartões com vizinha) continua a perguntar.
- **«localizar» (Tiago, ponto 4):** botão só com ícone (`locate-fixed`), `aria-label` e `title` «Mostrar o lugar no tabuleiro», ao lado do lugar no cartão; centra sempre (mesmo com o alvo já à vista), sem mudar de peça.
- **Ícones (Tiago, ponto 5):** Lucide, licença ISC (Lucide Icons and Contributors) + MIT (Cole Bemis) para os derivados do Feather, lida no `LICENSE` do repositório e guardada em `src/web/novo/icons/LICENSE-lucide.txt`; 20 SVG copiados sem alterações (inspecionados: só `svg`/`path`/`circle`/`line`/`rect`, sem scripts nem URLs externas), desenhados por máscara CSS com a cor do texto. Ícone com texto nas 3 abas, nos botões principais, nas ligações do cartão e em todas as entradas do menu «⋯»; sem texto só o «localizar», o «⋯» e os botões de zoom (estes três já eram só símbolo), todos com `aria-label`. Escolhas minhas: `puzzle` (Montar), `layout-grid` (Peças), `scan-line` (Importar scan), `check` (Encaixa), `x` (Não encaixa / Não pertence aqui / Fechar), `map-pin` (Colocar aqui), `skip-forward` (Saltar), `circle-question-mark` (Porquê), `undo-2` (Desfazer), `stethoscope` (Diagnóstico), `activity` (Atividade), `ghost` (forma esperada), `frame` (borda em falta), `square-dashed` (peças por confirmar), `keyboard` (teclas), `arrow-right`/`arrow-left` (Próxima peça / Voltar), `layout-dashboard` (interface completa). Os botões de zoom ficam com os símbolos de antes.
- **Ecrã vazio (Tiago, ponto 6):** a linha «para guardar à parte» sai (com a fila vazia era sempre 0); fica «N peças guardadas à parte, no tabuleiro «por confirmar» até uma vizinha encaixar.» (peças `posicao_conhecida` fora da fila). `montar.resumo` não mudou (`guardar` continua no JSON).
- **Vocabulário (meu, para não ter «guardar» num botão que agora diz «Colocar aqui»):** o título do cartão passa a «Sem vizinha montada», a contagem «k de n sem vizinha montada», «A seguir» «sem vizinha montada», a lupa «sem vizinha montada: pôr no lugar, por confirmar» e «No lugar por confirmar». O menu «⋯» a 390 px abre a toda a largura (ancorado ao botão saía pela esquerda).
- **`test_twin_real` (Tiago, ponto 7):** a memória do E-real-2 passa a viver no repositório, `tests/data/ereal2_memoria.npz` (53 KB: contornos inteiros como 1.º ponto + passos int8), feita por `tools/diagnostico/gemeos/ereal2_fixture.py` (≈ 45 s, sem `PPF_SCRATCH`; ida e volta exata verificada pelo próprio script); o teste lê-a e já não salta. Gerada com o `segment_scan` de hoje e passa com as asserções de 2026-11-01 sem mudanças.

## 2026-11-14 — Passo 0 da F2: intervalo do GIL confirmado e escritas atómicas (Tiago pediu; critério dele)

- **Salto a frio com o servidor parado (critério do Tiago: parar se 0,5 ms piorar > 10 %):** não piora. 3 + 3 corridas:
  médias +6,6 % / +8,9 % (browser céu / relva) e +6,7 % / +9,3 % (só o servidor), puxadas por uma corrida mais lenta
  nas 4 medidas ao mesmo tempo (suspeita de carga minha no PC); medianas +1,0 % a +5,8 %; 4 corridas de controlo sem
  nada a correr iguais nos dois intervalos. O 0,5 ms fica. A diferença ronda 1 / ronda 2 é a forma de medir
  (`docs/diagnostico/gui/DETALHE.md` §8.1).
- **Concorrência (decisão minha, pela auditoria do DETALHE.md §8.2):** todo o ficheiro que a composição ou o «verificar»
  leem fora dos bloqueios escreve-se por temporário + `os.replace` (`state.write_atomic`), apaga-se com repetição
  (`state.remove_file`) e lê-se com repetição curta enquanto está a ser trocado (`state.read_retry`, Windows); as caches
  de regiões, zoom, miniaturas e poses têm a chave (tamanho do log, mtime de `render/placements.json`). Teste de esforço
  `tests/test_concorrencia.py` na suite.

## 2026-11-14 — F2: painel da peça e do lugar, pôr e tirar à mão, desfazer global (plano aprovado pelo Tiago)

- **Aprovados como propostos (Tiago):** a (painel «Lugar marcado por ti»), b (desfazer de um nível, no cliente; a
  persistência vem das ações inversas nos painéis), d («Corrigir recorte» abre `/?peca=P####&contorno=1` na GUI antiga),
  e («Escolher na folha» = grelha das soltas do saco; tocar na folha fica para a F3), f (as 3 verificações contra as
  vizinhas, sem a arte), h («Tirar do lugar» neutro na F2), i (telemóvel real [NT]), j (medir o 1.º «verificar»).
- **c (Tiago, alterado):** «Tirar do lugar» numa peça de par limpa a posição «por confirmar» da outra peça que veio dessa
  colocação, e o par volta a «proposto» se a confirmação veio dessa colocação; se o par já estava confirmado antes, fica
  confirmado. O mesmo vale para o desfazer de «Encaixa» (decisão de 2026-11-12). Implementação: ação de estado nova
  **`pair_unconfirmed`** `{pair, ref_t, desfaz?}` (`Project.unconfirm_pair`; checkouts antigos deixam de ler um log
  que a tenha); `confirm(unplace=True)` procura no log, depois do último `placed` da peça, o `pair_confirmed` e o
  `position_known` origem `par` que essa colocação escreveu. Com `desfaz` (o desfazer de «Encaixa») a confirmação do par
  deixa de contar (`undone_decisions`); sem ele («Tirar do lugar») é neutro e continua a contar, como um `unplaced`
  simples. **Decisão minha:** se entretanto a outra peça foi colocada, o par fica confirmado (a colocação dela também
  assenta no par) e a resposta diz «fica como está».
- **g (Tiago, alterado):** «Pôr uma peça à mão» grava `place` só quando o lugar tem pelo menos uma vizinha colocada com
  forma no índice; sem vizinha grava posição conhecida («por confirmar»: não é molde nem conta no progresso até uma
  vizinha encaixar). Com vizinha e uma verificação a falhar, o botão passa a «Pôr na mesma» depois do aviso e grava
  `place`. O botão e a linha de estado dizem qual dos casos é («Pôr aqui» / «Colocar aqui, por confirmar»). Ação do
  servidor `por_mao` (o servidor decide pela regra, não o browser). O «Rodar» do Tiago manda sobre a pose da lista
  (`theta_force`, só com origem `manual`).
- **`verificar` sem bloqueio de escrita (Tiago):** segue a auditoria do passo 0: bloqueio e cache de tiras próprios,
  leitura por `Gui.read`, recomeça uma vez se uma escrita mudou o tabuleiro a meio; entra no teste de esforço.
  **Decisão minha:** o lugar «marcado por ti» também se verifica (`fit.hole_queries(include_marked=True)`, só no
  «verificar»; o ranking dos buracos continua a ignorá-lo). Sem isto a borda (1,29) dizia «não verificado».
- **As 3 verificações em palavras (decisão minha, não calibrada nesta forma):** lado liso = os lados F da peça rodada
  viram exatamente para fora (3 ou 1 traço); forma = 1 traço se um lado é impossível (T↔T, B↔B, corda acima do corte),
  3 se o pior lado tem RMS do perfil ≤ 1,1 mm (a mediana das adjacências verdadeiras, `fit.RMS_SCALE`), senão 2;
  imagem = o custo conjunto do molde (tiras + forma) contra `t_abs` (≤ metade 3, ≤ `t_abs` 2, acima 1), o único limiar
  calibrado; sem vizinhas, sem tira ou com a forma impossível, «não verificado».
- **Toque no tabuleiro (decisão minha):** o 1.º toque no alvo de um cartão da fila escolhe esse cartão (como na F1b); um
  toque no alvo do cartão atual, ou noutro lugar, abre o painel do lugar. Sem isto o painel «lugar vazio» nunca
  mostrava a sugestão do programa.
- **Desfazer das ações dos painéis:** «Tirar do lugar» → `place` outra vez (mesma célula e θ do log, origem `manual`,
  `reposicao: true`, informativo); «por confirmar» → `position_known` outra vez; grupo → `anchor` com o mesmo `cell0`,
  `rot`, `mirror`; «Já tem peça» ↔ «Afinal está vazio». Limite: uma pose manual («Editar posicionamento») perde-se ao
  tirar a peça (como já acontecia com `unplaced`).
- **Textos (Tiago):** «Sem vizinha montada» → «Ainda sem peças ao lado»; «por confirmar» e o tracejado ficam.

## 2026-11-14 — F2 (9): «Definições › Cor das peças», só visualização (Tiago)

- Dois controlos (mais escuro/mais claro = `brightness` 0,70–1,30; cor menos/mais viva = `saturate` 0,50–1,50), filtro
  CSS nas imagens de peça (cartões, painéis, grelha da folha, pré-visualização, lightbox da peça) e no tabuleiro
  (raster e detalhe), guardados no aparelho (`localStorage` `novo-cor`), «Repor». Nunca vai ao servidor: o teste
  `test_cor_das_pecas_is_display_only` prova que nenhum pedido que não seja GET sai do browser e que os recortes, os
  `npz`, as folhas, o log e as miniaturas servidas ficam iguais byte a byte.
- **Valor inicial (decisão minha):** brilho 0,92, saturação 1,00: o desvio scan/arte medido em
  `docs/estado-e-plano.md` §3 (L\*scan ≈ 1,06·L\*arte + 1,3, ≈ +5 L\* uniforme; a\*/b\* quase iguais) corresponde a ≈ 8 %
  a mais nos valores sRGB dos meios-tons; a saturação fica.
- **Tabuleiro (medido, DETALHE.md §9.2):** o filtro aumenta o tempo de pintura/rasterização em 20–70 % (≈ 0,5 → 0,9 ms
  por frame a 1366), com 0 frames perdidos, o mesmo nº de frames e 0 long tasks a arrastar e com a roda, a 1366 e a
  390 × 3: fica também no tabuleiro [V em Chromium headless; GPU real e telemóvel NT].

## 2026-11-14 — F2b: correções do teste do Tiago na GUI nova (lupa, Ctrl+C, lista a piscar, indicador de trabalho)

- **Primeira colocação real por «pôr à mão» [V, Tiago, 2026-11-14]:** Saco 9 · nº 89 na linha 1 · coluna 29 (a borda
  que faltava) funcionou. A cor das peças (Definições) fica com o valor inicial (brilho 0,92, saturação 1,00) por agora.
- **Lupa de dois separadores (Tiago):** «Peça» (Saco + nº; o 1.º campo aceita também `P####`, com ou sem zeros à
  esquerda e em minúsculas) e «Lugar» (Linha + Coluna); «Peça» por omissão; o separador escolhido fica no aparelho
  (`localStorage` `novo-lupa-sep`). Sem interpretar texto livre. Mensagens: «Não existe a linha 99. Linha 1 a 47.»,
  «Não existe a coluna …. Coluna 1 a 64.», «Saco 9 não tem nº 200.», «Não há o saco 77.», «Escreve …». O formulário tem
  `novalidate` (o `min` dos campos bloqueava o Enter com uma bolha do browser em vez da nossa mensagem). Os campos têm o
  aspeto dos de «Pôr uma peça à mão»; a 390 px a lupa passa para uma linha própria por baixo dos separadores.
- **Ctrl+C com um separador aberto (Tiago) — causa [V]:** o uvicorn, ao parar, espera que as ligações abertas
  terminem; o fluxo SSE `/api/events` nunca termina sozinho (o gerador só olha para `is_disconnected` ao fim do
  `keep-alive` de 15 s, e só se o cliente já saiu). Medido num subprocesso com um cliente SSE ligado: > 20 s sem sair
  (0,18 s sem cliente; 0,22 s depois da correção). O `projects/alpes/erro_terminal.txt` do Tiago (125 linhas de
  `CancelledError`) é o resultado de um segundo Ctrl+C forçado. Correção: `Gui.begin_shutdown()` chamado pelo tratador do
  sinal (`serve()` com uma subclasse de `uvicorn.Server`) acaba os fluxos SSE, e `timeout_graceful_shutdown` = 3 s é a
  rede de segurança para qualquer outro pedido longo. **Efeito colateral corrigido:** um browser que se religa a um
  servidor REINICIADO traz o `Last-Event-ID` do contador antigo; o servidor ignorava todos os eventos novos até o seu
  contador passar esse número (agora `last = min(last, gui.seq)`). No browser, `watchConnection` (core.js, as duas GUIs)
  mostra «Ligação perdida, a tentar religar…» e, ao religar, recarrega o estado.
- **Lista a piscar (Tiago) — causa [V]:** não foi a reconsulta incremental (ver abaixo). Depois de cada escrita o
  servidor invalida o ranking dos buracos (`_holes = None`) e recalcula-o em fundo (até minutos); durante isso
  `alta_json` devolvia `a_calcular` com `entries: []`, e as sugestões «pelo encaixe · alta» (e os cartões fundidos com a
  gémea) saíam do Montar e do «Vai buscar» até `holes_changed`. Teste que falhava antes: a lista `[]` em vez de
  `['P0002']`. Correção: `Gui._holes_prev` guarda o último ranking completo e, enquanto o novo se calcula, `alta_json`
  devolve as sugestões dele, **só as ainda válidas** (peça ainda solta, buraco ainda vazio e sem peça por confirmar, par
  não rejeitado, vizinhas ainda colocadas), marcadas `desatualizada`; a lista nova substitui-a quando acaba. A página
  «Buracos» continua a dizer «a calcular» (não tem lista anterior fiável a mostrar).
  **Reconsulta incremental (`run_query(only_cells=…)`, registada em `docs/estado-e-plano.md`):** medida numa cópia de
  `projects/alpes` (lista completa → `position_known` de P0113 → comparação da lista incremental com uma completa): 3
  entradas iguais nas duas [V, um cenário]; **não reproduzi** o erro registado, que fica por reproduzir [NT]; não foi a
  causa do piscar.
- **Indicador de trabalho (Tiago):** `trabalho()` em `novo.js`: «A gravar…» enquanto uma ação grava (o `POST`) e «A
  atualizar sugestões…» (com n de N das tiras) enquanto o servidor diz `a_preparar.buracos`; mostra-se numa faixa no
  cartão e num selo no canto do tabuleiro. Só os botões da ação em curso ficam desativados; o tabuleiro e o resto
  continuam a responder. Substitui a linha «A preparar mais sugestões…» do fundo do painel.

## 2026-11-14 — F2c: correções do uso real da GUI nova (arranque, aviso vermelho, borda, lupa, Ctrl+C)

- **Primeiro caso real de «pôr à mão» [V, Tiago, 2026-11-14]:** o Saco 9 · nº 89 encaixa fisicamente na linha 1 ·
  coluna 29 (a única borda que faltava): o primeiro caso real de «pôr à mão» (já registado na F2b como colocação
  que funcionou; agora também o encaixe físico).
- **Arranque (item 1):** `Gui.state` passa a `a_preparar` desde o 1.º instante quando há preparação (antes era `pronto`
  até a thread `preparar` correr `stale_assets`, e uma página aberta nesses segundos ficava só em «a carregar» à espera
  da composição do tabuleiro). `status.preparacao = {fase, texto, n, N}` e o SSE `prepare_progress` levam o que o
  servidor faz: `ativos` («A verificar as imagens…»), `imagens` («A refazer imagens: folha n de N»; n conta as linhas
  `S#### (…)` de `rebuild_assets`), `tabuleiro`, `formas`. A GUI nova mostra um cartão «A preparar o puzzle…» com o
  texto, a barra (a do topo também) e o n de N; a antiga mostra-os no topo do ecrã de preparação (o registo
  mantém-se por baixo). As sugestões pelo encaixe dizem «A preparar sugestões…» na 1.ª vez da página e «A atualizar
  sugestões…» nas seguintes. `status_json` não calcula o contador `alta` enquanto prepara (responde logo).
- **Aviso vermelho (item 2) — causa:** o servidor vivo mas ocupado **não** faz aparecer a faixa «Ligação perdida»
  [V: `tests/test_gui_f2c.py`, com o bloqueio de escrita tomado, o keep-alive do SSE a 1 s e a preparação gateada; e uma
  sonda a `/api/events` a cada 0,5 s durante um arranque a frio sempre com 200]. O que **reproduzi** com o texto que o
  Tiago leu: um `core.js` de antes da F2b na cache do browser ao lado de um `app.js` novo dá o aviso vermelho
  «watchConnection is not defined» (`boot().catch(toast)`). Os ficheiros da página (StaticFiles) não levavam
  `Cache-Control`, por isso o browser aplicava cache heurística (o `core.js` muda pouco: dura mais que o `app.js`).
  Correção: `Cache-Control: no-cache` em tudo o que não é `/api/` (revalida por ETag) e `watchConnection` opcional nas duas
  GUIs (`typeof … === "function"`). **A faixa legítima continua:** só aparece se a ligação cair mesmo (teste com o
  servidor morto). [NT] não sei qual dos dois o Tiago viu: se foi a faixa com a página aberta durante um reinício do
  servidor, é o comportamento previsto. Quem ainda tiver o `core.js` velho em cache precisa de um Ctrl+F5 uma vez.
- **«Mostrar a borda em falta» (item 3) — causa:** `Project.missing_border_cells()` devolve `[]` (1 · 29 = P1422,
  `colocada`; a borda está completa: 218 de 218) e a camada só desenha essa lista, por isso não aparecia nada. Não é
  defeito. O botão só existe na GUI nova (a antiga desenha sempre a camada, sem botão). Agora, com a opção ligada, o
  menu diz «Não falta nenhuma peça de borda.» (ou «Falta 1 peça…» / «Faltam N peças…») e um aviso confirma ao ligar.
- **Lupa (item 5; substitui os separadores com campos da F2b):** dois botões, «Peça» e «Posição»; cada um abre UMA caixa
  de texto por baixo dos botões (nunca por cima), a deslizar em 160 ms (`@keyframes lupa-abre`; desligada com
  `prefers-reduced-motion`); abrir um fecha o outro, Esc ou o mesmo botão fecha. Posição: «1,29», «1 29», «1.29»,
  «1-29» (e «1/29»); Peça: «9 89», «9/89», «9,89» (e «9.89», «9-89») ou «P1422» (qualquer capitalização, «P89» = P0089).
  Sem ambiguidade: a posição tem sempre dois números; «P» marca a peça. Mensagens na própria caixa («A linha 99 não
  existe: o puzzle tem as linhas 1 a 47.», «O saco 9 não tem a peça nº 200: vai de 1 a 96.», «Não há o saco 99. Existem
  os sacos …», «Falta o nº da peça no saco 9…», «Não encontrei a peça P9999.»). Ao achar, a caixa fecha. O último modo
  usado fica por aparelho (`novo-lupa-modo`; marcado no botão, a tecla «/» abre-o): a caixa não abre sozinha ao carregar.
- **Destaque (item 4):** achar um lugar ou uma peça (colocada, por confirmar ou com proposta) desenha na camada
  `#lyr-achado` o contorno branco que pulsa e uma onda âmbar que se repete no lugar; fica até ao próximo toque no
  tabuleiro (arrastar não o tira), ao fechar o resultado ou a outra busca. Sem animação com `prefers-reduced-motion`.
- **Ctrl+C (item 6) — causa:** o uvicorn, depois do encerramento gracioso, volta a levantar o sinal capturado
  (`Server.capture_signals` → `signal.raise_signal`), por isso um terminal acabava com o traceback de `KeyboardInterrupt`
  (e código ≠ 0). `serve()` esvazia `_captured_signals` e imprime só «Servidor parado.», código 0 (o `CancelledError` das
  ligações SSE já tinha acabado na F2b). Teste de subprocesso com e sem cliente SSE.

## 2026-11-15 — Fase de desempenho, P0 e P1 (Tiago, plano aprovado)

- **A vista não salta sozinha:** quando o cartão atual muda sem ação do Tiago (uma recarga por SSE: chegaram sugestões e
  passaram à frente), a vista fica onde está; se o lugar novo ficar fora da vista, o botão «localizar» pisca uma vez
  (com `prefers-reduced-motion`: marca estática até ao próximo clique nele ou à próxima ação). A vista só segue o cartão
  na 1.ª carga e por ação (Encaixa, Não encaixa, Colocar aqui, Saltar, escolher em «A seguir» ou no tabuleiro, a lupa,
  Desfazer); nunca durante um gesto (o salto espera pelo fim do arrasto/pinça). Uma recarga com o mesmo cartão não
  mexe na vista (antes trazia-a de volta ao alvo).
- **Fila de importação no teste:** um portão (`threading.Event`) em vez do `sleep(0.8)`; as `Gui` criadas por um teste
  são paradas no fim dele (`gui.stop()` por um fixture `autouse` em `tests/conftest.py`).
- **P1a, 390 px:** o salto da lupa tira o foco da caixa (o teclado fecha), espera 2 frames e, se o tabuleiro ainda tiver
  < 40 % da altura normal, refaz-se no redimensionar seguinte (até 2 s).
- **P1b:** a caixa da lupa nunca abre sozinha ao carregar (com ou sem o último modo guardado); o modo guardado só fica
  marcado no botão. Já era assim; fica um teste.

## 2026-11-15 — Fase de desempenho: C fora, ramos arquivados, atraso das sugestões no arranque (Tiago)

- **C (mosaicos do tabuleiro na grelha global) fica fora.** O código está na etiqueta `archive/desempenho-c` (`043435c`,
  era o ramo `wip/desempenho-c`, apagado). As duas condições do Tiago confirmaram-se: os mosaicos colados dão 0 píxeis
  diferentes da composição única, e o motor não lê a composição. Mas:
  - contra a grelha de hoje, a relva muda **24–38 % dos píxeis, até 33–55 níveis** (ppc 100 / 240); o limite aceite
    era ≤ 5 níveis em ≤ 0,06 %. No céu: 0,07–0,08 %, até 8–13 níveis;
  - com C, os **critérios 1 e 2 pioram**: 1.º salto 7,2–7,7 s, salto a frio 4,2 s (uma região junta até 12 mosaicos);
  - o **critério 3 quase não melhora: 2,4–3,8 s**.
  A C2 (tabuleiro inteiro a partir dos mosaicos) não foi medida, porque depende do C. Números em
  `docs/diagnostico/gui/DETALHE.md` §11.10 e `dados/r4_criterios_c_wip.json`.
- **Ramos arquivados como etiquetas e apagados:** `teste-a`, `teste-b` e `teste-b3` passam a `archive/teste-a`,
  `archive/teste-b` e `archive/teste-b3`. São três tentativas de 2026-11-04/05 da ronda GUI/render, cada uma com cor de
  visualização scan→arte, recorte da silhueta pelo viés célula↔silhueta, «Vai buscar» só com vizinha ortogonal
  montada e ajustes de layout. `wip/desempenho-parte1` foi apagado sem etiqueta: o que tinha está em `main`, exceto
  8 linhas substituídas de propósito.
- **Registado: no arranque, as sugestões «pelo encaixe» chegam ≈ 3 s mais tarde**, cerca de 6 s depois do «pronto»
  (5,9–6,1 s, `dados/r4_criterios_b.json`). A causa é a prioridade à interação (`983ae98`): o ranking dos buracos cede
  ao 1.º salto do tabuleiro (detalhe em composição). Depois de uma escrita não há diferença mensurável.

## 2026-11-15 — Seqlock das suspeitas e critério 3 (Tiago)

- **Seqlock** (`SeqLock` em `src/server.py`): o contador fica ímpar durante uma escrita e muda dentro do bloqueio de
  escrita. Uma leitura feita fora do bloqueio só é aceite se o contador era par no início e igual no fim.
  - **À 3.ª falha nunca se toma o bloqueio de escrita**: as suspeitas levam segundos e iam atrasar o POST do «Encaixa».
    Devolve-se o resultado anterior marcado `desatualizada` e repete-se na passagem seguinte.
  - Para já só se aplica às suspeitas. O «verificar» e o `rank_all` também devolvem estados que nunca existiram no
    cenário «mover» (DETALHE.md §13.5); fica por decidir se se corrigem.
- **Chave da cache das regiões = conteúdo da região** (as peças na região ± 1, a pose com que são desenhadas, a peça
  pronta e a arte), em vez de `render_version()`. Uma composição cruzada por uma escrita é servida mas não guardada.
- **Depois de uma escrita, o detalhe pede-se logo, em paralelo com a recarga**: sem os 350 ms do `scheduleReload` nem
  os 280 ms do `scheduleDetail`. A recarga (`/api/board`, `/api/ghosts`, `/api/montar`) corre dentro de
  `foreground()`.
- **Medições:** antes/depois só em pares alternados na mesma sessão (código antigo por `--repo` num worktree), com
  5 corridas e mediana e máximo. Os tempos absolutos variaram até 2× entre períodos do mesmo dia, com o mesmo código
  (DETALHE.md §13.1).
- **«Perto»:** a proposta é refazer só as células alteradas sobre o array da região em cache (DETALHE.md §13.4); por
  implementar.

## 2026-11-15 — Remendo das regiões, `rank_all` e «verificar» com seqlock (Tiago; DETALHE.md §13.7)

- **Remendo das regiões de detalhe** (`Gui._compose_region`, `render.compose_patch`): o servidor guarda, por
  `(ppc, região)`, a base sob as peças, a imagem e a caixa de cada peça (`PatchCache`, LRU por bytes, 128 MB,
  `--cache-remendo-mb`). Quando o conteúdo muda, as peças Δ saem da comparação das partes por peça (célula, pose
  desenhada, peça pronta), não da célula da escrita. Zona suja = união das caixas antigas e novas das peças Δ (com a
  sangria) + 2 px; nela redesenham-se, a partir da base e de um `zbuf` limpo, **todas** as peças cuja caixa a toca, pela
  ordem normal. Limiares: mais de **12 peças Δ** (`PATCH_MAX_PECAS`) ou zona acima de **35 %** da região
  (`PATCH_MAX_FRAC`) → composição inteira (com a base guardada); sem entrada ou com outra arte → composição inteira.
  Nenhum passo da composição lê para lá da caixa da própria peça (tabela de §13.7); a arte guarda-se, não se recalcula.
  Os arrays só ficam guardados se nenhuma escrita cruzou a composição (a regra de `f85c092`).
- **`rank_all` deteta e descarta:** o fio dos buracos começa quando não há escrita (`wait_even`) e só publica
  (`_holes`, `_holes_prev`, `holes_changed`) se o contador do seqlock não mudou; senão volta a calcular. Durante isso a
  lista mostrada é a anterior, marcada `desatualizada`. Se uma escrita chegar logo depois de publicar, calcula outra vez
  (o pedido dela foi absorvido pelo fio vivo). Dentro de uma escrita (`wait=True` com o bloqueio), uma passagem.
- **«verificar» repete:** `seq_read` (3 tentativas, nunca o bloqueio de escrita; espera por uma escrita em curso no
  máximo 0,5 s por tentativa, `VERIF_WAIT_S`, porque o «verificar» nunca espera por uma escrita). À 3.ª tentativa rasgada devolve o
  resultado anterior da mesma `(linha, coluna, peça, θ)` marcado `desatualizada`; **sem resultado anterior devolve
  `estado: "nao_verificado"`** (lista vazia, sem veredicto). O browser (`novo.js`) mantém «a verificar…» e pede outra
  vez ao fim de 500 ms, até 3 vezes; depois mostra «Não consegui verificar: o tabuleiro estava a mudar enquanto
  verificava». O botão «Pôr aqui» nunca fica bloqueado.

## 2026-11-15 — Regra de registo das entradas de `placements.json`: só cantos, sem imagem (Tiago; DETALHE.md §13.9)

- **Decisão pela medição, com o critério fixado antes** («com imagem» só se a mediana do |gap| melhorar **e** o p95 não
  piorar): nas 24 peças em que o refinamento pela imagem muda a pose dos cantos, as 70 juntas com as vizinhas colocadas
  (métrica `render.seam_gaps`, RENDER.md) dão |gap| mediana **0,202 mm** / p95 **0,499 mm** sem imagem contra
  **0,250 / 0,641 mm** com imagem (20 juntas melhoram, 50 pioram). Fica **«sem imagem»** (`render.REGISTER_IMAGE =
  False`). No tabuleiro inteiro: 0,188 / 0,599 mm (tudo cantos) contra 0,192 / 0,607 mm (tudo imagem).
- **A mesma regra em todos os caminhos:** o preenchimento do arranque, as escritas da GUI (`_refresh_render_assets`,
  que até aqui usava a imagem), `rebuild_*`, `register_all` (por omissão) e o registo na hora dos leitores.
- **A regra entra na chave** (`_entry_key` → `['regra', 'cantos' | 'imagem']`): uma entrada feita com a outra regra, ou
  antes de a regra estar na chave (as 79 de hoje), é desatualizada e refeita. Das 79, nenhuma tinha a imagem aceite: a
  pose refeita é igual e a composição do tabuleiro fica igual byte a byte.
- **Preenchimento (proposta B do §13.8):** o servidor completa as entradas em falta no arranque, em fundo (cálculo fora
  do bloqueio, a ceder à GUI; só o commit sob o bloqueio de escrita, com chave e `entry_token` — contorno, recorte —
  verificados de novo), grava o ficheiro uma vez, e começa depois dos fantasmas, com o ranking dos buracos no fim dele.
  Verificação permanente: aviso no arranque, `/api/status.placements`, `render.stale_assets.placements_em_falta`.

## 2026-11-16 — P-a: o detalhe passa à frente de /api/board, /api/ghosts e /api/montar, no servidor (Tiago; DETALHE.md §13.10)

- **Forma (b), escolhida pela regra fixada antes:** no lançador as duas formas cumpriam o «perto»; a (b) (os três cedem
  no servidor) deu 0,25 s contra 0,37 s da (a) (o browser atrasa `/api/board` e `/api/ghosts`), melhor em 0,12 s > 0,1 s,
  por isso fica a (b) seja qual for a «mais simples». Atrasar só os pedidos que não se veem ((b) sem `/api/montar`) dava
  0,43 s: o `/api/montar` é o que mais disputa o GIL e a espera dele fica escondida atrás do POST (cartão +0,02 s).
- **Como:** `Gui.priority` enquanto um pedido de detalhe (`/api/board.jpg` com `region=`) está em curso, tomado num
  middleware ASGI (`DetailFirst`) quando o pedido chega ao ciclo de eventos (no fio os três verificavam muitas vezes
  antes de o detalhe se registar); `Gui.after_detail` no início dos três, antes de qualquer leitura e de `foreground()`.
- **Limite da espera: `DETALHE_ESPERA_S` = 1,0 s.** Um detalhe que acaba, falha (500) ou é ultrapassado (409) solta-os
  logo; um que o browser cancela continua a ser composto no servidor e prende-os no máximo o limite. Nenhum bloqueio de
  escrita entra (uma escrita durante um detalhe espera < 50 ms pelo bloqueio, testado).
- Nada no browser: as duas GUIs ficam cobertas pelo servidor; a GUI antiga tem só o teste (sai na F6).

## 2026-11-16 — Fase de desempenho fechada (Tiago; DETALHE.md §11.13)

- **Decisão:** a fase de desempenho («antes da F4») fica fechada. Critérios 3 («perto» 0,28 s, «longe» 0,17 s), 4 (1.º «verificar» 0,21 s) e 5 (pico 1158 MB) estão [V]. Os critérios 1 (1.º salto 3,96 s na mediana de 10 pares, ≈ 4–6 s conforme a máquina; alvo 4 s) e 2 (salto a frio no browser 2,19 s; alvo 2 s) são **aceites como estão**.
- **Porquê:** a diferença que falta é pequena e do mesmo tamanho da variação da máquina entre sessões (≈ 2×, DETALHE §13.1), com IC do 1.º salto a incluir 0 (§13.10); mais rondas custariam mais do que valem e o Tiago prefere passar à GUI.
- **Sem mais rondas** de desempenho. Próximo: teste do Tiago à GUI nova, depois a F4 (plano em `/plan`).

## 2026-11-16 — P0833 rodada pela âncora; P0343 falso alarme (Tiago; `docs/diagnostico/reports/P0833-2026-11-16.md`)

- **P0833 (8,2):** o Tiago confirmou fisicamente que estava rodada 90° e tem de rodar 90° no sentido anti-horário. O diagnóstico (numa cópia) deu a mesma rotação: `melhor_rotacao` −90° em θ (θ roda no sentido dos ponteiros no ecrã), lado N contra P0807 RMS 2,17 mm. Origem: G0068 é uma secção de uma só peça (`montado_p15` nº 59), ancorada a 2026-11-02 com rot 180 e confiança `alta`. A pista do Tiago decidiu o lugar e a imagem decidiu a rotação, em céu cinzento onde a imagem não distingue rotações (180 → 5,148 contra 90 → 5,315). A margem da âncora compara só lugares, não rotações. A pose manual de 2026-11-07 (só translação) tinha tirado a peça das suspeitas.
- **Aplicado pelo Tiago em `projects/alpes`:** `src.confirm --unanchor G0068` e `--anchor G0068 8 2 --rot 90` (a pose manual é limpa sozinha). A peça ficou certa e o servidor arrancou bem. R0035 fechado com nota. O Tiago vai afinar à mão a pose de P0833 (rotação ligeira).
- **Contornos manuais de 2026-11-16** (P0833, P0807, P0640, P1023, P0660, P0139): ficam. Cortam a sombra do scanner (sempre do mesmo lado do scan) e nenhum foi deformado para compensar a rotação. Só P0139 muda a forma do índice (IoU 0,9999).
- **P0343 (5,20):** confirmada fisicamente pelo Tiago como certa; a suspeita «melhor_rotacao 180°» fica registada como falso alarme (`src.consistency --falso-alarme P0343`, assinatura `c44397f36638`). Hoje: 0 suspeitas de orientação, 18 de recorte (as do bloco c32|c33 e (4–5,32–33)/(43–44,32–33)).

## 2026-11-16 — Backlog: pose manual e âncoras de uma só peça (propostas por decidir, sem código)

Saídas do diagnóstico de P0833. Uma rotação feita só pela pose manual corrige o desenho e o `consistency` mas não o molde, a gémea nem as verificações, que leem a rotação da âncora ou do log (medido na cópia: (9,2) e (8,3) ficaram `sem` com d1 2,917 / 2,859).
1. **A pose manual serve só para ajustes finos** (por exemplo até ±15°). Uma rotação maior faz-se pela âncora ou pelo θ do log, com um botão «Rodar a peça 90°».
2. **Uma pose manual só tira a peça das suspeitas de orientação** se o θ manual diferir do θ da âncora em menos de 45°. *(Substituído em 2026-11-18 por «F3½: a pose manual nunca esconde a orientação».)*
3. **Uma secção de uma só peça só fica com confiança `alta`** se a rotação for confirmada pelas vizinhas montadas (ou se houver margem entre rotações, não só entre lugares). Esta foi a origem do erro de P0833.

## 2026-11-16 — «Editar posicionamento» na GUI nova: o que se vê por omissão (Tiago; entra na F5)

Para quando o editor de pose chegar à GUI nova (F5, «Mais opções › Ajustar posição», P8 do ESPEC; inventário B14/C12/PO1):
- **Por omissão vê-se só a peça (a imagem) e a linha e a pega de rotação.** Não há contornos por cima: hoje os amarelos e azuis tapam os encaixes. (Tiago)
- **Os contornos ficam atrás de um interruptor «Mostrar contornos», desligado por omissão.** É uma proposta do Claude; o Tiago confirma na maquete.
- **As folgas medidas, se existirem, aparecem como números no painel**, não como linhas no tabuleiro. (Tiago)
- Junta-se às regras do backlog acima: ajuste fino até ±15°, rotações maiores pela âncora.

## 2026-11-16 — F2d (antes chamada «F2c, 2.ª ronda com este nome»; a F2c é a de 2026-11-14): alvo, menu, rótulo, Procurar, erros do browser (commit `cbb189b`)

Do Tiago:
- **Tocar no alvo do cartão atual não abre o painel do lugar:** mantém o cartão, centra o lugar e o «localizar» pisca uma vez (marca estática com `prefers-reduced-motion`). O cartão ganha «Ver lugar», que abre o painel do lugar. Tocar no alvo de outro cartão da fila continua a escolhê-lo; tocar noutro lugar continua a abrir o painel desse lugar.
- **Menu de três barras (Lucide `menu`), que se comporta como mais um separador:** abre no lugar do painel (`#panel.com-menu`) e, ao fechar, volta ao separador anterior com o estado intacto (o mesmo cartão e a faixa «Desfazer»; esconde e mostra, sem voltar a desenhar). A 390 px ocupa o ecrã com «Fechar». Fecha também com o mesmo botão e com Esc.
- **Grupo «Procurar»** com o ícone lupa e as opções **Peça | Lugar** (antes «Peça | Posição»). Ids e comportamento iguais.
- **O rótulo «lugar provável» / «vai aqui» desaparece quando o texto já não se lê;** fica só o quadrado.
- **Os erros do browser ficam registados:** `core.js` (as duas GUIs) apanha `error`, `unhandledrejection` e `console.error` e manda-os para `POST /api/cliente/erro`. O servidor escreve uma linha de tipo `erro_cliente` (aviso) no ficheiro do dia e no painel «Atividade». No cliente: no máximo 1 erro igual por minuto e 20 por página.

Decisões minhas:
- **Limiar do rótulo: 9 px** de altura de texto no ecrã (o exemplo do pedido). Medido no projeto real: 1366×768 → zoom do cartão 11,8 px (visível), tabuleiro inteiro 3,3 px (escondido). 390×844 → zoom do cartão 4,7 px, por isso **a 390 o rótulo não aparece no zoom do cartão**; aparece ao aproximar (10,8 px).
- **Como o rótulo se atualiza:** um `MutationObserver` na `viewBox`, mais o evento `resize`. Não mexe em `board.js` nem na interface `S`, que `tests/test_board_interface.py` fixa.
- **O texto «Procurar» esconde-se a 390 px:** fica só o ícone, com o nome acessível.
- **A 390 px o menu tapa o botão de três barras:** ali fecha-se com «Fechar» ou Esc. As Definições da cor continuam a abrir como diálogo, depois de fechar o menu.
- **Erros do browser no servidor:** o corpo é cortado a 4 KB, há um limite de 20 por minuto por IP (429 sem linha), 400 com corpo vazio, e um corpo que não seja JSON é registado como texto. O envio usa `sendBeacon`, com `fetch keepalive` de reserva, e não entra em ciclo.
- **Testes existentes alterados:**
  - `tests/test_gui_novo_f2b.py` (texto «Posição» → «Lugar», mais um comentário) e duas docstrings de `tests/test_gui_novo.py`. Motivo: o vocabulário do ESPEC.
  - `tests/test_gui_novo.py::test_icons_local_aria_and_layout`, com o OK do Tiago: os botões do cartão medem-se antes de abrir o menu, porque com o menu como separador o cartão fica escondido.

## 2026-11-17 — F2e: transições, «Fechar» com ícone, toque duplo, «Ver lugar» com a sugestão do cartão

Teste do Tiago no iPhone (Brave): a interface do telemóvel está boa. Do Tiago:
- **Transições:** o menu e os painéis (painel do lugar, «Pôr uma peça à mão») entram a deslizar/aparecer em ≈ 180 ms, ease-out, e saem do mesmo modo. Sem animação com `prefers-reduced-motion`. Nada responde mais devagar: o conteúdo é o de hoje, só a entrada é animada.
- **«Fechar» (390 px)** passa a um ícone X (Lucide local `x`) com `aria-label` «Fechar».
- **Toque duplo no tabuleiro, só com `pointerType` touch** (rato e clique no PC não mudam): o toque simples espera ≈ 250 ms por um segundo toque; o duplo aproxima 2× no ponto tocado, até uma célula ocupar ≈ ⅓ da menor dimensão do ecrã (no limite não faz nada); nunca abre o painel nem escolhe cartão; a pinça e o arrasto não mudam; o WebKit do iOS não faz o seu zoom (`touch-action`).
- **«Ver lugar» vindo do cartão:** o painel do lugar mostra também a sugestão do cartão ao lado da arte (imagem da peça, saco e nº, o mesmo «Encaixa» do cartão) e um botão «Voltar ao cartão». Aberto de outra forma (tocar num lugar vazio) fica como antes («Voltar à fila»).
- **Documentos:** a ronda de 2026-11-16 que ficou como «F2c, 2.ª ronda com este nome» passa a chamar-se **F2d** (decisoes.md, ESPEC, HANDOFF e o ficheiro do prompt em `docs/prompts/`, renomeado para `2026-11-16-teste-gui-p0833-f2d.md`). Esta ronda é a F2e.

Decisões minhas:
- **O botão «Fechar» é só ícone em todos os tamanhos** (a 1366 também), não só a 390: é o mesmo botão, e assim não há duas formas.
- **Transição de entrada em CSS** (`@keyframes entra-lado`: opacidade e `translateX(24px)`, 180 ms ease-out) no menu e nos cartões `.painel` («lugar» e «à mão»), uma vez por abertura (não repete quando o painel se redesenha com os dados do lugar). **A saída é um clone visual** (`.sai-fantasma`, sem ids, `inert`, `aria-hidden`, `pointer-events: none`) que desliza e esvanece por cima durante 180 ms; o estado lógico (menu fechado, `S.modo`) muda logo. Com `prefers-reduced-motion` não há animação nem clone.
- **Toque duplo ligado por `S.toqueDuplo`** (só a GUI nova o liga; a GUI antiga, que partilha `board.js`, fica como estava, sem a espera de 250 ms). Dois toques a ≤ 30 px um do outro dentro dos 250 ms contam como duplo; o segundo toque noutro sítio dispara o primeiro de imediato. O `dblclick` nativo ignora-se quando o último ponteiro foi touch (senão o Chromium zoomava 2× por cima).
- **Limite do toque duplo:** ⅓ de `min(innerWidth, innerHeight)` px por célula (em 1366×768 são 256 px, a 390×844 são 130 px). Usa `zoomAt`, a função da roda e da pinça. O ponto tocado fica quieto.
- **`touch-action: none` também no `svg#board`** (já estava em `#board-wrap`); o meta viewport não mudou (`user-scalable` não foi mexido, por acessibilidade). Não é possível provar o iOS aqui [NT].
- **«Voltar ao cartão» substitui «Voltar à fila» no painel vindo do cartão**, com o mesmo id `p-voltar` e a mesma ação (volta ao cartão atual). A sugestão do cartão usa os ids `b-encaixa` / `b-guardar` e `doEncaixa` / `doGuardar`, por isso o pedido é o do cartão (testado: o corpo do POST é igual). O painel não repete essa sugestão na lista de baixo.
- **Testes existentes alterados:** `tests/test_gui_novo_f2c.py::test_menu_fills_the_phone_screen_with_fechar` (o botão deixa de ter o texto «Fechar»: verifica o `aria-label` e o ícone X) e `tests/test_board_interface.py` (`toqueDuplo` entra no conjunto `INTERFACE` da casca: é a nova opção declarada no cabeçalho de `board.js`). Nenhum outro.
- **Nomes que não se mexeram** (`tests/test_gui_novo_f2c.py`, `F2c_*` em `docs/gui/screenshots/redesenho/`, comentários «F2c» no código e no `CLAUDE.md` da 2.ª ronda): só se renomearam os documentos pedidos.

## 2026-11-18 — Correção do toque multi-dedo no tabuleiro (iPhone, Brave/WebKit)

Sintomas do Tiago depois da F2e: (a) uma pinça para afastar às vezes aproxima; (b) depois de uma pinça, um dedo a arrastar faz zoom sozinho e os toques num lugar deixam de funcionar até recarregar.

- **Erros do browser de hoje** (`projects/alpes/logs/servidor-20261118.log`): 4 linhas `erro_cliente`, 2 pares «Script error.» + «TypeError: undefined is not an object (evaluating 'window.ethereum.selectedAddress = undefined')» às 08:04:31 e 08:05:21 (script injetado pelo Brave, `/novo/:1:16`). Nenhuma vem do nosso código nem do toque.
- **Causas [V em Chromium com toque real via CDP `Input.dispatchTouchEvent`]:**
  - (a) introduzida pela F2e (`3dcfcc8`): o 2.º dedo não cancelava o toque pendente. Reproduzido: um toque completo seguido de dois dedos a pousar < 250 ms aproximava 2× (toque duplo) por cima da pinça. Antes da F2e (`d510f0a`) não havia toque duplo.
  - (b) anterior à F2e, vem do tabuleiro inicial (`f8151d3`): o mapa de ponteiros só limpava em `pointerup`/`pointercancel` no próprio elemento; um dedo que ficasse no mapa (`lostpointercapture`, `pointerup` fora do elemento) fazia de um dedo duas «pinças» e `ptrs.size` nunca voltava a 0 (sem toques). Reproduzido em `d510f0a` e em `3dcfcc8`. Além disso `setPointerCapture` lançava `NotFoundError` para um ponteiro já terminado, antes de o inserir no mapa. [NT que seja esta a sequência exata no iOS; o mecanismo está provado, o evento que falha no iOS não.]
  - Refutado: «a pinça não é limpa quando sobra um dedo» (sai um dedo, o outro arrasta sem salto: já passava, nos dois sentidos).
- **Correção (`src/web/board.js`, partilhado: a GUI antiga também ganha (b); rato inalterado):**
  - um 2.º dedo cancela o toque pendente (nem simples nem duplo);
  - `pointercancel`, `lostpointercapture` e `pointerup` em qualquer sítio (`window`) limpam o dedo; sem dedos o estado volta ao inicial (`start`, `pinch`, `moved`, `S.gesto`);
  - `setPointerCapture` dentro de `try`;
  - decisão minha: um `pointerdown` touch **primário** (1.º dedo no ecrã) limpa o que esteja no mapa, como defesa se o iOS não mandar nenhum evento de fim;
  - decisão minha: um `pointerup` fora do tabuleiro limpa o dedo mas nunca conta como toque.
- **Testes:** `tests/test_gui_novo_toque.py` (12, toque real CDP). Antes da correção 6 falhavam (arquivo `antes_toque.txt` no scratchpad), depois 12/12. Nenhum teste existente alterado.
- **Nota de teste:** no CDP o `touchEnd` leva os pontos que terminam, não os que ficam.


## 2026-11-18 — Uma árvore de trabalho, um agente de cada vez (Tiago)

- **Regra:** nunca correr a suite, nem medições, enquanto outro agente edita a mesma árvore de trabalho. Trabalho em paralelo só com worktrees separados (`git worktree add`); senão, em sequência. Registada também no `CLAUDE.md` («Subagents & Model Routing»).
- **Porquê:** nesta data a suite completa (704 passed, 1 skipped) correu sobre `3dcfcc8` enquanto o helper da correção do toque já editava `src/web/board.js` e criava `tests/test_gui_novo_toque.py` na mesma árvore; os testes Playwright podem ter servido o `board.js` a meio da edição, por isso o resultado não se pode atribuir a um commit. Só a suite seguinte, corrida depois do commit `1da45d8` (716 passed, 1 skipped), ficou limpa.

## 2026-11-18 — OK da F1b à F2e e F2f: as sugestões aparecem sempre no tabuleiro

**Decisões do Tiago (2026-11-18):** (1) OK da F1b à F2e da GUI nova; (2) ronda F2f: as sugestões aparecem sempre no tabuleiro.

F2f, como pedido: os alvos de todas as entradas da fila do Montar (incluídos os cartões «Colocar aqui») ficam desenhados sempre, também com outro lugar selecionado ou o painel de um lugar aberto; o do cartão atual forte, com rótulo e o limiar de zoom da F2d; os outros ténues, sem rótulo; os ténues somem abaixo de um zoom em que deixam de servir; tocar num ténue escolhe esse cartão; a seleção de um lugar continua visível e distinta; os alvos acompanham a fila sem recarregar a página.

Regra de hoje (verificada no código antes de mexer, `S.onBoardTap` em `src/web/novo/novo.js`): tocar num lugar que é alvo de uma peça da fila escolhe esse cartão (`S.pick`, modo cartão, fecha o painel); se for o do cartão ATUAL, não escolhe nada: centra e faz piscar «localizar» (F2d); noutro lugar abre o painel do lugar. Mantida; o que muda é só que o alvo escolhido passa a poder ser qualquer um da fila e só se o seu alvo estiver à vista.

Decisões minhas:
- **Limiar inicial: célula com menos de 16 px no ecrã esconde os ténues** (`FRACO_MIN_PX`, substituído no mesmo dia por regra relativa, ver «F2f: limiar dos alvos ténues relativo ao zoom»; o Tiago deu 12 como exemplo). Medido: o tabuleiro inteiro a 1366 px de largura dá 14,7 px por célula, por isso com 12 os ténues não saíam à vista do tabuleiro inteiro (o que o pedido quer evitar); com 16 saem ali e aparecem numa janela mais larga ou ao aproximar. A 390 px o tabuleiro inteiro dá menos. O rótulo do alvo atual mantém o limiar da F2d (texto < 9 px).
- **Os ténues escondidos não roubam o toque (decisão do helper, aceite pelo Tiago):** em `S.onBoardTap` só o cartão atual ou um ténue à vista (`fracosVisiveis()`) escolhe o cartão; escondido, o toque abre o painel do lugar como num lugar qualquer. Antes escolhia o cartão em qualquer zoom (só 3 «seguintes» estavam desenhados). A camada `#lyr-seguinte` já era `pointer-events: none`: o toque é por coordenadas em `board.js`, que não foi tocado (a espera de 250 ms do toque simples e a correção multi-dedo ficam: um toque só chega a `onBoardTap` depois de passar por elas, não conta como duplo).
- **O cartão atual fica desenhado forte e com rótulo também com o painel aberto** (hoje a fila inteira desaparecia por baixo do painel); o `followTarget` (a vista seguir o alvo) só corre fora do painel, como antes.
- **Seleção de um lugar** (`.painel-sel`): branco tracejado, traço 2,5 px (era 2) e véu branco a 12 % (antes só o contorno), contra o âmbar dos alvos (o ténue é âmbar a 55 %, 1,5 px, tracejado fino).
- **Desempenho:** os ténues são retângulos na camada própria `#lyr-seguinte`, refeita quando a fila muda (`renderMontar` → `drawTarget`, o mesmo caminho da recarga por SSE / ações / desfazer), não por frame; o zoom só liga/desliga uma classe (`longe`) na camada, dentro do observador da `viewBox` que a F2d já tinha. Medido [V, Chromium headless]: com 60 cartões extra `drawTarget` 0,45 ms e `updateAlvoTag` 4 µs por chamada; um arrasto de 60 passos, 121 frames de 16,7 ms, 0 acima de 25 ms (igual a 0 cartões). A fila real do `projects/alpes` tem hoje 1 cartão (1 «guardar»), por isso 60 é um teste de esforço [V].
- **A legenda «A seguir»** (`src/server.py`, `LEGEND`) passa de «as 3 peças seguintes» a «todas as outras peças da fila, só com a célula a 16 px ou mais».
- **Testes existentes alterados: nenhum.** Novos: `tests/test_gui_novo_f2f.py` (7 testes; 5 falhavam antes do código, 2 já passavam: o atual forte/ténues sem rótulo e o toque num ténue com o painel aberto). Suite 723 passed, 1 skipped.
- Capturas em `docs/gui/screenshots/redesenho/F2f_{antes,depois}_{cartao,painel,inteiro}_{1366,390}.png` (`tools/gui/f2f_capturas.py`); medição `tools/gui/f2f_desempenho.py`.
- [NT] iPhone/telemóvel real (toque num ténue com a espera de 250 ms), Firefox/Safari, e o aspeto com uma fila real de dezenas de cartões.

## 2026-11-18 — F2f: limiar dos alvos ténues relativo ao zoom

**Problema:** o limiar de 16 px absolutos por célula (`FRACO_MIN_PX`) só serve a 1366 px: a vista inteira dá 14,7 px/célula ali, mas ≈ 20 px a 1920 px, e os ténues voltavam a aparecer na vista inteira.

**Regra nova (orientador):** os ténues escondem-se enquanto o zoom ≤ 1,3 × o zoom de «caber tudo» (a vista do botão «⤢», `fitBoard`); constante `FRACO_ZOOM_REL = 1.3` em `src/web/novo/novo.js`, `fitPx()` calcula os px/célula dessa vista. O toque usa exatamente o mesmo critério (uma só função, `fracosVisiveis()`, para a classe `longe` e para `S.onBoardTap`). O rótulo do alvo atual mantém o limiar da F2d (texto < 9 px). `FRACO_MIN_PX` removido; texto da legenda «A seguir» (`src/server.py`), comentário do CSS e ESPEC atualizados.

**Pergunta do teste 4 (comportamento atual, não mudado):** com os ténues escondidos (vista inteira), tocar no alvo FORTE do cartão ATUAL mantém o comportamento da F2d: centra o lugar e faz piscar «localizar» (`centrarAlvo`), não abre o painel do lugar e o cartão fica o mesmo. Fixado em `test_vista_inteira_toque_no_alvo_do_cartao_atual_centra_e_pisca_sem_abrir_o_painel`.

**Testes novos** (`tests/test_gui_novo_f2f.py`, 5 casos com parametrização; os antigos não mudaram): vista inteira sem ténues a 1366 e a 1920; a 1,5 × o zoom de caber tudo ténues visíveis (e a 1,2 × escondidos) a 1366 e a 1920; o teste 4. Antes do código falhavam 3 (vista inteira a 1920; 1,5 × a 1366 por causa do passo a 1,2 ×, e a 1920), passavam 2. Depois: ficheiro 12 passed; suite completa 728 passed, 1 skipped, 0 failed (13 min 45 s).

## 2026-11-18 — F4 (grupos soltos no tabuleiro): decisões e critérios (B0)

Plano aprovado: [`docs/gui/redesenho/F4_PLANO.md`](gui/redesenho/F4_PLANO.md) (critérios de aceitação 1–15 no §4, blocos e paragens no §5). Âmbito (ESPEC §8.5): desenhar, mover, rodar, fixar e soltar os grupos que já existem. Hoje são 32 grupos visíveis com 73 peças: 14 de 1 peça, 11 de 2, 7 com margem ≥ `margin_min`.

**Verificação da margem [V, leitura do código e de `projects/alpes`]:**
- `margin` = (menor score de imagem entre as alternativas distintas) ÷ (score de imagem do candidato escolhido pela energia), em `legacy._decide`. O candidato escolhido vem de `solve_pages`: imagem + gémeas + sobreposição + foto + pistas.
- Uma margem < 1 quer dizer que a energia escolheu um lugar com pior imagem. Não é um bug de ordenação.
- Só G0049 tem margem < 1 (0,874). Os seus candidatos: (44,37) rot 180 score 17,742 (o escolhido); (45,47) rot 180 score 15,509; (28,13) rot 0 score 15,750.
- Os candidatos são de 2026-11-02, e (44,37) e (45,47) estão hoje ocupados por peças do legado.
- Q3 e Q4 não mudam.

**Do orientador, aceites pelo Tiago:**
- **Posição livre fora do log.** Fica em `projects/<id>/mesa.jsonl`, só acrescentar (como `overrides.jsonl`), com linhas `{gid, l0, c0, rot, t, log_n}`. Vale a última linha válida por grupo; a leitura ignora as linhas partidas, as de grupos desconhecidos ou fixados e as inválidas. Não há ação nova em `ACTIONS`, nem invariantes novas, e `render_version()` não muda.
  - Porquê: um grupo solto não tem efeito no motor. Guardar a posição no log custava os checkouts antigos e invariantes sem nada a ganhar. O ESPEC §5.3 foi corrigido.
- **`log_n`.** Cada linha leva o número de eventos do log no momento da escrita. Uma linha só vale se `log_n` for maior do que o índice do último `section_anchored` / `section_unanchored` desse grupo. Sem linha válida:
  - um grupo nunca fixado segue a Q3: não aparece até «Mostrar no tabuleiro»;
  - um grupo solto depois de fixado fica na posição da última fixação (Q10 a), sem escrita extra.
  - Teste em `tests/test_mesa.py`: mover → fixar → soltar deixa o grupo onde foi fixado.
- **Concorrência.** «Mover» e «Mostrar» validam e escrevem dentro do `wlock` (é curto; o critério do POST continua ≤ 0,3 s). Um «Encaixa» simultâneo não pode deixar um grupo por cima de uma colocada sem `sobreposto`. `sobreposto` é derivado na leitura e nunca gravado, e um grupo nunca salta sozinho. Há um teste com os dois pedidos em fios ao mesmo tempo.
- **Q3.** Um grupo nunca mostrado não aparece no tabuleiro. Aparece com «Mostrar no tabuleiro» na lista, que grava a posição: o candidato 1 se a margem for ≥ `margin_min` e estiver livre, senão a posição válida mais perto do centro da vista. Uma posição gravada nunca muda sozinha.
- **`render_version()` (para o futuro).** Quando uma ação tiver de ficar fora da chave, usa-se uma lista de exceções explícita; qualquer ação desconhecida invalida as caches.

**Do Tiago:**
- **Q1 b:** só o grupo escolhido se desenha com imagem; os outros grupos mostrados ficam com contorno violeta ténue.
- **Q2 c:** os grupos de 1 peça são grupos, mas «Fixar» só dá confiança «confirmado» com a rotação confirmada: `rot_fonte` tiago (usou «Rodar» ou a confirmação de Q8 a), ou vizinhas montadas que confirmam (verificação de `src/consistency.py` depois de fixar).
- **Q4 b:** o «lugar provável» a tracejado só aparece com margem ≥ `margin_min`.
- **Q5 b:** «Rodar» não desliza; se não couber, diz «Não cabe aqui rodado: move primeiro».
- **Q6 b:** no telemóvel só pelo botão «Mover» (um dedo arrasta até «Feito»). Manter o dedo premido fica para depois do teste no iPhone.
- **Q7 a:** bloqueiam as colocadas, os lugares marcados cheios pelo Tiago e os outros grupos mostrados; «cheia na foto, por confirmar» não bloqueia (política da dúvida).
- **Q8 a:** «Fixar o grupo de N peças aqui? Confirma na mesa que está nesta rotação.» · Fixar / Cancelar.
- **Q9 c:** se as vizinhas discordarem da rotação, o grupo fica fixado, com o aviso «As peças ao lado dizem outra rotação», «Desfazer» e as peças nas Suspeitas. Um grupo de 1 peça fica «a confirmar» em vez de «confirmado».
- **Q10 a:** depois de «Tirar o grupo inteiro do lugar», o grupo fica no mesmo sítio, como grupo solto.
- **Q11 a, fora da F4:** mini-fase **F3½** antes do B1. Uma peça com pose manual só sai das suspeitas de orientação se |θ_manual − θ automático| < 45° (ângulo circular), para todas as peças. Tem prompt e commit próprios. *(Substituído em 2026-11-18 por «F3½: a pose manual nunca esconde a orientação»: a regra das 45° não teria apanhado P0833.)*

**Critérios-chave** (lista completa no §4 do plano):
- Um grupo solto tem zero efeito no motor.
- Depois de 10 «Mover», o log, `render_version()` e as bytes de `board.jpg`, das regiões e de `placements.json` ficam iguais.
- «Perto» e 1.º salto: o IC 95 % da diferença contra `cc68ad4` (10 pares) exclui +0,25 s.
- `mover` ≤ 0,3 s; `fixar` ≤ 2,0 s.
- 0 frames acima de 25 ms a arrastar com os 32 grupos mostrados.

**Backlog (não é da F4):** no painel de um grupo cuja escolha pela energia difere da imagem (margem < 1, hoje G0049), mostrar «a imagem prefere outro lugar».

## 2026-11-18 — F3½: a pose manual nunca esconde a orientação (Tiago)

**Decisão do Tiago (depois da medição):** uma pose manual **nunca** esconde as suspeitas de orientação (`impossivel` / `melhor_rotacao`). A peça é avaliada com o `k` da pose manual (`corner.k` mais perto do θ manual, a rotação que se vê no tabuleiro), como qualquer outra. Para calar uma suspeita continua a haver o falso alarme, preso à assinatura, que inclui a pose manual: mudá-la torna a marca `obsoleto`. Substitui a regra de 2026-11-07 (peças com pose manual fora por omissão), o item 2 do backlog de 2026-11-16 e a Q11 a da F4 («< 45°»), que não teria apanhado P0833 (a pose dela diferia 2,9° da automática).

**Código:** `consistency.evaluate` perde `incluir_pose_manual`; ficam `n_pose_manual`, `pose_manual: True` nos itens e a pose manual na assinatura. `POST /api/pieces/{id}/pose/avaliar` já avaliava assim e deixa de passar o parâmetro. Testes: 5 novos em `tests/test_consistency.py` (3 falhavam antes; os 2 que afirmam «nada» passavam já) e o antigo `test_manual_pose_out_of_orientation_counts_unless_asked` passa a `test_manual_pose_is_graded_with_its_own_k`.

**Medição numa cópia de `projects/alpes`** (`tools/diagnostico/reports/f3meio_pose_manual.py`) [V]:
- **(a) Suspeitas** com o código de `d43493d` e com o novo: 18 = 18, as mesmas (todas `recorte`), nenhuma nova; 6 peças com pose manual.
- **(b) P0833** com G0068 em rot 180 (o estado de antes de 2026-11-16) e pose manual +3° (θ 175,9 → 178,9°): `melhor_rotacao` −90°, «−90° fica sem falhas (1 → 0)» (antes ficava escondida). Com a âncora certa (rot 90, θ 85,9°): +5° nada; +90° `melhor_rotacao` −90°.
- **(c) As 6 peças com pose manual** (θ manual / automático / Δθ): P0133 −140,3 / −136,2 / 4,1°; P0135 −51,6 / −51,6 / 0,0°; **P0147 −90,0 / 179,9 / 90,1°**; P0177 −178,9 / −178,9 / 0,0°; P0833 88,8 / 85,9 / 2,9°; P1023 −119,1 / −119,1 / 0,0°. Só P0147 tem Δθ ≥ 45°: rodada à mão, as vizinhas concordam com a pose manual (não é suspeita), mas a rotação automática está errada.

**Backlog:** P0147: rotação automática errada (90°), tapada pela pose manual. Se a pose manual for limpa (re-segmentação, rebuild_stale), a rotação errada volta. Corrigir a origem (θ do log ou da âncora) numa ronda futura.

## 2026-11-18 — F4 B1: `mesa.jsonl` (decisões do implementer)

Código: `src/mesa.py` (novo), testes `tests/test_mesa.py` (16; antes do código os 16 falhavam, o módulo não existia). Nada no servidor, na GUI, em `src/state.py` nem em `ACTIONS`. Decisões minhas (do implementer), dentro do que o B0 fixou:

- **Índice do `log_n` (`last_anchor_index`).** Uma passagem pelos bytes do log que só faz `json.loads` às linhas que mencionam `section_anchored` / `section_unanchored`, guardada em cache por caminho do log e estendida aos bytes acrescentados desde a última chamada (o log só cresce). Se o log encolheu, ou os últimos 64 bytes lidos mudaram (log reconstruído), lê-se tudo de novo. Só linhas completas contam (um evento a meio de ser escrito ainda não existe), e as linhas em branco não são eventos (como `read_log`). Porquê: não depende de o `Project` em memória ter o log todo (`Project.events()` lê e analisa o ficheiro inteiro a cada chamada) e o custo quente fica abaixo de 1 ms. Medido numa cópia de `projects/alpes` (3118 eventos, 2,3 MB; mediana de 20) [V]: `read_log` inteiro 20,2 ms; índice a frio 4,9 ms; índice quente 0,13 ms; `read_positions` 0,65 ms e `effective_positions` 0,62 ms com os 32 grupos visíveis mostrados; `write_position` 1,4 ms (validação contra os outros 31 + append + fsync). Na cópia os 32 grupos ficaram mostrados (candidato livre ou a primeira posição válida), `check_invariants` limpo, 0 avisos.
- **Uma linha conta** se o grupo existe, é visível (nem todas as peças `same_as`, a regra de `sections_json`), está sem lugar, `log_n` > índice (0-based) do último `section_anchored` / `section_unanchored` desse grupo e `log_n` ≤ número de eventos do log (um `log_n` maior quer dizer que o log foi reconstruído mais curto: a linha conta como inválida). A posição tem de ser inteira, `rot` múltiplo de 90 e todas as células dentro da grelha. **Uma colocada ou um lugar marcado por baixo de uma posição gravada não a invalida na leitura**: é o `sobreposto` derivado do B2 (o grupo nunca salta sozinho).
- **Avisos da leitura** por motivo: `linha_partida` (não é JSON, não é objeto, faltam chaves), `linha_incompleta` (última linha sem fim de linha), `grupo_desconhecido` (também um grupo invisível), `grupo_fixado`, `posicao_invalida`, e `anterior_a_fixacao` (normal, não é anomalia: linhas de antes da última fixação ou solta).
- **Posição efetiva:** linha que conta (`origem: "mesa"`) → posição do último `section_anchored` se o último evento do grupo for `section_unanchored` (`origem: "fixacao"`, Q10 a) → nada (Q3).
- **Validação na escrita** (`check_position`; recusa com `{error, motivo, celula}`, nada escrito): `grupo_desconhecido`, `grupo_fixado`, `rot_invalida`, `fora_da_grelha`, `colocada`, `marcada`, `outro_grupo`. «Marcada» é `Board.occupied` sem peça: um `ocupada_legado` confirmado, que na prática só é o marcado pelo Tiago (as outras fontes sem foto são erro de invariante); «cheia na foto» não bloqueia. «Outro grupo» usa as posições efetivas dos outros grupos, incluindo a de fixação (um grupo solto depois de fixado também ocupa o seu sítio); a posição antiga do próprio grupo nunca bloqueia. As frases não levam o G#### (critério 9).
- **`wlock`:** `write_position(..., *, wlock)` é palavra-chave obrigatória. Com um objeto, verifica que o fio que chama o tem (`SeqLock`: `_owner`; `RLock`: `_is_owned()`; senão `locked()`), e recusa com `motivo: "sem_bloqueio"`; `None` só para quem escreve sozinho sem servidor (testes, um CLI). O `mesa.py` nunca toma o bloqueio.
- **Append:** `open('a')` + `flush` + `os.fsync`, como uma linha de `overrides.jsonl` mas com o fsync. Se a última linha do ficheiro ficou incompleta (queda a meio), a escrita seguinte começa com um fim de linha, para a linha nova ficar legível (a partida conta no aviso). A leitura usa `read_retry`.
- **`mirror`:** as linhas só levam `"mirror": true` quando o grupo está espelhado (hoje nenhum candidato o está); a posição de fixação herda o `mirror` da âncora.
- **Git e cópias:** `overrides.jsonl` é versionado (o `.gitignore` só ignora `pieces/`, `crops/`, `overlays/`, `render/` e `logs/` de cada projeto) e nenhuma ferramenta o nomeia: as que copiam `projects/alpes` usam `shutil.copytree` do projeto inteiro (`tools/diagnostico/gui/desempenho.py`, `p0b_iguais.py`, `f3meio_pose_manual.py`, …), e as cópias leves (`gemeos/r7_gt.py`) também o deixam de fora. O `tests/conftest.py` não copia projetos. O `mesa.jsonl` fica igual: versionado, sem mudanças no `.gitignore` nem nas ferramentas [V, leitura].
- ~~Limite [NT]: um log reconstruído com o mesmo tamanho ou maior muda o significado dos `log_n` antigos; apagar o `mesa.jsonl` depois de reconstruir.~~ *Resolvido no B2 (decisão 3 do Tiago, abaixo): cada linha leva `log_sig`; deixa de haver passo manual.*

## 2026-11-18 — F4 B2: grupos soltos no servidor, «Fixar» e a rotação

Código: `src/grupos.py` (novo), `src/mesa.py` (`log_sig`, `rodado`), `src/server.py` (`/api/grupos*`), `src/montar.py` (contagem), e três parâmetros novos só aditivos: `state.Project.anchor_section(extra=)`, `confirm.confirm(anchor_meta=)`, `consistency._assignments(cell=)`. Testes: `tests/test_grupos.py`, `tests/test_server_grupos.py`, acrescentos em `tests/test_mesa.py`. Commits `bf4aa8d` (parte 1) e o seguinte (parte 2).

**Do Tiago (2026-11-18, ao aprovar o plano):**
1. **`rot_fonte`** vale `tiago` **só** se o «Rodar» foi usado nesse grupo antes de fixar; a confirmação de um clique da Q8 a é um aviso, não uma prova (sem «Rodar», `programa`). *(O campo `rodado` no pedido de fixar foi substituído pela C1, abaixo.)*
2. **Vizinhas que discordam** dão `confianca: "a_confirmar"` e o aviso, para grupos de qualquer tamanho, mesmo com `rot_fonte` tiago. `confirmado` exige `rot_fonte` tiago **ou** vizinhas que confirmam, **e** nenhuma vizinha que discorde.
3. **`log_sig` no `mesa.jsonl`:** sha1 da linha do evento `log_n − 1` (o último evento do log no momento da escrita). Na leitura, uma linha cujo `log_sig` não bate com a linha atual do log nessa posição não conta (motivo `log_reescrito`); uma linha sem `log_sig` também não (motivo `sem_log_sig`). Acaba o passo manual «apagar o `mesa.jsonl` depois de reconstruir o log» (o [NT] do B1 foi retirado acima).

**Correções do orientador ao aprovar (orientador, aceite pelo Tiago):**
- **C1. O `rot_fonte` é decidido pelo servidor, não pelo browser.** Uma escrita do «Rodar» no `mesa.jsonl` leva `rodado: true`; no fixar, `rot_fonte = "tiago"` se houver, para esse grupo, uma linha válida (`log_n`/`log_sig`) com `rodado` depois da última fixação ou soltura, senão `"programa"`. O corpo do pedido de fixar é ignorado. Teste: rodar → um `Gui` novo sobre o mesmo projeto (recarregar) → fixar dá `tiago`. *(Regra «qualquer linha desde a fixação» substituída em 2026-11-18 pela C1 do B4: decide a última linha válida.)*
- **C2. A verificação da rotação no fixar é feita peça a peça,** só nas peças do grupo com vizinha montada fora dele; nunca `consistency.evaluate()` sobre o tabuleiro. O tempo é medido à parte (`verificacao_s`).
- **C3. O fixar recusa** com 409 e o motivo em palavras se o grupo não estiver mostrado (`nao_mostrado`) ou estiver `sobreposto`.

**Decisões minhas (do implementer):**
- **A verificação corre antes de gravar a âncora**, na posição e pose que o grupo vai ter (pose de `render.initial_theta` para uma âncora hipotética: `grupos.group_theta`; `k` por `render.corner_register`), para o resultado entrar no `anchor` do mesmo evento `section_anchored` (o log só acrescenta). Validação [V, cópia de `projects/alpes`]: nas 66 secções fixadas, na própria âncora, o `k` assim calculado é igual ao `k` registado em todas as peças (0 diferenças); veredito 59 `confirmam`, 5 `inconclusivas`, 2 `discordam` (G0028/P0343, o falso alarme confirmado pelo Tiago a 2026-11-16, e G0051/P0615 num bloco de 34 peças: com só as vizinhas de fora do grupo uma rotação de 180° custa menos; o `evaluate` com as vizinhas do próprio bloco não a sinaliza).
- **Quarto valor `inconclusivas`** (por peça e global): a peça encaixa, mas outra atribuição também encaixa (por exemplo uma peça TBTB/BTBT com uma vizinha só) ou a peça não tem 4 cantos. Conta como «sem prova»: não confirma nem discorda. Por peça: `discordam` = um grau de `consistency._grade` (`impossivel` / `melhor_rotacao`); `confirmam` = nenhum lado a falhar e todas as outras atribuições falham; `sem_vizinhas` = nenhuma vizinha montada fora do grupo (não é verificada). Global: `discordam` > `confirmam` > `inconclusivas` > `sem_vizinhas`. O `anchor` leva `rot_fonte`, `vizinhas`, `vizinhas_pecas` e `confianca`.
- **Só o pedido `{rodar: ±90}` escreve `rodado`.** Um «Mover» com outra rotação (por exemplo «Levar para o lugar provável» com a rotação do candidato) não é o Tiago a rodar.
- **«Rodar»** roda em torno do centro da caixa das células do grupo, arredondado para cima a meio; se não couber, «Não cabe aqui rodado: move primeiro.» com o `motivo` da recusa (nunca desliza).
- **Posição inicial (Q3) sem candidato aceitável:** rotação 0 (a do scan), a posição válida cujo centro das células fica mais perto do centro da vista (em células), empate pela linha e depois pela coluna da âncora. «Mostrar» num grupo já mostrado não escreve e devolve onde está.
- **`log_sig`:** sha1 dos bytes da linha sem `\n`/`\r`; log vazio = sha1 de nada. O índice incremental guarda o sha1 de cada evento e passa a comparar também os primeiros 256 bytes do log (uma reconstrução do mesmo tamanho muda o princípio).
- **PNG do grupo:** 96 px por largura de célula, margem transparente de meia célula, peças desenhadas por ordem de célula com «over», sem prioridade de profundidade nem sangria (é uma pré-visualização); LRU de 48 por (grupo, rotação, escala, células + `piece_asset_sig` + cordas de cada peça + `display_params`). As peças vêm de `Gui.ready` (a mesma cache do tabuleiro).
- **Contagem:** `montar.resumo(..., grupos_soltos=)` só acrescenta a chave quando é dada (os testes existentes de `resumo` não mudam); `/api/montar.fora_da_fila.grupos_soltos = {grupos, pecas}`.
- **SSE:** `grupos_changed` em «Mostrar», «Mover», «Fixar» e também no `anchor` / `unanchor` do `/api/confirm` (soltar).

**Medido numa cópia de `projects/alpes`** (`$PPF_SCRATCH/b2`, servidor preparado, ranking dos buracos terminado) [V]:
- Critério 13: `POST …/mover` mediana 5,8 ms (21 pedidos, máx. 6,3 ms); `POST …/fixar` mediana 1,30 s em 8 grupos sem vizinhas (3–8 peças, máx. 1,84 s) e 1,02–1,55 s em 3 grupos com vizinhas montadas.
- Critério 15: PNG do grupo de 8 peças (G0080) a frio (processo novo, módulos importados, caches vazias, ficheiros na cache do sistema) 0,36–0,40 s, mediana 0,38 s (5 processos); pico de memória a mais 43,5 MB (`tracemalloc`, 3 processos); quente 0,5–1,2 ms. A 1.ª medição tinha o `tracemalloc` ligado durante o tempo (0,93–1,28 s): descartada para o tempo.
- Verificação peça a peça: 0,2–0,3 ms sem vizinhas; 0,7–112 ms com vizinhas (3 fixações); sozinha nos candidatos dos 32 grupos soltos, mediana 0,1 ms, máx. 255 ms (G0084, 2 peças verificadas).
- Nos candidatos 1 dos 32 grupos soltos (de 2026-11-02), 10 têm vizinha montada fora do grupo: 9 `discordam` e 1 `confirmam` (G0049). Não verificado se esses lugares estão errados ou só desatualizados [NT].

## 2026-11-18 — F4 B2b: um só critério de rotação e lugar provável válido

Origem: o diagnóstico B2½ (`docs/diagnostico/gui/F4_ROTACAO.md`, guião `tools/diagnostico/gui/f4_rotacao.py`). Código: `src/consistency.py` (`grade_at`), `src/grupos.py` (`rotation_check`, `likely_place`, `aviso_discordam`), `src/server.py` (`_grupo_row`, `grupo_fixar`). Testes: `tests/test_grupos_criterio.py` (novo, 15 testes, os 15 falhavam antes do código), `tests/test_server_grupos.py` (3 testes adaptados, abaixo). Medição: `tools/diagnostico/gui/f4_lugar.py`.

**Do Tiago (2026-11-18):**
1. **Um só critério de rotação.**
   - Uma função pura avalia uma peça numa célula e numa rotação, também hipotéticas: `consistency.grade_at`.
   - O `evaluate` (as Suspeitas) chama-a e fica igual.
   - O «Fixar» de um grupo chama-a só com os membros que o «Fixar» põe no tabuleiro: sem re-scans `same_as` e sem peças já colocadas.
   - As vizinhas de dentro do grupo contam e a regra «explicada» aplica-se.
   - O B2 fica só com a camada confirmam / inconclusivas / discordam por cima.
   - Posição inválida → recusa antes de avaliar.
   - O aviso nomeia a peça que discorda (saco · nº), não o grupo.
2. **`lugar_provavel` em `GET /api/grupos`:**
   - só candidatos válidos agora, com a margem recalculada entre os válidos e ≥ `margin_min`;
   - nenhum lugar se algum membro der `impossivel` em todas as rotações;
   - a imagem só desempata.
   - **Backlog (n = 1, não implementado):** a regra «é um re-scan» (membro a ≲ 1 mm do ocupante: P0615–P0041 a 0,81 mm; G0049 P0573–P0501 a 1,27 mm fica no meio; peças diferentes a 1,96–4,95 mm).
3. **Testes primeiro.** Os testes pedidos: um re-scan num grupo não é avaliado; um lugar ocupado nunca dá «confirmam»; o lugar provável é omitido nos casos equivalentes a G0093, G0094, G0095, G0096 e G0098; o `evaluate` fica inalterado nas Suspeitas.

**Decisões minhas (do implementer):**
- **`grade_at(project, pid, cell, k0, mounted, k_of, memo=None)`** devolve `{k0, res, grau, k_alt, explicada}`.
  - `mounted` = `{célula: peça}` do tabuleiro a testar, real ou hipotético.
  - `k_of(q)` = a atribuição cíclica de cada peça.
  - A regra «explicada» avalia cada vizinha do conflito T↔T / B↔B na célula dela em `mounted`.
  - `memo` partilha as notas de uma passagem.
  - `consistency._assignments` aceita `kmap` como dict ou como função.
- **«confirmam» precisa de pelo menos uma vizinha de fora do grupo.**
  - As peças do próprio grupo podem fazer uma peça discordar, mas não confirmam onde o grupo está.
  - Uma peça só com vizinhas do grupo e nada contra fica `sem_vizinhas`.
  - Sem isto, um grupo de 2 peças no meio do nada dava `confirmado`.
- **Membros fora da verificação** vão para `nao_avaliadas` com o motivo `re_scan`, `ja_colocada` ou `celula_ocupada`.
  - Também não contam como vizinhas.
  - Uma peça já colocada conta como vizinha, mas na célula onde está.
- **Recusa antes de avaliar:** `rotation_check` devolve a recusa de `mesa.check_position` (`{error, motivo, celula}`). No «Fixar» fica `motivo: "sobreposto"`, como a recusa C3 que já corria antes.
- **Aviso:** `«Saco 4 · nº 3: as peças ao lado dizem outra rotação.»`, várias peças separadas por vírgulas.
  - Uma peça sem saco (as do legado, que hoje são todas as peças dos grupos soltos) aparece como «Peça P0905».
  - [NT] O Tiago diz se prefere outra forma para essas.
- **Veto «impossível em todas as rotações»:**
  - Aplica-se quando o membro impossível aparece num candidato válido antes do lugar, pela ordem do solve. Aí a imagem pôs o grupo onde ele não pode estar, e não há lugar.
  - Depois do lugar, esse candidato só sai das alternativas.
  - A leitura literal (veto em qualquer candidato válido) dá os mesmos números na medição: 4 e 5 lugares.
  - Um candidato válido com `discordam` mas com rotação alternativa (G0098) só é retirado.
- **Margem recalculada:** só se veem os 3 candidatos guardados, e eles não estão por ordem de score (G0092: 1,88 guardada contra 2,02 entre os guardados).
  - **Lugar = candidato 1 do solve:** a margem guardada mantém-se, porque foi medida sobre todas as colocações e tirar alternativas só a sobe.
  - **Exceção:** se a alternativa que a definiu é um candidato guardado agora retirado (razão de scores igual à margem a ±`MARGIN_ROUND` = 0,002), vale a margem entre os guardados que ficam.
  - **Lugar = candidato posterior:** a margem entre os guardados que ficam.
  - **Sem alternativa distinta** (`legacy.DISTINCT_CELLS`): não há margem, logo não há lugar.
- **«A imagem só desempata» (a minha leitura).** A forma decide quais candidatos podem ser: válidos, sem `discordam`, com o veto. A imagem só ordena os que ficam e tem de ter a margem. Nenhum candidato com vizinhas que discordam passa por ter menos ΔE.
- **Resposta:** `lugar_provavel` acrescenta `candidato` (1–3) e `vizinhas`; o «Fixar» devolve `nao_avaliadas`.
- **Testes existentes alterados (3, em `tests/test_server_grupos.py`):**
  - `test_fixar_rot_fonte_and_neighbours` e `test_fixar_after_reload_keeps_rot_fonte_tiago`: um candidato que a vizinha contradiz já não é lugar provável, por isso o «Mostrar» já não o põe lá. Os testes levam o grupo ao candidato com um «Mover» com rotação, que não conta como «Rodar».
  - `test_fixar_only_checks_pieces_with_an_outside_neighbour` passa a `test_fixar_grades_every_piece_it_places`, pela decisão 1 do Tiago.
- **Backlog:** `state.anchor_section` põe no tabuleiro um membro `em_seccao` `same_as` cuja célula esteja livre. A verificação já não o avalia. Hoje há 0 casos (73 membros dos 32 grupos soltos, nenhum `same_as`).

**Medido numa cópia de `projects/alpes`** [V]:
- **Suspeitas 18 = 18:** lista, resumo e falsos alarmes iguais item a item.
- **Teste de esforço:** em 5 tabuleiros perturbados (80 peças rodadas em cada um), o `evaluate` de `HEAD` e o novo dão itens e resumo iguais (600 itens, 474 `explicadas`).
- **Lugar provável dos 32 grupos soltos:** 6 → 4 com os candidatos guardados (saem G0095 e G0096, sobre P1064).
- **Recalculando os candidatos com o tabuleiro de hoje:** 5 (G0071, G0080, G0084, G0088, G0092), todos `sem_vizinhas`. Detalhe em `F4_ROTACAO.md` §5.
- **Custo:** `GET /api/grupos` 60 ms quente.

## 2026-11-18 — F4 B4: a GUI nova dos grupos, decisões do Tiago, correções e etapa 1 (desenho e lista)

Plano aprovado (fora do repositório, na pasta de planos do utilizador): `.claude/plans/agente-implementer-skills-graphify-logical-summit.md`. O B4 faz-se em 3 etapas, cada uma com um commit e uma paragem para revisão do implementer: (1) desenho e lista, (2) mover e rodar, (3) fixar e soltar. Código da etapa 1: `src/web/novo/grupos.js` (novo), `index.html`, `novo.js`, `novo.css`, ponto 1 em `src/server.py` / `src/grupos.py`; testes `tests/test_gui_novo_f4.py` (13, os 13 falhavam antes do código) e `tests/test_server_grupos.py` (1 novo).

**Do Tiago (2026-11-18):**
1. **Lugar provável só em zonas calibradas.** O `lugar_provavel` de `GET /api/grupos` só se serve quando todas as células do lugar estão numa zona de `image_zones` com `dE_p90` calibrado (`profile.zone_of`; hoje só o céu). Nas outras zonas o painel diz «Ainda sem lugar provável fiável» e não mostra «Levar para o lugar provável». É um filtro sobre o que se serve, não mexe no critério de rotação nem na margem. Feito na etapa 1 (`grupos.place_calibrated`, chamada por `Gui._grupo_row`).
2. **O aviso de rotação depois de fixar não nomeia a peça.** Marca na imagem do grupo a(s) peça(s) que discordam com contorno âmbar e diz «Esta peça diz outra rotação». Na GUI nova não aparece nenhum `P####`, `G####` nem «âncora» (ESPEC §6). Os ids das peças que discordam vêm na resposta do «Fixar» e a GUI usa-os só para desenhar, nunca como texto. (Etapa 3; substitui o aviso «Peça P####» da B2b.)
3. **Os candidatos não são recalculados.** Fica no backlog: o solver tem de excluir as células colocadas pelo log.

**Correções ao aprovar:**
- **C1 (orientador, aceite pelo Tiago): o `rodado` passa a ser estado de cada linha do `mesa.jsonl`.** «Rodar» grava `rodado: true`; «Mover» copia o `rodado` da última linha válida; desfazer um «Rodar» repõe o valor anterior; no «Fixar», `rot_fonte = "tiago"` só se a **última** linha válida tiver `rodado: true`. **Feito pelo implementer no início da etapa 2** (commit «grupos: rodado como estado da linha do mesa.jsonl», decisões abaixo).
- **C2 (Tiago): «Mostrar no tabuleiro» não entra no desfazer.** Critério 3 de `docs/gui/redesenho/F4_PLANO.md` corrigido. Um «esconder» fica no backlog.

**Decisões minhas (do helper), etapa 1:**
- **Onde fica o filtro da decisão 1: em `Gui._grupo_row`, não em `likely_place`.** `initial_position` («Mostrar no tabuleiro», Q3) também chama `likely_place`; filtrar lá mudaria a posição inicial, que o plano não pediu. A condição: se o perfil não tem zonas com `rows` (`has_zone_rows()` falso, como o perfil sintético dos testes), nada se filtra; com zonas, **todas** as células do lugar têm de estar em zonas com `dE_p90` não nulo.
- **Sem gancho novo em `board.js` nesta etapa.** A camada `#lyr-grupos` desenha-se em `novo.js`/`grupos.js` na `viewBox` do tabuleiro; o toque numa célula de um grupo passa por `S.onBoardTap` (`grupoEm`). O gancho só se discute na etapa 2 (Ctrl+arrastar).
- **O comutador «Peça a peça · N | Grupos soltos · N»** é um grupo de dois botões em `#vista-sw`, no topo do painel (fora de `#tab-montar`, por isso não se redesenha com ele), só visível no separador Montar; «Grupos soltos» ativo a violeta, «Peça a peça» a âmbar. A vista «grupos» substitui o conteúdo de `#tab-montar` (lista, painel do grupo ou o vazio «Não há grupos soltos.»); tocar num alvo ou num lugar do tabuleiro volta à vista «peça a peça».
- **O grupo «escolhido» só existe na vista «Grupos soltos»** (Q1 b): voltar à vista «peça a peça» deixa todos os grupos mostrados com o contorno ténue. Tocar numa célula de um grupo mostrado escolhe-o (um alvo de sugestão por cima do grupo ganha o toque, como pede o plano).
- **A sombra do grupo escolhido são as células deslocadas, não um `filter`.** Um `drop-shadow` em SVG mede-se em unidades da `viewBox` (células), não em píxeis.
- **Peças do grupo sem saco** (as do legado, todas hoje) escrevem-se «Sem saco · peça N» (N = ordem no grupo); com saco, «Saco 4 · 3». Os chips não são botões (não há para onde ir numa peça solta). [NT] O Tiago diz se prefere outra forma.
- **«Levar para o lugar provável»** está ligado ao `POST …/mover` existente (mostra primeiro o grupo se ainda não estava) para o botão não ficar morto; **ainda não tem desfazer**, que entra na etapa 2 com o resto dos gestos.
- **«N em grupos soltos» no topo** lê `n_pecas` de `GET /api/grupos` (não de `/api/montar`) e só aparece com N > 0; a legenda do grupo solto só quando há algum grupo no tabuleiro.
- **`/api/grupos` recarrega-se** no arranque, em `grupos_changed` e (sem esperar) depois de cada `board_changed`, uma de cada vez (um pedido a meio repete-se uma vez). [NT] custo no projeto real com 32 grupos não medido nesta etapa (o critério 13 do B5 mede o `mover`, não a recarga).

**Backlog (novo):** o solver dos candidatos tem de excluir as células colocadas pelo log (decisão 3); um «esconder» do grupo (C2).

## 2026-11-18 — F4 B4: revisão da etapa 1 e C1 (`rodado` como estado da linha do `mesa.jsonl`)

**Decisões minhas (do implementer):**
- **Quem copia o `rodado`: `mesa.write_position`, não o browser.** `rodado=None` (omissão) = «Mover»: copia o `rodado` da posição efetiva do grupo (a última linha válida; `false` depois de fixar/soltar ou num grupo nunca mostrado); `True` = «Rodar»; `False` explícito. A cópia faz-se dentro da mesma validação, debaixo do `wlock` do chamador. Só se escreve `rodado: true`; uma linha sem a chave (ou com outro valor) vale «não rodado». No «Fixar», `rot_fonte = "tiago"` só se a **última** linha válida tiver `rodado: true`.
- **Como chega o desfazer: um «Mover» inverso com `rodado` explícito, sem campo `desfazer`.** `POST /api/grupos/{gid}/mover` aceita `rodado` (bool; outro tipo = 400 `pedido_invalido`; ignorado num `rodar`, que é sempre `true`) e a resposta de qualquer «Mover»/«Rodar» traz `anterior = {l0, c0, rot, mirror, rodado}` (a posição efetiva antes da escrita, lida debaixo do bloqueio). O desfazer da GUI manda `mover {l0, c0, rot, rodado}` com o `anterior`; se o lugar antigo deixou de ser válido, é recusado com a frase de sempre. É uma linha nova no `mesa.jsonl` (só acrescentar), não se apaga nada.
- **«Levar para o lugar provável» (revisão da etapa 1, ponto 3):** num grupo já mostrado é um «Mover» com `rodado: false` (a rotação é a do candidato do solve, logo `programa`) e desfaz-se como qualquer «Mover» (pelo `anterior`). Num grupo ainda não mostrado basta o «Mostrar»: a posição inicial (Q3) é o candidato 1 quando tem margem e é válido, e o lugar provável servido é sempre esse mesmo candidato, por isso o «Mover» a seguir é redundante; esse caso não se desfaz (C2). Fica para o helper na etapa 2.
- **Linhas antigas (B2):** um «Mover» escrito antes desta mudança não levava `rodado`; com a regra nova, «rodar → mover (antigo) → fixar» dá `programa`. Aceite: no projeto real não há `mesa.jsonl`.

**Achados da revisão da etapa 1** (`8f50e28`), para o helper e o Tiago:
- O filtro da decisão 1 está certo (todas as células do lugar numa zona com `dE_p90`; sem zonas com `rows` não filtra). Numa cópia de `projects/alpes`: os 4 lugares prováveis do B2b (G0071, G0080, G0085, G0088) estão todos na fila 17 (montanha), **0 de 4 sobrevivem**; hoje «Levar para o lugar provável» nunca aparece.
- **Incoerência por decidir (Tiago):** o «Mostrar» (Q3) continua a pôr o grupo no candidato 1 sem filtro de zona; na cópia G0071, G0080 e G0085 aparecem exatamente no lugar que o painel diz não ser fiável. Proposta: aplicar `place_calibrated` também em `initial_position` (cai para «perto da vista»).
- `GET /api/grupos` na cópia com os 32 grupos mostrados: 59–75 ms quente (≈ 90 % em `likely_place` → `rotation_check`), 17 kB; recarregar a cada `board_changed` é aceitável (uma leitura por escrita do Tiago, sem bloqueio).

## 2026-11-18 — F4 B4, correção 1b: o «Mostrar» só usa o lugar provável em zona calibrada

**Decisão do Tiago:** o «Mostrar no tabuleiro» aplica o mesmo filtro de zona que o lugar provável. `grupos.initial_position` usa o lugar provável (`likely_place`) só se `place_calibrated` o deixar (todas as células numa zona com `dE_p90`; perfil sem zonas com `rows` não filtra); senão vale a posição válida mais perto do centro da vista (`origem: "perto_da_vista"`). Resolve a incoerência da revisão da etapa 1: na cópia de `projects/alpes`, G0071, G0080 e G0085 deixavam de cair no lugar que o painel diz «Ainda sem lugar provável fiável». Teste: `tests/test_server_grupos.py::test_mostrar_uses_the_candidate_only_in_calibrated_zones`.

## 2026-11-18 — Testes F2f instáveis na suite completa: handler de rota de um contexto já fechado

**Causa:** em `tests/test_gui_novo_f2f.py` o `handle` de `/api/montar` faz `route.fetch()`. A recarga que o SSE `holes_changed` pede (≈ 1,3 s depois de abrir, mais tarde com a suite carregada) pode estar a meio desse `fetch` quando o teste fecha o contexto; o Playwright levanta então «Route.fetch: Request context disposed» no handler e entrega o erro na chamada seguinte, ou seja no `_abrir` do teste SEGUINTE (`Browser.new_context` / `BrowserContext.new_page`). Por isso falhavam testes diferentes (os que vêm depois de um teste curto), e nunca a asserção do próprio teste. Reprodução: `/api/montar` atrasado 0,3–0,6 s → 6 de 6 corridas do ficheiro com 1–3 falhas (13 em 72, entre elas `limiar…[vp0]` e `toque_num_alvo_tenue…`).
**Correção (só no teste):** `_fechar(ctx)` faz `page.unroute_all(behavior="ignoreErrors")` antes de `ctx.close()`. Depois: 0 falhas em 6 corridas iguais (72/72). O código da GUI não muda. `tests/test_gui_novo_p0.py` tem o mesmo padrão (`route.fetch` no handler), sem falhas registadas; não mexido.

## 2026-11-19 — F4 B4, etapas 2 e 3 (mover, rodar, fixar, soltar) e correções M1–M4 e B1–B2 da revisão

Código: `src/web/novo/grupos.js` (+ linhas em `novo.js` e `novo.css`); `board.js`, servidor e GUI antiga sem alterações. Commits: `5a8c598` (etapa 2), `99d6c9c` (correções M1–M4) e o desta etapa. Testes: `tests/test_gui_novo_f4.py` (40 em Chromium) e 1 novo em `tests/test_server_grupos.py` («rodar → desfazer → fixar» dá `programa`).

**Etapa 2 (decisões do helper, revistas pelo implementer):**
- **O arrasto não precisa de gancho no `board.js`:** um `pointerdown` em captura na janela (`initArrasto`) para a propagação quando o ponteiro cai num grupo mostrado (Ctrl+rato; ou qualquer ponteiro no «Mover»); como o ponteiro nunca entra no mapa do `board.js`, o pan não arranca. Um 2.º dedo (não primário) e um gesto do `board.js` em curso (`S.gesto`) nunca são intercetados (M2).
- **Validação no cliente antes de escrever** (fora da grelha, `colocada`, marcada pelo Tiago, outro grupo; «cheia na foto» passa): uma posição inválida volta atrás sem POST, com a frase do servidor. O servidor valida de novo.
- **«Mover» … «Feito»:** o deslocamento fica pendente (`S.mover`) e só o «Feito» grava (um POST). Cancelar, Escape, voltar à lista ou trocar de grupo repõem a posição sem POST.
- **Desfazer de mover/rodar:** `mover` inverso com a `anterior` da resposta e o `rodado` explícito dela (C1); «Mostrar» continua fora (C2). «Levar para o lugar provável» manda `rodado: false` e desfaz-se igual. «Ver no tabuleiro» num grupo já mostrado só faz `showCell`.
- **M1–M4 (revisão):** Escape ou recarga a meio de um arrasto no «Mover» não dão erro; um `pointerup` perdido já não mata o tabuleiro (`lostpointercapture` = cancelamento; um dedo primário novo repõe o estado); com `S.busy` o arrasto não arranca e, se começar a gravar a meio, repõe e avisa.

**Etapa 3 (decisões do helper):**
- **«Fixar aqui»** na linha do painel, desligado com `sobreposto` (a razão é a frase já mostrada); a confirmação de um clique (Q8 a) é um bloco no painel («Fixar o grupo de N peças aqui? Confirma na mesa que está nesta rotação.» · Fixar / Cancelar; Escape cancela). O corpo do `POST …/fixar` é vazio.
- **Aviso depois de fixar (Q9 c, decisão 2 do Tiago):** cartão no topo da lista com «Grupo de N peças fixado.», «As peças ao lado dizem outra rotação.» e «Esta peça diz outra rotação: está marcada a âmbar no tabuleiro.» (plural se forem várias), a rotação «confirmada» ou «ainda por confirmar» em palavras simples, «Desfazer» (= `unanchor` do `/api/confirm`) e «Está bem». As células a contornar a âmbar saem de `vizinhas_pecas` da resposta + a ordem de `g.pecas` = `g.footprint` (ids nunca vão para o texto). O cartão substitui a faixa de desfazer (não há dois «Desfazer»); sem cartão (ou «Está bem») o desfazer fica na faixa e no Ctrl+Z.
- **Soltar (Q10 a):** é o «Tirar o grupo inteiro do lugar» do painel da peça (F2, já existia); o servidor deixa o grupo onde estava fixado e `grupos_changed` desenha-o como solto. Corrigi o plural «1 peças» nesse painel («1 peça»).
- **B1:** um `loadGrupos` a meio de um Ctrl+arrastar mantém o deslocamento (`pendente` lê o `arrasto` em curso).
- **B2:** o encaixe é pela célula debaixo do ponteiro (a de agora menos a do `pointerdown`), não um arredondamento em píxeis; sair e voltar à célula de origem não faz POST.
- **Alvo das sugestões por cima do grupo:** já era assim (`#lyr-grupos` antes de `#lyr-seguinte` e `#lyr-alvo`); coberto por teste.
- **Capturas:** `docs/gui/screenshots/redesenho/F4_depois_{lista,grupo_mostrado,mover_ativo,confirmacao_fixar,fixado_cartao,aviso_ambar,fixado_tirar_grupo}_{1366,390}.png`, numa cópia de `projects/alpes` (32 grupos; aviso âmbar com G0033, a única peça que discorda entre as que tentei).

**Para o Tiago / B5:** o painel da peça (F2) mostra o `P####` (`#p-pid`), o que a ESPEC §6 não deixa; não é do B4. Medição de desempenho (critérios 11–15) e igualdade byte a byte ficam para o B5. [NT] iPhone real, Firefox/Safari e fixar fisicamente ≥ 3 grupos.

## 2026-11-19 — Desfazer o «Fixar» e o «Tirar o grupo inteiro do lugar» (M3, M4 da revisão do B4; decisões do Tiago)

Da revisão de `99d6c9c` e `72c4283` pelo implementer. Os dois achados vieram da verificação ponta a ponta numa cópia de `projects/alpes` no scratchpad, com o G0072 e o G0083.

- **M4 (decisão do Tiago): o desfazer do «Fixar» é a inversa completa.** Se a fixação teve `rot_fonte: tiago`, a inversa é `unanchor` e depois um «Mover» para a mesma posição e rotação com `rodado: true`. Assim o grupo fica solto onde estava, com o `rodado` do Tiago, e voltar a fixar dá outra vez `tiago`/`confirmado`. Antes o `unanchor` sozinho deixava `rodado: false` (regra C1), e voltar a fixar dava `programa`/`a_confirmar`. **É uma exceção explícita à C1**, que continua a valer para tudo o resto (o `rodado` volta a `false` depois de uma fixação ou soltura). Sem «Rodar» (`rot_fonte: programa`), a inversa continua a ser só o `unanchor`. Está em `src/web/novo/grupos.js` (`fixarGrupo`); o servidor não mudou.
- **M3 (decisão do Tiago, corrigido já no servidor, fora do âmbito do B4): um `anchor` do `/api/confirm` com `desfaz: true` repõe a meta da âncora que o último `section_unanchored` desse grupo tirou** (`confianca`, `rot_fonte`, `vizinhas`, `vizinhas_pecas`), só quando a célula, o rot e o mirror batem certo e o último evento de âncora do grupo é esse `unanchor`. Caso contrário a âncora fica com o valor por omissão de uma âncora manual (`confirmado`, sem `rot_fonte`). Antes, desfazer «Tirar o grupo inteiro do lugar» voltava a fixar sempre com `confianca: confirmado`: um grupo «a confirmar» passava a confirmado sem ninguém o decidir. Implementado em `src/server.py` (`undo_anchor_meta`, função pura sobre os eventos). A inversa da GUI nova (`src/web/novo/novo.js`, painel da peça) passa a mandar `desfaz: true`. O `fonte` da âncora reposta continua a ser `manual`.
- Testes: `tests/test_server_grupos.py` (soltar → desfazer repõe `a_confirmar`/`programa`/`vizinhas`; noutra célula, noutro rot ou sem `desfaz` não repõe; a sequência da inversa M4 volta a dar `tiago`) e `tests/test_gui_novo_f4.py` (as inversas que o browser manda em M3 e M4).

## 2026-11-19 — F4 B4, correções da revisão da etapa 3 (A1, A1b, M1, M2, M5, B2, B3)

- **M2, decisão do Tiago (2026-11-19): «âmbar com outro traço».** O contorno do aviso de rotação mantém o âmbar mas deixa de ser igual ao do alvo (cheio, 3 px): traço-ponto grosso (4 px, `10 3 2 3`), distinto também do tracejado violeta do «Lugar provável». Etiqueta «outra rotação» por cima da célula (escondida abaixo de 9 px de texto, como a dos alvos) e uma entrada na legenda («Peça que diz outra rotação») só enquanto o aviso se vê. O texto «marcada a âmbar» mantém-se.
- **A1:** o `gid` fica em `S.fixado` e no `S.undo` do fixar; o «Desfazer» do cartão só existe se o último desfazer for o deste fixar, e outra escrita que substitua o `S.undo` (`gravarGrupo`, `act`, `actPainel`, «Pôr à mão») apaga o cartão. **A1b:** com `S.busy` o botão do cartão fica desligado (antes o clique perdia-se em silêncio).
- **M1:** o aviso (contorno, etiqueta, legenda) só se desenha na vista «Grupos soltos»; se o grupo reaparece entre os soltos (solto por outro caminho) o cartão e o contorno acabam. **B2:** com `discordam` e nenhuma célula mapeada o cartão não diz «marcada a âmbar».
- **M5:** «Rodar à esquerda» / «Rodar à direita» com texto; «Mover» numa linha inteira e os dois «Rodar» lado a lado (a 390 px cabem numa linha).
- **B3 (testes):** o 409 do fixar na GUI, o âmbar só na célula da peça que discorda num grupo rodado de duas peças; removido `test_fixar_after_undoing_a_rodar_gives_programa` (duplicava `test_rodar_then_undo_then_fixar_is_programa`).

## 2026-11-19 — Testes instáveis na suite completa: p0 (feito), superseded (causa provada), outros dois (não provados)

**Contexto:** três testes falharam uma vez cada na suite completa e passam sozinhos: `test_gui_novo_f2.py::test_phone_layout_panels` (asserção `#pm-grade button`), `test_gui_contorno.py::test_contour_overlay_layout[911-512]` (GUI antiga) e `test_server.py::test_superseded_detail_request_is_dropped_before_composing` (`409 == 200`). Em 2026-11-19 a suite completa deu ainda 2 falhas noutros testes (`test_gui_novo_f4.py::test_desfazer_fixar_pela_faixa_e_ctrl_z`, `test_gui_verificar_repete.py::test_nao_verificado_repete_e_mostra_o_veredicto`), ambos a passar sozinhos e com o seu ficheiro (57 passed); sem causa investigada.

**a. `tests/test_gui_novo_p0.py`:** o mesmo padrão do `5cb3843`: `_fechar(ctx)` (importado de `test_gui_novo_f2f`) em vez de `pg.close()`/`ctx.close()`, para desligar as rotas (`unroute_all(behavior="ignoreErrors")`) antes de fechar. Este ficheiro tem `route.fetch()` no handler de `/api/montar`. Preventivo: não houve falha registada neste ficheiro; 15/15 depois.

**b1. `test_superseded_detail_request_is_dropped_before_composing`: causa provada [V].** O teste ordenava os pedidos com `time.sleep(0.1)` entre os arranques das threads; cada thread cria `TestClient(create_app(gui))` antes de pedir. Com a máquina carregada a thread do seq 1 chega ao servidor depois de o seq 2 ter registado (`_detail_seq`), e o seq 1 é descartado como ultrapassado (409 onde se espera 200). Reprodução: atraso forçado de 0,15 s e de 0,35 s no arranque do seq 1 (cópia temporária do teste): 0 atraso passa, 0,15 s e 0,35 s falham com `assert (409 == 200)`. Correção (só no teste): em vez do `sleep(0.1)`, esperar que o servidor tenha registado o seq (`gui._detail_seq["a"] >= seq`) antes de lançar o seguinte. Depois, com os mesmos atrasos (0, 0,15, 0,35, 1,0 s): 4 de 4 passam; 3 corridas normais passam. O código do servidor não muda.

**b2. `test_phone_layout_panels`: não provado.** Tentei: atraso de 0,5 s e 1,5 s em `piece_png`, `lots_json`, `montar_json` e nos três juntos (instância do `Gui`, como o `_slow_verify`), e 6 corridas em paralelo (carga de CPU). Todas passaram (≈ 4–9 s). Hipóteses por confirmar: o `bounding_box` apanhado a meio da transição de 180 ms do painel (F2e) ou de uma recarga do SSE. Nada alterado.

**b3. `test_contour_overlay_layout[911-512]` (GUI antiga): não provado.** Tentei: atraso de 0,6 s e 2 s em `contour_json`, `contour_png`, `contour_solve`/`contour_preview` e nos quatro juntos, nos viewports 911×512 e 1366×768. Todas passaram. Nada alterado.

## 2026-11-19 — F4 B5: medição e fecho do lado do código (critérios 11–15)

Base `a57aa41` contra `cc68ad4` (`git worktree` no scratchpad, removido no fim), numa cópia de `projects/alpes` (log 3118 eventos, 32 grupos soltos com 73 peças; nunca o projeto real), máquina sem outro agente na árvore. Guiões novos em `tools/diagnostico/gui/`: `f4_iguais.py` (11), `f4_ic.py` (IC do 12 sobre os pares de `pa_pares.py`), `f4_medir.py` (13 e 15), `f4_arrasto.py` (14, promovido do guião do helper do B4); capturas `tools/gui/f4_capturas.py`.

- **11 [V] iguais byte a byte.** Com 32 grupos mostrados e 10 «Mover» com êxito no maior grupo (G0080, 8 peças): o `log.jsonl`, o `render/placements.json` (bytes e `mtime_ns`, logo `render_version()`), o `versao` do `/api/status`, o `/api/board.jpg` inteiro (ppc 60) e as regiões céu, vale, relva e a caixa por onde o grupo andou (ppc 100 e 40) ficam iguais no mesmo servidor, num servidor reiniciado e no `cc68ad4` sem grupos; 0 `board_changed` durante os «Mostrar»/«Mover».
  - **Achado, anterior à F4 (decisão minha: não é uma diferença da F4):** cada arranque do servidor lê `render/gui/board_60.jpg`, descodifica-o e grava-o re-codificado (`Gui._base`), por isso um reinício sozinho muda as bytes do tabuleiro inteiro (perda por geração, 0,002–0,003 níveis de diferença média por arranque). O `cc68ad4` dá exatamente as mesmas bytes geração a geração (b971176100 → aee780c176 → d87ed49976 nos dois códigos). O guião repõe esse ficheiro antes de cada reinício. **Backlog:** não regravar a cache do disco quando o tabuleiro vem dela sem mudanças.
- **12 [V] passa.** 10 pares alternados `cc68ad4 | a57aa41` (`pa_pares.py`, a mesma base dos dois lados). «Perto» 0,311 → 0,301 s, diferença média −0,011 s, IC 95 % t [−0,034, +0,012], bootstrap [−0,030, +0,008]. «1.º salto» 3,78 → 2,81 s, −0,816 s, t [−1,112, −0,520], bootstrap [−1,046, −0,567]. Sem diferença: «longe», cartão seguinte, POST, salto a frio, região fria por HTTP; pico de memória +3 MB.
  - **Mas a abertura da página ficou mais lenta [V]:** `abrir_s` (até `data-ready` e o raster) 0,72 → 2,26 s, +1,43 s, IC t [+1,03, +1,83]. O `loadAll` da GUI nova espera agora pelo `/api/grupos` (0,24 s a frio sozinho, mais com o ranking dos buracos a correr ao abrir). O 1.º salto mais rápido é em parte o mesmo tempo mudado de sítio: abrir + 1.º salto 4,39 → 5,13 s, +0,61 s, IC t [+0,45, +0,77], bootstrap [+0,48, +0,74]. O critério 12 não mede a abertura; fica para o Tiago decidir (não se otimizou: regra da PARAGEM). Proposta: não esperar pelo `/api/grupos` para o `data-ready`.
- **13 [V].** `POST …/mover` mediana 23 ms (21 pedidos, máx. 36 ms, HTTP do cliente incluído; alvo 0,3 s). `POST …/fixar` mediana 1,25 s nos 31 grupos que se podiam fixar (máx. 2,28 s, G0049, a 1.ª fixação depois do arranque; G0084 saltado por estar `sobreposto`), com vizinhas 1,43 s (n = 4, máx. 1,75 s); alvo 2,0 s na mediana. Cada fixação desfeita com `unanchor`.
- **14 [V].** 60 passos grandes, 32 grupos mostrados e desenhados, 3 corridas, Chromium headless 1366 × 768: máx. 16,8 ms, p95 16,7–16,8 ms, 0 frames > 25 ms.
- **15 [V], com pouca folga.** PNG do G0080 (8 peças) a frio 0,474–0,488 s, mediana 0,477 s (5 processos; alvo 0,5); quente 0,5 ms; pico de memória a mais 47,6 MB (`tracemalloc`, 3 processos; alvo 50). No B2 tinham dado 0,38 s e 43,5 MB com outro guião (não guardado); não investigado.
- **Achado de texto [V nas capturas]:** o Montar da GUI nova ainda diz «32 grupos sem lugar: ver na interface completa» (texto da F1c), apesar de os grupos já estarem no separador «Grupos soltos». Para o helper.
- **Capturas:** `docs/gui/screenshots/redesenho/F4_{antes,depois}_{montar,tirar_grupo}_{1366,390}.png` (o «antes» é do `cc68ad4`); as do B4 ficam.

## 2026-11-24 — Abertura da GUI nova: todas as fases medem a abertura; pronto = detalhe inicial utilizável

**Regra (decisão minha, a seguir à F4 B5):** daqui em diante todas as fases que mexem na GUI nova medem também a abertura de `/novo/`, e o «pronto» é o **detalhe inicial utilizável**: `data-ready`, raster da versão carregado, sem ecrã de preparação nem erro, tratadores ligados e, se o tabuleiro pediu um detalhe, esse detalhe decodificado e visível (`PRONTO_JS` em `tools/diagnostico/gui/desempenho.py`, medido dentro do browser desde o navigationStart, sem marcas na página, igual em qualquer commit; `abrir_prova.py` prova que não dispara cedo). Métrica do critério: **abrir + 1.º salto** (céu 5,30), porque mudar tempo da abertura para o 1.º salto não pode contar como ganho.

- **A regressão existia [V].** Com este instrumento, `cc68ad4` → `ecc9444` (o `loadAll` esperava pelo `/api/grupos`): abertura +0,861 s, IC 95 % t [+0,559, +1,162] (10 voltas, `docs/diagnostico/gui/abertura-f4/tres.json`).
- **1.ª correção «abrir sem esperar pelos grupos» [F no critério].** O `/api/grupos` sai do `loadAll` e carrega em fundo depois do «pronto» (`loadGruposFundo`; a contagem do topo e do comutador vem do `/api/montar` até lá; «Grupos soltos» pede-os logo). A abertura voltou (1,508 ± 0,105 s contra 1,438 ± 0,120), mas o 1.º salto passou de 0,916 para 1,258 s: abrir + 1.º salto +0,412 s, IC t [+0,253, +0,571], acima do limite +0,10 s.
- **Causa do salto lento [V].** O `loadGruposFundo` dispara logo que o detalhe inicial aparece, ou seja ≈ 65 ms depois de o salto pedir a sua região; o `/api/grupos` (0,23–0,84 s no servidor) corre em Python ao mesmo tempo que a composição da região e tira-lhe o GIL: região do salto 0,83–0,87 s no servidor sem ele, 0,89–1,48 s com ele. Prova: 4 voltas alternadas na árvore nova com o `/api/grupos` retido pelo Playwright até depois do salto: salto 0,863–0,912 s; sem reter: 0,930–1,513 s (resource timing do browser; dados e guião em `docs/diagnostico/gui/abertura-f4/diag.json` e `diag_grupos.py`). O desenho dos grupos no cliente não entra (na vista «Peça a peça» não se pedem PNG).
- **Correção [V].** `/api/grupos` e `/api/grupos/{gid}.png` chamam `Gui.after_detail()` no início, como `/api/board`, `/api/ghosts` e `/api/montar` (P-a): uma região de detalhe em composição passa à frente, espera máxima `DETALHE_ESPERA_S` 1,0 s; são leituras, nenhuma escrita espera; os grupos continuam a aparecer sozinhos.
- **Medido [V]** (`abrir_pares.py`, 10 voltas, 3 commits em rotação, cópia e servidor por corrida; IC com `f4_ic.py`; dados em `docs/diagnostico/gui/abertura-f4/corr.json`), média ± dp em s:

| Commit | abertura | 1.º salto | abrir + 1.º salto |
|---|---|---|---|
| `cc68ad4` | 1,262 ± 0,175 | 0,894 ± 0,026 | 2,156 ± 0,193 |
| `ecc9444` | 1,839 ± 0,319 | 0,916 ± 0,039 | 2,755 ± 0,343 |
| corrigida | 1,210 ± 0,155 | 0,886 ± 0,038 | 2,096 ± 0,184 |

  Corrigida − `cc68ad4`: abertura −0,052 s [−0,147, +0,042]; 1.º salto −0,008 s [−0,038, +0,022]; **abrir + 1.º salto −0,061 s, IC t [−0,171, +0,050]** (bootstrap [−0,153, +0,030]): passa (≤ +0,10). `ecc9444` − `cc68ad4` nesta série: abertura +0,578 s [+0,335, +0,820], abrir + 1.º salto +0,599 s [+0,334, +0,864].

- **Nota:** comparar só diferenças dentro da mesma série; os absolutos variam entre séries (cc68ad4 abertura 1,44 vs 1,26 s).

## 2026-11-24 — pieces/ e overlays/ apagadas; guarda nos guiões de medição
- `projects/alpes/pieces` e `overlays` (no `.gitignore`) apareceram vazias ao servidor das 10:08; causa **não provada [NT]**: nenhum `rmtree`/`remove` em `src/`, `tools/` ou `tests/` apaga essas duas pastas por nome, e todos os guiões de medição apagam só `<--work>/proj*` ou um `mkdtemp`.
- Guarda (`tools/diagnostico/gui/guarda.py`, teste `tests/test_guarda.py`): `rmtree`/`copytree` resolvem o caminho (`realpath`: `..`, ligações, junções) e recusam o que seja, esteja dentro ou contenha um projeto real (`projects/*` do checkout, do repositório principal de um worktree e de `PPF_REPO`; `PPF_PROTEGIDOS` acrescenta); por omissão só actuam debaixo do temporário do sistema ou de `PPF_SCRATCH`; `rmtree` recusa pastas com ligações para o projeto real.
- Regra no `CLAUDE.md`: a vigilância de apagados conta também `pieces/` e `overlays/`.

## 2026-11-24 — F4b: grupos com lugar provável aparecem sozinhos; imagem em todos os grupos mostrados (Tiago)

Código `5bd56e5` (`src/grupos.py` `auto_positions`, `src/server.py` `_shown_all`, `src/web/novo/grupos.js` `carregarPngs`, `novo.js`). Testes: `tests/test_gui_novo_f4.py` (5 novos `f4b`, 3 reescritos), `tests/test_server_grupos.py` (adaptados).

- **(a) [V]** Um grupo solto sem posição própria (`mesa.jsonl` / fixação) mas com lugar provável servido (`likely_place` válido agora, margem ≥ `margin_min`, zona calibrada) aparece no tabuleiro sozinho, na posição e rotação desse candidato (`origem: "provavel"`, `automatico: true`, `rodado: false`). É **derivado em cada pedido**, nunca gravado: abrir a página deixa `mesa.jsonl` (ou a sua ausência) e o `log.jsonl` iguais byte a byte. Os grupos tomam-se por ordem de id e cada um valida-se contra os próprios e os já derivados, por isso dois derivados nunca se sobrepõem. Os outros continuam só na lista.
  - Só «Mover», «Rodar» ou «Fixar» escrevem; o servidor usa a posição derivada como posição atual desses três (`_grupo_target` devolve `_shown_all`) e valida contra os derivados também. «Mostrar»/«Ver no tabuleiro» de um grupo já mostrado não escreve nem emite `grupos_changed`.
  - Candidato inválido (célula ocupada, sobreposto a outro grupo) = o grupo não aparece. Um grupo com posição em `mesa.jsonl` mantém-na (a posição própria manda sobre o lugar provável).
  - Consequência a saber: um grupo derivado cujo candidato fica ocupado deixa de aparecer em vez de ficar «sobreposto» (só os que o Tiago moveu/rodou/mostrou ficam sobrepostos, porque têm posição gravada).
  - Custo: `auto_positions` repete o `likely_place` dos grupos sem posição própria em cada `GET /api/grupos` e em cada escrita de grupo (o `rotation_check` de um grupo derivado corre uma vez mais antes do «Fixar»).
  - **Dados de hoje [V]:** na cópia de `projects/alpes` (bd496aa) há **0 grupos derivados** (4 com posição própria, 28 soltos sem lugar provável servido). A funcionalidade fica exercida pelos testes sintéticos, não pelo projeto real.
- **(b) [V]** A imagem (`/api/grupos/{gid}.png?rot=`) aparece em **todos** os grupos mostrados, não só no escolhido (a sombra e o fundo violeta continuam só no escolhido). Os PNG pedem-se em fundo, **um de cada vez**, depois do «pronto» e do 1.º detalhe (`carregarPngs`, só com `body.dataset.detail` ou depois do `ir` de `loadGruposFundo`; cada `<image>` liga-se ao `href` no sítio, sem redesenhar a camada, para não perder um arrasto em curso); no servidor o PNG já passava por `after_detail` (P-a). Teste: nenhum PNG pedido antes de o 1.º detalhe terminar, um pedido por grupo.
- **Medição [V] (instrumento `abrir_pares.py`, 10 pares alternados, cópia e servidor novos por corrida, «pronto» = detalhe inicial utilizável; `bec3bb5` num worktree temporário, já removido; IC com `f4_ic.py`; dados em `docs/diagnostico/gui/abertura-f4b/`).** Cópia real (4 grupos com posição própria, logo 4 PNG de fundo), média ± dp em s:

| Lado | abertura | 1.º salto | abrir + 1.º salto |
|---|---|---|---|
| `bec3bb5` | 2,958 ± 0,038 | 3,322 ± 0,070 | 6,280 ± 0,088 |
| F4b | 2,964 ± 0,040 | 3,316 ± 0,052 | 6,280 ± 0,068 |

  F4b − `bec3bb5`: abertura +0,006 s, IC t [−0,018, +0,030]; 1.º salto −0,007 s [−0,073, +0,060]; **abrir + 1.º salto −0,000 s, IC t [−0,077, +0,076]** (bootstrap [−0,066, +0,060]): **passa** (limite superior ≤ +0,10). Os valores absolutos são mais altos do que na série de 2026-11-24 (1,2 s de abertura): a máquina estava mais lenta nesta sessão; só valem as diferenças dentro da série (nota da regra de 2026-11-24).
  - **Stress (não é o critério) [NT concluído]:** 32 grupos todos com posição própria (28 escritos na cópia, 32 PNG de fundo): abrir + 1.º salto +0,021 s, IC t [−0,243, +0,286] (dp ≈ 0,4 s, a máquina estava ruidosa: `bec3bb5` dp 0,375 contra 0,088 na série limpa); nem confirma nem exclui um custo com 32 PNG. Uma repetição da série de 4 grupos saiu inválida (as 28 posições não se tinham escrito: `write_position` exige o `wlock` do chamador), ficou guardada como `corr_4grupos_repetida.json` e não conta.
  - Nota: nenhum guiado pela causa do 1.º salto lento ficou por testar, porque o critério passou; se um dia houver 32 grupos derivados, medir com PNG retidos por `route` (como em `diag_grupos.py`).

## 2026-11-25 — Cache do tabuleiro segue as entradas de placements; miniaturas dos grupos

- A cache do tabuleiro (`render/gui/board_60.*`) só via o log no snapshot: 57 peças que o 1.º arranque de 24/11 não desenhou («sem registo») e que o seguinte registou («0 poses mudadas») ficaram em falta. O snapshot inclui agora `placement_digest` (entrada válida de `placements.json`), em `_base` e em `_board_after_fill`. Medido: 254 células com diferença média > 6 → 0 > 12 depois de refazer a cache no projeto real.
- Miniatura de cada grupo na lista dos grupos soltos, descarregada em fundo (os mostrados primeiro); «Corrigir recorte» e «Algo está errado» por peça no painel do grupo. Pendente do Tiago: se as miniaturas devem ser só dos grupos da lista visível.

- **Decisões do Tiago (ronda 215158e/f5439cf, 2026-11-25):**
  - **Miniaturas [V]:** só se descarregam quando a linha do grupo entra na área visível da lista (`IntersectionObserver` em `observarThumbs`, `src/web/novo/grupos.js`), em fundo, pela mesma regra do detalhe primeiro (`carregarPngs`: «pronto» + 1.º detalhe, `after_detail` no servidor). Com a lista fechada um grupo fora do tabuleiro não pede o PNG (os dos grupos mostrados no tabuleiro vêm na mesma: a camada precisa deles; por isso o teste conta os pedidos do grupo que não está no tabuleiro, não «0 PNG» absoluto). Teste: `test_miniaturas_so_quando_a_linha_entra_na_area_visivel`.
  - **Cache do tabuleiro:** fica em JPEG. A perda de qualidade entre arranques (cada arranque recodifica `board_60.jpg`) é **aceite**: só afeta a vista geral; o detalhe compõe-se sempre a partir das peças.
  - **Intermitências de GUI:** ver a entrada seguinte.

## 2026-11-25 — Intermitências dos testes de GUI: 20 corridas de `tests/test_gui*.py`

- **Medição [V]:** 20 corridas de `.venv/Scripts/python.exe -m pytest tests/test_gui*.py -p no:cacheprovider -q -rfE` (29 ficheiros, 316 testes) sobre o código de `f5439cf` mais o `IntersectionObserver` das miniaturas, uma de cada vez, sem mais nada a correr; saída completa de cada corrida em ficheiro fora do repositório (`gui20/run01.log` … `run20.log` na pasta temporária da sessão). As corridas 1–3 e 4–20 vieram de duas execuções do mesmo ciclo (a primeira morreu a meio da 4.ª corrida com o código igual).
- **Resultado [V]:** 13 corridas com 316 passed (3, 5, 6, 7, 10, 11, 12, 13, 14, 16, 17, 19, 20) e **7 com 1 falha** (315 passed: 1, 2, 4, 8, 9, 15, 18), 35 % das corridas.
- **Assinaturas [V], 7 falhas em 7 testes diferentes (nenhum repetido):**
  1. `initPointer is not defined` em `novo.js:1486` (`boot`), página `/novo/` (corrida 1, `test_gui_novo_f2f.py::test_atual_forte_com_rotulo_e_outros_tenues_sem_rotulo`) e `initVista is not defined` em `novo.js:1487` (corrida 8, `test_gui_novo_toque.py::test_pointercancel_in_the_middle_of_a_pinch_resets_the_state`): um dos `<script>` (`board.js`, `grupos.js`) não foi executado e `body[data-ready='1']` nunca chega (`wait_for_selector` 60 s). É a assinatura «carregamento do board.js» pedida pelo Tiago, reproduzida.
  2. `Page.wait_for_selector: Timeout 60000ms` em `body[data-ready='1']` na GUI antiga `/` (corridas 2 e 9, `test_gui_layout.py::test_search_in_top_bar[1920-1080-1.5]` e `[1024-768-1.0]`): mesmo sintoma, outra página (sem o erro do cliente na saída capturada).
  3. `net::ERR_NO_BUFFER_SPACE` em `Page.goto` (corrida 4, `test_gui_layout.py::test_tabs_in_top_bar[1024-768]`, e corrida 18, `test_gui_detalhe_prioridade.py::test_novo_reload_waits_for_the_detail_at_most_the_limit[cancel]`): o Windows sem espaço de buffer de sockets (WSAENOBUFS) na ligação de loopback.
  4. `assert 21 >= 28` em `test_gui_holes.py::test_hole_block_layout[1366-768]` (corrida 15): asserção de layout, sem erro de rede.
  - **`test_phone_layout_panels` (`#pm-grade button` sem caixa) não falhou em nenhuma das 20 corridas [NT]**: continua por reproduzir; a assinatura fica registada.
- **Causa [NT]:** não provada. Pista forte: 2 das 7 falhas são `ERR_NO_BUFFER_SPACE` do sistema operativo, e as falhas de `<script>` em falta e os 60 s sem `data-ready` são compatíveis com um pedido de `board.js`/`grupos.js` falhado pelo mesmo motivo (não há `requestfailed` registado para o confirmar). A suite abre centenas de servidores uvicorn (porta livre por teste) e páginas com SSE; sem fecho limpo, esgotam-se buffers/portas efémeras do loopback do Windows. Falta, para fechar: registar `requestfailed`/`response` (`board.js`) dos testes que falham e contar sockets (`netstat`) ao longo de uma corrida.
- **Correção:** nenhuma (sem causa provada não se põe um repetir às cegas). Proposta para o Tiago decidir: o `conftest` regista `requestfailed` por página e a falha de `wait_for_selector` imprime-os; só depois se escolhe entre repetir o `goto` e reduzir o número de servidores/páginas abertos.

### Registo de rede e 10 corridas (2026-11-25, seguimento)

- **Código [V] (`13a1d95`):** o `conftest` regista por página os `requestfailed`, as respostas HTTP >= 400, os `pageerror` e os `console.error` das páginas criadas com `Browser.new_page`/`BrowserContext.new_page` e, num teste que falha (setup, call ou teardown), junta-os ao relatório numa secção «Registo de rede das paginas»; testes verdes não imprimem nada; sem repetições nem esperas. `pytest.ini` ganha `-p pytester` para o teste do registo (`tests/test_net_log.py`, prova com um script abortado e com um subprocesso pytest que falha).
- **Medição [V]:** 10 corridas de `tests/test_gui*.py` (316 testes, ≈ 10 min cada) sobre `13a1d95`: 10 verdes, 0 falhas. Antes 7 em 20 (35 %); 10 verdes seguidas com p = 0,65^10 ≈ 1,3 % se a taxa fosse a mesma: sugere que a taxa anterior era maior do que agora (carga da máquina?), mas não prova nada [NT]. Na suite completa antes de cobrir o teardown houve 1 erro de teardown com `ERR_NO_BUFFER_SPACE` (`test_suspeitas_block_filter_and_locate`, asserção `errs == []` da fixture): o erro do Windows volta a aparecer fora do `goto`, num recurso da página [V que ocorreu].
- **Hipótese:** continua [NT]; falta apanhar um `requestfailed` num script. **Proposta (não implementada):** só com um `requestfailed`/`ERR_NO_BUFFER_SPACE` registado num script, repetir o `goto` uma vez nas fixtures (ou reduzir servidores/páginas abertos); sem isso, deixar o registo ligado nas próximas suites completas e esperar a próxima falha.


## 2026-11-25 — Ronda reports nos grupos, imagem dos grupos, R0036 (`docs/prompts/2026-11-25-reports-grupos-png.md`)

- **Decisões do Tiago:** D1 uma peça ou grupo com report aberto mostra a flag a vermelho; D2 um report fecha-se com o OK do Tiago, ou pelo Claude quando o bug está corrigido e verificado (nota com o que foi feito + commit + evidência); se a correção depende de confirmação física, fica aberto (CLAUDE.md, secção Reports); D3 «Voltar à lista» do painel do grupo passa para cima, seta ao lado do título; D4 push para `origin/main` no fim; D5 um contorno manual do Tiago é a verdade de terreno da silhueta (exato, sempre; nenhum código o rejeita, corrige, substitui, alisa, erode, troca pelo automático ou considera suspeito; se algo derivado sai mal, o erro está no código que o usa; regra em CLAUDE.md, Conventions); D6 a borda está completa, 218/218 células com peça, incluindo (1,29) (as notas «(1,29) vazia»/«217/218» ficam só como histórico das medições).
- **Bloco A [V]:** `/api/grupos` traz `reports_abertos`/`tem_report`; flag vermelha na peça, no título e na linha do grupo; seta `#grp-voltar` no cabeçalho do painel do grupo.
- **Bloco B, causa provada:** `carregarPngs` deixava `pngsP` preso quando acabava sem esperar, por isso um grupo mostrado/movido não voltava a pedir a imagem. Correção (`c66faf6`): `await null` em `carregarPngs`; o redesenho pede o endereço novo; `descarregarPng` com no máximo 2 novas tentativas e erro para o registo (`erro_cliente`). Critério «abrir + 1.º salto» [F]: −0,139 s, IC t [−0,450, +0,172] contra `d72b194`, limite +0,10 s; a máquina abrandou a meio da medição; não repetido nem ajustado. Arrasto com 32 grupos: 0 frames > 25 ms [V].
- **Bloco C (R0036, P0395):** o índice (`contour_px`) de um contorno manual lia-se com um halo sem limite de distância que apanhava a faixa escura do scanner (13,85 mm fora da aresta; BBFT 22,0/20,2/21,4/18,2). Passa a ler-se contra a aresta pintada: `limitar_indice`, `INDICE_HALO_MAX_MM` = 2,0 (aresta sempre inteira; BFBT 18,31/18,53/18,23/18,38). O contorno do Tiago ficou intacto: `overrides.jsonl` igual byte a byte. P0395 é o segundo scan de P0021, em (47,56); `same_as` não foi aplicado porque não tem desfazer. R0036 fica aberto (identidade por decidir pelo Tiago).
- **Bloco D:** o Montar já apontava para «Grupos soltos» (`001ca99`, botão `#m-ver-grupos`, sem «interface completa»); capturas em `docs/gui/screenshots/2026-11-25/D_*.png`.

## 2026-11-26 — Falhas intermitentes de b2/b3 em `tests/test_gui_novo_b_grupos_png.py`: eram do teste

- **b2 (`pngsP === null` falso):** a miniatura de G2 na lista (IntersectionObserver) estava legitimamente a descarregar no instante da leitura (registado: pedido em voo, 200 ao fim de 0,08 s, `pngsP` volta a null). Passa a `wait_for_function("pngsP === null", 5 s)`; com o `grupos.js` de `c66faf6^` (H2) continua a falhar por prazo esgotado [V].
- **b3 (`EncodingError`):** quando a miniatura já tinha descarregado a imagem de G2 antes do `page.route`, as 2 falhas iam para os carregamentos dos próprios `<image>`/`<img>` (com route ativo o Playwright não usa a cache HTTP) e o `decode` do teste partilhava um pedido com 500; o `descarregarPng` nem corria. Forçado (miniatura descarregada antes do route): 5/5 com a assinatura do `falha_gui1.txt` [V]. O route passa a apanhar só a imagem de G2 de uma versão nunca pedida (escrita `cell_full` depois de `pngsP` livre); a 2.ª parte usa `cell_empty`. Falha no código antigo (H2) e sem as tentativas (`PNG_RECUO_MS = []`: «sem imagem») [V].
- `src/web/novo/grupos.js` não mudou. Ficheiro B 10/10 corridas verdes (8 testes).

## 2026-11-26 — golden atualizado (`tools.verify --refresh-golden`)

- **Porquê (`--porque`):** manifesto inicial do golden (D1 = A, ronda 2026-11-26-verificacao-implementacao-1, bloco 2)
- HEAD `2316750`; contagens {"pecas": 267, "borda": 218, "quadrado": 40, "manual": 10, "scans": 31}
- overrides.jsonl: 80 linhas
- manifesto novo

## 2026-11-26 — Verificação determinística: decisões D1–D5 e do planeamento (`docs/prompts/2026-11-26-verificacao-implementacao-1.md`)

- **D1 = A:** golden = manifesto de hashes (`tests/golden/manifesto.json`) sobre os scans já no git; nada copiado. Entram: as 218 peças colocadas em células de borda (célula física = verdade), as 40 peças dos quadrados 1–10 (teste físico de 2026-11-11), as 10 peças com contorno manual ativo; sha256 dos 31 ficheiros de scan, de `quadrados_17.json` e de cada uma das 80 linhas de `overrides.jsonl` (só acrescentar). Só muda com `python -m tools.verify --refresh-golden --porque "..."` (escreve aqui uma entrada).
- **D2 = C:** medir a origem primeiro (feito nesta ronda, sem correção; números no «Resultado» do prompt e em `docs/diagnostico/verify/D2/`). A regra do teste 4.1 (c) fica por decidir (tabela de opções no «Resultado»).
- **D3 = C:** o teste de simetria 4.2 aceita a lista «por rever» `tests/golden/simetria_por_rever.json` (P0140/P0499, P0495/P0938, P0500/P1178); imagens de prova em `docs/diagnostico/verify/simetria/`.
- **D4 = A:** hook `commit-msg` versionado em `tools/githooks/`, ativado por clone com `git config core.hooksPath tools/githooks`; recusa Co-Authored-By e Claude como autor/co-autor; aceita caminhos como `.claude/` e `CLAUDE.md`.
- **D5 = B:** `src/edges.py` e `src/gui.py` ficam (lista branca dos lints futuros).
- **Planeamento 1:** desta ronda, em `projects/alpes` só muda `puzzle.json` (`symmetry.excecoes`), num commit próprio.
- **Planeamento 2 (baseline e projeto vivo):** regras absolutas sem baseline, 0 violações, sobre uma cópia: `check_invariants`, mesma célula, borda completa, F por célula, grupos sobrepostos, 4.1 (b) e (d). A baseline (`tests/golden/baseline.json`) só tem métricas das peças do golden (estado, célula da borda, `cls`, cordas, aresta fora do índice, pares gémeos do golden acima de `TWIN_LOCAL_MAX_MM`, suspeitas das peças do golden). Suspeitas: falha só uma `(peça, grau)` nova numa peça do golden; o total não entra. Limiares fixos em `tests/golden/limiares.json` (corda ±0,3 mm, `cls` igual, aresta fora +0,05 mm²), escritos uma vez a partir de constantes do código, nunca de um resultado.
- **Planeamento 3:** o passo 0 de `tools.verify` falha se `core.hooksPath` não for `tools/githooks` (ou o hook não existir).
- **Planeamento 4:** `TWIN_EXCEPTIONS` saiu de `src/consistency.py`; a exceção c32|c33 vive em `symmetry.excecoes` do perfil (`PuzzleProfile` valida-a e preserva-a). Prova: `consistency.evaluate` igual item a item (19 itens, 18 sem falso alarme, assinaturas iguais) antes e depois, numa cópia e no projeto real só em leitura. Teste AST `tests/test_simetria.py`: «alpes» proibido em literais e nomes do código de `src/`, com lista branca explícita dos defaults de `--project` (artreg, fit, ingest `DEFAULT_PROJECT`/`DEFAULT_PROFILE`, render, reports, server).
- **Efeito lateral (aceite pela decisão 1):** `fit._profile_sha` é o sha1 de `puzzle.json`, por isso as caches do encaixe (tiras e lados erodidos em `render/fit`) e da GUI ficam inválidas uma vez: o 1.º arranque do servidor depois de atualizar recalcula-as (ranking igual).

## 2026-11-26 — baseline do golden congelada de novo (`tools.verify --congelar-baseline`)

- **Porquê (`--porque`):** 4.1 (c) = opção A (Tiago, 2026-11-26): o índice dos contornos manuais com aresta lê-se como contour_px ∪ aresta (fa22099); as 8 peças com aresta fora do índice ganham 0,2–1,6 mm² e P0754/P1064 mudam de canto no chanfro de sombra (cordas 1,03 / 0,59 mm; docs/diagnostico/verify/D2/uniao.json)
- HEAD `2752876`; limiares inalterados

## 2026-11-26 — 4.1 (c) = A: a aresta pintada fica inteira dentro do índice (`docs/prompts/2026-11-26-regra-4-1c-opcao-a.md`)

- **Decisão (Tiago, «Sim, opção A»):** a regra 4.1 (c) é aresta ⊆ índice, exata (0 px), em todas as linhas manuais com aresta. Regra D5: o contorno manual é a verdade de terreno.
- **Onde:** na leitura (`overrides.index_contour_from`: índice = `contour_px` ∪ aresta, `strokes.indice_com_aresta`; geométrico, sem o scan; depois do `limitar_indice`, que já mantém a aresta inteira). O `overrides.jsonl` não muda. `render.stale_assets` ganha o motivo `manual` (o npz não é o índice que o código lê agora da linha; npz e log concordam entre si, por isso nada mais o apanhava) e `rebuild_stale` aplica essas linhas sem re-segmentar a folha (`piece_resegmented` motivo `manual`): é o arranque do servidor que aplica a leitura nova a `projects/alpes`.
- **Não feito (bloqueado por testes que afirmam o contrário da regra D5):** a união na gravação (`strokes.normalizar` / `resolver(..., normalizar_indice=True)`). `tests/test_strokes.py::test_normalizar_keeps_auto_outside_influence_and_the_peca_gain` e `::test_deep_fundo_cut_survives_normalisation` afirmam `mask[~influencia] == auto[~influencia]`; no prado sintético a aresta tem 9 px fora do automático fora da influência, por isso com a união os dois falham (medido com um protótipo, revertido). Fica para decisão do Tiago. Sem ela, o que se grava continua a ser o derivado e a leitura acrescenta a aresta: o programa usa sempre o índice lido.
- **Identidade mantida:** uma gravação sem traços efetivos continua a ser o automático bit a bit e é uma linha só de desenho (`indice: "automatico"`, fora de `latest_overrides`): a leitura não lhe toca.
- **`tools.verify`:** 4.1 (c) passa de «não piora» contra a baseline (C) a regra absoluta `invariantes.manual_aresta_no_indice` (0 px); as regras e as métricas correm depois do arranque simulado na cópia (`invariantes.arranque` = `render.rebuild_stale`; a cópia leva os recortes, ≈ 4 s); o limiar `aresta_fora_do_indice_delta_mm2` de `tests/golden/limiares.json` deixou de ser usado (não foi mexido).
- **Medido numa cópia (`tools/diagnostico/verify/d2_uniao.py`, `docs/diagnostico/verify/D2/uniao.json`):** aresta fora 1086 → 0 px nas 8 (P0315/P0395 já 0); Δárea = a área que estava fora (0,215–1,591 mm²); classes iguais; cordas |Δ| ≤ 0,23 mm em 6, P0754 1,03 mm e P1064 0,59 mm (o canto NO salta no chanfro de sombra do índice: antes a meio do chanfro, depois a 2–3 px do canto da aresta; os lados opostos ficam mais desiguais); arranque: 8 peças em 8 folhas, 8 eventos `piece_resegmented` motivo `manual`, 0 restantes; Suspeitas 18 = 18, iguais item a item. Baseline congelada de novo (`fad2964`).
- **Ronda 2 (Tiago, «Sim, muda-os»):** a união passa também para a gravação (`strokes.resolver` com traços efetivos, `server._solve_a2` nos caminhos de retoque e base gémea); os dois testes de `test_strokes.py` passam a «fora da influência, índice = automático ∪ aresta»; a identidade sem traços efetivos continua o automático exato; CONVENCAO §3 medido de novo: reposição 17/17 com e sem união (bit a bit do `resolver` 14/17 nos dois); `aresta_fora_do_indice_delta_mm2` sai de `limiares.json`.

## 2026-11-26 — `tools.verify` simula o arranque do servidor na cópia antes das regras: aprovado (`docs/prompts/2026-11-26-verificacao-integracao.md`)

- **Decisão (Tiago, 2026-11-26):** fica aprovada a decisão 3 da ronda anterior (`docs/prompts/2026-11-26-regra-4-1c-opcao-a.md`, decisões pendentes, 3): `python -m tools.verify` corre `invariantes.arranque` (= `render.rebuild_stale`, o que `Gui._check_stale` faz ao arrancar) sobre a cópia temporária antes das regras absolutas e das métricas do golden.
- **Porquê:** as regras e as métricas leem o projeto como o programa o vê depois de arrancar. Um projeto real com contornos manuais ainda por aplicar (p. ex. depois de mudar a leitura de uma linha) aparece na secção «Arranque simulado» de `comparacao.md`, e não como uma violação falsa da 4.1 (b). Só é falha se, depois do arranque simulado, ficarem peças desatualizadas ou houver erros (código 1).
- **Custo:** a cópia leva os recortes (≈ +4 s); o verify inteiro ≈ 25 s.
- **Garantias que se mantêm:** nada é escrito no projeto real (cópia feita e apagada com `tools/diagnostico/gui/guarda.py`; vigilância e `git status` no início e no fim). No projeto real, o mesmo re-registo só acontece no próximo arranque do servidor.
- **Coberto por:** `tests/test_invariantes_projeto.py` (a fixture faz o arranque) e `tests/test_indice_aresta.py::test_arranque_aplica_a_leitura_nova_de_uma_linha_ja_gravada`.
- **Na mesma ronda (ligação ao fluxo):** regra no `CLAUDE.md` («Conventions»: verify antes de cada commit que toque `src/`, `tools/verify/`, `tests/golden/` ou `projects/`; exit ≠ 0 = parar e reportar, nunca congelar a baseline para passar), secção «Verificação» nas skills `cv-visual-verification` e `piece-fit-matching`, hook `tools/githooks/pre-commit` (ativar por clone com `git config core.hooksPath tools/githooks`) e o lint `tests/test_lint.py`. Esperas fixas contadas como chamadas (AST): 172; as 175 do `grep` incluem um comentário, uma docstring e uma chamada dentro de uma string do `pytester`.
- **Esperas fixas, decisão do Tiago (2026-11-26):** fica a definição por chamadas (AST), 172 em 38 ficheiros, como lista branca de `tests/test_lint.py`; não se usa a contagem textual de 175.

## 2026-11-26 — baseline do golden congelada de novo (`tools.verify --congelar-baseline`)

- **Porquê (`--porque`):** passos 1–3 (segmentação, classificação, matching) acrescentados à baseline (ronda «fecho» de 2026-11-26), congelados com src/ igual a a6e2c73, antes de qualquer alteração a src/; limiares do bloco regressao fixos a partir de constantes medidas (tools/verify/regressao.py LIMIARES_REGRESSAO)
- HEAD `b3e4b10`; limiares inalterados
- **Na mesma congelação (ronda «fecho», 2026-11-26):** «limiares inalterados» acima refere-se aos limiares que já existiam. Esta ronda acrescentou a `tests/golden/limiares.json` o bloco `regressao` (passos 1–3), escrito a partir da constante `tools/verify/regressao.py` `LIMIARES_REGRESSAO`, cada valor com a fonte: contagem de peças por folha igual; contorno `d_max` ≤ baseline + 0,3 mm e IoU que não desce (repetibilidade de lado 0,3 mm, M3); `cls` igual e cordas ±0,3 mm; F por célula; E-sym mediana ≤ 0,5 mm e top-1 20/20; E-real-2 0 `aceite` em negativos e aceites nos pares gémeos que não descem; quadrados 10/10 e ligações que não descem; molde em leave-one-out sem peça certa perdida nem «alta» errada nova. Nenhum valor veio do resultado. Baseline medida (modo completo, 323,9 s): 31 folhas com a contagem guardada; 257 peças do golden medidas (10 fora por contorno manual), IoU 1,000 e `d_max` 0,000 mm em todas; F certo 217/217; E-sym 0,383 mm, 20/20 nas 3 direções; E-real-2 15 pares gémeos aceites, 1 proposta BE×céu, 0 em negativos; quadrados 40/40 ligações, 10/10; molde 214/226 top-1, 131 «alta», 0 erradas. `src/` igual a `a6e2c73` no congelamento.

## 2026-11-26 — fecho da verificação determinística (agentes com skills, D3, passos 1–3, prova da GUI)

- **Agentes:** `Skill` no `tools:` de `.claude/agents/{helper,implementer,planner}.md`; `skills:` (cv-visual-verification, piece-fit-matching, graphify) no helper e no implementer. Fora do repositório: `Skill` em `~/.claude/agents/emp-qa.md` e `emp-revisor.md` (ajuste 3 do Tiago). A prova (um helper a invocar uma skill) fica para o gestor, com `claude -p`.
- **D3 = A não aplicada ao perfil nesta ronda (paragem):** medido numa cópia (`tools/diagnostico/verify/d3_excecao.py`), alargar `symmetry.excecoes` c32|c33 a [1, 5] e [43, 47] tira os 3 pares das violações da simetria 4.2 (3 → 0; 6 → 9 pares na exceção), mas **não tira nenhum item** de `consistency.evaluate`: 19 → 19 (18 suspeitas + o falso alarme de P0343), resumo igual; nas 6 peças (P0140, P0499, P0495, P0938, P0500, P1178) só mudam `excecao` e `texto`. É o comportamento documentado de `src/consistency.py` («Cells of a known exception … are still listed, with the exception as text»): as 12 peças da exceção antiga também continuam na lista. A expectativa «18 → 12» do prompt não se cumpre, e a regra da ronda manda parar. Além disso, `tests/test_simetria.py::test_perfil_alpes_declara_a_excecao_c32_c33` afirma as filas e o texto antigos: mudar o perfil exige mudar esse teste (não alterado, à espera do OK). `puzzle.json` e `simetria_por_rever.json` ficam como estavam.
- **Passos 1–3 do verify e `--rapido`:** ver a entrada anterior (bloco `regressao`). Tempos: completo 323,9 s (passos 1–3: 307,7 s, dos quais segmentação das 31 folhas ≈ 3 min e molde em leave-one-out ≈ 100 s); `--rapido` 64,1 s (E-sym + 5 folhas: as 2 do E-sym que são do golden e as 3 com mais peças do golden, S0009, S0010, S0020; E-real-2; quadrados). Pre-commit: `--rapido`, completo quando o stage toca `src/segmentation.py`, `src/shape.py`, `src/fit.py` ou `src/twin.py`.
- **Prova de regressão (worktree temporária, cópia do projeto real):** `_SCAN_LAB_WEIGHTS` 0,5 → 2,0 em `src/segmentation.py` dá código 5 (772 regressões: as 257 peças com IoU abaixo de 1, `d_max` até 1,76 mm, cordas; E-sym 0,601 mm > 0,5); `RMS_SCALE` 1,1 → 4,4 em `src/fit.py` dá código 5 (quadrados 37/40 ligações, 7/10; molde 214 → 196); reposto, código 0.
- **Prova da GUI:** `python -m tools.gui.prova`, 22 capturas, código 0 em 64 s. A cópia vai sem `logs/`: o registo real tem linhas `erro_cliente` antigas do Brave no iPhone (`window.ethereum.selectedAddress`, script injetado pela carteira do browser), que fariam falhar a prova sem relação com a corrida.

## 2026-11-26 — D3 = A aplicada ao perfil («só o perfil», decisão do Tiago)

- **Decisão do Tiago:** aplicar a D3 = A só no perfil, sem mudar `src/consistency.py`. As células de uma exceção continuam nas Suspeitas, com o texto da exceção (18 suspeitas + 1 falso alarme, sem mudança).
- **Perfil (`a63993b`):** em `projects/alpes/puzzle.json`, a exceção c32|c33 passa a `rows` [[1, 5], [43, 47]], com o texto «corte c32|c33 não simétrico (confirmado pelas imagens, D3 = A)». O `_profile_sha` muda, por isso as caches do fit refazem-se uma vez no próximo arranque.
- **Testes (`e3428c1`):** `tests/golden/simetria_por_rever.json` fica com `pares: []`, e `test_perfil_alpes_declara_a_excecao_c32_c33` afirma as filas e o texto novos (alterado com o OK do Tiago). Há um teste novo, `test_simetria_com_a_excecao_antiga_falha_nos_3_pares_da_d3`: com a exceção antiga e sem lista, falha exatamente nos 3 pares, para o 4.2 continuar a conseguir falhar. `test_simetria_sem_a_lista_por_rever_falha_nos_3_pares` não mudou e com a lista vazia passa sem testar nada (não tem `[]` de 3 pares a comparar).
- **Medido [V]:** `tests/test_simetria.py` 15 passed. `python -m tools.verify` completo dá código 0 em 263,2 s sem congelar a baseline de novo. No pre-commit dos dois commits, `--rapido` dá código 0.

## 2026-11-28 — verificação determinística, últimos ajustes (4 decisões do Tiago)

- **Teste que sai:** `tests/test_simetria.py::test_simetria_sem_a_lista_por_rever_falha_nos_3_pares`. Com a lista «por rever» vazia passa sempre; `test_simetria_com_a_excecao_antiga_falha_nos_3_pares_da_d3` cobre o caso (`33731fd`).
- **Pre-commit com stage completo:** antes do verify, o hook recusa o commit (exit 1, lista dos ficheiros) se um caminho vigiado (`src/`, `tools/verify/`, `tests/golden/`, `projects/`) tiver alterações fora do stage (`git diff --name-only`) ou ficheiros não rastreados (`git ls-files --others --exclude-standard`; os ignorados não contam). Sem `git stash`. **Só conta quando o commit corre o verify:** com um stage sem caminhos vigiados o hook sai antes, mesmo que o disco tenha alterações em `src/`. Decidido assim porque esse commit não corre o verify e não toca nesses caminhos, e recusá-lo bloquearia commits de docs por trabalho em curso de outra coisa. Testes em `tests/test_githook_precommit_stage.py` (5 falharam antes da regra); os 52 dos outros ficheiros do hook passam sem alterações (`7b80680`).
- **Código 7:** as regressões dos passos 1–3 (`RG.comparar`, grupo `baseline` lá dentro) são remapeadas para o grupo `regressao` em `tools/verify/__main__.py` (`regressoes_cv`), código 7, com prioridade logo a seguir às regras (2, 3, 6, 4, 7, 5, 1). O 5 fica para as outras métricas e para «sem baseline». `RG.comparar` não mudou (um teste existente afirma o grupo `baseline` à saída). Prova numa worktree temporária sobre uma cópia do projeto real (com `pieces/` e `overlays/`, só por `guarda.copytree`/`rmtree`): `_SCAN_LAB_WEIGHTS` (0,5, 1, 1) → (2,0, 1, 1) dá **7** (772 regressões, todas no grupo `regressao`, vigilância 39/39/39); reposto, **0**. Worktree, junção e cópia removidas.
- **Molde do buraco:** fica só no modo completo; escrito na skill piece-fit-matching («Verificação»): no `--rapido` o `fit.py` fica coberto só pelos quadrados 2×2.

## 2026-11-28 — `same_as` com desfazer; P0395 = P0021; π do céu alto (medição)

- **Ação nova `same_as_cleared`** {piece, other, motivo?} (`ff6d724`): desfaz `same_as` (a peça volta ao pool se estava solta; estado, célula e secção não mudam). `Project.mark_same_as(..., motivo=)` passa a ser idempotente (`noop` se já é segundo scan da mesma peça) e recusa um segundo scan de outra peça sem desfazer primeiro; `unmark_same_as` recusa sem `same_as`. Invariante nova: `same_as` aponta para outra peça do projeto. CLI `python -m src.confirm P --mesma Q [--nota]` / `P --mesma-desfazer`. Como as outras ações novas, um checkout antigo deixa de ler um log que a tenha. Testes `tests/test_state_same_as.py` (4).
- **P0395 marcada segundo scan de P0021** (47,56) com o OK do Tiago (`7ba6146`): G0033 (só P0395) sai da lista «sections to anchor»; Suspeitas iguais (18 recorte); invariantes OK. R0036 fechado (`6910f0e`). O commit do uso do Tiago (`9c67a8c`) serviu de cópia de segurança do log.
- **Medição (sem mudar regras), `docs/diagnostico/ceu/PI_ALTO.md`:** π dos buracos do céu de 1 vizinha 0,73 [0,53; 0,89] por mistura d1 × margem; o CEU.md subestimou-o por usar o legado como «presente». Limite real: margem das peças de lotes com 1 vizinha (mediana 1,36 com 524 soltas; 1,73 com 60). Duplicados e zona desprezáveis no céu. Grupos soltos: 16 por margem da imagem < 1,5, 8 com os 3 candidatos ocupados, 4 perdem a margem quando o concorrente fica inválido (regra discutível), 2 em montanha, 1 impossível.
- **Propostas por decidir (técnicas):** PI_ALTO.md §5 (média de 1 vizinha «a verificar» na GUI nova; «Peças a experimentar» top-3; medir forma sem imagem nas peças de lotes; forma no lugar dos grupos e recalcular candidatos; regra da margem perdida; calibração por zona na montanha; afetação nas listas de 1 vizinha; P0980 ~ P1113).
- **Decisão do Tiago (2026-11-28):** a proposta 2 (top-3 «Peças a experimentar» em todos os lugares de 1 vizinha) fica à espera do resultado da página `MEDIR_PI` (15 lugares do céu); não se implementa antes.

## 2026-11-28 — modo «Testar encaixes» (GUI nova)

- **Sem ação nova no log:** as respostas são os eventos do molde do buraco com `origin: "teste"` (`Project.hole_confirm`/`hole_reject(origin=)`, `HOLE_ORIGINS`) e meta nova `conjunto`, `zona`, `fonte_viz`, `nenhuma` (`HOLE_META`). «Encaixa» = `hole_confirmed` + `placed` origem `teste`; «Não encaixa» = `hole_rejected` (só exclui a peça desse lugar: `model.rejections` por célula); «Nenhuma encaixa» = `hole_rejected` com `nenhuma: true` em cada candidata mostrada disponível e sem resposta. O contador/pausa «alta», `fit.report` e `montar.track_record` só contam `origin == "buraco"`, por isso as respostas de teste ficam fora sem mudar essas regras (`tests/test_testes.py`). Checkouts antigos continuam a ler o log.
- **Desfazer / mudar:** `unplace desfaz` e `rejection_undone` (já em `undone_decisions`); `teste_mudar` desfaz a resposta em vigor e grava a nova num só pedido, e devolve como inversa o `teste_mudar` de volta.
- **Conjuntos fixos** em `projects/<id>/testes/conjuntos.json` (`src/testes.py`): congelados a partir do `dados.json` das páginas de 2026-11-28 (mesma amostra, mesma semente; só `theta_deg`/`J` recalculados, iguais aos da página); `ceu_1vizinha` definido por regra, inativo e sem lugares (`congelar_regra` fica por chamar: ativar é decisão).
- **Contador «N de M testados»** conta só lugares com resposta (`encaixa`/`nenhuma`); `ocupado` e `sem_candidatas` saem da lista sem contar. Candidata indisponível (colocada noutro lugar, segundo scan, em grupo, posta de parte, guardada à parte noutro lugar) fica esbatida com o motivo, sem botões, fora do «Ir buscar» e do «Nenhuma encaixa».
- **Relatório** `python -m src.testes --relatorio`: posições 1.ª/2.ª/3.ª/4.ª–10.ª, nenhuma, π cru (Wilson) e corrigido por `p_topk` (0,94 no céu, PI_ALTO §3), precisão da 1.ª e da regra (b), por zona e por fonte das vizinhas.
- **GUI:** separador «Testar» (`src/web/novo/testes.js`) e entrada no menu; a 390 px os separadores ficam só com texto e «Ir buscar» começa fechado (o lugar fica à vista); prova da GUI com o ecrã `testar` (12 ecrãs).

## 2026-11-29 — ordem das fases; correções dos grupos soltos (feedback do Tiago de 2026-11-28)

- **Ordem (decisão do Tiago):** terminar primeiro os ecrãs da GUI nova: correções dos grupos soltos → F3 (Peças e Importar) → F5 (Corrigir recorte / Ajustar posição / Diagnóstico) → F6 (GUI nova por omissão, remover a antiga). A F4b (grupos propostos) e a F4c (verificar junções) passam para a fase seguinte, a de resolver o problema do céu (`docs/gui/redesenho/ESPEC.md` §7).
- **Fase do céu (registo, nada feito agora):** o Tiago importou o lote 10 depois de procurar na caixa as peças lisas de céu; estima 90–95 % do céu digitalizado e mesmo assim falta mais de metade do céu no tabuleiro; as sugestões do lote 10 que seguiu bateram todas certo. Os conjuntos do «Testar» foram congelados antes do lote 10: ficam como estão (respostas válidas) e refazem-se nessa fase.
- **Q10 a invertida (item b):** `mesa.effective_position` perde o ramo `origem: "fixacao"`: um grupo fixado e depois solto fica sem posição e volta à lista. Para que um grupo com lugar provável (F4b a) não volte sozinho ao tabuleiro, o servidor escreve uma linha `oculto` logo a seguir a um `unanchor` do `/api/confirm` (`mesa.write_hidden(require_shown=False)`). O desfazer («anchor desfaz») fixa-o outra vez e a linha `oculto` fica velha (`anterior_a_fixacao`). No projeto real (cópia, 2026-11-29) só G0080 (8 peças) estava no tabuleiro apenas pela Q10 a: passa à lista. O CLI `src.confirm --unanchor` não escreve a linha `oculto` (fica à mercê do F4b a, como antes).
- **Linha `oculto` no `mesa.jsonl` (item a):** `{gid, oculto: true, t, log_n, log_sig}`, com as mesmas regras de contagem das linhas de posição (`log_sig`, posterior à última âncora/soltura); a última linha que conta ganha. `read_hidden` lista os grupos ocultos e `grupos.auto_positions(hidden=)` salta-os (o lugar provável continua a ser servido em `lugar_provavel`). Um checkout anterior a 2026-11-29 lê a linha `oculto` como `linha_partida` (só aviso no `/api/grupos`).
- **Endpoints:** `POST /api/grupos/{gid}/tirar` («Tirar do tabuleiro»; 409 `grupo_fixado`/`nao_mostrado`; resposta com `anterior`); `POST …/mover` com `repor: true` põe de volta no tabuleiro um grupo que lá não está (desfazer do «Tirar do tabuleiro» e 2.º passo do desfazer do «Fixar»: o `unanchor` agora tira o grupo do tabuleiro, por isso o desfazer do «Fixar» manda SEMPRE o `mover` com `repor`, com `rodado` = `rot_fonte == tiago`).
- **C2 invertida:** «Pré-visualizar» (antes «Mostrar no tabuleiro») entra no desfazer; o inverso é «Tirar do tabuleiro». Num grupo já no tabuleiro o botão passa a «Localizar» (ícone `locate-fixed`), que não escreve: centra e faz o contorno piscar uma vez (`pisca`; com `prefers-reduced-motion` fica `localizado`, estático).
- **Visual sem seleção (item c), proposto e aplicado:** grupo só mostrado = contorno violeta tracejado 2 px, véu violeta leve nas folgas, etiqueta «solto» (escondida abaixo de 9 px de texto, a regra do alvo); fixado = peças do tabuleiro, sem contorno; legenda «Grupo solto (tracejado): …». Capturas antes/depois em `docs/gui/screenshots/2026-11-29/` (`antes_*`, `depois_*`; o grupo mostrado nas «antes» é G0071 e nas «depois» G0080, porque G0080 estava no tabuleiro só pela Q10 a).
- **X vermelho (item a):** na camada nova `#lyr-grupo-x` (por cima da grelha: na camada dos grupos a grelha apanhava o clique), 36 px de diâmetro fixos (escala inversa da vista em `updateGrupoX`, chamado em `updateAlvoTag`), só no grupo escolhido, mostrado, fora do «Mover»; o `pointerdown` não chega ao `board.js`.
- **Faixa «Desfazer» (item g):** todas as ações de grupo deixam `S.undo` com texto («Grupo de N peças no tabuleiro, só para ver.», «… tirado do tabuleiro: voltou à lista.», «… movido.», «… rodado para a direita/esquerda.», «… fixado.», «… levado para o lugar provável.», «… tirado do lugar: voltou à lista dos grupos soltos.»); o cartão do «Fixar» deixa de ter o seu próprio «Desfazer» (só a faixa); o botão da faixa fica desligado enquanto grava (a regra A1b passa do cartão para a faixa).
- **Item f (recorte):** «Corrigir recorte» chega-se pelo toque numa célula de um grupo mostrado (painel do grupo, um por peça) e pelo toque numa peça de um grupo fixado (painel da peça); depois de gravar um contorno o endereço da imagem do grupo muda (versão nova) e o PNG é outro [V, `tests/test_gui_novo_f4_correcoes.py`]. Nada a corrigir na invalidação. **Os espaços transparentes entre peças de um grupo vêm da pose, não do recorte** [V numa cópia, 45 juntas dos grupos soltos]: a imagem do grupo põe o centro do corpo de cada peça no centro nominal da célula (`grupos.group_rgba`, sem registo pelos cantos como o tabuleiro); a folga entre os cantos que deviam coincidir correlaciona com a largura transparente na junta (r = 0,83). Exemplo: G0072, P0845 | P0846 (junta W|E): cantos afastados 1,07 mm, faixa transparente 0,69 / 1,70 mm perto dos dois cantos. Motor não mexido (pedido do Tiago).

## 2026-11-29b — imagem dos grupos soltos desenhada como o tabuleiro (decisão do Tiago: «Sim, numa ronda»)

- **Regra:** a imagem de um grupo solto (`GET /api/grupos/{gid}.png`, camada `#lyr-grupos` e miniaturas) usa as poses do tabuleiro numa célula hipotética e o ciclo de peças do tabuleiro. `render.register_at(project, pid, cell, theta0)` = o registo de `register_piece` (cantos, linhas F, mesma porta; sem imagem, `REGISTER_IMAGE` está desligada) numa célula qualquer, sem a regra F da célula (`corner_register(flat=())`: um grupo solto não sabe onde está a borda; decide a atribuição mais perto de `group_theta`); `grupos.group_placements` dá as entradas nas células locais (canto superior esquerdo da caixa = (1, 1)); `group_rgba` chama `render._draw_jobs` (bleed por baixo, depois as peças com prioridade de profundidade, por ordem de célula) sobre uma base transparente, com o acumulador novo `alpha=` (sem ele, o tabuleiro não muda). Pose manual: só existe num grupo fixado; mantém-se, rodada pela diferença entre `rot` e a rotação da âncora.
- **Achado [V] (corrige a conclusão de 2026-11-29 «os espaços vêm da pose»):** a pose por cantos dá as mesmas folgas que a pose antiga (centro do corpo no centro da célula + `group_theta`): folga dos cantos e junta do tabuleiro iguais a 0,01 mm nas 45 juntas (as duas regras põem a média dos cantos no centro da célula e a rotação difere décimas de grau). O que tirava a cor das juntas era o desenho: o recorte de `piece_ready` vem sem a orla de sombra (alfa 0) e no tabuleiro a passagem de bleed (silhueta inteira + 0,3 mm na cor funda da peça) tapa-a; a imagem antiga não tinha essa passagem. Prova: o código novo sem a passagem de bleed dá os números de antes (transparente p95 1,279 / máx. 1,850 mm, igual).
- **Medido [V]** (cópia de `projects/alpes`, 45 juntas dos grupos soltos, 240 px/célula, `tools/diagnostico/gui/grupos_juntas.py`, antes = `git worktree` de `f8631b2`): na rotação 0, faixa transparente perto dos cantos (alfa < 128) mediana 0 → 0, p95 1,53 → 0,76, máx. 1,85 → 1,00 mm; varrimento 8–92 % do lado mediana 1,47 → 0,08, p95 2,08 → 1,00, máx. 2,16 → 1,23 mm. Na rotação do 1.º candidato de cada grupo: p95 1,28 → 0,39, máx. 1,77 → 1,08 mm; varrimento mediana 1,31 → 0,00, p95 2,16 → 0,66 mm. G0072 P0845|P0846: 0,85 / 1,77 → 0 / 1,00 mm (rot 0; é a junta «de lado») e 1,16 / 0,15 → 0,31 / 0 mm (rot 90). PNG do maior grupo (G0080, 8 peças) a frio, 2 corridas alternadas de 5: 0,448 / 0,430 → 0,434 / 0,422 s, pico 43,4 → 41,5 MB (alvos 0,5 s / 50 MB) (`f4_medir.py --so p`).
- **Tabuleiro igual byte a byte [V]:** `tools/diagnostico/gui/grupos_png_iguais.py` com o código antigo e o novo sobre a mesma cópia: 826 sha1 iguais (`register_piece` das 715 peças colocadas sem imagem e de 40 com imagem; tabuleiro inteiro a 60 px; regiões céu/vale/relva; a caixa de cada um dos 66 grupos fixados; um `compose_patch`).
- **Resta (não corrigido):** (1) grupo mostrado «de lado»: a célula é 18,5 × 17,9 mm; numa rotação em que as peças ficam mais altas do que largas (G0072 e G0080 a 0°, os candidatos dizem 90°/270°) as juntas W|E abrem ≈ 0,7 mm a mais e as N|S sobrepõem-se, com qualquer regra de pose; o «Pré-visualizar» de um grupo sem lugar provável usa rot 0 (`initial_position`). Proposta (por decidir, Tiago): escolher a rotação inicial pela orientação das peças (mais largas do que altas). (2) Contorno exterior: o bleed alarga 0,3 mm a silhueta e a orla da peça mostra-se como uma linha escura fina, igual ao tabuleiro (visto nas capturas a 240 px/célula; a 96 px/célula é ≈ 1 px). (3) Peças com cantos maus (P0845: cordas 18,2 / 19,8 mm em lados opostos) deixam cunhas que nenhuma regra de pose fecha.
- **Cache:** `grupos.PNG_REGRA` = `cantos-1` na URL da imagem (`…png?rot=R&r=cantos-1`, o browser guarda um PNG uma hora) e na chave da LRU do servidor, com a célula, o `offset_mm` da silhueta e a pose manual; o resto da chave (recorte, aresta, cordas, `display_params`) como antes, por isso corrigir um recorte continua a refazer a imagem.
- **`grupos.js`:** a imagem continua posta pela caixa do grupo (`origem_local`, `celulas_n`, `margem`), que não mudou; o tracejado e o X seguem a pegada; nada a ajustar (captura `grupo_mostrado_1366.png` da prova).
- **Capturas:** `docs/gui/screenshots/2026-11-29b/` (G0071, G0072, G0080 antes/depois na rotação do candidato, e G0072 a 0°, sobre magenta para se verem as faixas).

## 2026-11-29c — rotação inicial dos grupos soltos sem lugar provável (decisão do Tiago: «Sim, roda logo para ficar deitado»)

- **Regra:** `grupos.initial_position` (Q3), no ramo sem posição própria e sem lugar provável, usa a rotação de `grupos.lying_rotation`: cada peça com forma e 4 lados na pose de rotação 0 (`group_theta`); um lado cuja corda aponta a menos de 45° da horizontal do tabuleiro é «horizontal» (N/S), senão «vertical» (E/W); `largura_mm` / `altura_mm` = média das cordas horizontais / verticais do grupo. Roda `LYING_TURN` = 90 quando o grupo a 0° tem o aspeto da célula ao contrário por ≥ `LYING_MIN_MM` = 0,2 mm (célula do perfil mais larga do que alta: `altura − largura` ≥ 0,2; célula mais alta: o contrário; célula quadrada, sem forma ou abaixo do limiar: 0, a regra antiga). Depois a posição válida mais perto do centro da vista nessa rotação; se o grupo não cabe em lado nenhum rodado, volta à rotação 0 (regra antiga). Nada mais muda: posição própria do `mesa.jsonl`, lugar provável (F4b a, com a rotação do candidato), «Rodar»; a linha escrita pelo «Pré-visualizar» não leva `rodado` (o «Fixar» grava `rot_fonte: programa`).
- **Sentido (90, não 270):** a forma não distingue 90 de 270 (as duas deitam o grupo); 90 é um «Rodar» para a direita. Nos 17 grupos soltos rodados, o 1.º candidato guardado diz 270 em 7, 90 em 4 e 0/180 em 6 (margens baixas): nada que justifique o sentido contrário ao «Rodar» por omissão. Com a paridade certa o Tiago tem no máximo de dar meia volta.
- **Limiar 0,2 mm:** a 96 px/célula 1 px ≈ 0,19 mm; abaixo disso as duas rotações dão juntas iguais à vista e fica a rotação do scan. Na verdade de terreno dos grupos fixados o limiar 0 acertaria mais 1 grupo (41/47 em vez de 40/47): não muda a conclusão.
- **Medido [V]** (cópia de `projects/alpes` por `guarda.py`; `tools/diagnostico/gui/grupos_rotacao.py`): 31 grupos soltos, 29 sem lugar provável (incluídos os 5 já mostrados, avaliados como se nunca o tivessem sido); 17 dos 29 saem rodados a 90, 0 voltam à rotação 0 por não caberem; 26 dos 29 ficam deitados (os outros 3, G0070, G0074, G0095, com diferença 0,11–0,18 mm, dentro da banda morta). Paridade (0/180 contra 90/270) igual à do 1.º candidato guardado: 18/29 (12/17 com ≥ 2 peças, 6/12 com 1 peça); os candidatos destes grupos têm margem baixa (por isso não há lugar provável), por isso isto não é verdade de terreno.
- **Verdade de terreno (grupos fixados, âncora conhecida) [V]:** paridade da regra das cordas igual à da âncora em 53/66 (40/47 com ≥ 2 peças, 13/19 com 1 peça); regra antiga (rotação 0) 30/66 (21/47, 9/19); 1.º candidato 59/65 (46/46, 13/19), mas nos `legado_scan` a âncora veio do candidato (circular); só nos 11 fixados à mão: cordas 6/11, rotação 0 6/11, candidato 7/11. Nota: as cordas de uma peça variam ±1–2 mm (cantos, sombra; as células do cortante não são todas iguais), por isso numa peça sozinha a regra acerta pouco mais do que a moeda; com várias peças acerta ≈ 85 %. A regra serve o visual (as juntas fecham na rotação em que a forma medida tem o aspeto da célula), não a localização.
- **Juntas [V]** (`tools/diagnostico/gui/grupos_juntas.py --rot inicial` contra `--rot 0`, 240 px/célula, código novo): nas 27 juntas dos 13 grupos rodados com ≥ 2 peças, faixa transparente perto dos cantos (alfa < 128) p95 0,83 → 0,22, máx. 1,00 → 0,46 mm; varrimento 8–92 % do lado mediana 0,23 → 0,00, p95 1,06 → 0,52, máx. 1,23 → 1,31 mm (uma junta W|E de G0080 piora; cantos maus de uma peça); |junta do tabuleiro| mediana 0,46 → 0,22, p95 1,06 → 0,66 mm. Todas as 45 juntas: transparente p95 0,76 → 0,52, máx. 1,00 → 0,77 mm. G0072: junta W|E 1,00 → 0 mm. Capturas `docs/gui/screenshots/2026-11-29c/` (G0072, G0080: rotação 0 à esquerda, a nova à direita, sobre magenta).
- **Testes:** `tests/test_grupos.py` (grupo sintético «de lado» numa célula 18,5 × 17,9 sai a 90; a rotação deitada não cabe → rotação 0; célula quadrada → 0; lugar provável mantém a rotação do candidato); `tests/test_server_grupos.py::test_mostrar_lying_rotation_is_the_programs_not_tiagos` (linha sem `rodado`, «Fixar» com `rot_fonte: programa`). Nenhum teste antigo afirmava a rotação 0 de um grupo «de lado»: os perfis sintéticos têm célula quadrada, por isso ficam na regra antiga sem mudança.
- **Decisão em aberto (técnica, não implementada):** o sentido da rotação deitada é sempre 90 (`LYING_TURN`). Alternativa: usar o sentido (90 ou 270) do 1.º candidato guardado quando este tem a paridade 90/270; poupava meia volta em parte dos grupos (nos 17 rodados o 1.º candidato diz 270 em 7, 90 em 4, 0/180 em 6), mas os candidatos destes grupos têm margem baixa e não há verdade de terreno sobre o sentido. Fica para decidir depois do teste do Tiago («aparece deitado; de pernas para o ar?»).

## 2026-11-29d — pedidos do Tiago para depois dos ecrãs; F3 (Peças e Importar scan); «Descartar» com desfazer

- **Backlog (pedidos do Tiago de 2026-11-29, para DEPOIS dos ecrãs; não feitos nesta ronda):**
  1. Grupos soltos: o «Mover» deixa de ser botão; um grupo selecionado já se arrasta; enquanto se move, botões «Rodar à esquerda» / «Rodar à direita».
  2. ~~Bug: procurar a peça P0980 na lupa mostra «ainda não foi colocada» mas sem a imagem/recorte da peça no painel lateral.~~ **Resolvido nesta ronda** (ajuste 2 do Tiago na aprovação do plano): a lupa numa peça solta sem cartão no Montar abre o painel da peça solta, com a imagem, a folha marcada, o saco e o nº. Confirmado numa cópia de `projects/alpes` (`guarda.copytree`): lupa → P0980 (saco 4 · nº 22) mostra o painel com a imagem, a 1366 e a 390 px [V].
- **F3 (ESPEC §4.7, §4.8, §8.7 P9/P11/P13):** os separadores «Peças» e «Importar scan» da GUI nova deixam de ser provisórios e deixam de levar à GUI antiga.
  - **Peças:** `src/pecas.py` (puro) + `GET /api/pecas` (`Gui.pecas_json`: `montar_json` + `lots_json` + `mesa.is_loose`, sem cache própria: o custo é o do `/api/montar`). Um filtro por peça, por prioridade: `tabuleiro` (colocada) > `descartada` > `grupo` (em secção solta visível) > `buscar` (tem cartão na fila do Montar, também «Colocar aqui») > `espera` (o resto: soltas sem sugestão, pares, guardadas à parte fora da fila, segundos scans marcados «repetida»; P13). Blocos: sacos do mais recente para o mais antigo, depois as peças sem saco num bloco por folha («Peças antigas · folha N», por ordem do scan). Rótulo «grupo N» = número do id do grupo (o mesmo grupo tem o mesmo número em todos os sacos; não é o código G####). O filtro só esconde por CSS; os mosaicos são reaproveitados entre desenhos (as miniaturas ficam); as miniaturas pedem-se só quando o mosaico entra na área visível (`IntersectionObserver`, margem 300 px, 4 de cada vez, 2 novas tentativas). A versão das miniaturas é a da 1.ª carga da sessão (`S.pecasV`): um recorte corrigido só muda a miniatura de «Peças» depois de recarregar a página (o painel da peça usa a versão de agora).
  - **Layout:** «Peças» e «Importar scan» ocupam a largura toda; o tabuleiro fica por baixo com `visibility: hidden` e `inert` (o SVG mantém o tamanho, por isso o `board.js` não mede zero). A lupa usada nestes separadores volta primeiro ao Montar (só com texto válido); o resultado da lupa fecha ao entrar neles.
  - **Painel da peça:** peça com lugar (colocada ou «por confirmar») → o painel do lugar da F2, com «Voltar às peças»; as outras → painel da peça solta (`pecas.js`, `soltaEl`), dentro de «Peças» (a grelha fica escondida, filtro e scroll guardados) ou no painel do Montar (vindo da lupa). Imagem rodada como fica no tabuleiro quando há pose prevista, senão como foi digitalizada (C20); «Ver o grupo»; propostas com «Ver lugar» / «Ver o cartão»; «Corrigir recorte» (ponte da GUI antiga, F5); «Algo está errado» (`reportBlock` passou a receber o painel dono); «Mais opções › Não é uma peça / está repetida» só para soltas e pares (o que `Project.discard` aceita), com confirmação no painel antes; numa descartada, «Afinal é uma peça: voltar a pô-la nas peças».
  - **Importar scan:** `importar.js`; três passos; nº do saco proposto pelo servidor (`Gui.proximo_saco` = 1 + máx. dos sacos dos scans e dos trabalhos em fila / a correr, em `GET /api/import_queue` e no SSE `queue_changed`; a GUI antiga usa-o também, junto com o cálculo dela); dpi em «Mais opções»; a fila em linhas compactas (Cancelar só em fila, Repetir só falhado/cancelado: as regras de `ImportQueue`); fim: «Encontrei N peças no saco L; K podes ir já buscar» (K = itens do `/api/montar` com esse saco, atualizado a cada recarga do Montar) com «Ir montar» e «Ver o saco». Mudar a ordem da fila (▲/▼) fica na GUI antiga até à F5 (inventário I7).
- **«Descartar» com desfazer (ajuste 1 do Tiago):** ação nova no log `piece_undiscarded` (`Project.undiscard`, `confirm(undiscard=True)`, `--desfazer-descarte` no CLI, `acao: "undiscard"` em `POST /api/confirm`). O evento guarda `to` (estado de antes), `cell` (a célula de uma guardada à parte), `falsos_alarmes` (os que o descarte apagou), `discard_t` e `desfaz: true`; o estado de antes sai do replay do log até ao último `piece_discarded` dessa peça. O que mudou entretanto é respeitado: `emparelhada` sem par ativo volta `solta`; uma célula guardada já ocupada não é devolvida. Teste de ida e volta (`tests/test_pecas.py::test_descartar_e_desfazer_da_o_replay_de_antes`, 4 casos: solta, par, guardada à parte, com falso alarme): `replay(log)` depois de descartar + desfazer = o de antes (tabuleiro, peças, pares, falsos alarmes) [V]. Confirmação antes mantém-se; faixa «Desfazer» como nas outras ações (no Montar e em «Peças»). **Compatibilidade:** ação nova: um checkout anterior a esta ronda deixa de ler um log que a tenha (o preço já pago por `piece_resegmented`, `position_cleared`, `same_as_cleared`).
- **Decisões por defeito desta ronda (a confirmar pelo Tiago):** «Mudar de saco» e importar folhas de montado/blocos ficam só no CLI; sacos do mais recente para o mais antigo, legado no fim um bloco por folha; guardadas à parte contam como «À espera» (P13), mas o painel que abrem é o do lugar (têm lugar).

## 2026-11-29e — F5 parte 1 da GUI nova: «Corrigir recorte», miniaturas vivas, «Ajustar posição»

- **Um só motor (núcleo partilhado):** o editor por traços saiu de `src/web/editor.js` para `src/web/editor_core.js` (estado `S.ced`, traços, laço/pincel/borracha, marcas, histórico, pinça/toque, resolução ao vivo com debounce e `seq`, vértices, gémea, `cedSaveBody` = o corpo do `POST /contorno`); `editor.js` fica só o anfitrião da interface completa (a janela, a faixa da gémea, o texto do estado, voltar à gaveta). Ganchos do anfitrião: `build`, `sair`, `confirmar` (Promise; a GUI nova não usa `confirm()` nativo), `depoisDeGravar`, `status`, `sugRender`, `vistaSaiDaGrelha`. O mesmo para a pose: `src/web/pose_core.js` (geometria, camada `#pose-layer`, arrastar, pega, Alt+roda, setas/Q/E em `poseKeyMove`, avaliação ao vivo, `poseSaveBody`) e `pose.js` com o painel da interface completa. As duas interfaces mandam o mesmo corpo por construção; medido nas duas cópias (ver o ficheiro da ronda).
- **GUI nova:** `src/web/novo/recorte.js` (ecrã `#ced` por cima de tudo, maquete `Editor.dc.html`: «Tirar» = marca fundo, «Acrescentar» = marca peça, «Tamanho do pincel» 2–30, «Desfazer», «Recomeçar», «Como fica», «Guardar»/«Cancelar», «Usar o recorte da peça gémea»; em «Mais opções»: laço, borracha, «Incerto», «Refazer», vistas Scan/Atual/Diferença/Lado a lado, «Afinar vértices», nota, ajuda e «Voltar ao recorte automático») e `src/web/novo/posicao.js`. Entradas: `#p-recorte` (painel do lugar), `#ps-recorte` (peça solta, também em «Peças»), `.grp-recorte` (painel do grupo). A ponte `/?peca=…&contorno=1` saiu das três; `openFromUrl` da antiga fica. Textos sem P#### nem medidas (o estado diz «Pronto para guardar.» / «Igual ao recorte guardado.» / «Assim não dá para guardar…»). Duplo clique na imagem ajusta a vista e tira os dois pontos que os cliques pintaram (os pincéis pintam no clique).
- **Recorte com desfazer (ajuste 1 do Tiago):** endpoint novo `POST /api/pieces/{id}/contorno/repor` (`Gui.reset_contour` → o mesmo código de `save_contour`, com `_linha`): `{para: "automatico"}` escreve uma linha *reposição* (`metodo: "reposicao"`, `contour_px` = o contorno da segmentação) e re-segmenta a folha (o caminho de reposição que já existia); `{para: "registo", n}` volta a escrever a n-ésima linha da peça tal como está (o mesmo `contour_px`, `aresta_px`, traços, índice; `motivo: "desfazer"`, `derivado_de` = o seu `t`), aplicada por `rebuild_piece`. `POST /contorno` e `…/repor` devolvem `desfazer` (o corpo do pedido inverso, com `linhas` = contagem de linhas da peça depois da escrita: o desfazer recusa-se se outra escrita veio pelo meio). Re-resolver os traços antigos pelo `POST /contorno` não servia: o índice deriva-se do contorno ATUAL, que já é o novo. O contorno manual do Tiago não é recalculado: volta exatamente a mesma linha.
- **Miniaturas vivas:** `S.pecaV[pid]` (contador por peça) sobe com o SSE `piece_changed` (que a GUI nova passou a ouvir) e depois de gravar; entra no `v=` das miniaturas de «Peças» (`pcUrl`, base da sessão + contador), dos painéis (`pv(pid)`, `data-pv`) e no endereço da imagem dos grupos que têm a peça (`pngUrl`). Só as imagens dessa peça e dos grupos dela voltam a descarregar.
- **Ajustar posição (P8):** em «Mais opções» do painel da peça no lugar (só colocadas). Por omissão só a peça e a pega de rotação (`#pose-layer.sem-contornos`); «Mostrar contornos» mostra o dela e o das vizinhas. Folgas N/E/S/O em números («0,2 mm de folga» / «sobrepõe 0,3 mm») e a consistência numa frase; sem linhas no tabuleiro. **Limite ±15°** face à rotação automática (duro: arrastar, teclas e roda ficam presos, com «Para rodar mais, usa «Rodar» no grupo ou no lugar»); dx/dy com os limites do servidor. «Alinhar a 90°» saiu (contraria o ajuste fino); «Ver a posição automática» só pré-visualiza. Desfazer pela faixa: gravar → `POST /pose` com a manual de antes ou `…/pose/repor`; repor → `POST /pose` com a de antes. A faixa não aparece enquanto se ajusta (evita desfazer outra coisa a meio).
- **Por defeito (a confirmar pelo Tiago):** ±15° é limite duro relativo à automática; diagnóstico (selos, áreas, atalhos) para a F5 parte 2. A decisão por defeito «Sem desfazer para o recorte» foi substituída pelo ajuste 1.

## 2026-11-30 — F5 parte 2 da GUI nova: Diagnóstico, ▲/▼ da fila, «Mudar de saco», folhas de montadas e blocos pelo servidor

- **Diagnóstico na GUI nova** (`src/web/novo/diagnostico.js`, ESPEC §4.11): ecrã na largura toda (`#app.largo`), aberto pelo menu («Diagnóstico» e «Atividade do programa»), com 7 secções e contadores: Números das sugestões (peça por saco e nº ou P####, lugar por linha e coluna, ou «Ver números» no «Porquê esta peça?» e nos painéis; tabela Medida/Valor/Limite/Passa a partir de `/api/pieces/{id}`, `/api/cell/{l}/{c}` e `/api/holes/{l}/{c}`; «Sugestões não mostradas»), Atividade (`/api/atividade` + SSE `atividade`, filtros, ficheiro do registo, «Limpar a vista», a fila inteira com ▲/▼), Problemas reportados (abertos/todos/eliminados, captura, histórico, fechar/reabrir/eliminar/restaurar com nota por `reports.set_state`, editar o texto, inversa no «Desfazer»), Peças suspeitas (Mostrar no tabuleiro, Falso alarme/Restaurar com inversa, falsos alarmes ativo/obsoleto), Rejeições e acertos, Buracos (agrupamento de `src/web/holes_core.js`, partilhado com `holes.js`: as constantes e `holeGroupOf` mudaram só de ficheiro), Manutenção (`/api/status`, ficheiros das importações, gestos e teclas, legenda completa). P####, classe e mm só aqui (`tests/test_gui_novo_f5b.py::test_sem_numeros_fora_do_diagnostico`).
- **Nenhuma ligação da GUI nova abre `/`** (`#m-diag`, `#m-atividade`, `#m-completa` → Diagnóstico › Números, `#m-pausa` → Rejeições e acertos; `tests/test_novo_sem_links_antigos.py`). A GUI antiga continua em `/` e continua a de omissão (F6).
- **`GET /api/rejeicoes`** (só leitura, cache pela versão do log): `src/diagnostico.py::rejeicoes` lê o log porque `model.rejections` só guarda (peça, lugar, origem): data e meta do último `twin_rejected`/`hole_rejected` com esse triplo, motivo do último `rejection_noted` ligado por `ref_t`. Os pares rejeitados (`pair_rejected`) não entram (não estão em `model.rejections`).
- **«Anular» uma rejeição e o seu desfazer:** «Anular» = `acao: undo_reject` (já existia); a resposta traz agora `inversa = redo_reject`. `acao: redo_reject` (novo em `/api/confirm`, `confirm(redo_reject=)`) volta a gravar o evento original com os mesmos campos e um tempo novo (`hole_reject(meta=…)` no molde do buraco, `log_event` na gémea): **nenhuma ação nova no log** (os checkouts antigos continuam a ler). Repor uma rejeição já em vigor é erro e não grava nada.
- **«Mudar de saco» move a folha inteira** (decisão aceite): o saco é da folha (invariante «lote da peça = lote do scan»), por isso mudam todas as peças da folha; a GUI diz antes quantas e o nº novo da peça (`GET /api/relot/previsao`, `Project.lote_plan`, sem gravar). `acao: relot` em `/api/confirm` chama `confirm.relot` (o do CLI `--relot`, sem mudar o comportamento).
- **A inversa do `relot` repõe os números de antes com `numbers=`** (decisão aceite): `Project.set_lote(..., numbers={peça: n})` (novo; valida que estão todas as peças da folha, sem repetidos nem choques no saco de destino) e `confirm.relot(numbers=)`. Uma renumeração de volta não chega: se a folha não era a última do saco de origem deixava um buraco e dava números novos (teste: folha do meio do saco 3, nº 4–5 → saco 4 nº 2–3 → de volta por renumeração daria 8–9; pela inversa 4–5). O evento continua a ser `lote_changed` com `pieces` (o replay já os aplicava): nenhuma ação nova no log. O cálculo saiu de `set_lote` para `lote_plan` sem mudar o comportamento (testes de lotes de `tests/test_state.py` verdes). Escondido em peças do legado (sem saco). O `/api/fetch` passa a servir o saco e o nº atuais da peça (sem reconsulta).
- **Folhas de montadas e de blocos pelo servidor** (decisão aceite: o servidor reconsulta no fim, como as soltas; o CLI não reconsulta; `solve_project_sections` continua só no CLI/rebuild): `POST /api/ingest` com `tipo` (soltas | montado | blocos), `pagina` (pNN ou só o número) e `auto_anchor` (omissão ligado = sem `--no-auto-anchor`); legado = um ficheiro de uma página, sem saco. Os trabalhos da fila levam `tipo`, `pagina_legado`, `auto_anchor` (um `job_added` de soltas fica igual ao de antes); `Gui._legacy_sheet` segmenta fora do `wlock` com a mesma chamada de `legacy.ingest_page` e grava sob o `wlock` com `legacy.ingest_page(..., segment=)` + `save`, o mesmo do CLI. Comparado numa cópia (`tests/test_server_ingest_legado.py`): `montado_p01` (43 peças, 7 grupos, 3 fixados) e `blocos_p01` (28 peças, 11 grupos, 0 fixados) pelo CLI e pelo servidor dão as mesmas peças, contornos, grupos, candidatos, notas e tabuleiro [V]; sem «Fixar automaticamente» nenhum grupo fica fixado [V]; a mesma página outra vez falha sem gravar nada [V].
- **«Reconstruir ativos desatualizados»:** o servidor só o faz no arranque (`_check_stale`); não há POST, por isso não há botão (decisão aceite); o Diagnóstico › Manutenção diz isso.
- **Destino de cada elemento:** coluna «GUI nova (2026-11-30)» em `docs/gui/redesenho/F0_INVENTARIO.md` (141 linhas, 127 sem falta, 14 com uma parte em falta: pré-visualização do encaixe no tabuleiro, números e filtros dos grupos soltos, menu de botão direito das imagens, R####/S#### na lupa (decisão c), pares rejeitados, RMS da gémea, miniaturas dos reports, chip «conflito: gémea diz», «É aqui» da F6).

## 2026-11-30 — Esperas e verificações de uma ronda (escolha do Tiago entre as propostas da investigação dos tempos)
- **Aplicadas (só regras, nenhum código):** P1 (nunca esperar por um texto num ficheiro; `run_in_background` + notificação), P2 (`timeout` dentro dos comandos longos: suite 2400 s, verify 900 s, prova 600 s), P5 (só testes da área durante a ronda; suite completa uma vez, no fim), P6 (verify `--rapido` no início, antes de editar), P7 (verify `--rapido` no fim, salvo ronda que toque segmentation/shape/fit/twin ou `projects/`), P8 (prova da GUI uma vez, no fim, só se a GUI mudou). Texto em `CLAUDE.md` (Routing) e no fim de `.claude/agents/implementer.md` e `helper.md`.
- **Não aplicadas (por decisão do Tiago):** P3 (`pytest-timeout`), P4 (parar tarefas de fundo antes de entregar), P9 (`pytest-xdist`), P10, P11, P12. Números e riscos em `docs/prompts/2026-11-30-tempos-rondas.md` §4.
- Ganho previsto [NT]: ≈ 15–35 min por ronda de GUI; confirmar nas próximas rondas pelos transcripts.

## 2026-11-30 — F6 passo 1: a GUI nova em «/», a antiga em «/antiga/»; «Ver encaixe», pares rejeitados, copiar/guardar imagem

- **A GUI nova é a de omissão** (decisão do Tiago): `GET /` serve `src/web/novo/index.html` (também `/?ui=novo`); a antiga em `GET /antiga/` (os ficheiros dela por uma montagem `StaticFiles` em `/antiga`, com os caminhos relativos de sempre); `/novo`, `/novo/`, `/novo/index.html` e `/index.html` respondem 307 para `/` com a pesquisa (marcadores e ligações de telemóvel antigos); `/antiga` → `/antiga/`. O `index.html` da nova passou a caminhos absolutos (`/core.js`, `/novo/novo.js`, …), que resolvem em qualquer endereço; a montagem em `/` deixou de ter `html=True` (as páginas são rotas). `--ui` tem `novo` por omissão (anuncia `/`, também nas linhas da rede local); `--ui antiga` anuncia `/antiga/`; `tools/abrir_mesa.ps1` abre `/` no PC e no telemóvel. A nova não menciona `/antiga` em lado nenhum (`tests/test_novo_sem_links_antigos.py`, alargado). A antiga não é removida: é o passo 2, depois do OK do Tiago.
- **`Cache-Control: no-cache` nas duas páginas principais** (acrescento do Tiago na aprovação): o browser do telemóvel revalida `/` e não mostra a GUI antiga guardada nesse endereço depois da mudança; já era o caso pelo middleware dos ficheiros da página, agora é explícito na rota (`tests/test_server_f6.py::test_paginas_principais_sem_cache`).
- **«Ver encaixe»** (B13/H3 do inventário; `src/web/novo/encaixe.js`): no painel do lugar vazio (bloco «Peças que podem encaixar aqui», as 3 do molde, e na sugestão do cartão quando a peça tem desenho) e em Diagnóstico › Buracos. Desenha na camada nova `#lyr-encaixe` com `holeDraw` (movido de `holes.js` para `holes_core.js`, a antiga usa o mesmo), a partir do `desenho` de `GET /api/holes/{l}/{c}` (sem lógica nova no servidor). Uma faixa por cima do tabuleiro diz a peça (saco · nº) e o lugar e tem «Voltar»; «Voltar» e Esc repõem a vista (`S.vb`) e o ecrã de antes (o painel fica aberto; do Diagnóstico volta à mesma secção com o buraco aberto). Uma 2.ª «Ver encaixe» seguida guarda a vista de antes da 1.ª.
- **Pares de peças soltas rejeitados no Diagnóstico** (RJ1): `GET /api/rejeicoes` passa a trazer `pares`/`n_pares` (`src/diagnostico.py::pares_rejeitados`: pares com `estado == "rejeitado"`, data do último `pair_rejected`, motivo do «Porquê?» por `ref_t`, `anulavel` = as duas peças soltas, a regra de `Project.unreject_pair`); `n` continua a contar só as rejeições peça × lugar. «Anular» = `undo_reject` com `{pair}` (o caminho que já existia, `pair_unrejected`); a inversa é `redo_reject` com `{pair}`, que volta a rejeitar com `Project.reject_pair` só um par `proposto`. Nenhuma ação nova no log; ida e volta com o replay igual (`tests/test_server_f6.py`). Um par com uma peça já fora das soltas fica na lista sem «Anular», com a frase de porquê.
- **Copiar / guardar a imagem de uma peça** (X5): o menu do botão direito da antiga saiu de `app.js` para `src/web/png_core.js` (partilhado; o comportamento e os rótulos da antiga não mudam: `tests/test_gui_png.py`). Na nova: botão direito em qualquer `<img>` de peça (`/api/pieces/P####.png?…pose=board|scan`) → «Copiar imagem» / «Guardar imagem»; para o toque, «Copiar imagem» / «Guardar imagem» em «Mais opções» do painel da peça no lugar e da peça solta («Mais opções» passa a existir sempre nesses painéis). Sem Clipboard (fora de localhost/https, p. ex. o telemóvel pela rede de casa) só aparece «Guardar imagem». Ícones Lucide novos: `eye`, `copy`, `download`.
- **Os números dos lugares candidatos dos grupos soltos não passam** (ME5; decisão do Tiago): zona, rotação e margem de cada lugar candidato ficam só na antiga e saem com ela no passo 2.
- **Testes da antiga que passaram de `/` para `/antiga/`:** `test_gui_atividade`, `test_gui_buscar_buracos`, `test_gui_contorno`, `test_gui_detalhe_prioridade`, `test_gui_fila`, `test_gui_flows`, `test_gui_guardadas`, `test_gui_holes`, `test_gui_layout`, `test_gui_mesa`, `test_gui_mesa_b`, `test_gui_png`, `test_gui_pose`, `test_gui_reports`, `test_gui_search`, `test_gui_suspeitas`; parametrizações `["/novo/", "/"]` → `["/", "/antiga/"]` em `test_gui_f2c` (3 testes) e `test_gui_novo_f2c` (erros do browser); `test_gui_f2c::test_page_files_are_revalidated` com `/` e `/antiga/`; `test_montar::test_switch_routes` e `test_gui_novo::…` (o interruptor `/?ui=novo` já não redireciona). Os testes da nova que abrem `/novo/` continuam a passar pelo redirecionamento.

## 2026-11-30 — Diagnóstico do céu (só medição; `docs/diagnostico/ceu/DIAGNOSTICO.md`)

- **Premissa do Tiago verdadeira como contagem [V]:** 547 soltas com aspeto de céu pela imagem (classificador `cell_scores` contra a arte: 368/369 céu, 0/346 não-céu nas colocadas) + 18 em grupos soltos para 527 vazios; π (mistura, m = 1) 0,78 [0,59; 0,92].
- **Funil dos 527 vazios [V]:** 449 sem vizinha, 65 com 1 vizinha (17 «média»), 11 com 2+ e margem < 1,5, 2 perdidos pela afetação; 0 mostrados (nem encaixe nem gémea; 523/527 gémeas vazias).
- **Defeitos encontrados, não corrigidos (ronda de medição):** (1) `fit.assign` deixa um buraco de 1 vizinha «sem» tirar a 1.ª a um «alta» ((3,51) P1471, (6,15) P1342: as duas «alta» do tabuleiro); (2) P0099 colocada sem `theta_deg` não é vizinha no molde (`render.initial_theta`). Testes `tests/test_ceu_afetacao.py` (dois `xfail(strict=True)`).
- **Simulação [NT, aceita tudo como certo]:** V0 (regra de hoje) +0 (+6 com a afetação corrigida); V1 (1 vizinha com margem ≥ 1,5) +68, precisão LOO 0,97–0,997 (π 0,5–0,9); V2c (margem ≥ 1,3, afetação corrigida) +142, 0,90–0,98 a m = 1; V3 (top-3) +335, 0,52–0,85 a m = 1.
- **Achado técnico [V]:** com 1 vizinha a forma de um lado só não discrimina (top-1 ≈ 0,1); decide a imagem, e a tira das peças de lotes é muito pior do que a do legado nas mesmas filas (margem ≥ 1,5 só pela imagem 0,37 contra 0,91, filas 1–3) e mesmo na mesma folha (0,33). Causa por medir [NT].
- **Por decidir (Claude do Project + Claude Code):** correção da afetação (só lugares mostráveis, ou «alta» primeiro); pose registada no molde quando o log não a tem; investigação da tira de imagem das peças de lotes. **Pelo Tiago:** a regra (V1 / V2c / lista de 3), ver o «Precisa de ti» do ficheiro da ronda.


## 2026-11-30 — Céu, regra (a): sugestões de 1 vizinha, afetação por camadas, pose do molde (`docs/prompts/2026-11-30-ceu-regra-a.md`)

- **Decisão do Tiago:** «(a) e corrigir defeitos» (variante V1 do diagnóstico).
- **Afetação conjunta por camadas (defeito 1):** `fit.assign` afeta primeiro os buracos «alta» entre si, depois os buracos de 1 vizinha que a regra (a) mostra, depois os outros com as peças que sobram. Escolhido «alta primeiro» e não «todos os mostráveis juntos»: o custo de 1 vizinha é de um só lado, mais baixo e mais ruidoso do que a média de 2–4 lados (é o mecanismo do defeito), e a «alta» tem 70/70 na mesa; um buraco de 1 vizinha que perde a sua 1.ª deixa de ser sugestão (conflito), não mostra a 2.ª.
- **Pose do molde (defeito 2):** `fit.placed_theta` = pose do log, senão da secção, senão a pose registada que o tabuleiro desenha (`render.registered_theta`). Nenhum dado mudado. P0099 é TTTT e o registo pelos cantos é ambíguo (θ 79,8°, escolhido pelo resíduo); indício de que está certo [V indireto]: (5,59) tem a mesma 1.ª (P1162) com 1 vizinha e com 2, e o custo do lado de P0099 (≈ 1,03) é mais baixo do que o da outra vizinha (1,14).
- **Regra (a):** `sugestao = uma_vizinha` quando m = 1, d1 ≤ `t_abs` (com `t_abs` calibrado) e d2/d1 ≥ `margin_one`, e só em zonas com `dE_p90` calibrado (`fit.uma_zone_ok`, a condição do `aceite` da gémea; nos Alpes só o céu): a folha de contacto das 20 sugestões da 1.ª corrida mostrou (42,17) (relva) com uma peça amarela/laranja e (19,63) duvidosa; as 17 do céu coerentes. Medido numa cópia: 17 sugestões «1 vizinha», todas no céu, 0 conflitos; 3 «alta» mostradas ((3,51) P1471, (6,15) P1342, (5,59) P1162; antes 0); LOO lotes m = 1 precisão 0,991 a π 0,78; simulação V1c +70 no céu [NT na mesa]. Limiar lido do perfil: `calibration.buraco.margem_uma_vizinha` se existir, senão `margin_min` (1,5 = o V1); `calibration.buraco.uma_vizinha: false` desliga. O `puzzle.json` não foi editado: o valor já está no perfil (`margin_min`), e mudar o ficheiro invalida as caches de tiras e lados (chave com o sha1 do perfil) e bloquearia o commit (alterações do Tiago em `projects/alpes`). Nenhuma mudança no limiar «alta».
- **Contador próprio:** `fit.rule_counter(regra)`; a decisão conta pelo campo `regra` gravado no `hole_confirmed`/`hole_rejected` (novo em `HOLE_META`; o servidor escreve a `sugestao` do buraco); mesma janela e limite (≥ 3 rejeições nas últimas 20), independente; reativar = `holes_alta_resumed` com `regra: uma_vizinha` (sem ação nova; um checkout antigo leria esse evento como reativação da «alta», efeito só informativo). As decisões «média» de 1 vizinha anteriores (página «Buracos», sem `regra`) não contam.
- **GUI:** Montar da GUI nova: cartões «buraco» com `decision: uma_vizinha`, sempre «a confirmar por ti», depois dos «alta» do mesmo saco, uma vez por peça (uma gémea ou «alta» da mesma peça manda), nunca fundidos; linha «Pelo encaixe, com só uma peça ao lado: experimenta na mesa antes de a deixar.»; `GET /api/holes/uma_vizinha`, `/api/fetch.buracos_uma_vizinha`, `POST /api/holes/alta/reativar {regra}`; Diagnóstico › Rejeições e acertos com dois cartões de contador. A GUI antiga não os mostra em «Vai buscar» (caminho não partilhado; a antiga está a sair).

## 2026-12-01 — F4b: grupos montados pelo Tiago entre peças soltas (`docs/prompts/2026-12-01-grupos-entre-soltas.md`)

- **Só com a resposta do Tiago:** `projects/alpes/grupos_propostos.json` (gerado por `tools/diagnostico/grupos_soltos/propostas.py` a partir de `quadrados_17.json`; configuração versionada, o único ficheiro novo em `projects/`) lista 13 propostas: os 17 quadrados fundidos pelas peças partilhadas (Q01+Q12 = 7 peças; Q07+Q08+Q16+Q17 = 11 peças; os outros 11 de 4), com a coerência das posições e rotações das peças partilhadas conferida (68/68 ligações dos quadrados viradas para a parceira no referencial fundido, `tests/test_propostas.py`). Nenhum grupo é registado sem «Tenho assim» / «Está diferente».
- **Ações do log (e como se desfazem):**
  - `section_registered` (existente) ganha campos opcionais na secção: `rot_local {peça: 0..3}` (o lado k olha a direção `DIRS[(k - rot) % 4]`, a convenção de `quadrados_17.json` e de `fit.theta_for` com sigma +1), `proposta`, `fonte: "tiago"`. As secções do legado ficam com o dicionário de antes (`Section.to_dict` omite os campos vazios). Uma peça já `colocada` entra no grupo sem mudar de estado nem de célula (`register_section(aceitar_colocadas=True)`; o replay só passa a `em_seccao` as que não estão colocadas).
  - `section_dissolved` (nova, `desfaz: true`): o desfazer de «Tenho assim» / «Está diferente»; só num grupo não fixado; as peças voltam a `solta`/`emparelhada` (a regra de `pair_rejected`), as colocadas ficam como estão; a secção sai do modelo.
  - `group_proposal_declined` (nova): «Não tenho / desmanchei» `{proposta, pecas}`; desfaz-se com `group_proposal_restored` (nova).
  - `section_unanchored` passa a poder levar `desfaz: true` (o desfazer do «Encaixa» de um cartão de grupo; tira a decisão do histórico).
  - `hole_rejected` aceita a origem `grupo` («Não encaixa» de um cartão de grupo; peça = a peça do grupo que ganhou o lugar; campos `grupo` e `ancora` em `HOLE_META`); desfaz-se com o `rejection_undone` de sempre.
  - **Preço:** um checkout anterior a 2026-12-01 deixa de ler um log com `section_dissolved`, `group_proposal_declined` ou `group_proposal_restored` (o mesmo preço de `piece_resegmented`); um `section_registered` com os campos novos também o faz falhar (`Section(**d)` com chaves desconhecidas).
- **Pose por peça:** `render.section_theta` (usado por `render.initial_theta` e `grupos.group_theta`) usa `rot_local` quando a secção o tem (`render.layout_theta`: média circular dos 4 lados), senão a regra do legado (rotação da página), bit a bit igual (`tests/test_grupos_tiago.py::test_legacy_group_theta_unchanged`). Prova visual: as 13 propostas desenhadas como ficariam (`docs/diagnostico/grupos_soltos/f4b/folha_propostas.png`): todas fecham; folgas de cantos nas 66 juntas mediana 0,63 mm, p95 1,13 mm, máx. 1,71 mm (Q03, P1210|P0982) contra o limite de 1,5 mm fixado antes [F numa junta; uma rotação errada dá ≈ 9 mm].
- **Candidatos:** depois de «Tenho assim», `grupos.group_candidates` (`locate.locate_group` com o recorte de cada peça rodado para o referencial do grupo, lados F, sem espelho, `prior_expect = 0`) → `section_candidates_updated`, para o `likely_place` funcionar como no legado.
  Medido numa cópia [V]: das 13 propostas, só o grupo de 11 peças fica com lugar provável pela cor (margem 1,66); as outras 1,00–1,30. O 1.º candidato do Q11 fica a uma coluna da âncora que o encaixe dá: no céu o cartão vem do fallback, não da cor.
- **Peças já colocadas (ponto 4):** `grupos.implied_anchor` (cada peça colocada vota na rotação inteira do grupo mais perto da sua pose, ±30°, e na célula); um voto só = cartão «colocadas» («o resto do grupo vai aqui»); votos diferentes = o grupo fica sem esse cartão e `grupos_caidos` diz qual a peça. `mesa.check_position` aceita a célula da própria peça colocada; «Fixar» salta-a (`ja_colocada`): 0 conflitos, 0 duplicados (`tests/test_server_f4b.py::test_placed_member_gives_the_group_card_and_no_duplicate`). «Tirar do lugar» de uma dessas peças devolve-a ao grupo (`em_seccao`). Um grupo com todas as peças colocadas à mão deixa de ser solto.
- **Montar (fallback do Tiago, obrigatório):** as peças `em_seccao` dos grupos do Tiago não fixados continuam no ranking dos buracos como peças individuais (`fit.pool_ids`; sem restrição de rotação nem reserva de footprint). `Gui.grupo_cards` converte um buraco `alta`/`uma_vizinha` ganho por uma delas na âncora do grupo (`grupos.member_anchor`: rotação do grupo = `rot_local` − rotação da peça no buraco), validada com `grupos.valid` + `rotation_check` (cai com `discordam` e diz porquê); mais as âncoras implícitas e o lugar provável com ≥ 1 vizinha montada (também do legado). Cartão `tipo: grupo` à frente da fila, um por grupo; «Encaixa» = `POST /api/grupos/{gid}/fixar` com o lugar do cartão e `origem: grupo` (a mesma confirmação de um clique do «Fixar aqui»); «Não encaixa» = `POST /api/grupos/{gid}/rejeitar`. Uma peça de grupo nunca aparece sozinha (está `em_seccao`; o «Encaixa» de um buraco pela página Buracos recusa-a com a frase).
  Numa cópia com as 13 propostas confirmadas [V]: 2 cartões de grupo (Q11 em (5,42) rot 90; o grupo de 11 peças em (8,46) rot 270, o mesmo lugar que a cor lhe dá sozinha), 0 caídos, 0 peças de grupos sozinhas.
- **Origem «grupo» à parte:** `montar.track_record` conta `section_anchored` com `anchor.origem == "grupo"` (acerto) e `hole_rejected` origem `grupo` (falha), por zona; desfeitas não contam (`undone_decisions`); «quase certo» só com n ≥ 10 e Wilson ≥ 0,80 da origem `grupo`. O contador e a pausa da «alta» não as contam.
- **6c (critério fixado antes: precisão das conversões ≥ precisão da regra nos mesmos buracos):** leave-one-out com as 38 secções do legado fixadas com ≥ 2 peças, numa cópia, só em memória (`tools/diagnostico/grupos_soltos/f4b_6c.py`, `docs/diagnostico/grupos_soltos/f4b/6c.json`): 57 sugestões em 18 das 38 secções (28 `alta`, 29 `uma_vizinha`; todas com as vizinhas a «confirmar» a rotação); regra 57/57 certas; conversões 57/57 com o grupo inteiro nas células certas (Wilson 0,88–1,0 em cada regra), 0 caídas → passa [V]. Ressalva: a rotação de cada peça no grupo vem da pose com que está no tabuleiro (não independente da pose que o ranking dá); os grupos do legado são das zonas onde o legado está.
- **6a completo não entrou (decisão desta ronda):** passou o critério, mas a restrição de rotação já é automática numa peça sozinha e o bloco na afetação muda `fit.assign` para todos os buracos (o caminho «alta» verificado na mesa); com o fallback a dar 57/57 fica como decisão pendente.
- **Lista «Grupos soltos»:** bloco «Grupos que montaste: confirma (N)» no topo, contador «N a confirmar» no comutador; ordenar pelo nº de peças (botão com os ícones Lucide `arrow-up-narrow-wide` / `arrow-down-wide-narrow`; 1.º clique ascendente, depois alterna; `localStorage` `novo-grupos-ordem`; sem escolha, a ordem do servidor).
- **Grupos do legado depois de `e13a071` (ponto 5):** `GET /api/grupos` igual em `e13a071` e agora numa cópia: 31 grupos (72 peças), 6 no tabuleiro (os que o Tiago mostrou/moveu), 0 com lugar provável, 0,8 s [V]. Os grupos aparecem na lista; no tabuleiro só os 6 que já tinham posição: um grupo sem lugar provável não se desenha sozinho (decisão F4b a de 2026-11-24). Não é um bug de `e13a071`; o que faltava eram os 17 quadrados.

## 2026-12-01 — Buracos óbvios sem sugestão + nível «a testar» (`docs/prompts/2026-12-01-nivel-a-testar.md`)

- **Diagnóstico (A, só medição, antes de mudar regras):** replay do log desde 2026-11-30 20h (65 momentos, `tools/diagnostico/ceu/d1201_sem_cartao.py`): só 4 buracos do céu com ≥ 3 vizinhas ficaram sem cartão, todos com m = 3, nenhum com 4: (5,33), (8,11), (9,62) por margem (1,20 / 1,35 / 1,29, d1 ≤ `t_abs`) e (5,62) por afetação em 49 momentos (a 1.ª, P1329, que era a peça certa, ia para outro buraco da camada «resto»; depois margem 1,41; colocada como «alta» às 03:45). Nenhum defeito (vizinhas do molde = vizinhas ocupadas em todos; nenhuma 1.ª de grupo; nenhuma peça certa rejeitada; nenhuma pausa).
- **Leave-one-out (`tools/diagnostico/ceu/d1201_loo.py`, peças de lotes, 197 peças do céu, 2179 subconjuntos de vizinhas m = 1–4):** com a peça presente, d1 > `t_abs` 0 vezes em 677/878/511/113 (m = 1/2/3/4); sem ela, 14–27 %. Com m ≥ 3 e margem < 1,5 a 1.ª acerta 30/30 quando a peça está presente, mas isso só acontece em 4,8 % dos buracos com a peça presente contra 77 % dos buracos sem ela: precisão estimada 0,18 a π 0,78 (a «alta» 0,999). Logo a margem baixa com 3 vizinhas é sobretudo sinal de peça ainda não digitalizada; A(4) não promove esses buracos.
- **Frase «provavelmente ainda não foi digitalizada»:** `fit.absent_hint` (zona com `dE_p90`, m ≥ `AUSENTE_MIN_M` = 1, d1 > `t_abs` ou nenhuma candidata), campo `ausente_provavel` em cada buraco e em `GET /api/cell/{l}/{c}` (lido do ranking já calculado, nunca o espera), linha `#p-ausente` no painel do lugar. Hoje só 1 lugar do céu: as peças que faltam costumam ainda ter alguma peça abaixo de `t_abs`.
- **Nível «a testar»:** faixas fixadas antes de medir (ficheiro da ronda, commit `494034e`): `testar_2a/2b/2c` (m ≥ 2; margem [1,30; 1,5) / [1,15; 1,30) / < 1,15) e `testar_1a/1b` (m = 1; [1,30; 1,5) / [1,15; 1,30)), d1 ≤ `t_abs`, só zonas com `dE_p90`. Regra de ligar (fixada antes): precisão LOO a π 0,78 ≥ 0,70. Ligadas: `testar_2a` (0,93) e `testar_1a` (0,92); desligadas por omissão: `testar_2b` (0,45), `testar_2c` (0,07), `testar_1b` (0,66) (`FitCalibration.testar_off`; o perfil pode mudar com `calibration.buraco.testar = {cortes, desligadas}` ou `false`; o `puzzle.json` não mudou).
- **Afetação:** camadas alta → uma_vizinha → faixas na ordem de `TESTAR_RULES` → resto; um cartão «a testar» só aparece se a 1.ª sobrou das camadas de cima (nunca se mostra a 2.ª no lugar dela). Provado: `tests/test_nivel_testar.py` (30 casos aleatórios) e numa cópia real (sugestões alta/uma iguais com o nível desligado, por omissão e todo ligado).
- **Contador e pausa:** `fit.rule_counter(faixa)` pela `regra` gravada no evento (o servidor já gravava a `sugestao` do buraco), janela 20 / 3 falhas por faixa, reativar com `holes_alta_resumed` + `regra` (sem ação nova no log). Servidor: `Gui.testar_json`, `GET /api/holes/testar`, `/api/fetch.buracos_testar`, `resumo.testar`.
- **Montar:** cartões `buraco` com `decision` = faixa, `a_testar`, `faixa_txt`, sempre «a confirmar por ti», depois de TODOS os cartões dos níveis atuais (por saco, mesma ordem de sacos), antes dos «Guardar à parte»; uma vez por peça. Peças de grupos do Tiago não geram cartão «a testar» (o cartão de grupo só nasce de «alta»/«1 vizinha»; P0160 hoje). Diagnóstico › Rejeições e acertos: um cartão de contador por faixa ligada.

## 2026-12-01 — «Encaixa» mais rápido (especulação) e pensar à frente (lookahead, não ligado) (`docs/prompts/2026-12-01-encaixe-rapido-lookahead.md`)

- **Alvo e critérios fixados antes de medir** (commit `593f50b`): cartão seguinte visível ≤ 1 s em ≥ 90 % dos cliques «Encaixa» (clique → cartão final no DOM, browser real, 10 pares, espera de 8 s entre cliques); critérios de B (AUC +0,03 com IC > 0, precisão à cobertura da regra, AUC ≥ 0,5 com a vizinha ausente).
- **Especulação (A1), ligada:** com um cartão de buraco aberto, o browser pede `POST /api/especular` para «Encaixa» e «Não encaixa»; o servidor calcula num fio próprio, só em memória (`src/especular.py`: `SpecProject`, `cache_view`; `run_query` não escreve num projeto especulativo; `check_invariants(events=)`), com o mesmo código da escrita (`Gui._hole_apply`) e da fila (`_SpecGui` → `montar_json`). No clique, com a mesma versão do log, o browser mostra logo a fila especulativa; a escrita real do mesmo pedido publica o ranking especulativo em vez de o recalcular. Qualquer escrita apaga as especulações; a especulação aborta se a versão mudar. Igualdade: testes + 16/16 numa cópia real + 100/100 cliques na medição.
- **Medido:** cartão seguinte 2,59 s → 0,002 s (mediana), ≤ 1 s 0/100 → 100/100 [V]; com 2 s de espera, 16/20 [V, informação]. (2) incremental e (3) processos não feitos: o alvo cumpriu-se com (1).
- **Âmbito:** só cartões de buraco (alta, 1 vizinha, «a testar»); gémea/borda (`/api/confirm`) e grupos ficam pelo caminho normal.
- **Lookahead (B), não ligado:** LOO duplo do céu (675 amostras de lotes, 3 top-1 errados, AUC da margem 0,996): fecho de ciclo +0,004 (IC [0; +0,010]) < +0,03; profundidade 2 e cadeia piores; com a vizinha ausente o ciclo desce para 0,86. Decisões reais: 1 rejeição em 133 → não avaliável. Reavaliar com ≥ 20 rejeições reais.

## 2026-12-01 — Ajustes da GUI nova: arrastar o grupo escolhido, X do grupo, «Peças» (barra fixa, «Reportadas»), desfazer de vários passos (`docs/prompts/2026-12-01-gui-ajustes.md`)

- **Arrastar o grupo escolhido sem «Mover»:** o modo «Mover … Feito / Cancelar» saiu. Conflito com o pan resolvido no `board.js` por um gancho opcional da casca, `S.onDragClaim({x, y}, ev)`, perguntado uma vez por gesto quando o ponteiro único passa os 6 px do limiar toque/arrasto: só diz «é meu» se o ponteiro pousou no grupo escolhido. Sem grupo escolhido ou fora dele: pan, como sempre; toque e toque duplo (sem movimento) continuam do `board.js`; um 2.º dedo chega sempre ao `board.js` (pinça com os dois dedos) e a casca larga o arrasto, o grupo volta e nada grava; depois de uma pinça não se pergunta. Recusado: intercetar o `pointerdown` em captura também em touch (o que o «Mover» fazia), porque roubava o toque duplo e obrigava a forjar a pinça. Ctrl+arrastar continua em captura. Rodar a meio do arrasto (botões ou Q/E) grava primeiro o sítio (se couber) e depois roda: duas entradas no desfazer; se o sítio não couber, não roda.
- **X do grupo:** raio 0,2 da célula entre 10 e 24 px de ecrã, escondido abaixo de 10 px (célula < 50 px; a etiqueta «solto» some a ≈ 53 px), alvo de toque ≥ 16 px de raio; centro a 0,22 da célula + raio de toque para cima e para a esquerda do canto do retângulo do grupo: nem o X nem o alvo de toque entram no retângulo alargado pela saliência das peças.
- **«Peças»:** barra dos filtros `position: sticky` com `top` negativo igual ao padding do separador (18 px; 12 px abaixo de 900 px), senão uma faixa de mosaicos passava por cima dela. «Reportadas» é transversal (marca, não filtro de estado), sem as postas de lado; «Fechar»/«Eliminar» por report no painel da peça pelo mesmo pedido do Diagnóstico, inverso `reopen`/`restore`.
- **Desfazer de vários passos:** `S.undo` passou a ser o topo da pilha `S.hist` (acessor em `novo.js`; o código das ações não mudou), guardada no `sessionStorage` do separador (sobrevive a recarregar, outro separador começa vazio; ≤ 200 entradas; sem as funções de redesenho, que são substituídas por um refrescar geral). Cada entrada desfaz-se pelos pedidos inversos que já existiam, um a um, pelo servidor. Entrada sem inverso (`razao`): fica na lista e trava o recuo para trás dela. Falha a meio: pára no passo, as já desfeitas saem da pilha, a que falhou fica no topo com os pedidos já feitos contados (`feitos`). O aviso de baixo só desfaz a sua ação enquanto for a última. Testes que assumiam um só nível (`!S.undo` depois de desfazer com duas ações feitas) foram adaptados.

## 2026-12-01 (tarde) — Três defeitos da mesa: rotação de P0955, (5,33) sem cartão, saco no «Encaixa» (`docs/prompts/2026-12-01-defeitos-tarde.md`)

- **A/B, ação nova `piece_rotated` (decisão desta ronda):** nem a pose manual (`pose_set`) nem o `por_mao` servem: o molde (`fit.placed_theta` → `render.initial_theta`) lê o `theta_deg` do log e ignora a pose manual, e `por_mao` exige tirar e pôr (dois eventos, mexe no par e no contador). `Project.rotate_placed(pid, 90|180|270)` grava `piece_rotated` {θ novo, `antes`, `graus`, `theta_base` (peça de secção), `pose_manual` (None) e `pose_manual_antes`, `ref_t`/`origem`/`regra` da colocação}; `unrotate_placed` = o desfazer (`piece_rotated` com `desfaz`, θ e pose manual de antes). Replay: `theta_deg` ← θ do evento, `pose_manual` ← a do evento. A chave do registo (`render._entry_key`) e o `board_snapshot` já contêm o θ: o desenho e o molde passam à pose nova sem mais nada. CLI `--rodar GRAUS` / `--rodar-desfazer`; servidor `acao: rodar` / `rodar_desfazer` em `/api/confirm` (cada um devolve o outro como `inversa`). **Checkouts antigos deixam de ler um log com `piece_rotated`** (o preço de `piece_resegmented`).
- **GUI nova (B):** painel da peça no lugar (não de grupo, com θ no log) › «Está no lugar certo, mas rodada» › 3 imagens (90° para a direita, meia volta, 90° para a esquerda; `GET /api/pieces/{id}.png?theta=`) + «Agora no programa» › «Rodar assim»; «Desfazer» pela `inversa`.
- **C, contadores:** `state.rotation_failures(events)` = confirmações cuja colocação tem um `piece_rotated` de pé; `fit.rule_counter` devolve `lugar {acertos, falhas}` (como antes `acertos`/`falhas`) e `rotacao {certas, erradas, total}`; a janela soma `falhas_lugar` + `falhas_rotacao` e a pausa (≥ 3 em 20) usa a soma. Diagnóstico › Rejeições e acertos: «Lugar certo», «Lugar errado», «Rotação errada (no lugar certo)».
- **D, rotação ambígua (R1):** `fit.rotation_alt` (custo das 4 rotações da mesma candidata); cada candidata leva `rot_alt`, `J_alt`, `margem_rot`, `theta_alt`, `rot_ambigua` (m = 1 e `margem_rot` < `MROT_AMBIGUA` = 1,15). Regra fixada antes (o menor de {1,15; 1,30; 1,50} com rotação errada ≤ 2 % e Wilson sup. ≤ 5 % acima dele) dá 1,15; abaixo, a certa está entre as 2 melhores em 217/217 → o cartão mostra as duas orientações («Encaixa da 1.ª maneira» / «da 2.ª», `orientacao: alternativa` no `hole_confirmed`). **Nota honesta:** a regra é fraca: a rotação errada global no LOO é 8/828 (0,97 %), abaixo dos 2 % sem limiar nenhum; com 1,15 a P0955 (1,236) NÃO seria apanhada; 1,30 apanhava-a e mais 2 (1 errada sobra em 593), com 18 cartões a mais em 828 → decisão pendente.
- **D, cadeia sem fecho (R2):** `fit.chain_open` + `_placed_by`: nenhum cartão de regra de 1 vizinha num buraco cuja única vizinha X foi posta por uma regra de 1 vizinha e ainda só tem a vizinha com que foi posta; ligada (no log há 4 decisões assim, < 10; todas no lugar certo, 1 com a rotação errada, a P0955). Uma peça rodada pelo Tiago (`piece_rotated` de pé) conta como conferida e não trava (decisão desta ronda). **Correção da definição antes de medir de novo:** a 1.ª versão escrita («nenhuma outra vizinha além do buraco») era vazia (uma peça posta com 1 vizinha tem sempre essa); medida com «≤ 1».
- **F, saco:** a hipótese (a especulação não leva o saco) estava errada: o browser manda `saco` nos dois caminhos. A causa era `montar.fila`: a ordem dos sacos só via os níveis de cima, um saco só com cartões «a testar» saía da ordem e o servidor mudava de saco (`m.saco`), e o browser seguia-o. Agora a ordem vê todos os níveis e, dentro de cada saco, os «a testar» vêm no fim desse saco (o browser já ordenava por saco primeiro).
- **E, (5,33) (replay de 286 momentos desde 2026-11-30 20h, `tools/diagnostico/ceu/d1201t_replay.py` + `d1201t_e.py`, `docs/diagnostico/ceu/d1201t/e.json`):** P1115 foi SEMPRE a 1.ª e a atribuída: com 3 vizinhas (00:59–17:47, 108 momentos) d1 1,202, margem 1,198; com 4 (17:47–18:25, 129 momentos) d1 1,194, margem 1,281; faixa `testar_2b` (desligada) → sem cartão. Pelo critério fixado antes, **regra, não defeito** (nem afetação, nem pausa, nem peça fora do pool). A frase do painel («provavelmente ainda não foi digitalizada») nunca apareceu lá (d1 ≤ `t_abs`); o erro foi o texto do relatório e do HANDOFF da ronda anterior, que leu uma razão de verosimilhança (P(margem baixa | ausente) 77 % contra 4,8 % presente) como se fosse a probabilidade de a peça faltar. A frase do painel apareceu em 333 (buraco × momento), 2 buracos, nunca com a peça certa no pool (mas nenhum deles foi preenchido: não testável) → fica como está.
- **E, faixa `testar_3` (regra do Tiago):** m ≥ 3, d1 ≤ `t_abs`, margem < 1,30 (fica com a parte m ≥ 3 de `testar_2b`/`testar_2c`), ligada, última camada, contador e pausa próprios, frase «…se não encaixar, a peça certa pode ainda não ter sido digitalizada». Replay: 4 buracos assim; 1 preenchido ((5,33)), 1.ª certa 1/1 (n = 1, não conclusivo); a afetação nunca lhes tirou a 1.ª (0 em 519 momentos), por isso não foi preciso mostrar a 2.ª. Hoje (cópia com P0955 rodada): 3 cartões `testar_3` ((9,62) P1163, (11,5) P1179, (14,56) P1199) e 0 buracos com ≥ 3 vizinhas e d1 ≤ `t_abs` sem cartão em 5 (`docs/diagnostico/ceu/d1201t/agora.json`).

## 2026-12-01 (noite) — Rotação ambígua a 1,30, ordem das orientações pela imagem, e o recorte de P0955 (`docs/prompts/2026-12-01-rotacao-recorte.md`)

- **`MROT_AMBIGUA` 1,15 → 1,30 (decisão do Tiago).** `fit.rot_ambiguous(m, margem_rot)` (o predicado, agora função). LOO da ronda da tarde (m = 1, 1.ª certa, 828 amostras): com 1,30 o cartão das duas orientações apanha 7 das 8 rotações erradas (P0955, P1462 e P0106 a mais do que com 1,15; sobra P0129 com 1,316) [V]. **Correção de contagem:** a ronda da tarde contou nas «ambíguas» as 203 amostras sem 2.ª rotação finita (`margem_rot` None, que nunca dão cartão): as ambíguas são 14/828 (1,7 %) com 1,15 e 32/828 (3,9 %) com 1,30, não 217 e 235 («1 em cada 4» no HANDOFF estava errado; corrigido). Hoje numa cópia: 0 cartões de rotação ambígua (13 sugestões, nenhuma com a 1.ª ambígua) [V].
- **Ordem das duas orientações pela imagem (critério 2b fixado antes, ligado):** `fit.orient_by_image` (chamado no fim de `rank_all`, só candidatas de rank 1 com `rot_ambigua`): ΔE do recorte contra a arte da célula (`locate.de_cell`, o teste da gémea) nas duas orientações; se a alternativa tem ΔE ≥ `ROT_IMG_DELTA` = 1,0 mais baixo, passa a 1.ª (θ, rot, custo da orientação trocados; `J` do ranking igual; `orient_imagem` trocada/mantida/indecisa, `orient_dE`). Medido nas 32 ambíguas do LOO: a imagem decide 20, acerta 20/20 (Wilson 84–100 %), a forma acerta 17 dessas 20; sem limiar a imagem acerta 32/32 [V]. Tirar a ambiguidade (uma só orientação) exigia Wilson inf. ≥ 95 %: não passa, o cartão continua a mostrar as duas. Custo: +0,17 s por `rank_all` quente (+0,46 s a frio, com a arte) [V]. P0955 própria: ΔE 9,90 (certa) contra 9,99 → indecisa (a imagem do céu claro não a separa).
- **O recorte (2a): (a), sistemático, não um caso isolado.** O contorno do índice das peças claras fica fora da face nos lados do scan virados a S e O (sombra do scanner) e justo nos N e E: mediana contorno − face em 104 peças claras do céu (L\* ≥ 80): N 0,10, E 0,15, S 1,25, O 1,02 mm (`d1201r_sombra.py`, `rotacao/sombra.json`) [V]. P0955: N 0,05, E 0,10, S 1,30, O 0,85; P1135: N 0,05, E 0,10, S 1,28, O 1,00 [V, imagens `rotacao/P0955_borda.jpg`, `P1135_borda.jpg` vistas]. O lado certo de P0955 (lado 0, tab, no lado E do scan, justo) e o errado (lado 2, tab, no O, com sombra) SÃO diferentes no contorno (corda 19,67 contra 18,81 mm, perfil RMS 0,66 mm, máx. 1,72 mm; repetibilidade ≈ 0,3 mm) [V]; o defeito é que a sombra os deforma em sentidos opostos: com os lados crus o certo encaixa melhor no vazio de P1135 (RMS 0,83 contra 1,03 mm), com a erosão isotrópica de 0,60 mm do molde o errado ganha (0,41 contra 0,64 mm; custo 0,736 contra 0,910; a tira de imagem preferia a certa, ΔE 3,25 contra 3,63, sem chegar) [V, `rotacao/p0955.json`, `p0955_perfis.png`]. Não há gémea para comparar: (39,7) vazia e nenhuma peça a ≤ 0,5 mm de forma livre (a melhor a 0,67) [NT].
- **Correção: nenhuma ligada.** É a sombra incluída de propósito em `segment_scan` (E-sym) e o modelo de sombra adiado do M3; corrigir na segmentação muda o índice inteiro (fora desta ronda). Contorno manual de P0955: não resolve (sistemático; a P0955 já está rodada). Protótipo de erosão anisotrópica no molde (`d1201r_aniso.py`: erosão por ponto 0,63 + 0,575·n_y − 0,435·n_x mm, das 4 medianas) [F]: resolve P0955, mas piora o LOO do céu: m = 1 1.ª certa 829 → 817 / 936, rotação errada 8 → 10; m = 2 1252 → 1244 / 1256, rotação errada 0 → 4 (`rotacao/aniso.json`). Fica por decidir uma ronda própria (sombra por folha/scanner, medir nas peças escuras, recalibrar `t_abs`/`RMS_SCALE` com a erosão nova).

## 2026-12-01 (noite) — Montar no telemóvel: maquete B, cartão em faixa (`docs/prompts/2026-12-01-telemovel-montar.md`)

- **Maquete antes do código, regra fixada antes de medir:** ganha a proposta com mais tabuleiro à vista com os 4 elementos (menu, tabuleiro, imagem da peça, botões) visíveis sem scroll; área = amostra de 4 px do `#board-wrap` onde `elementFromPoint` é o SVG. Numa cópia do projeto: antes 96 096 px² (390 × 844) / 74 304 px² (360 × 740, botões fora do ecrã); A 221 456 / 167 440; **B 246 288 / 190 480 (escolhida)**; código final 249 184 / 193 152 [V]. Capturas e protótipo em `docs/gui/telemovel/`.
- **Separadores no menu (custo de B):** abaixo de 900 px `#tabs` some; `#m-tabs` no topo do menu (Montar, Testar, Peças, Importar scan, `aria-current`), `#m-testar` escondido (duplicado); o nome do separador (`#tab-atual`) substitui o nome do puzzle no topo. Peças / Importar / Testar passam a dois toques no telemóvel.
- **Faixa do cartão:** `#app[data-compacto]` (atributo, não classe: a classe mudaria os nomes dos elementos na comparação da disposição do PC) quando o Montar mostra um cartão da fila (peça ou grupo) e o ▲ (`#b-mais-cartao`, `S.cartaoAberto` = chave do cartão) está fechado; grelha `auto / 1fr / auto`, o painel tem a altura da faixa. Só o CSS do telemóvel lê o atributo. Os outros ecrãs do Montar (painel do lugar, «Porquê?», «Não encaixa › Porquê?», «Pôr à mão», grupos soltos, vazio) ficam na disposição de antes (38/62). Peça nova = faixa outra vez.
- **Por tipo:** gémea/borda/encaixe/«a testar»/1 vizinha: imagem 92 px (80 px ≤ 380 px) · saco e nº · ▲ · os dois botões ao lado da imagem; «ainda sem peças ao lado»: imagem 64 px, «Colocar aqui» / «Não pertence aqui» por baixo a toda a largura (os textos longos quebravam em três linhas ao lado da imagem); rotação ambígua: as duas orientações (64 px) no lugar da imagem, «Encaixa 1.ª» / «Encaixa 2.ª» / «Não encaixa» por baixo (textos curtos só em faixa no telemóvel, `TEL_MQ`; no PC e no cartão aberto «Encaixa da 1.ª maneira»); grupo: imagem do grupo, «Grupo de N peças», e a confirmação de «Encaixa» entra na faixa no lugar dos botões.
- **Lupa:** `#lupa-tel` (só no telemóvel) abre `#search[data-aberta]`: «Peça | Lugar» e o campo do último modo por baixo do topo (posição absoluta no `#top`, longe do teclado virtual); tocar no modo já aberto não fecha (no PC fecha, como antes); fecha depois de procurar, por Esc, pelo ícone ou ao tocar fora.
- **Comutador:** `#vista-tel` no topo (premido = grupos soltos, roxo; distintivo com os grupos a confirmar); `#vista-sw` escondido no telemóvel.
- **Legenda:** escondida por omissão no telemóvel; `#lg-btn` (olho) por baixo dos botões de zoom (no canto de baixo à esquerda, onde o protótipo o tinha, apanhava toques e arrastos do tabuleiro: dois testes de arrasto com um dedo em `tests/test_gui_novo_f4.py` falharam por isso), `#board-wrap[data-legenda]`, escolha em `localStorage` `novo-legenda`. No PC a legenda mostra-se sempre (o atributo não conta).
- **Aviso do fundo:** com a faixa, `posToast` põe o aviso logo acima do painel (senão tapava os botões); a regra «nunca tapa a legenda» continua por cima disto.
- **No PC nada muda [V]:** `tests/test_gui_novo_telemovel.py::test_pc_igual_*` compara a caixa de cada elemento visível do ecrã Montar a 1366 × 768 (cinco tipos de cartão) com `tests/data/telemovel_pc_1366.json`, tirada com o código de antes (commit `5d975ef`, duas gerações iguais byte a byte); capturas antes/depois da cópia iguais.
- **Testes mudados (a disposição do telemóvel mudou, não o comportamento):** helpers `_tab`, `_vista`, `_abrir_lupa` em `tests/test_gui_novo.py` e `_separador` em `tests/test_gui_novo_f5b.py` (separadores pelo menu, comutador pelo ícone, lupa pelo ícone); `test_phone_layout`, `test_guardar_phone_layout`, `test_icons_local_aria_and_layout` medem «Saltar»/«Porquê?» depois do ▲; `test_lupa_phone_layout`, `test_search_group_procurar_peca_lugar` tocam primeiro no ícone da lupa; `test_aviso_do_fundo_nao_tapa_a_legenda` liga a legenda no telemóvel.
- **[NT]:** telemóvel real (barra do browser a aparecer/desaparecer com `100dvh`, teclado virtual com a lupa aberta, iPhone/Safari com `:has`), paisagem (844 × 390: a faixa e o topo deixam ≈ 230 px de tabuleiro).

## 2026-12-01 (noite) — Registo de previsões: avaliação prospetiva, nada se liga sozinho (`docs/prompts/2026-12-01-registo-previsoes.md`)

- **Critério e «rotulada» fixados antes do código** (commit `5594271`): ponto 4 = ≥ 20 erros prospetivos de lugar na população (definitivas, d1 ≤ `t_abs` gravado, sinal e margem definidos); passa se AUC(sinal) − AUC(margem) > 0 com o limite inferior do IC 95 % > 0, bootstrap pareado por estado (2000, semente 20261201). DeLong recusado (não trata amostras do mesmo estado). Passar só mostra «pronto para decidir»: nada muda sugestões.
- **Ficheiro `projects/<id>/previsoes.jsonl` fora do git** (`.gitignore`): escrito em fundo depois de cada escrita, ≈ 1,4 MB por dia de montagem (backfill de hoje: 168 estados, 1,43 MB em 18,8 h de log), volátil como `logs/`; se fosse rastreado, cada «projeto: trabalho na mesa» teria de o incluir e o pre-commit recusaria commits com ele por pôr em stage. Custo: é um conjunto de dados que não se pode refazer (o retrospetivo não o substitui); cópia de segurança à parte se o Tiago a quiser.
- **Linhas `cheio` + `delta`:** a 1.ª linha de cada processo e a cada 50 é cheia (≈ 92–96 KB, 203–220 buracos); as outras só levam os buracos que mudaram, os que deixaram de ser buraco e a diferença da pool (mediana ≈ 4,4 KB). Uma linha partida ou um delta sem base perdem-se só até à cheia seguinte (`read_states`).
- **Lookahead partilhado:** o cálculo de `tools/diagnostico/ceu/d1201_lookahead.py` passou para `src/previsoes.py` sem mudar contas (o guião importa-o). Custos por lado reutilizados entre estados enquanto a pool é subconjunto do contexto e nenhuma forma mudou (custos por candidata: uma pool maior dá os mesmos números): 2,3–3,8 s → 0,2–0,3 s por estado, iguais em 30/30 estados verificados [V].
- **Sem informação do futuro:** no servidor o cálculo só começa sem escrita a correr, para o estado do ranking publicado, e é deitado fora se uma escrita começa ou acaba pelo meio (seqlock); cada linha leva `log_n`/`log_sig`/`codigo`. Teste: a linha gravada é igual à recalculada a partir do replay de `eventos[:log_n]`, também depois de escritas posteriores; o rotulador nunca usa uma linha com `log_n` > índice da decisão nem uma desatualizada (evento que muda o estado entre a linha e a decisão).
- **Exceção declarada do retrospetivo:** formas, tiras, recortes e regras são os de hoje; por isso só informação, nunca conta para o critério.
- **Custo [V]:** no `Gui` real numa cópia, 1,8 s no arranque (frio) e 0,22–0,26 s por escrita, em fundo, a ceder à GUI; +18–21 MB de working set (custos por lado guardados 11,5 MB; até ≈ 31 MB num dia inteiro de backfill). Latência da GUI no browser com o registo ligado: [NT].
- **Backfill retrospetivo (só informação):** 168 estados, 167 rotuladas, 18 erros (11 deles rejeições seguidas da top-1 em (16,59) e (16,61)); combinação margem + ciclo +0,028 [+0,004; +0,066] na AUC, ciclo +0,022 [−0,017; +0,082], cadeia invertida; prospetivo 0 erros de 20. Pormenor no ficheiro da ronda.

## 2026-12-02 — «Encaixa» rápido e sem cliques perdidos (frente B)

**Causa dos ≈ 10 s [V]:** o `GET /api/montar` não é caro sozinho (0,1 s numa versão já vista), mas o 1.º depois de uma escrita custa ≈ 1,4 s de CPU (contadores das regras, `fetch.json`, cartões de grupo com a verificação de rotação dos grupos soltos) e era calculado **por cada pedido**: depois de cada escrita cada página aberta pedia-o 2 vezes (recarga do `board_changed` e outra 350 ms depois pelo `holes_changed` do ranking reaproveitado; uma 3.ª se a resposta do POST viesse > 2 s depois do SSE), em paralelo com `/api/board`, `/api/ghosts`, as duas especulações do cartão novo, as suspeitas e as previsões, todos a disputar o GIL do mesmo processo. Na cópia (1 browser): 2 `/api/montar` por escrita, 3,0 s cada com especulativo e 5,3 s sem (mediana). No registo do Tiago (PC + iPhone abertos) 3–4 de cada vez, ≈ 10 s.

**Causa dos cliques perdidos [V]:** `act()` prendia `S.busy` até a recarga acabar; o cartão especulativo aparecia com os botões com ar de ativos, mas `doEncaixa` saía em silêncio (`if (S.busy) return`). Antes: 10 de 10 pares rápidos com o 2.º clique perdido.

**Causa do «load fail» [V reproduzido; o gatilho no iPhone NT]:** o uvicorn fecha uma ligação keep-alive parada aos 5 s (por omissão); o WebKit (Safari, Brave no iPhone) manda o POST nessa ligação no instante em que ela fecha e falha com `TypeError: Load failed` sem o pedido chegar ao servidor (por isso nada no registo). Reproduzido com Playwright WebKit e 40 ms de latência: 6 de 21 POSTs enviados 4,90–4,95 s depois da resposta anterior; Chromium 0 de 21 (repete sozinho); 78 de 84 POSTs chegaram ao servidor. Uma ligação fechada sem resposta dá o mesmo texto no WebKit («Failed to fetch» no Chromium).

**Decisões:**
- `Gui.montar_json` calcula uma vez por estado (`_montar_sig`: projeto, log, ranking publicado / a calcular / anterior e progresso, `fetch.json`, `mesa.jsonl`, `grupos_propostos.json`, `puzzle.json`, `placements.json`, saco): pedidos iguais em simultâneo esperam pelo que está a calcular, repetidos vêm de uma LRU de 8; uma resposta cujo estado mudou a meio não fica guardada. O cálculo de sempre ficou em `_montar_compute` (o `_SpecGui` usa-o sempre). Depois de uma escrita que usou o especulativo, o Montar especulativo dessa versão fica guardado antes dos eventos (`_montar_seed`).
- A resposta das escritas traz `versao`; o browser partilha a recarga dessa versão (sem a janela de 2 s) e ignora o `holes_changed` especulativo da versão que já está a recarregar.
- Fila de cliques no browser (`S.fila`, `clicar`, `drenar`): registo no clique, gravação por ordem, o cartão seguinte só quando existe (especulativo do único clique por mostrar, ou resposta que já conhece todos os cliques pela `versao`); entretanto «Registado… a preparar a próxima». `S.busy` passou a ser «a gravar» (botões presos OU fila por gravar); os botões do cartão só olham para `S._busy`. Dois toques em < 350 ms = um clique (`TOQUE_DUPLO_MS`): sem isto, com o cartão seguinte já no ecrã, um toque duplo sem querer punha a peça seguinte (antes era o `S.busy` que, sem querer, o engolia).
- Rede: `api()` repete um pedido sem resposta (300, 800, 1600, 3000, 5000 ms) e cada POST leva `X-Pedido`; o middleware `Idempotent` guarda a 1.ª resposta < 400 de cada identificador (15 min, 500) e devolve-a à repetição sem voltar a escrever; falha de vez = «Sem ligação ao computador: não ficou gravado…» no cartão, com «Tentar de novo» (mesmo identificador) e «Esquecer». `timeout_keep_alive` 75 s.
- Os erros da carteira do Brave (`window.ethereum…`, «Script error.» sem fonte) saem do registo no browser e no servidor (`cli_err_alheio`).

**Depois [V]** (mesma cópia e máquina, Chromium 1366 × 768, `tools/diagnostico/gui/montar_rapido.py`, antes = `fb824b2`): 1 `/api/montar` por escrita (2 quando nada foi especulado: o 2.º traz o ranking novo), 0,14 s cada (antes 3,0 s com especulativo, 5,3 s sem); cartão seguinte 2,3 ms com especulativo (agora com os botões vivos), 0,98 s sem especulativo no browser (antes 6,3 s), 2,74 s sem especulativo em lado nenhum (antes 2,72 s); repetido na mesma versão 0,002 s (antes 0,088 s); 70 pares rápidos (60 a 1366, 10 a 390 × 844) com 0 cliques perdidos, 0 a mais, todos pela ordem (antes 10/10 perdidos); `/api/montar` igual ao cálculo de sempre em 20 + 18 + 16 estados, 0 diferenças (`tools/diagnostico/gui/montar_iguais.py`). iPhone/Brave reais [NT].

## 2026-12-02 — Céu parou: diagnóstico, regra das gémeas com a imagem contra, modo «fim de zona» por juntar (frente C1, `docs/prompts/2026-12-02-ceu-parou.md`)

- **Porquê nenhuma sugestão [V]:** 74 buracos no céu com vizinha (m = 1: 48, m = 2: 20, m = 3: 6); 64 com margem abaixo das faixas ligadas (34 m = 1 < 1,15 sem faixa; `testar_1b`/`2b`/`2c` desligadas), 5 com `testar_3` em pausa (3 rejeições em (14,56)), 4 com d1 > t_abs, 1 cadeia sem fecho; nenhum perdido na afetação. 55 células vazias com arte de céu nas filas 15–17 estão na zona montanha (sem `dE_p90`).
- **LOO com π = 1 [V]:** precisão do rank 1 m = 1: 0,48 (< 1,15), 0,88 (1,15–1,30), 0,96 (1,30–1,50); m = 2: 0,79 / 1,0. Afetação conjunta melhor-mútua +1,6 pt contra critério +5 [F]: fica a afetação de hoje. Viés de seleção: são tetos.
- **Gémeas (juntado, `src/query.py`):** gémea `ambigua` escondida quando a imagem contradiz (ΔE > 30) numa zona sem `dE_p90`; 278 gémeas verdadeiras colocadas nessas zonas com ΔE máx. 22,6 → 0 escondidas [V]; as 5 recusadas de 2026-12-02 (ΔE 54–77) passam a 0.
- **Modo «fim de zona» (por juntar, ramo `ronda/2026-12-02-ceu`, commit `c6febc1`, `src/fit.py`/`src/server.py`):** interruptor `calibration.buraco.fim_de_zona` (lista de zonas, vazia por omissão); numa cópia com `["ceu"]` 50 cartões (14 m = 2 < 1,30; 11 m = 1 1,15–1,30; 25 m = 1 < 1,15), pausa 9 em 20. Só se liga com a confirmação do Tiago de que a zona está toda digitalizada; revisão antes de juntar.

## 2026-12-02 — Juntas pretas no tabuleiro: causa é a sombra S/O do scan desenhada (frente C2, `docs/diagnostico/juntas/JUNTAS.md`)

- **Causa [V]:** fundo à vista 0,000 em 1075 juntas do céu; o contorno inclui a sombra a S (1,30 mm) e O (1,15 mm) do scan, contra N 0,55 / E 0,40. O preto depende de k = nº de lados S/O do scan virados para a junta, não da origem: k = 0/1/2 preto 0,034 / 0,105 / 0,226. Legado: 642/642 juntas com k = 1 (páginas na pose do tabuleiro). H2 (`BOARD_SHADOW`/orla) e H3 (relax incremental) refutadas.
- **Correção proposta (ronda com /plan, `src/render.py`):** translação pelo centro da face (simulado: k = 2 0,226 → 0,129, −43 %, critério −50 % [F]) + alfa do desenho sem a faixa de sombra + métrica de juntas por faces. O 2.º passo precisa de um modelo de sombra por peça (a frente A mostrou que o global não chega). Decisão do Tiago: (a) só posição já, ou (b) tudo junto.

## 2026-12-02 — Sombra no contorno de encaixe: medições F0–F2, paragem P2, não se liga (frente A, `docs/prompts/2026-12-02-sombra-medicoes.md`)

- Modelo global da sombra corrige a assimetria (S−N 1,25 → 0,02 mm) mas come a face em 15,9 % (O) / 7,2 % (S) dos pontos (C1 [F]); na afinação V1 e V2 pioram a 1.ª certa (C5/C6 [F]). Validação nunca aberta (fica intacta para outra tentativa, só com modelo por peça). Pista para ronda própria: `RMS_SCALE` 1,1 → ≈ 0,58 baixa rotações erradas m = 1 30 → 17, perde 25 primeiras certas.

## 2026-12-02 — Telemóvel: «localizar» na coluna da seta do cartão (frente D)

- Faixa: à esquerda do ▲; cartão aberto: por baixo do ▼; um só por cartão; DOM do PC inalterado (`tests/data/telemovel_pc_1366.json` intacto). Duas corridas antigas de `test_gui_novo_f4.py` (já falhavam em `fb824b2`) corrigidas no teste (`00510b3`).

## 2026-12-02 — «Fim do céu» ligado só no céu de cima (filas 1–14) (`docs/prompts/2026-12-02-fim-do-ceu.md`)

- **Decisão do Tiago (13h):** céu de cima (filas 1–14) todo digitalizado → `calibration.buraco.fim_de_zona: ["ceu"]` no `projects/alpes/puzzle.json` (`c740cbf`; reverter = `git revert`, sem `.bak`). Céu entre os picos (filas 15–17) NÃO está completo: zonas do perfil inalteradas, pendente até o Tiago avisar. Juntas pretas: para depois do céu, posição e desenho juntos (a correção só da posição fica recusada).
- **Junção:** `c6febc1` → `bc2a656` (sem conflitos). Com o interruptor desligado, ranking e `/api/montar` iguais byte a byte aos de `17f0140` no mesmo estado (log `db07f911…`; só `segundos` tirado) [V].
- **Estado real:** 59 buracos `fim_zona`, 49 cartões (16 m = 2; 11 m = 1 margem 1,15–1,30; 22 m = 1 < 1,15), todos nas filas 6–14; teto ≈ 42/49 [V]. «Não encaixa» → `hole_rejected` e a peça sai das candidatas do lugar [V, browser numa cópia].
- **GUI:** a linha «A testar» passa a sair para `a_testar` (também `fim_zona`); no telemóvel a regra `#m-testar { display: none }` (para o botão do menu) escondia a linha de todos os cartões «a testar» desde 2026-12-01 → `#menu #m-testar`. O id repetido fica por renomear.

## 2026-12-03 — O que o registo de 2026-12-02 ensina: só análise, regras propostas e não ligadas (`docs/prompts/2026-12-03-registo.md`, `docs/diagnostico/registo/RESULTADOS.md`)

- **Período e contagens [V]:** arranque às 21:58:24 (não 14:46); 277 `hole_confirmed` / 33 `hole_rejected` (1 desfeita), 3 peças à mão, 9 grupos fixados dos quais **7 por cartão de grupo** (F4b) e só G0074/G0069 (legado) à mão.
- **«Fim do céu» realizado 51/80 = 0,64 [V]** contra o teto B2: m = 2 < 1,30 0,87 (teto 1,0); m = 1 1,15–1,30 0,74 (0,86); m = 1 < 1,15 **0,35** (0,77). A mistura de faixas é a de B2 (39 % contra 43 % na pior faixa): a diferença está dentro das faixas. 0 das 32 recusas acabaram no mesmo lugar; 22 eram peças de lugares que ainda não eram buraco (ou por pôr); 7 eram a 1.ª no seu próprio lugar e a afetação mandou-as para outro (5 delas de (15,39)/(15,40), fora do `fim_zona`). Decisão: o «mundo fechado» (π = 1) só vale para os buracos; o pool tem peças de lugares sem vizinhas e de fora da zona.
- **Peças à mão [V]:** P1029 (8,17) e P1013 (14,56) com custo infinito no lugar certo de 4 vizinhas pelo corte duro das cordas num só lado (\|Δ\| 2,16 / 2,14 mm > 2,0); P1291 (8,24) era a 1.ª com margem 2,9 mas estava excluída por uma recusa de 2026-12-01 com m = 1.
- **Pausas [V]:** 3 no log inteiro (testar_3 01:58, fim_zona 22:22 e 23:58), nenhuma «justa» (precisão depois da reativação 11/11 e 15/20); com p = 0,637 uma janela de 20 tem ≥ 9 falhas com probabilidade 0,28.
- **Regras propostas, nenhuma ligada:** R2a «resgate das cordas», R2c «grupos do legado no pool», R4 «pausa pela causa» (C4 passa: (a) bloqueia 4 certas / 9 erradas, 0 pausas de regra contra 3), R5 «recusa que expira» (1 acerto, 0 incómodos em 94 recusas; C5 [F] por n < 3); R2a: 2 propostas, 2 certas (P1029 desde 2026-12-02 01:36, P1013 às 23:50), C2a passa com n = 2; R2c: 3 certas em 7 com verdade, C2c [F]. Todas ficam à escolha do Tiago (HANDOFF).
- **P1184 (R0039) [V, visto]:** verde pintado sobre o encaixe esquerdo na folha original; a folha nova (não importada) dá o encaixe inteiro (+29,5 mm²). Proposta «substituir a digitalização de uma peça» (evento novo `piece_rescanned`, desfazível) para uma ronda com /plan.

## 2026-12-03 — Terminal do servidor: ligação fechada pelo cliente sem traceback (`docs/diagnostico/terminal/FECHO.md`)
- Uma ligação fechada à força pelo telemóvel/browser deixa de imprimir «Exception in callback … ConnectionResetError [WinError 10054]»: o handler de exceções do loop (`ClientClosed`, instalado por `make_server`) troca-a por uma linha info no registo de atividade, no máximo uma por minuto. Só os três erros de ligação fechada levantados de dentro do `asyncio`; o resto continua com traceback.
- Causa confirmada no código e por injeção [V]; o gatilho natural no telemóvel não se reproduziu [NT]. Se voltar a aparecer um traceback, guardar o texto em `docs/diagnostico/terminal-AAAA-MM-DD.txt`.
- Worktrees: o pre-commit recusa commits num worktree sem `projects/alpes/pieces` e `overlays` (vigilância, código 6); trabalho de código num worktree junta-se a main por patch e commit na árvore principal.


## 2026-12-03 — Regras A, C, D ligadas, «fim do céu» de volta sem a pior faixa; «Digitalizei esta peça de novo» (`docs/prompts/2026-12-03-regras-redigitalizar.md`)
- **Interruptores em `calibration.buraco` (todos desligados por omissão):** `resgate_cordas` (A), `pausa_por_lugar` (C), `pausa_regra_off` (lista de regras sem pausa por regra), `recusa_expira` (D), `fim_faixas_off` (faixas do «fim do céu» desligadas: `m2_lt130`, `m1_115_130`, `m1_lt115`). Desligados, o ranking e o `/api/montar` ficam iguais byte a byte ao `cd50d29` (`rank_iguais.py`, `d1202_c1_montar.py`, cópia do log `53d9d1d1…`) [V]. No perfil real: `resgate_cordas`, `pausa_por_lugar`, `pausa_regra_off: [fim_zona, testar_3]`, `recusa_expira`, `fim_faixas_off: [m1_lt115]`.
- **A = R2a exata:** m ≥ 3, zona com `dE_p90`, só quando o ranking normal não dá regra porque d1 > `t_abs` ou nenhuma candidata é finita; o lugar volta a ser ordenado sem o corte de cordas (`chord_cut=None`), d1 ≤ `t_abs` e margem ≥ 1,30; regra «a testar» `resgate_cordas` com contador e pausa próprios, frase «um lado não mede o que devia: a peça pode estar mal lida». Camada da afetação: depois de `testar_3` e antes do resto (interpretação de «depois das faixas atuais»). Confirmada contra `p2_regras.py`: as mesmas 2 propostas (P1029 (8,17), P1013 (14,56)), d1 e margem iguais à 6.ª casa (`p8_resgate.py`, `docs/diagnostico/registo/p8_resgate.json`) [V]; C2a não precisou de ser medido de novo.
- **C = pausa por lugar (R4 com «pool mudou»):** um lugar com ≥ 2 recusas em pé desde a última vizinha nova fica sem sugestão; sai com uma vizinha nova, com uma peça nova no pool (`piece_added`) ou com uma das 3 primeiras do lugar no momento da última recusa colocada noutro sítio (`top3` gravado nos `hole_rejected` daqui em diante; para o passado, o registo de previsões). A pausa por regra fica desligada no `fim_zona` e no `testar_3`, as outras regras pausam como antes. C4b (critérios fixados em `485e60e`): (i) 11 decisões bloqueadas, 2 certas, precisão 0,18 ≤ 1/3 com n ≥ 5 [V]; (ii) das 4 certas que a R4 bloqueava, a R4b bloqueia 2 (≤ 2) [V]; (iii) 0 pausas de regra (≤ 3) [V]. A R4 sem as saídas reproduz as 13 bloqueadas do `p4` (validação da definição) [V]. `docs/diagnostico/registo/p8_c4b.json`.
- **D = R5 como definida:** uma vez por (peça, lugar): uma só recusa em pé dessa peça nesse lugar, o lugar tem agora mais vizinhas do que na recusa e a peça é a 1.ª com a regra normal; o cartão diz «já recusaste esta peça aqui; agora tem mais peças à volta»; a decisão grava `recusa_expirada: true`. Ligada por escolha do Tiago com C5 [F] (1 caso em todo o registo). Diferença para a medição: no produto o `chain_open` aplica-se depois.
- **Estado real (cópia, interruptores ligados):** 184 buracos, 31 soltas; 1 cartão «fim do céu» (14,15) volta ao Montar (estava em pausa pela regra); 1 lugar em pausa (16,61), 4 recusas; 0 resgates; 0 peças a voltar por D [V]. Ranking quente 2,5–3,1 s com e sem interruptores [V]; o primeiro ranking depois de mudar o perfil refaz a cache dos lados (a chave inclui o perfil), uma vez.
- **«Digitalizei esta peça de novo» (`src/rescan.py`):** ação nova `piece_rescanned {piece, scan_novo, index_in_scan, antes, depois, rot_deg, celula, avisos}` (campos `RESCAN_FIELDS`: folha, índice, bbox, classe, cordas, área, flags, Lab, recorte, `theta_deg`, pose manual); o desfazer é o mesmo evento com `desfaz: true` e `depois` = o `antes` do anterior. A folha nova é um scan `kind: "substituicao"` no saco da peça (`meta.substitui`, `folha_original`, `indices_ignorados`), idempotente pelo sha256 (o mesmo ficheiro outra vez = nada; depois de um desfazer = volta a ela sem scan novo), sem peça nem nº novos; arrays em `pieces/<folha nova>.npz`, recorte `crops/P####__S####.png` (os antigos ficam intactos: o desfazer é exato). A forma diferente só avisa (free distance > 0,6 mm, classe, corda > 0,3 mm). `theta_deg` passa para a folha nova pelo registo rígido da silhueta antiga sobre a nova (`theta_novo = theta − rot`; no desfazer, se nada mexeu, o valor exato de antes). A folha antiga conta o lugar que a peça deixou (`Model.away`) na reconstrução; «Mudar de saco» leva a folha nova com a de origem e a peça mantém a posição na numeração. **Checkouts antigos deixam de ler um log com `piece_rescanned`.**
- **Contorno manual:** vale para a folha em que foi desenhado (`overrides._last_of_sheet`: só as linhas da folha atual da peça contam; `latest_arestas` com a folha na chave da cache; o desfazer do editor só vê linhas da folha atual, `lines_of_sheet`); exceção escrita na convenção do `CLAUDE.md`. Sem `piece_rescanned`, os contornos lidos e as regras `manual_*` do verify dão um JSON igual byte a byte ao do `cd50d29` na cópia [V]; teste `test_sem_redigitalizacao_os_contornos_manuais_sao_os_de_antes`.
- **P1184 numa cópia [V]:** área 386,06 → 415,59 mm² (+29,53), classe BTTT nas duas, os dois encaixes inteiros na imagem nova (o da direita estava comido); aviso «a silhueta muda 1,82 mm»; registo no tabuleiro refeito (cantos); desfazer: campos iguais aos de antes, contorno manual de novo lido, IoU no tabuleiro 1,0; repetir o ficheiro não cria folha. Não aplicado no projeto real, não importado; R0039 fica aberto.

## 2026-12-03 — «Pensar à frente»: propagação não vale a pena; margem + ciclo passa o critério (`docs/diagnostico/previsoes/LOOKAHEAD.md`)
- Propagação limitada e profundidade maior não separam melhor os erros do que margem + ΔL (critério fixado antes, [V]); não se faz.
- Margem + ΔL ciclo passa o critério do ponto 4 com os dados de 2026-12-03 (IC [+0,006; +0,110], recalculado; os IC lidos às 02:50 não se reproduzem). Nada se liga. Pendente entre o Claude do Project e o Claude Code: o uso estreito proposto (ΔL só no `fim_zona`, cartões de pior ΔL escondidos ou no fim, contador próprio, medido na mesa), ou esperar ≈ 20 erros a mais.

## 2026-12-03 — Juntas: desenhar a face sem a sombra do scanner; critérios [F], interruptor fica desligado (`docs/prompts/2026-12-03-juntas-desenho.md`)
- Código entra em `main` atrás de `calibration.desenho.face` (desligado por omissão; ausente = desligado): `src/face.py` (face por peça e por folha, `render/face/S####.npz`, CLI `python -m src.face`), `render.piece_ready(face=)` (6.º campo `s`), `_job_geom` (pivô + `s`, rodado pelo warp), `render.draw_params` (separado de `display_params` para não tocar no `fit.strip_key`), `fit._profile_sha` sobre `profile.without_drawing` (sha de hoje igual, [V]), chaves do `ReadyCache`, meta do raster, `grupos.png_rule`, editor de pose (`desenho=1`). Desligado: tabuleiro, regiões, caixas dos grupos, 6 regiões a 300 dpi, PNG de grupo solto, peça e secção iguais byte a byte ao `95b066d` [V].
- Critérios fixados antes (`33e0e5b`): C1 (a)(c)(d) [V], (b) [F] por pouco (soltas k = 0 p90 0,089 > 0,081); **C2 [F]** (fundo à vista em 15,6 % das juntas, limite 1 %); **C3a [F]** (face automática morde a aresta pintada p95 0,29 mm, limite 0,15; máx. 1,12 mm); C3b [V]; C4 [V] no preto. Pela regra do plano: **não se liga** em `projects/alpes`.
- Constantes escritas antes de medir os critérios: `FACE_MARGEM_MM` 0,10, `FACE_L_CLARA` 75, `FACE_MIN_PTS` 8, `FACE_W_PRUD` = p10 das 602 claras − 0,10 (0 nos sectores N/E com p10 < 0,1). Leitura do C3c: largura 0 onde p10 < 0,1 (não se alarga a peça); assinalado, não escondido.
- Próximo (por decidir, ronda própria com critérios novos): posição pelo centro e pelos lados da FACE (não pelos cantos da silhueta) para fechar as folgas (C2), e largura por ponto nas reentrâncias (C3a). As medições desta ronda já não servem de validação limpa para C3a (foram vistas).

## 2026-12-03 — Juntas: posição pela face e largura ponto a ponto (face-2); critérios [F], interruptor fica desligado (`docs/prompts/2026-12-03-juntas-posicao.md`)
- Código `face-2` em `main` atrás do mesmo `calibration.desenho.face` (desligado; desligado = bytes de `d3f021c` [V]): largura ponto a ponto com tabelas prudentes separadas para retos e encaixes (calibradas antes de medir em 602 claras sem contorno manual; as 37 com aresta pintada fora de qualquer calibração), recuo à normal da corda nos troços retos, cantos da face `F4` em `render/face/`, `render.draw_pose` (pose de desenho calculada na hora a partir da entrada de `placements.json`, que não muda), sangria a cobrir a silhueta na cor de dentro da face.
- **Pose manual (decisão do implementer):** a rotação é a do Tiago; a translação do Tiago fica como desvio sobre a posição automática pela face (pivô = centróide de F4 + o mesmo `d`). Razão: o Tiago corrigiu um desvio sobre a pose automática que via; a pose automática passou a ser a da face.
- **C2 com limite novo** (fixado antes, justificado só pelo desligado de referência 3,6 %): ligado ≤ desligado em fração, p99 e máximo, no todo e no céu.
- Resultado: C1 [V] todo, C3b [V], C4 [V], C5 [V], C7/C8 [V]; **C2 [F]** (3,6 → 7,2 %, juntas k = 0), **C3a [F]** («visto», p95 0,227 mm). Não se liga.
- Diagnóstico depois de falhar: a face por cor é ≈ 0,3 mm menor do que a peça física de cada lado (relevo); centrá-la deixa ≈ 0,6 mm entre faces e o Tiago pinta a borda física (≈ 0,2 mm fora da face por cor). Próximo, se o Tiago quiser: tirar só a sombra projetada (largura medida − relevo dos lados iluminados), e validar C3a em contornos manuais novos (pedidos ao Tiago).

## 2026-12-03 — Juntas: hipótese do relevo testada e refutada; sem código, nada ligado (`docs/prompts/2026-12-03-juntas-relevo.md`)
- Teste fixado antes (`f4f97d3`): H-a ρ = (passo − largura da face por cor)/2, mediana 0,535 mm (porta 0,15–0,45) [F]; H-b silhueta − face nos lados iluminados, mediana 0,05 mm (porta ≥ 0,15) [F]. Pela regra: sem código de produto, critérios não medidos, não ligado.
- Leitura: a faixa escura S/O é sobretudo a borda da própria peça escurecida no scanner (silhueta ≈ passo + 0,09 mm por lado); a peça física ≈ silhueta. As tentativas face-1/face-2 encolhiam a peça, daí o fundo à vista.
- Recomendação ao Tiago: aceitar o desenho atual; alternativa única coerente (não testada): recolorir a faixa com a cor da face mantendo silhueta e pose. `src/face.py` e `draw_pose` ficam em `main`, desligados, até decisão.
- **Nota de 2026-12-03 (correção de registo, `docs/prompts/2026-12-03-correcao-registo-relevo.md`):** a «Leitura» acima vale só para peças claras (L* ≥ 75), na mediana, medida só em L*; não exclui sombra projetada no papel numa fração das peças (a cauda, silhueta − passo p90 +0,56 mm, é compatível; «vem dos cantos» não foi verificado) nem diz nada sobre escuras/verdes (o Tiago vê sombra real em muitas peças). A separação sombra/borda faz-se pela cor, não medida; interpretação física [NT]. Lição: antes de tirar uma coisa de uma imagem, medir se está dentro ou fora do objeto, em todas as classes de peça e com o sinal que as separa (cor, não só brilho). O histórico acima fica.

## 2026-12-03 — Juntas: o Tiago aceita o desenho atual (assunto fechado)

Depois das três rondas (`2026-12-03-juntas-desenho`, `-posicao`, `-relevo`), o Tiago aceitou o desenho do tabuleiro como está. `calibration.desenho.face` fica desligado; `src/face.py` e `render.draw_pose` ficam no código, desligados e sem efeito (desligado = bytes iguais a `d3f021c`), sem nova ronda. A via não testada (pintar a borda escura com a cor da peça, sem mudar tamanho nem posição) fica registada, não planeada. O pedido de ≈ 20 recortes corrigidos à mão para o C3a fica sem efeito.

Ressalva (2026-12-03, correção de registo): a afirmação de que a faixa escura é a borda da própria peça vale só para peças claras, na mediana e medida em L*; não exclui sombra real no papel nem diz nada sobre escuras/verdes (ver a nota na entrada anterior).

## 2026-12-03 — Juntas: validação humana do desenho (A recorte × B pintar); nada ligado (`docs/prompts/2026-12-03-juntas-validacao.md`)
- **Método:** a verdade de terreno são os olhos do Tiago, não medidas do próprio programa. Critérios, versões e amostra commitados antes de gerar imagens (`1be1041`); tabela do critério 1 testada nos limites (`tests/test_validacao_analise.py`).
- **Versões:** A = `piece_ready(face=True)` + `draw_pose` (face-2 tal como está); B = o desenho de hoje com silhueta, pose e `s` intactos e só o RGB da faixa `alfa ∧ ¬face` pintado com a cor da face (`_fill_transparent(alfa ∧ face, BAND_MM/mmpp)`, vizinho mais perto + desfoque gaussiano σ 0,15 mm só na faixa, `ext` refeito com `_bleed_rgba`, alfa do `ext` igual a hoje por `assert`), escolhido sem afinação. B só em `tools/diagnostico/juntas/validacao/variantes.py`; entra em `src/` só se passar.
- **Repetições escondidas** (3, da 1.ª metade para a 2.ª) como medida de consistência; respostas guardadas por item, não por peça.
- **Imagens pré-calculadas** em `projects/alpes/validacao_juntas/` (fora do git, ≈ 49 MB); podem ficar desatualizadas se uma peça da amostra mudar de lugar: o ecrã avisa por peça.
- **Desvios ao plano, antes das imagens:** nuvens com croma ≤ 20 (≤ 10 dava 0 candidatas; 15 → 9, 20 → 25); ordem da classe clara → verde → escura (com verde primeiro, 333 peças de céu ciano claro e metade das nuvens eram «verdes», contra «claras (inclui as nuvens)»).
- **Amostra (semente 20261203):** pool 1165 colocadas (excluídas 35 C3a, 4 pose manual, 64 sem arte); claras 18 (6 claras, 6 nuvens, 6 dúvida: todas as dúvidas são claras), escuras 6 (todas céu escuro), verdes 6 (4 relva, 2 céu escuro); `docs/diagnostico/juntas/validacao/amostra.json`.
- **O que vi nas imagens (antes de qualquer resposta):** A tira a faixa escura mas deixa à vista o fundo cinzento em juntas e cantos de blanks, e a linha da face tem «pelos» (traços radiais) nos fundos dos blanks; B mantém as juntas fechadas mas em peças com faixa larga a pintura fica em riscas/mancha lisa (claras P1315, relva P0486); nas duas há riscas no prolongamento da peça na fronteira (P0860) e restos escuros em blanks que vêm das vizinhas.
- **Respostas:** `projects/<id>/validacao_juntas.jsonl` (só acrescentar, fora do git); análise por `tools/diagnostico/juntas/validacao/analise.py`; ligar fica para outra ronda com decisão do Tiago.
- **Commit do código por fazer:** o pre-commit recusou o commit de `src/` porque `projects/alpes` tem alterações do Tiago fora do stage (`fetch.*`, `log.jsonl`, `project.json`, `reports.jsonl`, `scans/S0034.json`, `scans/S0041.json` novo); não contornado. O código está no disco e no stage; commit depois de o Tiago arrumar essas alterações.

## 2026-12-06 — Diagnóstico compreensível (`docs/prompts/2026-12-06-diagnostico-compreensivel.md`)

- Peças suspeitas em palavras, «A) como está» ao lado de «B) como sugere», respostas «Está como B: rodar» (`acao: rodar`, graus = `rot_alt_deg` mod 360) e «Está como A: está certa» (falso alarme num clique, sem nota). O mesmo bloco no painel do lugar, com «Ajustar à mão». P#### e números só em «Detalhes técnicos».
- «Rejeições e acertos» → «Respostas às sugestões»: frase por regra, tabela fechada.
- «Validar juntas» fica, com textos explicados; as chaves das respostas não mudaram (a análise e os critérios de 2026-12-03 valem).
## 2026-12-06 — F6 passo 2 preparado: a GUI antiga sai do servidor (ramo, à espera do OK do Tiago) (`docs/prompts/2026-12-06-f6-passo2.md`)

- **Estado:** preparado e testado num ramo, **não** em `main`. Só se junta depois do OK do Tiago ao guião `docs/TESTE_GUI_NOVA.md` (agora com o §7, «o que deixa de existir»).
- **Ficheiros que saem:** `src/web/app.js`, `app.css`, `index.html`, `holes.js`, `pose.js`, `editor.js`, `activity.js`, `queue.js` (3110 linhas de JS/CSS/HTML).
- **Servidor:** `/antiga`, `/antiga/`, `/antiga/index.html` → 307 para `/` com a pesquisa (marcadores antigos abrem a nova; o `?peca=…&contorno=1` da ponte antiga passa mas a nova ignora-o); a montagem `StaticFiles` em `/antiga` saiu (os ficheiros da antiga dão 404). `--ui` só aceita `novo` (fica por causa do `tools/abrir_mesa.ps1`). `GET /api/sections`, `GET /api/sections/{gid}.png` (`Gui.sections_json`, `section_png`, `_section_png`, `SECTION_LRU`, `_sections`) saíram: só a aba «Mesa» da antiga os usava (a nova usa `/api/grupos`). `POST /api/pieces/{id}/contorno/preview` (`Gui.contour_preview`) saiu: nenhuma das duas GUIs o chamava (era do editor ponto a ponto de antes de 2026-11-07). `GET …/contorno.png` fica (o editor novo usa-o via `crop_png_url`; `tools/diagnostico/editor/gt_photoshop_recortes.py` também).
- **Legenda:** `legend_for(profile)` serve todas as linhas; saíram as 8 linhas que só a antiga desenhava (`buscar`, `buscar_amb`, `buscar_par`, `conhecida`, `sugestao`, `sugestao_fraca`, `mesa`, `selecao`) e o CSS delas em `board.css`. `?ui=novo` em `/api/board` e `/api/legend` aceite e ignorado. **Defeito corrigido de passagem:** Diagnóstico › «Legenda completa do tabuleiro» pedia `/api/legend` sem `ui` e por isso mostrava a legenda da antiga («Vai buscar», «Grupo da mesa», «Sugestão segura»…) e não a da nova. Diagnóstico › Buracos dizia «Vai buscar» (`HOLE_GROUP_TXT`/`HELP` em `holes_core.js`): passa a «Montar».
- **Núcleos partilhados:** tirado o que só a antiga usava (`CED_VISTAS`, `CED_AJUDA`, `CED_SUG_TITLE`, `CED_LEGENDA`, `cedSugIgnorar`, `fz`, `poseSetFromInput`, `HOLE_CONF_TXT`); cabeçalhos de `core.js`, `board.js`, `png_core.js`, `editor_core.js`, `pose_core.js`, `holes_core.js` sem a casca antiga. `cedPagePoint` fica (os testes usam-no).
- **Testes:** saem 16 ficheiros só da antiga (`test_gui_{fila,guardadas,flows,mesa,mesa_b,suspeitas,holes,pose,contorno,atividade,png,search,reports,layout,buscar_buracos,static}.py`) e 6 testes da antiga dentro de ficheiros mistos (2 de paridade antiga = nova em `test_gui_novo_f5.py`, a ponte em `test_gui_novo_f2.py`, a recarga da antiga em `test_gui_detalhe_prioridade.py`, o preview e o PNG das secções em `test_server.py`). Parametrizações `["/", "/antiga/"]` → `["/"]`. **Passado para a nova:** a sugestão pela gémea no recorte (`test_gui_contorno.py::test_contour_twin_suggestion` → `test_gui_novo_f5.py::test_recorte_usar_o_da_gemea`; era o único teste de browser do «Usar o recorte da peça gémea»); «nenhum texto diz ancorar» (`test_gui_mesa_b.py` → `test_novo_sem_links_antigos.py`, sobre os ficheiros da nova; a asserção `AQUI_TXT == "É aqui"` saiu com a aba «Mesa»). Novos: rotas `/antiga*` → `/`, ficheiros da antiga 404 e não voltam a `src/web/`, `--ui antiga` recusado, legenda sem as linhas da antiga, cada linha SVG da legenda desenhada pela GUI. `ESPERAS_BRANCA` 167 → 135 (−33 dos ficheiros que saíram, +1: o `_serve` mudou para `test_gui_novo_f5.py`).
- **Cobertura que ficou [V, por procura nos testes]:** os pedidos que os testes de browser da antiga exercitavam têm teste de API: reports, suspeitas e falso alarme, pose (`avaliar`, gravar, repor), `contorno/resolver` (`test_server.py`), fila de importação (`test_server_queue.py`, `test_server_pecas.py`), `holes/alta/reativar` e buracos (`test_server_alta.py`, `test_server_holes.py`), atividade (`test_activity.py`, `test_gui_novo_f2c.py`), lupa (`test_f2.py`). O que deixa de ter teste é só o desenho da antiga.
- **Fica (por decidir):** `src/gui.py` (Tkinter) e `src/edges.py` não são servidos pelo servidor e ficam; `tools/gui/f1a_capturas.py`, `f1b_capturas.py`, `f1_estrutura.py`, `f2c_capturas.py` só correm num checkout anterior (capturas históricas da antiga) e ficam; `docs/gui-design.md` descreve a antiga e fica como histórico.
- **Suite completa (Linux, contentor na nuvem, Python 3.13, OpenCV 4.11, Playwright 1.65 com o Chromium 1243 pré-instalado; não a `.venv` do Tiago):** 1311 passaram, 21 saltados, 13 falharam. 3 eram `tests/test_gui_static.py` (lê `app.js`/`app.css`, saiu). As outras 10 não são desta mudança [V]: 9 falham igual no código de antes (`2fa599c`, worktree à parte): `test_guarda::test_ligacao_para_o_projeto_real_recusada` (`NotADirectoryError`), `test_gui_novo_f4::test_criterio_14_…` (frames lentos), 5 × `test_gui_novo_telemovel::test_pc_igual_*` (referência de layout medida no Windows), 2 × `test_server_ligacao_fechada`; e `test_gui_novo_b_grupos_png::test_b1a_ver_muda_pelo_meio` é intermitente nos dois (3 corridas cada, alternadas: antes 1 de 3 passou, depois 2 de 3 passaram). Falta a suite na `.venv` do Tiago [NT].
- **`tools.verify` [NT]:** não corre neste contentor (o `projects/alpes` aqui não tem `pieces/` nem `overlays/`, que estão fora do git); tem de correr na máquina do Tiago antes de juntar.

## 2026-12-07 — Diagnóstico, 3.ª volta (feedback do Tiago no main)

- Peças suspeitas: botões «Sugestão certa: rodar» / «Sugestão errada» (= falso alarme) / «Nenhuma: ajustar à mão» (também no Diagnóstico: abre o lugar e o ajuste da posição); recorte: «O recorte desta peça está mal?» com «Esta peça» | «Gémea: mesma forma», «Sim: corrigir recorte» / «Não, está bem».
- Buracos: grupos em palavras, lugar e «Saco · nº» à vista, custo/margem/lados só em «Números».
- Manutenção: o «nullnull» vinha do `replaceChildren` nativo com filhos `null` (filtrados) e do `null` cru na linha do registo das peças (agora «—»).

## 2026-12-08 — Diagnóstico, 4.ª volta (feedback do Tiago a `ee6e77d`) (`docs/prompts/2026-12-08-diagnostico-4.md`)

- **«Ver no tabuleiro» não aproximava (defeito):** `dgMostrar` só abria o painel; agora chama `focarLugar(l, c)` (zoomCells do lugar ±1, sempre, venha a vista de onde vier) e abre o painel com `deDiag: {sec}`.
- **Voltar ao Diagnóstico:** o painel aberto daí tem «Voltar às suspeitas» (`#p-volta-diag`, botão primário no topo) e o «Voltar» de baixo também volta. Depois de responder à suspeita no painel (`actPainel` devolve agora true/false), `depoisSuspeita` lê `/api/suspeitas` e volta sozinho se houver outra (sem contar a respondida, porque as suspeitas recalculam em fundo); a faixa «Desfazer» segue (`S.undo.dg`).
- **(47,33) e a «gémea»:** não é defeito de cálculo: (1,32) é a célula gémea pela regra e a imagem já vinha rodada 180°; (47,33) está na exceção c32|c33 do perfil, onde o corte não se repete. O Tiago confirmou fisicamente que a peça de (1,32) não tem a mesma forma (confirmação física da exceção D3 = A, pelo menos para este par). Mudança só na GUI: numa exceção, sem razão `baía`, a pergunta é «O recorte segue bem a peça?» sem a imagem da gémea; fora dela a legenda passa a «Gémea (lado oposto, rodada)». `src/consistency.py` não mudou (decisão de 2026-11-26: as células da exceção continuam nas Suspeitas).
- **«Respostas às sugestões» → «"Não encaixa" que deste»:** um só propósito à vista (anular um «Não encaixa» dado por engano), cada linha com a peça e o desenho do lugar; contadores por regra fechados em «Quantas sugestões acertaram» (uma regra em pausa sobe ao topo com «Reativar»); pares rejeitados só quando existem.
- **Buracos:** cada lugar com o desenho do lugar e a melhor peça (rodada como no ranking) lado a lado; só o 1.º grupo aberto; 12 lugares por grupo e «Mostrar mais».
- **Pré-visualização com deslizador:** nas suspeitas do Diagnóstico, coluna direita com a peça e as vizinhas montadas (SVG com os PNG `pose=scan&desenho=1` e as poses de `GET /api/pieces/{id}/pose`, o mesmo referencial do «Ajustar posição»); nas rodadas um deslizador roda a peça de θ até θ + graus (270 → −90) em torno do pivô. Só mostra, não grava. A pose sugerida real (cantos) pode diferir uns décimos de mm do que o deslizador mostra.
- **Testes:** `tests/test_gui_novo_suspeitas.py` +3 (aproximar/voltar/regressar, deslizador, exceção); adaptados `test_gui_novo_f5b.py`, `test_gui_novo_f6.py` (grupo fechado, pares sem secção vazia).
- **2026-12-09 (teste do Tiago ao PR 4):** «O recorte segue bem a peça?» com as respostas na ordem da pergunta («Sim, está bem» / «Não: corrigir recorte»). «Ver encaixe» (`src/web/novo/encaixe.js`): a faixa ganha uma 2.ª linha com o interruptor «Peça» (esconde/mostra a candidata), «Rodar» (+90°), «Encaixa» e «Não encaixa»; a candidata arrasta-se (caminho `#hole-hit`, `stopPropagation` como o editor de pose; o tabuleiro não se mexe). «Encaixa» = `POST /api/holes/{l}/{c}/confirmar` e, com rotação, `acao: rodar` com os graus (o arrasto não se grava); «Desfazer» = `unplace desfaz`. «Não encaixa» = `…/rejeitar`, inversa `undo_reject`. Fecha o desenho e volta ao ecrã de antes. Testes em `tests/test_gui_novo_f6.py`.
- **2026-12-09 (idem):** «Pôr no tabuleiro» no painel da peça solta (só com saco e em `solta`/`emparelhada`/`posicao_conhecida`): `porLugarInicio` → Montar com a faixa «Toca no lugar onde vai…» (`#porlugar-bar`, Cancelar / Esc; sai ao mudar de separador); o toque num lugar ocupado avisa e continua à espera; num lugar livre abre o painel e «Pôr uma peça à mão» já no passo 2 com a peça (mesmas verificações e gravação `por_mao` de sempre: `place` com vizinha montada, senão «por confirmar»). Nenhuma mudança no servidor.

## 2026-12-10 — A sombra do scanner sai do desenho (nunca pintada) e as peças encostam às vizinhas (`docs/prompts/2026-12-10-sombra-desenho.md`)
- Regra do Tiago (2026-12-06, repetida 2026-12-10): a sombra é **removida**, não pintada com a cor da peça. A versão de 2026-12-06 («removida e peça movida», `src/sombra.py` num ramo local) nunca chegou ao `main` e perdeu-se; refeita de raiz.
- `src/sombra.py` + `calibration.desenho.sem_sombra` (ligado em `projects/alpes`; desligado = bytes e chaves de antes). Faixa pela cor (núcleo quase preto a S até 1,6 mm e a O até 0,6 mm, nunca N/E), só peças claras (L* ≥ 45), sem sangria; encosto por translação ≤ 1 mm às vizinhas colocadas, guardado em `render/encosto.json`.
- `src/face.py` (face-2) continua desligado e é exclusivo: com `face` ligado, `sem_sombra` não corta.
- Não toca no índice, no log, em `placements.json`, no fit nem nas sugestões (o molde com a sombra tirada piorou rotações a 2026-12-06).
- Imagens: `docs/diagnostico/sombra_desenho/antes_depois.jpg`. [NT] no browser do Tiago.

## 2026-12-10 (frente 1) — A vista afastada mostrava os recortes antigos: o browser guardava a imagem
- Causa: o `v=` das imagens (`/api/board.jpg`, regiões, PNG das peças e grupos, folhas) era só a versão do log (tamanho do `log.jsonl`), servidas com `max-age=3600`; a página reutiliza a imagem pelo URL. Depois da regra «sem sombra» o log ficou igual (5148427 desde as 02:12), o URL também, e o browser continuou com o tabuleiro inteiro desenhado pelo servidor antigo. O raster do servidor já estava certo: `render/gui/board_60.jpg` (10:32) igual à composição atual em 3 regiões (> 40 níveis em 0,01–0,6 % dos píxeis, só as 3 peças do `3f53c47`) [V].
- Correção: `Gui.draw_version()` (sha1 do arranque do servidor + `render.draw_params`), `desenho_v` em `/api/board`, `S.dv` em `board.js`, acrescentado a todos os `v=${S.ver}` (18 sítios) e à chave do detalhe e ao `pv` das miniaturas. Cada arranque (código novo depois de um `git pull`) e cada regra nova do desenho mudam os URLs. Custo: o browser descarrega o tabuleiro uma vez por arranque.
- De passagem: `_board_after_fill` gravava o `board_60.json` sem `desenho`, o que obrigava o arranque seguinte a recompor o tabuleiro inteiro (≈ 62 s).
- Testes `tests/test_versao_imagens.py` (o token muda com o arranque e com a regra; nenhum `v=${S.ver}` sem `S.dv`). Prova: `docs/diagnostico/sombra_desenho/vista_afastada_antes_depois.jpg`. [NT] no browser do Tiago.

## 2026-12-10 — Contorno fino e escuro à volta de cada peça (opção B do Tiago)
- Provas mostradas antes (versão 1 claro/escuro, recusada; versão 2 só escuro, 0,35 mm; A desaparece / B mais fino e ténue ao afastar): o Tiago escolheu **B**.
- `src/contorno.py`: o mesmo cinzento (45) em todas as peças, ao longo da fronteira dos píxeis que cada peça ganha no tabuleiro (junta entre vizinhas e peça/arte), só por dentro das peças; 0,35 mm, opacidade 0,8 a partir de 100 px por célula; abaixo, largura e opacidade descem na proporção (60 px/célula, o tabuleiro inteiro: 0,21 mm a 0,48).
- `render._draw_jobs(owner=)` regista a peça que ganha cada píxel; `compose_board` e `compose_patch` aplicam o contorno; o remendo alarga a zona pelo alcance do contorno (igual byte a byte à composição inteira, `tests/test_contorno.py`).
- Interruptor `calibration.desenho.contorno` (`true` ou `{largura_mm, opacidade, cinzento, ppc_cheio}`), ligado em `projects/alpes`; fora da chave do fit; entra em `render.draw_params` (caches do tabuleiro e o `desenho_v` dos URLs mudam). Desligado = bytes de antes.
- Não feito: a imagem dos grupos soltos (`grupos.group_rgba`) não leva contorno. [NT] no browser do Tiago.
- **2026-12-10 (interruptor):** «Mostrar o contorno das peças» no menu da GUI nova (`#m-contorno`, `localStorage` `novo-contorno`, ligado por omissão). O tabuleiro vem do servidor com ou sem o contorno: `/api/board.jpg?contorno=0`; o tabuleiro inteiro guarda as duas imagens do mesmo desenho (`Gui._compose_both`, `render.compose_board(both=True)`, `render/gui/board_60_sem_contorno.jpg`), o detalhe compõe-se com `outline=False` (chaves da LRU e da `PatchCache` com o interruptor). `tests/test_contorno.py::test_interruptor_do_servidor`, `tests/test_gui_novo_contorno.py`.

## 2026-12-10 — «Corrigir recorte»: histórico da peça e «Mostrar o que pintei»
- Histórico: `GET /api/pieces/{id}/contorno/historico` (todas as linhas de `overrides.jsonl` da folha atual + o automático original, da mais recente para a mais antiga; `atual`, `repor` = corpo de `POST …/contorno/repor`) e `…/historico/{n}.png` (o recorte da versão a laranja sobre o scan). Como o ficheiro só acrescenta, as peças antigas também têm o histórico. «Voltar a esta versão» usa o mesmo `repor` do «Desfazer» (exato: as linhas do Tiago repostas sem mudança, `motivo: desfazer`); fica na pilha do desfazer. `Gui._auto_contour` sai de `_reset_line`.
- «Mostrar o que pintei» (`#rc-tinta`, `localStorage` `novo-tinta`): esconde a camada dos traços gravados no desenho do editor (`E.semTinta` em `editor_core.cedDraw`); o traço a ser pintado continua visível. Nada muda no que se grava.
- `tests/test_gui_novo_recorte_historico.py`. Capturas: `docs/diagnostico/editor/historico/`.
- **2026-12-10 (ajustes do Tiago):** o histórico deixa de ser um pop-up: é uma janelinha recolhível no canto superior direito da área da imagem (`#rc-histp`, aberta no PC e fechada abaixo de 900 px por omissão, `localStorage` `novo-hist-recorte`), com «Nesta edição» (cada pincelada logo que é feita, do mais recente para «Ao abrir»; tocar num passo põe `E.pos` nesse passo, os de depois ficam a cinzento e voltam com outro toque) e «Versões guardadas» (as do servidor). A tinta pintada passa de opacidade 0,5 a 0,25 (o traço a ser pintado 0,3; 0,2 com «Mostrar o que pintei» desligado). Alvos de toque ≥ 44 px.
- **2026-12-10 (2.ª ronda de ajustes):** símbolos − (Tirar), + (Acrescentar), ⌫ (Borracha), ? (Incerto) nos pincéis e em cada passo do histórico; passos de cima para baixo pela ordem em que foram feitos («Ao abrir» em cima); o histórico começa sempre fechado, com seta; «Versões guardadas» é uma secção recolhível dentro dele (fechada, lida do servidor só ao abrir); interruptor «Mostrar as linhas tracejadas» (`#rc-linhas`, `E.semLinhas`, `localStorage` `novo-linhas-recorte`, ligado por omissão) esconde as linhas azul, branca, azul-clara e verde do editor (a laranja, o recorte, fica sempre).
- **2026-12-10 (3.ª ronda):** passo do histórico numa só linha: o texto encolhe com reticências (`.rc-passo-txt`) e «agora» é uma etiqueta à direita que não parte a linha; «Ao abrir (o recorte guardado)» passa a «Ao abrir» (a explicação fica no `title`).

## 2026-12-10 — O contorno das peças desenhado liso (ponto 3, OK do Tiago às provas)
- `calibration.desenho.liso` (`true` = σ 0,25 mm de arco, ou um número), ligado em `projects/alpes`: em `render.piece_ready` a silhueta desenhada passa por `contorno.smooth_alpha` (filtro gaussiano circular ao longo do contorno, preenchimento com 4× de sobreamostragem, a cor por baixo de um píxel novo vem do vizinho mais fundo). Tira os altos e baixos de 0,1–0,3 mm do recorte; os encaixes ficam; os cantos arredondam ≈ 0,2 mm.
- Nunca numa peça com aresta pintada (o contorno manual do Tiago é verdade de terreno: desenha-se como foi desenhado). Só desenho: índice, log, fit e sugestões iguais. Entra em `draw_params` (caches e URLs mudam). Provas: `docs/diagnostico/sombra_desenho/liso_*.jpg`.
- Por fazer: alisar o recorte guardado (o índice) mexe no encaixe e nas gémeas; medir numa cópia antes de decidir.
- **2026-12-10 (3b, índice alisado medido numa cópia, `tools/diagnostico/liso/liso_indice.py`):** a forma do índice recalculada do contorno alisado (σ 0 / 0,15 / 0,25 mm; contornos manuais nunca tocados) contra o guardado. σ 0 reproduz o guardado exatamente (E-sym 0,383 mm 20/20/20, quadrados 40/40, molde LOO 254/266 top-1, 172 `alta`, 0 `alta` errada) [V]. σ 0,15: E-sym 0,387 20/20/20, quadrados **38/40**, molde 254/266, 168 `alta`; σ 0,25: E-sym 0,379 20/20/20, quadrados **38/40**, molde 255/266, 169 `alta`; classe igual nas 267 peças do golden, mas as cordas mudam até 0,43–0,53 mm (p95: os cantos arredondados deslocam o canto detetado) [V]. **Decisão: o índice não é alisado** (nada melhora e perdem-se 2 ligações dos quadrados e 3–4 `alta`); o liso fica só no desenho.

## 2026-12-10 — O corte verdadeiro traçado de uma vez (ideia do Tiago: «delinear o recorte e tirar tudo o que fica fora»)
- A sombra do scanner é a peça deslocada: silhueta = face ∪ (face − v). Logo face = silhueta ∩ (silhueta + v) (`sombra.face_by_shift`). Medido contra as 12 arestas pintadas pelo Tiago (P0395 fora: linha real), `tools/diagnostico/liso/corte_desvio.py`: o v melhor de cada peça (0,51–1,19, −0,85 a −1,19) mm, em folhas S0003–S0030, relva incluída; com v = (1,0, −1,0) mm a fronteira fica a 0,150 mm da linha dele em média (p95 0,50) contra 0,53 do índice e 0,36 do corte por cor (`shadow_mask`); grabCut 0,39 / com a sombra marcada 0,30 (`corte_metodos.py`) [V, n = 12].
- `calibration.desenho.corte_mm` = [1,0, −1,0] em `projects/alpes`: em `render.piece_ready` a alfa passa a alfa ∩ face (em vez de `shadow_mask`); `s` = v/2 (o centro da face, não o da silhueta, vai ao centro da célula, `draw_pose`). Nunca numa peça com aresta pintada. Só desenho.
- `sombra.offsets` (encosto) guardava os deslocamentos só pela versão do módulo: a chave passa a incluir a regra de desenho inteira (`_version`, também a memória e os contornos em cache), senão uma regra nova desenhava-se com os deslocamentos da antiga.
- Também nesta ronda (por baixo, quando `corte_mm` não existe): `shadow_mask` tira o verde do papel sombreado nos lados S/O (`sem-sombra-2`; cor comparada com a da própria peça 1,5–3 mm para dentro, matiz ≥ 120°).
- Por fazer: pontas escuras dentro de alguns encaixes; juntas que não fecham; o Tiago vê peças «comidas» → ronda de validação de 50 peças difíceis no Diagnóstico. O índice continua com a sombra (passar o corte para o índice = medição numa cópia).

## 2026-12-10 — Diagnóstico › «Validar recortes» (pedido do Tiago)
- `src/validacao_recortes.py`: amostra de 50 peças colocadas sem contorno manual, as mais difíceis de recortar pela pontuação `detalhe/20 + verde*2` na faixa de 1,5 mm junto ao corte (gradiente de L* e fração com cor do papel verde); metade repartida igualmente pelas zonas da arte do perfil (só pela pontuação seriam quase todas da relva). Em `projects/alpes`: 32 relva, 6 céu, 6 vale, 6 montanha. Ficheiros fora do git (`validacao_recortes/amostra.json`, `validacao_recortes.jsonl` só acrescentar, `null` = desfazer).
- Servidor: `GET /api/validacao_recortes`, `GET …/img/{pid}.jpg` (scan com o corte a laranja | a peça como fica no tabuleiro), `POST …/responder` {pid, resposta: bem | mal | nao_sei | null} com `inversa`, sob `val_lock`, SSE `validacao_changed`. GUI: `src/web/novo/recortes_val.js` (secção 9 do Diagnóstico); «Mal recortada» grava e abre o «Corrigir recorte»; o contorno que o Tiago gravar passa a ser verdade de terreno dessa peça (já contam no golden de recortes manuais).
- Uso seguinte: as peças marcadas «mal» e corrigidas são a base para afinar `corte_mm` e o resto do corte (medição contra as arestas pintadas, `tools/diagnostico/liso/corte_desvio.py`). Testes `tests/test_validacao_recortes.py`, `tests/test_gui_novo_recortes_val.py`.

## 2026-12-11 — O que os 25 recortes da ronda ensinam (`tools/diagnostico/liso/gt25*.py`)
- 37 arestas pintadas (25 da ronda «Validar recortes», todas marcadas «mal» pelo Tiago, + 12 antigas; P0395 fora). Corte traçado v = (1,0, −1,0) mm contra a linha dele: erro médio 0,144 mm (as 25 novas 0,142); por lado (mediana assinada, + = o automático sai para fora da linha dele) N +0,085, E 0, S +0,085, W 0 mm, p10/p90 cerca de ±0,25 mm [V]. O v melhor peça a peça continua entre (0,6–1,2, −0,7 a −1,2) mm, quase sempre ≈ (1,0, −1,05); com v (1,0, −1,08) o erro médio não muda (0,147) [V].
- O desenho (limpeza `_clean` ∩ corte ∩ liso) dá 0,154 mm, mas com o dobro das mordidas: componentes > 0,3 mm² da linha do Tiago fora do desenho 262 contra 128 só com o corte; o corte sozinho deixa mais bocados a mais (258 contra 187) [V]. Tirar a limpeza por cor do desenho troca mordidas por restos de sombra/franja; nenhum dos dois chega à linha do Tiago.
- Conclusão: com estes dados o automático está a ≈ 2 px da linha dele em média e os erros visíveis são locais (mordidas da limpeza por cor e restos de 1–2 px), não um desvio sistemático que se corrija com um parâmetro. As 25 peças corrigidas ficam certas por serem manuais. Nada foi mudado no código nesta medição.
- **2026-12-11 (pedido do Tiago):** no editor, Shift + roda anda na vertical e Ctrl + roda na horizontal, sem zoom (`editor_core` `wheel`; `deltaY || deltaX` porque o Shift no Windows passa a roda para `deltaX`); fundo de «Como fica» escolhível (`RC_FUNDOS`: transparente, branco, preto, magenta, azul, amarelo; `localStorage` `novo-fundo-recorte`). `tests/test_gui_novo_recorte_historico.py::test_roda_com_shift_ctrl_e_fundo_da_previsualizacao`.

## 2026-12-11 — Índice de um contorno manual: as «pontes» sobre um buraco saem (P0074, P0388)
- Ao guardar os 25 recortes da ronda o verify parou (código 4, `f_por_celula`): P0074 (45,62) e P0388 (45,57), peças do meio, liam BTFT. A aresta do Tiago lê BTBT (certa); o índice que o editor derivou dela fechava a boca de um buraco com papel, e o lado ficava liso. A regra do projeto: o erro está no código que lê a linha.
- `overrides.index_contour_from(shadow_v_mm=)` + `_bridges`: um bocado do índice fora de aresta ∪ (aresta − v) (a sombra da aresta, v = `sombra.corte_mm` do perfil, tolerância 2 px) com mais de 3 mm² sai; a aresta nunca. Sem `corte_mm` no perfil nada muda. `index_contour` passa o v e guarda-o na chave da cache.
- Nas 38 arestas de `projects/alpes` mudam 7 índices (P0074, P0080, P0088, P0388, P0471, P0474, P0478); só P0074 e P0388 mudam de classe (BTFT → BTBT); aplicados por `render.rebuild_stale` (7 `piece_resegmented` motivo manual) [V]. Teste `tests/test_overrides_pontes.py`.
- **2026-12-11 (verify):** o passo de segmentação comparava o nº de objetos de uma folha com as peças que hoje vivem nela; uma peça redigitalizada (`piece_rescanned`, P1184 de S0034 desde 2026-12-03) continua no papel da folha de origem, e o verify completo dava 65 contra 64 (anterior a esta ronda: igual sem a mudança de hoje). `regressao._redigitalizadas_fora` soma-as à folha de origem; verify completo código 0 [V]. Não é congelar a baseline: a contagem esperada passa a contar o que está no papel.

## 2026-12-11 — Ideias do Tiago medidas: «caneta de curvatura» e «encaixes iguais entre peças»
- Caneta (`tools/diagnostico/liso/caneta.py`): pontos a cada 0,8 mm do corte traçado, «certos» os de contraste ΔE ≥ 25 entre 0,5 mm dentro e fora, unidos por Catmull-Rom fechada: 0,167 mm da linha do Tiago contra 0,144 do corte (37 arestas) [V]; corta caminho nos cantos onde os pontos são duvidosos (lado da sombra). Próximo passo proposto: âncoras fixas nos 4 cantos e nas pontas dos encaixes; à espera de o Tiago confirmar que é a ideia dele.
- Encaixes repetidos (`encaixes_repetidos.py`): 2362 lados T/B de peças colocadas com a gémea colocada; distância de perfil (× corda média) ao mesmo lado da gémea (o mesmo corte) mediana 0,378 mm (p90 0,652), ao lado mais parecido de outra peça mediana 0,255 mm (p10 0,190); em 93,7 % dos lados há um «sósia» de outra peça mais perto do que a mediana da gémea [V]. Leitura: à resolução do perfil, encaixes e buracos de peças diferentes parecem-se tanto como o mesmo corte medido duas vezes; um «sósia» não é uma referência fiável para corrigir um recorte. As referências exatas de um lado são a vizinha que encaixa nele (a mesma linha de corte) e a gémea (o mesmo corte). Sem mudança no código.
- **2026-12-11 (modelo vetorial do lado, `tools/diagnostico/liso/vetor.py`):** a partir do corte traçado, cantos de `shape.analyse` fixos; lado F = reta canto a canto; lado T/B = ombros retos (reta pelos primeiros/últimos 22 % do lado, prolongada enquanto os pontos ficam a < 0,18 mm) + cabeça alisada (σ 0,30 mm). Contra as 37 arestas: 0,148 mm (corte 0,144) [V]. Visualmente os lados lisos ficam retos e os degraus do corte por translação nos ombros desaparecem; a métrica não o premeia porque as próprias arestas do Tiago são pintadas a pincel (também têm degraus de píxel). Sem mudança no código.

## 2026-12-11 — Recorte em vetor no tabuleiro e «Linha em vetor» no editor (pedido do Tiago)
- `src/vetor.py` (o protótipo de `tools/diagnostico/liso/vetor.py`): cantos fixos, F = reta, T/B = ombros retos + cabeça gaussiana σ 0,30 mm; um polígono que se cruza devolve None (fica a linha normal). `calibration.desenho.vetor` ligado em `projects/alpes`: em `render.piece_ready` a alfa passa a ser a peça em vetor (sobreamostragem 4×; a cor por baixo de um píxel acrescentado vem da peça mais perto, `_fill_transparent`), em vez do liso; nunca numa peça com aresta pintada; entra em `draw_params`.
- Editor: o resolver devolve também `contour_vetor` (só quando a linha em vetor e a leitura dela como máscara passam `check_override`); `cedFinalPoly` usa-a com «Linha em vetor (cantos, retas e curvas)» ligada (`#rc-vetor`, `localStorage` `novo-vetor-recorte`, ligada por omissão), por isso é ela que se mostra e se grava como aresta. Nas 37 arestas do Tiago a linha em vetor é válida em 37 (1 sem 4 cantos fica sem vetor) [V].
- Sem interruptor na GUI para o tabuleiro (só no perfil): o tabuleiro inteiro teria de ser guardado em quatro versões (contorno × vetor). Testes `tests/test_vetor.py`, `tests/test_gui_novo_recorte_historico.py::test_linha_em_vetor_no_editor`. Provas `docs/diagnostico/sombra_desenho/vetor_tab_*.jpg`. [NT] no browser do Tiago.
- **2026-12-11 (vetor-3, o Tiago com 47/1 e 46/5: «ondinhas pequenas não existem; a única onda é o encaixe ou o buraco»):** cada lado T/B passa a ser UMA B-spline cúbica com 16 pontos de controlo, ajustada por mínimos quadrados com as pontas nos cantos (não consegue fazer ondinhas nem as reentrâncias do corte por translação junto ao pescoço); cantos arredondados com arco de 0,5 mm; F continua reta. Contra as 37 arestas (pintadas a pincel): 0,158 mm (vetor-1 0,148, corte 0,144); 12 pontos 0,174, 20 pontos 0,156; pesar menos os pontos para dentro (ignorar reentrâncias) dá peças inchadas (0,18–0,30) e ficou desligado (`REENTRA_MM` 1e9) [V]. Escolha visual (P0048 46/5 e P0670 47/1). `tools/diagnostico/liso/vetor_param.py`.
- **2026-12-11 (vetor-4, o Tiago com 47/1 e 46/5):** o canto é o cruzamento das retas dos dois lados vizinhos (lado liso inteiro ou o ombro de um lado T/B, 20 % da ponta), cada uma ajustada sozinha, desde que a menos de 2 mm do canto detetado; arredonda-se com o raio do arco tangente às duas retas que passa pelo ponto do contorno mais perto do cruzamento (0,1–1,5 mm); os pontos do lado «para trás» do canto novo saem (senão a curva fazia um gancho); o arco passa sempre pelo lado do canto. Os pescoços vão mais para dentro: no ajuste da B-spline um ponto do contorno mais de 0,04 mm para dentro da curva pesa 6× (a curva segue-o e não apanha papel). Contra as 37 arestas 0,153 mm (vetor-3 0,158) [V]; linha em vetor válida em 36 das 39 arestas.
- **2026-12-11 (vetor-6):** reescrito com o modelo do Tiago: retas (lado liso = reta robusta; ombro = reta desde o canto até ao primeiro ponto a mais de 0,6 mm dela, recuado até ao último a menos de 0,2 mm: as ondinhas antes disso não acabam o ombro), cantos = cruzamento das retas arredondado por um arco tangente às duas que passa pelo contorno, forma = B-spline cúbica de 12 pontos de controlo só sobre a cabeça/pescoço, presa e tangente às pontas dos ombros (braço mínimo 0,3 mm), pontos para dentro a pesar 3×. Contra as 37 arestas 0,144 mm (vetor-4 0,153; corte 0,144); válido em 39/39 arestas e em 200/200 peças colocadas ao acaso [V].
- **2026-12-11 (investigação dos cantos, pedida pelo Tiago; `tools/diagnostico/liso/cantos*.py`):** 314 pares de gémeas colocadas (o mesmo corte), cordas comparadas lado a lado na rotação certa: no índice (com a sombra) |Δcorda| médio por par mediana 0,351 mm, p90 0,657; na face (índice ∩ índice deslocado por v) mediana 0,202, p90 0,409 (−42 % / −38 %) [V]. Cantos no cruzamento das retas: índice 0,324 / 0,580, face 0,197 / 0,434 (quase nada). Contornos manuais: aresta vs auto 8 de 37 com corda > 0,3 mm (índice) [V]. Leitura: a sombra na forma usada para comparar peças é a fonte principal de ruído das cordas (depende de como a peça estava no vidro); a P0670 parou o verify por isso (o índice de um contorno manual tem uma sombra inventada). Proposta ao Tiago: medir as formas na face, numa cópia, com a regressão completa (E-sym, quadrados, molde LOO, E-real-2) antes de decidir. Sem mudança no código.
- **2026-12-11 (vetor-8, as marcas do Tiago em P0048/P0670):** `src/sombra.py` `suporte` = distância à borda vista no scan (a borda do índice onde olha para a luz ou corre ao longo da sombra, e onde olha para a sombra essa borda movida por v); `vetor.modelo` não conta os pontos da face a mais de `SUPORTE_PX` 2 px dela (o bloco de sombra que `face_by_shift` deixa no canto de um pescoço cuja abertura fica de través à sombra: a borda do corpo movida por v cai dentro da sombra) e a curva atravessa esse sítio lisa (`SUAVE` 0,05 × 2.ª diferença dos pontos de controlo). Contra as 38 arestas do Tiago (face do índice automático): |e| 0,216 → 0,204 mm; pescoços côncavos de través à sombra 0,426 → 0,373 (a face sozinha 0,528); côncavos do lado da luz 0,228 → 0,204; vetor válido nas faces automáticas de 400 peças ao acaso 384 → 399 [V]. O vetor-7 (pesos por orientação da borda) saiu: quase não mudava o desenho. Medido também: a face automática fica em média POR FORA da aresta do Tiago (+0,11 mm; côncavos +0,17 a +0,52), a laranja da P0670 (lado iluminado por dentro) é exceção. O resto do erro nos pescoços (a sombra num pescoço é maior do que o modelo de 1 mm) fica para o pincel da linha. Rejeitado: índice de um contorno manual pelo modelo da sombra (aresta ∪ aresta − v): contra as gémeas colocadas (34 pares) max|Δcorda| mediana 0,97 mm contra 0,59 (índice de hoje) e 0,55 (automático) [V].
- **2026-12-11 (pincel da linha, pedido do Tiago):** ferramenta `linha` em `src/strokes.py` (marca `peca` = empurra para fora, `fundo` = para dentro; o editor decide pelo sítio onde o traço começa, dentro ou fora da linha laranja; Shift/Alt forçam), ignorada pelo resolver de píxeis (os índices de `tracos_ignorados` continuam os da lista inteira). O vetor passou a ser um modelo explícito (`vetor.modelo` → `desenhar`: canto com arco, retas, curvas por pontos de controlo) e cada traço (`vetor._aplicar`) mexe só nos elementos que a borda nova toca: uma reta volta a ser ajustada aos pontos empurrados (× `PUXADO_PESO` 3) e ao resto dela, a curva por mínimos quadrados com o resto preso onde estava, o arco do canto muda de raio. Sem traços é o vetor de antes, bit a bit (0 px em 4 peças); na P0670 com 2 traços nas zonas que o Tiago marcou: 0,29 → 0,11 mm e 0,40 → 0,10 mm contra a aresta dele, o resto 0,355 → 0,358 mm [V] (`docs/diagnostico/sombra_desenho/pincel_P0670.jpg`). Rejeitada uma 1.ª versão (refazer o vetor da máscara inteira com pesos 20): deformava a cabeça do encaixe e encolhia o vetor a cada traço. GUI: botão «Ajustar a linha» (tecla V) liga «Linha em vetor»; passos «Linha para fora/dentro» no histórico.
- **2026-12-11 (gravar em vetor: a causa da P0670 parar o verify):** o f501389 mandava a linha em vetor como aresta do cliente e o servidor lia-a como um retoque de vértices em todo o contorno: o índice era derivado de novo à volta da peça inteira (cantos arredondados; P0670 corda 17,70 → 19,39 mm, contra a gémea P0236 max|Δ| 0,45 → 1,52 mm). Agora o corpo leva `vetor: true`, o servidor grava como aresta o SEU vetor destes traços (`Gui._vetor_linha`, nunca o polígono do cliente como retoque) e o índice é o dos traços com a aresta inteira lá dentro; teste `tests/test_vetor_gravar.py` (o caminho antigo tirava 237 px do índice dos traços no sintético, o novo 0). Na P0670 o índice só dos traços dá [16,30; 20,06; 17,00; 17,88] mm contra a baseline [16,17; 20,07; 17,02; 17,70] [V]; o registo de 02:13 continua com o índice mau até o Tiago a gravar de novo (só a P0670 foi gravada em vetor desde f501389 [V]). O verify fica em código 5 só por ela até lá.

## 2026-12-11 — Sombra para baixo: um 2.º deslocamento no corte (`docs/prompts/2026-12-11-sombra-para-baixo.md`)
- Hipótese do Tiago (a sombra cai para baixo, na direção da digitalização) medida em 561 peças claras de todas as folhas (`tools/diagnostico/sombra/padrao.py`): faixa por normal S 1,61 / SO 1,54 / O 1,28 / SE 0,63 / NO 0,37 / N, E ≈ 0 mm; vy −1,19 mm constante (dp 0,11), vx = 0,78 + 0,0019 × x mm (cresce da esquerda para a direita da folha) [V].
- Contra as 39 arestas pintadas: nenhum vetor único (constante ou pela posição) bate (1,0; −1,0) (0,149 mm) [F]; o erro que sobra está nas bordas viradas a SE (+0,27 mm). Com (0,4; −0,9) cortado junto: 0,136 mm, melhor em 38/39; em vetor 0,130 → 0,125 mm [V].
- Ligado: `calibration.desenho.corte_extra_mm: [[0.4, -0.9]]` (`sombra.corte_extra`, `face_by_shift(extra=)`, `suporte(extra=)`). Só desenho. Não ligado: vx pela posição, 3.º deslocamento, limpeza por cor. Por fazer: preto nos pescoços dos encaixes.

## 2026-12-11 — Grupos antigos no ranking dos lugares (`docs/prompts/2026-12-11-grupos-antigos-no-ranking.md`)
- O céu tinha 23 casas vazias e 0 cartões: as peças delas estão nos 27 grupos soltos do legado (55 peças), que `fit.pool_ids` deixava fora (só entravam os grupos `fonte == 'tiago'`). Passam a entrar todos os grupos não fixados; um lugar ganho por um membro dá o cartão do grupo inteiro (`grupos.member_anchor` sem `rot_local`: a volta do grupo mais perto da pose do encaixe, ≤ 30°; `grupos.loose_member`).
- Numa cópia: 12 `alta` + 7 `uma_vizinha`, 14 cartões de grupo, `ausente_provavel` 19 → 0; 4 membros do G0080 concordam na mesma âncora; «Encaixa» / «Desfazer» de ponta a ponta [V]. [NT] na mesa.
- Soltas por saco: 4: 1; 5: 7; 7: 1; 9: 3 (nenhuma de céu). Não ligado: cartões de 1 vizinha na montanha.

## 2026-12-11 — Teste às cegas: encaixe com a face sem sombra e em vetor (`docs/prompts/2026-12-11-teste-as-cegas-vetor.md`)
- Leave-one-out das 1287 colocadas contra um pool com todas (`tools/diagnostico/vetor_cego/`), erosão afinada por forma em 300 peças, medido nas outras 987 (3586 ligações): ligação sozinha 57,8 % (índice) / 63,9 % (face) / 62,5 % (vetor), índice → face 492 ganhas / 270 perdidas [V]; lugar inteiro 96,7 / 97,9 / 97,5 %, diferença não significativa (p 0,06 e 0,22); rotação certa ≈ 99 % nas três [V].
- O ganho é de tirar a sombra, não do vetor (face → vetor 244 / 294, p 0,035) e está no céu. Não ligado no encaixe: mede a 1.ª do ranking, não a confiança dos cartões; ligar a face (erosão ≈ 0,2) pede recalibração de `calibration.buraco` e medição dos falsos «alta», com plano.

## 2026-12-14 — Corte pela cor nas curvas dos encaixes viradas para a sombra (`docs/prompts/2026-12-14-corte-pela-cor-nos-encaixes.md`)
- O corte traçado deixa um bloco quase preto nos pescoços/bocas virados para a sombra (média 4,3 mm² por peça clara). `sombra.corte_cor` tira-o pela cor, só à volta das curvas (`vetor.zona_formas`), só em peças claras sem preto no interior; cantos presos aos de antes (`vetor.modelo(cantos=)`), `sombra.cor_aceite` recusa um desenho que cresça ou corte fundo. Ligado: `calibration.desenho.corte_cor: "formas"`. Só desenho.
- Medido: 165 de 265 claras mudam, preto 2,66 → 0,34 mm² [V]. Sem a porta «interior sem preto» comia 3,3 mm² de peça por 1,3 mm² de sombra nas arestas pintadas [F]; nas 2 pintadas que passam a porta o corte fica por dentro da linha do Tiago (+1,9 / +5,9 mm²): decide ele pelo que vê.
## 2026-12-06 — Teste de imagem por posto na montanha e no vale, estado «a testar» (`docs/prompts/2026-12-06-imagem-por-zona.md`)
- Critérios fixados antes (`docs/diagnostico/imagem/ZONAS_CRITERIOS.md`), resultados em `ZONAS_RESULTADOS.md`: V1 (ΔE píxel a píxel) escolhida, AUC N1 0,994 (montanha, n 67) / 0,998 (vale, n 26); q = 0,02; S_V montanha cobertura 97 %, N1 1,8 %, N2 9,6 % (no limite de 10 %) [V]; vale [NT] (n S_V 13 < 20).
- Ligado no perfil real em `a_testar` (cartão `imagem_zona`, sempre «a confirmar»; gémeas nunca `aceite` por isto). `calibrada` depois de n ≥ 30 com Wilson inf. ≥ 0,80; desligar com Wilson inf. < 0,65 (`fit.zone_rank_report`, `--relatorio`).
- As chaves `rank_*` ficam fora da chave das caches do encaixe (`profile.without_fit_neutral`), como o `calibration.desenho`: ligar não refaz tiras nem lados.
- Achado: 47 dos 67 positivos da «montanha» são das filas 15–17 (céu entre os picos), onde o teste é mais fraco (N2 10 % contra 2,5 % nas filas 18–27). Proposta ao Tiago: zona própria para 15–17. Não feito.

## 2026-12-14 — Teste de imagem por posto juntado ao main e medido de novo com o mapa de zonas (`docs/prompts/2026-12-14-imagem-por-zona-no-main.md`)
- O ramo `claude/project-thread-9qkgri` (2284783) entra no main sem mudanças de código além do `__all__` de `src/profile.py`; o `zone_of` do teste passa a ser o do mapa por casa (`zonas.json`), por isso a máscara de cada zona mudou (montanha 781, vale 832 casas).
- Medição refeita com os mesmos critérios (`ZONAS_RESULTADOS.md` §7): montanha AUC N1 0,994, cobertura S_V 24/24, N1 2,1 %, N2 5,7 % (antes 9,6 %, no limite); vale 13/13, N1 3,8 %, N2 4,8 %, [NT] por n. Fica ligado em `a_testar` com `rank_q` 0,02 nas duas.
- A zona própria para as filas 15–17 (proposta de 2026-12-06) já não é precisa: o mapa por casa tirou o céu de lá. Resta um ponto mais fraco nas encostas claras junto ao céu (N2 11 % nas casas de montanha das filas ≤ 17), que os contadores da zona vão medir na mesa.
- `zonas_efeito.py` tira as chaves `rank_*` da base em memória (o `puzzle.json` já as tem).

- 2026-12-14 (tarde): o Tiago viu o antes/depois e diz que as peças ficam com cor comida: `corte_cor` desligado em `projects/alpes` (o código fica, atrás do interruptor). Próximo passo: teste visual de recortes no Diagnóstico (ele vota o recorte mais próximo da peça) para afinar com as respostas dele.

## 2026-12-14 — «Escolher recortes»: votação às cegas de níveis de recorte (`docs/prompts/2026-12-14-escolher-recortes.md`)
- Os votos do Tiago passam a ser a medida para afinar o corte do desenho (o corte pela cor foi desligado por comer cor). Cinco níveis = variações de `calibration.desenho` (`src/recortes_voto.py`, `NIVEIS`), desenhados por `render.piece_ready` sobre uma vista do projeto; níveis iguais numa peça juntam-se; letras baralhadas por peça.
- Votos em `projects/<id>/recortes_voto.jsonl` (fora do log e do git, só acrescentar, com `inversa`); amostra criada no 1.º pedido; peças com report aberto `mal_lida` à frente. Nenhum voto liga nada sozinho: ler com `python -m src.recortes_voto` e decidir numa ronda própria.

## 2026-12-14 noite — votos, recortes manuais e junções do vetor (`docs/prompts/2026-12-14-afinar-com-votos-e-recortes.md`)
- `vetor-9`: `JUNTA_RECUO_MM` 0,6 (o ombro acaba antes e a curva faz a volta): junções 0,071 → 0,045 mm contra 100 arestas, dobra 67° → 33° [V]. `N_CABECA` 16 medido (0,039) e não adotado.
- O modelo «sombra = peça deslocada» está no teto (oráculo por peça 0,144 → 0,136 mm [F]): não afinar mais deslocamentos.
- Corte aprendido por píxel (RTrees, validação por peça): 0,140 → 0,083 mm, 96/100 melhores [V]; só protótipo em `tools/diagnostico/recorte_aprendido/`. Entrar no produto (como nível novo de «Escolher recortes») depende do Tiago: muda a regra «ML fora do âmbito».
- Votos: 48 % «nenhum está bom»; «com sombra» nunca; hoje > leve; onde a cor atua, tudo > hoje.

## 2026-12-14 noite 2 — corte aprendido como nível de «Escolher recortes» (`docs/prompts/2026-12-14-corte-aprendido-no-voto.md`)
- Decisão do Tiago (cartão): entra como opção de voto. Exceção à regra «ML fora de âmbito»: `cv2.ml.RTrees` por píxel, só no desenho de uma opção de voto (`calibration.desenho.aprendido`, ligado só pelas vistas de `recortes_voto`).
- `src/recorte_aprendido.py`: treino uma vez em fundo (≈ 15 s), modelo em `render/` fora do git, re-treino só por CLI; face sempre dentro da silhueta lida e ≥ 80 % dela; nunca em peças com recorte manual.
- Versão do produto em validação cruzada por peça: 0,140 → 0,097 mm, 96/100 melhores [V]; em peças ao acaso [NT] (é o que o voto mede).
- Votos sem esta opção voltam a pedir-se (o antigo fica como par); a amostra alarga-se uma vez com 30 peças.

## 2026-12-15 — corte aprendido: 2.ª ronda de votos, entalhes da regra da orla e ronda nova por zonas fracas (`docs/prompts/2026-12-15-aprendido-pecas-escuras.md`)

- Votos (63 peças): aprendido 37, hoje 10, tudo 1, nenhum 15; por zona céu 14/14, fora 10/14, montanha 7/10, relva 4/12, vale 2/13. Decisão do Tiago: ainda não ligar no tabuleiro; melhorar as escuras e votar outra ronda só de relva e vale.
- A hipótese «treinado sobretudo em claras» foi refutada (39 escuros / 38 médios / 38 claros; validação cruzada nas escuras 0,128 → 0,103 mm, 35/39) [V]. Defeito encontrado no desenho: `render._display_masks` cortava antes da face aprendida e as mordidas saíam como entalhes; com o aprendido ligado a face decide sozinha (`alfa0` em `render.piece_ready`). Efeito nos votos [NT].
- `recorte_aprendido.VERSAO = "aprendido-2"` (o desenho mudou: re-treino automático na 1.ª abertura). `recortes_voto.nova_ronda` + `zonas_fracas` (`RONDA_GANHA` 0,5, `RONDA_MIN` 5, `N_RONDA` 40): modelo novo → ronda só das zonas onde o aprendido perdeu; votos com `ronda`; `modelo` e `zonas` na amostra. Nenhum nome de zona no código.

## 2026-12-15 — auditoria de desempenho verificada (`docs/prompts/2026-12-15-auditoria-desempenho.md`)
- `log.jsonl` e `overrides.jsonl` lidos uma vez por processo (`state.read_jsonl_cached`, incremental); os registos devolvidos são partilhados e só de leitura. O replay do `Project.open` continua a ler à parte.
- A regra de desenho compara-se na forma do JSON (`server._json_rule`): a cache do tabuleiro em disco volta a valer entre arranques.
- Suspeitas: uma avaliação por versão em voo; gzip nível 6; votos/validações do Diagnóstico não recarregam o tabuleiro; `drawRaster` só aplica a última imagem pedida.
- Arredondamento das 8 peças com contorno manual: por corrigir numa ronda própria (índice lido de contornos manuais).

## 2026-12-15 manhã — corte aprendido no teste às cegas do encaixe (`docs/prompts/2026-12-15-aprendido-teste-as-cegas.md`)

- Ronda 2 de votos (relva/vale, 40): aprendido 25, outros 7, nenhum 8; relva 18/27, vale 7/13.
- LOO do molde, 1051 peças de validação: ligação sozinha índice 56,8 % → aprendido 77,3 % (921 × 138), lugar inteiro 96,4 → 98,7 % (31 × 7, p 0,00012); face 63,7 / 98,2, vetor 64,4 / 98,1. Erosão ótima do aprendido 0,0 mm. [V] Nada ligado: ligar no encaixe exige recalibrar `calibration.buraco` e os cortes dos níveis, com plano, e a decisão do Tiago (exceção «ML fora de âmbito» alargada).

## 2026-12-15 tarde — corte aprendido ligado no molde do buraco (`docs/prompts/2026-12-15-aprendido-nas-sugestoes.md`)

- Decisão do Tiago («Sugestões primeiro»): o molde lê as peças no corte aprendido. `calibration.buraco.aprendido` (erosão 0,0, `t_abs` 1,8, `testar_3` desligada) só vale com o modelo treinado; sem modelo o encaixe é o de antes valor a valor (golden e verify sem mudança). Só `src/fit.py` (via `_Cache.shape`); gémeas, Suspeitas e registo do desenho ficam no índice.
- Medido (LOO 1351, 7535 perguntas): cartões com a peça presente 2803 → 4104, certos 97,9 → 99,4 %, falsos com a peça ausente 1157 → 898 [V]. `t_abs` escolhido nos mesmos dados (viés pequeno, dito). [NT] com soltas reais: hoje o tabuleiro não tem cartões em nenhuma das formas.
- Por fazer: cache das formas analisadas (≈ 30 s a mais em cada arranque do ranking); medir a tabela de «fim do céu» na forma nova com respostas reais; decidir o desenho do tabuleiro.

## 2026-12-15 tarde — corte aprendido ligado no desenho do tabuleiro (`docs/prompts/2026-12-15-aprendido-no-desenho.md`)

- Decisão do Tiago («Ligar agora», 14:04), depois de assinalar 21 peças do céu mal desenhadas (R0046–R0066): `calibration.desenho.aprendido: true`. Só com modelo treinado; sem modelo o desenho é o de antes (golden/verify iguais). A regra entra em `sombra.draw_token` (peças prontas, encosto e regiões refazem-se); fora da chave do encaixe.
- `recorte_aprendido.mascara_desenho` lê a máscara do contorno guardado (`render/recorte_aprendido_formas.npz`, com `__aprendidas`).
- A olho, ≈ 16 das 19 `mal_lida` ficam certas, 3 com um bico no canto; encosto e preto nas juntas como hoje [V numa cópia]. Não é a raiz: a silhueta do índice continua com área a mais (gémeas, Suspeitas, poses). 1.º arranque ≈ 5 min a compor o tabuleiro (uma vez) [V no contentor, NT no PC].

## 2026-12-15 — «Desfazer» perdido depois de «Tirar o grupo inteiro do lugar»

- Caso: o Tiago tirou sem querer o grupo do legado G0065 (céu, 46 peças no tabuleiro + 9 duplicados da borda em conflito) e carregou logo em «Desfazer»; o log do PC não tem nenhum pedido de desfazer (13:50:31 `section_unanchored`, depois só reports), por isso o grupo ficou na lista e a pré-visualização mostrava os 9 duplicados da borda.
- Causa: `actPainel` (e o «Fixar» de um grupo) mantinham os botões presos durante a recarga depois da escrita (5–10 s com o servidor ocupado: `/api/montar` 4,2 s, `/api/ghosts` 6,1 s); o «Desfazer» do aviso some ao clicar e `doUndo` voltava em silêncio com `S._busy`. Não tem a ver com a cache do log da auditoria (`read_jsonl_cached`): o pedido nunca chegou ao servidor [V].
- Correção: os botões ficam livres logo que a escrita acaba (como `act`, frente B); `doUndo` ocupado diz «Espera um momento…» em vez de nada. Teste `test_desfazer_tirar_o_grupo_durante_a_recarga_lenta` (falha sem a correção, passa com ela) [V].
- Dados: no PC, cópia `log.jsonl.bak-20261215-antes-repor-G0065` e o mesmo pedido que o desfazer mandaria (`anchor` G0065 (1,19) rot 90 `desfaz`) pelo servidor em execução: as mesmas 46 peças nas mesmas casas, os mesmos 9 conflitos; a `fonte` da âncora passa de `legado_scan` a `manual` (o desfazer nunca repôs a fonte).

## 2026-12-15 — entalhes falsos no ombro (`docs/prompts/2026-12-15-entalhes-falsos.md`)

- Regra do Tiago: um lado é reto, ou tem um buraco, ou tem um encaixe. `src/vetor.py` `vetor-10`, `_sem_entalhes` em `_ombro`: um troço que sai da reta do ombro (> `FORMA_MM`) e volta a ela antes do meio do lado, fundo ≤ 2,0 mm e comprimento ≤ 2,5 mm, não conta. Causa: o ombro acabava no entalhe e a curva da forma engolia-o (o corte aprendido não tem «borda vista»).
- 2,5 mm e não 6,0: com 6,0 a regra endireitava ombros reais tortos em 3 recortes manuais (P0045, P0660, P1267); com 2,5 os 123 ficam iguais [V]. No desenho das 1237 colocadas sem recorte manual mudam 72 peças (97 troços); 12 vistas a olho, nenhuma pior, 2 com canto vivo junto ao pescoço [V a olho].
- Não cobre as ondas na curva da cabeça (P0535), que ficam para a troca do modelo.
## 2026-12-15 noite — grupos entre peças soltas (`docs/prompts/2026-12-15-grupos-entre-soltas-novas.md`)

- Não existia encaixe solta com solta no produto (só o guião de 2026-11-10). Novo `src/soltas.py`, só leitura de `src/fit.py` (custo de lado, `pool_ids`, `_Cache`; corte aprendido quando há modelo): ligações melhor-mútuas com custo ≤ 0,8 e margem ≥ 1,1, grupos coerentes pela ordem do custo, máx. 8 peças. As propostas usam o caminho F4b (`tenho`/`diferente`/`nao_tenho`) com ids `J-…` que dizem as ligações; um «Não encaixam» recusa essas ligações para sempre (até «repor»).
- Medido às cegas (`docs/diagnostico/soltas/CEGO.md`, semente 11): propostas certas céu 83–88 %, montanha + vale 90–100 %, relva 0 propostas [V]. Constantes no módulo, fora do `puzzle.json` (não mudam a chave das caches do encaixe).
- Por fazer: crescer um grupo confirmado com uma solta (hoje só solta + solta); cor junto ao corte na relva.
## 2026-12-15 — A interface não salta debaixo do rato; reports repetidos juntam-se

- Caso: no painel da peça (aberto por «Ver no tabuleiro» dos reports) a folha digitalizada chega até ≈ 1 s depois e empurrava «Tirar do lugar», «Corrigir recorte» e o «Fechar»/«Eliminar» do report para baixo, debaixo do rato parado; foi assim que um grupo do céu saiu do lugar (ver a entrada anterior). No PC, R0040 e R0041 (peça P0856, (18,33), `mal_lida`, sem texto, 18 s de diferença): dois «Enviar» do mesmo report, o 1.º sem sinal de que estava a enviar.
- Causa na raiz: imagens com `height: auto` (0 px até chegar) e um bloco que entra por cima depois (a suspeita da peça, pedida depois do lugar). Correção: altura fixa para tudo o que chega depois (`.folha-btn img` 180 px, `.arte-box img` 220 px, `.rd-fig img` 150 px, `aspect-ratio` em `.vj-img-b`/`.vr-fig`, altura fixa em `.rv-fig`), e o painel pede a lista das suspeitas ao mesmo tempo que o lugar e espera por ela até 800 ms antes de se desenhar (`SUSP_ESPERA_MS`).
- Rede para o que ainda mexer: `src/web/salto.js` (carregado logo depois do `core.js`). Um clique de rato é ignorado, com «O ecrã mexeu-se: clica outra vez.», quando o botão debaixo do clique não é o que estava debaixo do rato no último movimento E a página mudou (DOM, imagem, fim de animação, janela; o tabuleiro e os avisos flutuantes não contam) depois desse movimento, há < 400 ms. O mesmo botão redesenhado ou um pouco deslocado continua a ser o mesmo (chave = id, ou texto + dados do botão e do bloco: dois «Fechar» de reports diferentes são diferentes). Depois de travar, o 2.º clique no mesmo sítio conta. Rolar com a roda/teclas volta a ler o botão debaixo do rato. Vale para todos os botões, não só os destrutivos (um «Encaixa» no sítio errado também custa). Ficou de fora: o toque (no telemóvel não há rato parado em cima de um botão; uma 1.ª versão que travava toques nos 400 ms depois de um redesenho fazia falhar 13 testes de telemóvel com toques legítimos), o teclado e os cliques por código. Desligada sob `navigator.webdriver` (o robô dos testes clica 40 ms depois de cada redesenho, o que num humano é o salto); `tests/test_gui_novo_salto.py` liga-a e testa a regra.
- Achados pelo caminho: com a folha a ocupar o seu espaço, o painel da peça passa a rolar num ecrã de 768 px; o menu do botão direito numa miniatura fecha-se com o «scroll» (o `focus()` do menu e o rolar automático do Playwright); `showPngMenu` usa `focus({ preventScroll: true })` e o teste usa o rato no centro da miniatura em vez do `pg.click`.
- Reports: `reports.open_duplicate` (mesmo tipo, mesma peça, ou mesma célula sem peça, aberto) e `merge_text` («a · b», nada se perde); `add_report` acrescenta a um aberto em vez de criar outro e responde `duplicado: true`; o servidor não grava captura nova. Outro tipo continua a ser outro report. «Enviar» (painel da peça e grupo) fica desligado com «A enviar…» enquanto o pedido corre, também depois de um redesenho pelo meio.
- Dados no PC: R0041 eliminado (reversível) com nota «duplicado de R0040»; os dois sem texto, nada perdido; R0040 continua aberto para o Tiago.

## 2026-12-15 — «Parar» e «Apagar esta importação» (`docs/prompts/2026-12-15-parar-apagar-importacao.md`)

- Apagar = pôr de lado as peças das folhas do trabalho + a folha deixa de contar como importada (`scan_removed`); nada sai do disco nem do log, para o desfazer ser exato. Recusado com peças colocadas ou em grupos (nunca tirar do tabuleiro às escondidas).
- Parar = entre folhas (a segmentação de uma folha não se interrompe); as folhas gravadas ficam; o trabalho acaba `cancelado` com `parado` e «Continuar» (retry) importa só as que faltam (as feitas ficam «ignorada» pelo sha256).


## 2026-12-15 noite — grupos também pelas sugestões de lugar; interruptor «Só onde já há peças ao lado»

- Pedido do Tiago: «Sugestões de grupos» só com 4+ peças (decisão dele no cartão, contra a recomendação de pôr pares/trios
  numa lista fechada), num separador em Grupos soltos, nunca no Montar.
- 2.ª fonte de ligações em `src/soltas.py` (`ligacoes_previstas`, `CUSTO_PREVISTO` 2,0): sugestões de lugar (fetch.json)
  em células vizinhas, confirmadas pelo encaixe dos lados virados um para o outro. Nos dados do PC: 0 grupos (as
  vizinhas sugeridas não encaixam entre si: rms 0,51 mm, ΔE 23); números em `docs/diagnostico/soltas/CEGO.md`.
- Montar: interruptor «Só onde já há peças ao lado» (`novo-so-encaixe`, por aparelho) tira da fila e do tabuleiro os
  cartões «guardar» (sem peça montada ao lado).
- Validação pelas vizinhas sugeridas (o Tiago: «boa validação para sugestões futuras»): um cartão «guardar» cujas
  sugestões vizinhas não encaixam (e nenhuma encaixa) desce no Montar com o motivo; nenhum sai (uma das duas está
  errada, não se sabe qual). PC hoje: 25 de 73 descem.

## 2026-12-15 noite: arranque lento («A preparar sugestões 0 de 2» durante minutos)

- Registo do PC do Tiago (22:30–22:40): ranking dos buracos parado em «tiras e lados 0/2» mais de 10 min, detalhes do
  tabuleiro de 90 a 387 s, a colocação das 22:34 gravada no log mas sem reconsulta. Os grupos entre soltas NÃO são a
  causa (só correm depois do ranking; 2,3–3,7 s). Depois de reiniciar e esperar: 1.º ranking 65,5 s (56 s em «0/2»).
- Causas medidas (cópia do projeto, py-spy e cProfile): (1) a forma lida no corte aprendido (`recorte_aprendido.forma`)
  só vivia em memória: `shape.analyse` de ≈ 1800 peças em cada arranque, 38–52 s, a ceder à GUI (com o tabuleiro a
  ser arrastado, o ranking ficava à espera indefinidamente); (2) desenhar uma peça a frio (`render.piece_ready`)
  ≈ 0,09–0,12 s, dois terços no vetor (`vetor.mascara`: modelo + `analyse` + `is_simple`), e cada região do detalhe
  desenhava centenas de peças depois de cada arranque.
- Corrigido: `render/recorte_aprendido_shapes.npz` (formas por campo, chave = a do contorno + modelo + sha1 de
  `src/shape.py`; ler 0,6 s em vez de 38–52 s) e `render/vetor_mascaras.npz` (a máscara do vetor por conteúdo: máscara,
  mm/px, suporte, cantos, sha1 de `vetor.py` + `shape.py`; gravada a cada 150 novas e no fim do pré-aquecimento).
  Peça a frio 90–120 → 31–36 ms. Iguais byte a byte: 150/150 peças prontas, 1777/1777 formas entre gravar e ler [V].
- Não resolvido na raiz: o ranking continua a ceder a vez a cada pedido do tabuleiro; com o tabuleiro a ser arrastado
  logo no arranque ainda atrasa, só que agora cada pedido é ≈ 3× mais curto. Nota à parte (anterior a isto): o
  contorno aprendido guarda-se em float32, por isso 57 formas mudam ligeiramente entre a 1.ª vez e a leitura do disco.

## 2026-12-16 — peças escuras: contactos dos grupos, imagem na relva, gémeas que a imagem contradiz

- Dados do PC do Tiago (log até 02:47): 6 propostas de grupos respondidas, 2 «tenho assim» e 4 «está diferente»
  (29 peças propostas, 20 mantidas). G0118: o «encaixe contra encaixe» que o Tiago viu = P1794 lado 3 contra P1810
  lado 0, T–T, um contacto do layout que NENHUMA ligação cobria: `soltas.layout` só testava as ligações escolhidas
  [V; reconstrução em `docs/prompts/2026-12-16-pecas-escuras.md`]. A outra IA chegou ao mesmo par sozinha.
- Corrigido: `soltas.contactos(lay)` (todos os pares lado a lado) e `soltas.contacto_de(ids, meta, M)` (custo finito
  em `custos`: T↔B, corda dentro do corte, imagem válida; lado liso para dentro = não); `agrupar(..., contacto=)`
  recusa a ligação que poria lado a lado duas peças que não podem encaixar. Só o «possível/impossível», sem limiar de
  custo nos contactos implícitos (o custo das ligações não separa as confirmadas das não confirmadas nos dados do PC:
  mediana 0,648 contra 0,670, números da outra IA; não verificado por mim).
- Às cegas (`cego.py --sem-contactos` contra o novo, 5 repetições, c 0,8 m 1,1): céu n100 propostas certas 17,0/19,8
  → 17,4/20,0, n200 (4+ peças) 18,4/20,6 → 18,0/20,4; montanha+vale igual (n 101 colocadas, 100 %); relva 0 propostas
  nos dois. O teste às cegas não tem verdade nas zonas escuras onde o erro apareceu (as peças do Tiago são soltas):
  a correção prova-se pela física (T–T é impossível), não pelo cego.
- Cor: P1848 (41,62) e P1890 (43,29), gémeas `ambigua` na relva, buscadas e recusadas «imagem». As duas já tinham
  `encaixe: incompativel` e a relva não tinha teste de imagem (sem `dE_p90` nem `rank_q`). Ligado: `image_zones.relva`
  `rank_q` 0,02 `a_testar` (como montanha/vale: também dá cartões `imagem_zona` na relva) e
  `query.RANK_CONTRADICTS` 0,05: uma gémea `ambigua` de uma zona «a testar» cujo posto da imagem passa de 5 % vai para
  `suprimidas` (`motivo: imagem_contradiz`, `posto`). Critério fixado em `docs/diagnostico/imagem/zonas_rank.json` V1
  antes de olhar para as duas: verdadeiras acima de 5 % 0/47 montanha, 0/26 vale, 1/90 relva. Numa cópia com o log
  cortado antes da recusa: P1890 suprimida (posto 18,7 %), P1848 deixa (41,62) e passa a (34,35) com posto 0 %
  [NT na mesa]; 15 gémeas suprimidas pelo posto (de 68).
- Recorte das escuras (agente, 125 recortes manuais, validação cruzada por folha): escuras 0,096 / médias 0,099 /
  claras 0,067 mm; o lado S/O é pior em todos os grupos (é a sombra, não a escuridão); nas escuras 67 % dos pontos
  > 0,25 mm são pescoços e cabeças, quase tudo sobra; o comido só onde a orla é quase preta. Peso 2,5× às escuras sem
  efeito; concavidade + textura −1,8 %; limiar global pior. Nada ligado. A outra IA (3 peças de S0048, 1,95×) e
  proposta dela de digitalizar 30 escuras rodadas 180° para separar sombra de impressão: apoiada, por decidir.
- «Modo mesa»: já existe «⋯ › Definições › Cor das peças» (brilho, saturação). Gama/contraste só se não chegar.

## 2026-12-16 — pré-visualizações depois de «Encaixa» e a peça final no painel

Pedido do Tiago: depois de pôr uma peça as pré-visualizações demoram imenso; a peça do painel é diferente da que fica
no tabuleiro. Medido no registo do PC (`servidor-20261216.log`): `POST /api/confirm` 5–7 s, depois `/api/montar`,
`/api/ghosts`, `/api/pecas` 8–12 s cada, com suspeitas (14,5 s), previsões (15,4 s) e especular (16 s ×2) em fundo.
Numa cópia do projeto (Linux, py-spy por fio) a gravação gastava 4,3–6,5 s em `query.write_fetch` a redesenhar as
folhas `fetch_<lote>.jpg` (nenhum ecrã as lê) e o fio dos buracos 3,4–5 s por escrita em `soltas.custos` (P × P).
Decisões:
- O servidor não desenha as folhas `fetch_<lote>.jpg` (`Project.fetch_sheets = False` em `server._open_project`;
  `python -m src.query` continua a desenhá-las). Gravação 8,2 → 1,6–1,9 s [V, cópia].
- `soltas.custos(memo=True)` reaproveita os pares de peças que não mudaram (assinatura dos lados e tiras), igual bit a
  bit ao cálculo completo (dados reais: 4 casos; `tests/test_soltas.py::test_custos_memo_igual_ao_calculo_completo`);
  4,4 → 0,03 s, passe completo 4,6 → 0,4 s [V]; cede à GUI entre peças.
- Fantasmas das gémeas: contorno guardado por (peça, pose, recorte, forma) entre versões.
- Pré-aquecimento: as peças da lista «Vai buscar» entram primeiro na cache das peças prontas.
- Imagem da peça (`/api/pieces/{id}.png`): `render.piece_rgba_final` = `piece_ready` (o mesmo recorte, sem sombra,
  vetor, corte aprendido) pelo ciclo de peças do tabuleiro, com o contorno cinzento; chave com `ReadyCache.key`.
  Comparado lado a lado com o tabuleiro composto em 3 peças (`/mnt/project-files/previsualizacoes/antes_agora_tabuleiro.jpg`).
Resultado na cópia: tudo assenta 3–5 s depois do clique (antes ≈ 15 s). Por fazer: o especulativo (2 estados por cartão
de buraco, 5–8 s de CPU cada) e o remendo do tabuleiro (`sombra.offsets`, 1–2 s) continuam a disputar o processador.
Validação da resposta da outra IA (mesmo pedido, em paralelo; patch dela guardado à parte no PC):
- Aproveitado: o cartão de um buraco era desenhado na pose errada (P1642 a 0° no cartão, −90° no tabuleiro) porque
  `board_pose` não conhece a rotação de uma proposta de buraco; agora o cartão manda célula + rotação e
  `render.card_rgba` regista a peça nessa célula e desenha-a com o ciclo do tabuleiro (teste
  `test_cartao_proposta_usa_pose_e_pixels_do_tabuleiro`: píxeis iguais ±1 à peça sozinha no tabuleiro). Também: o
  Montar não pede os desenhos dos buracos (`fetch_json(drawings=False)`), `/api/ghosts` só com a camada ligada, o
  especulativo só no separador Montar e a imagem do cartão seguinte descarregada antes.
- Não aproveitado: desenhar as folhas `fetch_<lote>.jpg` num fio de fundo com validação de versão. Nenhum ecrã as
  lê, por isso o servidor deixou de as desenhar (mais simples e não gasta o processador depois do clique).


## 2026-12-16 (2.ª volta) — desenho sem a limpeza da orla por cima da face aprendida; grupos que cabem no tabuleiro

- O desenho com a face aprendida cortava-a do alfa já limpo da orla verde (regra de 2026-11 para a silhueta lida):
  duas erosões em série. Agora corta-se do alfa do recorte. Contra os 125 recortes manuais em validação cruzada:
  0,148 → 0,097 mm, comido 13,9 → 7,6 mm² (`docs/prompts/2026-12-16-pecas-escuras.md`, 2.ª volta).
- Grupos de soltas só com lados lisos possíveis no tabuleiro (`soltas.cabe_no_tabuleiro`) e sem ligações recusadas
  como contacto implícito; propostas vindas da 2.ª ronda da outra IA, verificadas às cegas (sem perda de certas).
- `fetch.json` guarda a assinatura das regras; mudar regras ou zonas refaz a lista inteira na consulta seguinte.
- Fundo de plástico em vez de papel: não recomendado (a sombra vem da espessura da peça e da luz do scanner, não do
  papel; brilho e fluorescência mudam a cor; o modelo e os 125 recortes manuais são em papel verde; «mais
  experiências de cor de fundo» está fora de âmbito no CLAUDE.md). Segunda digitalização a 180°: recusada pelo Tiago.

## 2026-12-16 (ronda 2) — dois cliques seguidos

Medição da outra IA no Windows (b8c2b44): 2.º clique 650 ms depois do 1.º = 6,02 s (POST 4,41 s; `cell_scores` no
`_step_twins` fora da cache; ranking da versão intermédia a correr até ao fim e deitado fora). Validado no código:
- `query._Ctx` relia a arte a cada consulta e o objeto novo fazia falhar a cache de `imagerank` (chave `id(art)`):
  `query._cached_art` (uma leitura por ficheiro/registo/grelha). Passo «gémeas» da consulta 0,7 → 0,1 s [V, cópia].
- As escritas dos cartões (`/api/confirm`, `/api/holes/…`) correm como pedido da GUI (`Gui.card_write` =
  `foreground()`): ranking, previsões, suspeitas e especulativo cedem-lhes a vez na pausa seguinte.
- Um passe do ranking cruzado por uma escrita pára na pausa seguinte (`_Crossed`) e o ciclo usa o ranking que a
  escrita entretanto publicou (o especulativo do clique) em vez de recalcular.
Dois cliques seguidos «Não pertence aqui» na cópia: tudo gravado 1,3–2,2 s depois do 1.º. Cartões de buraco não
medidos aqui (a fila da cópia já não os tinha). O recorte «comido» que o Tiago marcou é o do desenho do tabuleiro (o
cartão tem os mesmos píxeis, `test_cartao_proposta_usa_pose_e_pixels_do_tabuleiro`), não do cartão.

## 2026-12-16 — grupos soltos: ver em grande e a peça «ponte» que não encaixou

Pedido do Tiago (thread «Ampliar peças e subgrupos nos grupos soltos»):
- Sugestões de grupos / Grupos que montaste: a imagem do grupo abre no lightbox com `ppc` à medida do ecrã (×dpr, ≤ 240)
  e uma zona de toque por peça (`#lb-hot`, posições pelas células da proposta e `png_margem` = `grupos.PNG_MARGIN_CELLS`
  vindo de `/api/grupos/propostas`); a peça abre em `pose=scan&size=700` com «Ver o grupo». A miniatura da peça no
  cartão também abre. `.lb-close` com `z-index` e o lightbox com espaço por cima (a imagem tapava o «Fechar»).
- «Está diferente» / «Só algumas» começa com todas as peças marcadas («Desmarca as que não encaixaram»). O servidor
  (`confirm._grupo`, `propostas.partes`) regista cada parte ligada de ≥ 2 peças como um grupo do Tiago (várias secções
  com a mesma `proposta`) e, num grupo de soltas (`J-…`), recusa só as ligações das peças disponíveis por marcar:
  `group_proposal_declined` de um id `J-…` com só essas ligações (sem ação nova no log; `soltas.ligacoes_recusadas`
  já o lê). O inverso é `dissolver` com `sections` + `recusa` + `marcadas`; o refazer é `diferente` com a mesma
  `recusa` (exata). Antes uma escolha não ligada era recusada e nada era recusado nas peças por marcar (podiam voltar a
  ser propostas com a mesma ligação errada).
- «Não encaixam» continua a recusar todas as ligações do grupo (é o caso «nenhuma encaixou»); o caso parcial é o
  «Só algumas». Um contacto (sem peça a falhar) que não encaixa entre duas partes não tem resposta própria: raro.
- Testes: `tests/test_server_soltas.py::test_ponte_que_nao_encaixou_deixa_dois_grupos`,
  `tests/test_propostas.py::test_partes_uma_ponte_que_falta_parte_o_grupo`,
  `tests/test_gui_novo_f4b.py::test_imagem_do_grupo_e_pecas_em_grande` (1366 e 390 px) [V no contentor].
## 2026-12-16 — «Guardar» preso no recorte; importação apagada liberta os números; miniaturas em disco

- Causa do «A guardar…» preso: `POST /api/pieces/P1734/contorno` 239,0 s → 200 (gravou às 04:59:34); a consulta
  incremental viu `fetch.json` sem `regras` (609362f) e correu completa (gémeas 223,8 s) dentro do `wlock`. Decisão:
  o servidor nunca refaz a lista inteira dentro de um clique; um passe em fundo (`Gui._relista_start`, cópia
  `SpecProject`) refá-la e grava-a, reconsultando o que mudou entretanto. O CLI continua a refazê-la na hora.
- Ids `P####` nunca se renumeram. Uma importação apagada (`scan_removed`) liberta os nº do saco (numeração,
  invariante, `lote_plan`); «Repor» renumera depois do último nº se houver colisão; «Peças» esconde-as.
- Miniaturas «como digitalizada» em `render/gui/miniaturas/` (206 pedidos > 1 s hoje, 0 ontem: a miniatura passou
  a desenhar a peça final em b8c2b44).
- (18:49) Miniaturas pré-carregadas em fundo no arranque (`Gui._warm_thumbs`, depois do `_prewarm`), todas a 128 px;
  `piece_png(background=True)` não mete nada nas caches em memória.


## 2026-12-17 — sugestões de lugar vizinhas verificadas como grupo

O Tiago via no Montar 4+ sugestões lado a lado e nenhum grupo em «Sugestões de grupos». Causa medida (cópia do projeto
do PC): a junta entre duas sugestões vizinhas só contava com custo ≤ 2,0, limite medido no céu; na relva recusa 37 % das
juntas verdadeiras (a cor muda no corte) e um grupo de 4 precisa de 3–4 juntas aceites. Não era um defeito dos grupos
nem, na maioria, lugares errados (65 de 80 gémeas com forma aceite e imagem a 0 %). Decisão: `soltas.veredito` com três
saídas (encaixam / não encaixam / dúvida): onde a cor não decide, forma rms ≤ 0,6 com cor só como veto (dE ≤ 30);
contradição com rms > 0,8, dE > 35 ou custo infinito; no céu o custo como antes. Duas sugestões que se contradizem
nunca ficam lado a lado num grupo. Resultado nos dados dele: 0 → 3 grupos (6, 5, 4 peças); 25 → 4 cartões «não
encaixa». Números e limites em `docs/diagnostico/soltas/VIZINHAS.md`. O cartão do Montar diz «forma um grupo de N» e
sobe; a proposta diz as linhas/colunas sugeridas. Constantes no módulo (fora do `puzzle.json`, como as outras de soltas).

## 2026-12-17 — crescer e juntar grupos soltos

**Decisão:** sugestões novas no Montar «peça a peça» (pedido do Tiago): uma peça solta que encaixa num grupo solto,
dois grupos soltos que encaixam um no outro, e uma solta que liga dois grupos (conectora). «Encaixa» junta tudo num só
grupo (o maior, no seu referencial: a posição na mesa mantém-se); «Não encaixa» recusa essas ligações. As sugestões
para o tabuleiro (peças e grupos) não mudam (os cartões novos vêm no fim do saco da solta e nunca para uma peça que já
tem cartão). Ação nova no log `section_reshaped` (`Project.reshape_section` / `unreshape_section`, desfazível; os grupos
absorvidos voltam com o mesmo id): checkouts antigos deixam de ler um log que a tenha.

**Regra:** ligação melhor-mútua com custo <= 1,2 e margem >= 1,5 (mais exigente na margem do que os grupos entre soltas,
0,8 / 1,1). Às cegas (`docs/diagnostico/juntar/CEGO.md`): com 0,8 / 1,1 só 10/16 certas na montanha + vale (a peça
certa quase nunca está no monte); com 1,2 / 1,5, 27/29 na escolha e 42/47 na validação noutra semente (céu 28/29,
montanha + vale 11/15, relva 3/3) [V às cegas, NT na mesa]. Ligações das propostas `J-` de onde o grupo saiu que ligam
uma peça deixada de fora («Só algumas») contam como recusadas.

**Nos dados de hoje:** 0 sugestões (as únicas duas fortes são peças que o Tiago tirou do G0118). Aparecem com sacos
novos.

## 2026-12-17 — fundo da folha errado numa folha cheia (S0051, saco 2)

**Causa:** o fundo de `segment_scan` estima-se numa faixa a 8,5–21 mm da borda da folha. Na folha 1 do PDF do saco 2
(S0051) as peças tapam quase toda essa faixa: a mediana caiu na cor das peças e a moda robusta ficou lá (Lab 54/−30/34
em vez de 77/−50/48). O limiar passou a apanhar o papel à volta das peças: todas as 66 peças incharam (área mediana
493 mm² contra ≈ 380 nas outras folhas, 66/66 `suspeita_recorte`, 8 sem classe) e 2 peças ficaram abaixo de 150 mm²
e foram deitadas fora. O aviso «fundo: ΔE 35 … a segmentação pode falhar» foi gravado mas não parou nada.

**Correção:** `_rim_background` compara a estimativa da faixa com o pico do histograma Lab da folha inteira (caixas de
8, passo 4 px); se estão a ≥ 15 (o raio da moda robusta), recomeça a moda a partir do pico. Nas 70 folhas que temos
(todas as de `images/pieces/` e as 4 novas) a distância é ≤ 9,6, por isso o fundo delas é exatamente o de antes; só
S0051 muda (→ 78/−50/48). Teste `test_rim_background_folha_densa_usa_o_pico_do_papel` (falha no código antigo).
Re-segmentada na nuvem: 68 peças, as 2 que faltavam aparecem [V].

**Casos parecidos:** nenhum. Só S0051 tem o aviso do fundo; nas 54 folhas a área mediana só sai do normal em S0051.

**Fica por resolver (não é esta causa):** peças com zonas de relva verde clara quase da cor do papel perdem essas zonas
logo no passo de `segment_pieces` (a 1.ª deteção), e a banda de 1,5 mm do contorno fino não as recupera: S0051 ainda
tem 2–3 assim (as 2 recuperadas incluídas) e o saco 5 (S0053) as que o Tiago apontou (P2108, P2113, P2118, P2119…). O
fundo dessas folhas está certo. É a limitação conhecida «peça da cor do fundo».

**2.ª volta (2026-12-17, saco 5): textura da impressão.** A relva clara impressa quase na cor do papel fica abaixo do
limiar de cor e o contorno ficava aos dentes nessas zonas (S0053: P2108, P2113, P2118, P2119…). Novo em `segment_scan`:
um píxel cuja variação local de L (janela 0,76 mm) passa 7 é impressão (o papel é liso), erodido pela janela, e só
entra em manchas sólidas (abertura 0,42 mm, ≥ 1 mm²) que o limiar de cor perdeu (`_scan_texture_gain`, interruptor
`_SCAN_TEXTURE`). Comparado ligado/desligado em 51 folhas (`images/pieces/lotes`, legado, E-sym): 0 peças perdidas ou a
mais, desvio mediano 0,000 mm em todas, ganho máximo 3,5 mm² fora do saco 5; no saco 5 até 8,8 mm² (P2118) [V]. Saco 2
e saco 5 reimportados numa cópia do projeto: saco 2 folha 1 com 68 peças, área mediana normal, 3 suspeitas (eram 66);
saco 5 com 62 + 20 peças. **Ganho visual pequeno no saco 5 [V, imagens em `/mnt/project-files/provas-saco2-5/`]:** os
dentes encolhem mas não desaparecem (n.º 111 continua aos dentes), e o desenho do tabuleiro e das miniaturas já era limpo
antes (o corte aprendido e o vetor tapam-nos). Continua por resolver: a peça roxa n.º 54 do saco 2 (o lóbulo escuro de
cima perde-se no 1.º passo, `segment_pieces`) e a n.º 71 (apanha a tira branca da borda do scan).

## 2026-12-18 — papel laranja nos sacos 2 e 5

**Pedido do Tiago:** a correção de ontem do saco 2 não chegou (n.º 54 comida, n.º 71 com a tira branca). Ele acha que o
papel verde confunde as peças verdes e digitalizou os sacos 2 e 5 em papel **laranja** (o rosa ficava claro demais).

**Medido [V] (cópia do projeto na nuvem, verdes S0055–58 apagados, laranja importado como S0059–62):**
- Deteção: saco 2 = 54 + 26 = 80 peças, saco 5 = 57 + 25 = 82 (as mesmas contagens do verde), 0 rejeitadas, 0 sem forma.
  Fundo Lab ≈ 73/35/32; escala 1,004–1,008 (verde 1,01–1,018).
- Separação da cor (fração do interior das peças a menos do limiar do papel): laranja saco 2 0,0 %, saco 5 0,3–0,7 %;
  verde saco 2 0,01 %, saco 5 0,26 %. Uma peça de arte laranja/castanha no saco 5 tem 12,8 % do interior perto do
  papel, mas o contorno aguenta. **O laranja não separa melhor no geral**: o que estragava o verde era o fundo mal
  medido (S0051) e o 1.º passo `segment_pieces`, não a cor do papel por si.
- Mesma peça física nos dois papéis (emparelhada pela forma, Hungarian): RMS mediana 0,50 / 0,55 mm (saco 2 / 5);
  o contorno laranja é ≈ 0,1–0,15 mm mais justo (área −9 a −15 mm² mediana). Os piores pares são em parte
  emparelhamentos errados (peças estragadas de um dos lados).
- Falhas que ficam no laranja: arte laranja/amarela (árvores de outono do saco 5) e algumas zonas escuras junto à
  borda são comidas (ex.: laranja saco 5 n.º 117 e 105, saco 2 n.º 112). No saco 2 (relva) o laranja corrige a n.º 54
  e a n.º 71 (sem tira branca). Nenhum papel é perfeito: verde falha na relva verde-clara, laranja na arte laranja.
- Sugestões: gémeas propostas para as peças destes sacos: verde reimportado 52, laranja 60; para a mesma peça, 40
  iguais, **0 com célula diferente**, 12 só no verde, 20 só no laranja (todas `ambigua`). Efeito no molde do buraco
  não medido (estas peças não têm lugar conhecido) [NT].

**Mudanças:**
- `render.piece_background_lab`: a limpeza da orla e o desenho usam o fundo medido da própria folha quando está a
  ≥ 15 ΔE do do perfil (`SCAN_BG_OWN_DE`); as folhas verdes ficam iguais (só S0051, o fundo errado de ontem, e o
  laranja passam a ≥ 15).
- `recorte_aprendido.papel_do_perfil`: o corte aprendido (treinado nas arestas pintadas no verde) não corre numa folha
  de outro papel; fica o corte traçado. No laranja comia os fundos escuros das peças (n.º 78, 115, 120, imagens em
  `/mnt/project-files/provas-saco2-5/laranja/`). A chave da forma guardada muda só nessas peças.
- `ingest.background_check`: papel longe do do perfil mas saturado (C* ≥ `BG_CHROMA_OK` 40) dá só `nota`, sem o
  aviso «a segmentação pode falhar»; papel pálido continua a avisar.
- `segmentation._scan_texture_gain` (correção da 2.ª volta de ontem, `175c289`): uma mancha de textura só entra se a
  distância mediana ao papel for ≥ 0,8 × limiar. O verify completo apanhou P0658 (S0020) com 0,93 mm a mais: papel
  com textura junto à margem branca do scan (D 19); a impressão clara do saco 5 está a D ≥ 26 e continua a entrar.
- Verify completo: as mesmas falhas que o código de antes desta thread na nuvem (ambiente sem `core.hooksPath`,
  `manual_aresta_no_indice` 11, P0223/P0613, quadrados 38/40, molde LOO), P0658 resolvida.

## 2026-12-18 — extração: peça inteira a partir do limiar de cor (qualquer papel)

Ronda `docs/prompts/2026-12-18-extracao-pecas.md`; relatório `docs/diagnostico/segmentacao/EXTRACAO.md`.

- **Causa**: o limiar de cor a resolução inteira segura a peça; o que a estraga é o 1.º passo (`segment_pieces`, que
  corta pela arte da cor do papel e deita fora o bocado mais pequeno) e a banda de 1,5 mm à volta desse contorno.
- **Decisão**: `segment_scan` ganha um último passo, `_adopt_whole_components` (`_SCAN_WHOLE`): a peça é comparada
  com a sua componente inteira do limiar e recupera partes grossas perdidas, junta fragmentos, acrescenta peças
  largadas e separa na ponte peças encostadas. Uma mancha colada ao contorno com cor de papel em sombra fica de fora.
  A risca clara da borda do papel sai do limiar (`_frame_line_mask`, `_SCAN_LINES`).
- **Porquê no fim**: antes dos contactos mudava 2 peças do golden (S0020) em 0,3–2,1 mm², porque o passo dos contactos
  recebia outras sementes. No fim, as 250 peças do golden ficam com IoU 1,000.
- **Convenção mantida**: a silhueta do índice inclui a sombra. Medido: com o tamanho igualado, a mesma peça no verde
  e no laranja na mesma rotação dá RMS 0,28 mm; rodada, 0,49–0,52 mm. O critério «RMS ≤ 0,30 entre papéis» só se
  cumpre com uma silhueta sem sombra (recalibrar o encaixe): decisão do Tiago, não tomada.
- **Não ligado**: `_WHOLE_BITES` (mordidas pequenas no lado iluminado, direção da sombra medida na folha por
  `_shadow_direction`): 19 peças mudam, 6 no golden. Limiar afinado ao papel: 22 no laranja dá área −0,5 / −2,6 mm²
  e 0 entalhes, mas não há regra que o tire da folha (distância ao preto → 25,1; escurecimento fixo → 26,4).
- **Verificação**: verify completo sem regressões (única falha da 1.ª corrida: `core.hooksPath` do contentor);
  57 folhas comparadas com `bec2864`: 8 peças mudam, 0 no golden; tempo +4,7 %.
  Suite sem os testes de browser: 1182 passam, 5 falham, nenhuma da ronda (3 conhecidas do Linux, `test_net_log`
  por ambiente, `test_rotacao::test_orient_by_image_orders_the_two_orientations` falha igual em `bec2864`, por
  corrigir). A suite completa não acabou em 40 min na nuvem; os testes de browser não correram [NT].
- **Testes ajustados**: o controlo «peça comida» da cena sintética da relva (`recover_bays=False`) passou a
  `tests/synth.segment_eaten` (também sem «peça inteira»): o passo novo devolve sozinho a mesma parte que o das
  baías (13,28 mm²), por isso o controlo antigo já não dava uma peça comida. Caminho do produto igual.

## 2026-12-18 — comparação Claude × GPT na extração: fica a união, a face do GPT entra desligada

- **Pedido do Tiago**: verificar o trabalho do GPT (ramo local `codex/extracao-contraste`, sem commit), comparar e
  juntar o que ele fez melhor. Ronda: `docs/prompts/2026-12-18-comparacao-gpt.md`; números:
  `docs/diagnostico/segmentacao/COMPARACAO_GPT.md`.
- **Índice**: `_full_scan_regions` + `_broken_strip` (GPT) correm a seguir às baías; `_adopt_whole_components`
  (Claude) no fim. 57 folhas: 13 peças mudam (GPT 10, Claude 8, 5 em comum), 0 no golden. A marca `regiao_mm2`
  fica nas flags da peça.
- **Rapidez** (GPT): distância Lab por canal, textura só nos candidatos, apêndices na caixa, cantos filtrados de
  uma vez (`shape._find_corners`), peças levantadas em 4 fios em `segment_pieces`. Contornos iguais nas 57 folhas;
  tempo para metade.
- **Face sem sombra** (`src/scan_face.py`, GPT): entra no código, só corre se `segment_scan(face_models=…)`; nada a
  liga. Medida de novo: critério 3 [V], 4 e 5 [V], 2 [F] por 2 peças em 133 (o «0» do GPT não resiste a outra
  divisão dos dados); gémeas 0,19 mm contra 0,30–0,38. É um segundo modelo aprendido (a exceção a «ML fora de
  âmbito» foi dada pelo Tiago ao `recorte_aprendido`): ligar a face, e onde, é decisão dele; se for ligada deve
  substituir o `recorte_aprendido`, não somar-se a ele.
- **Não feito**: ligar a face; recalibrar; mexer no PC do Tiago (ramo do GPT com trabalho por guardar).
- **Verificação**: testes da área 123 passam; suite sem browser 1198 passam, 5 falham (todas iguais em `bec2864`);
  verify completo corrido pelo pre-commit deste commit (código 0, senão o commit não existia).

## 2026-12-18 — face sem sombra: onde ligar, ajustes pelo GPT e ramos separados

- **Decisão do Tiago (12:10):** a face sem sombra (`src/scan_face.py`) liga-se ao desenho das peças E às sugestões
  (o Claude tinha recomendado só o desenho). As sugestões são reafinadas numa cópia antes de se ligar.
- **Decisão do Tiago (12:11):** antes disso, o GPT corrige as partes pequenas em que a face come a peça (exemplo
  dele: n.º 54 do saco 2 verde, buraco de cima e canto superior direito). Prompt e critérios em
  `docs/prompts/2026-12-18-ajustes-face-gpt.md`. A ligação espera pela face fechada (senão reafina-se duas vezes).
- **Regra do Tiago (12:12):** nas rondas em que o GPT e o Claude trabalham na mesma frente, cada um no seu ramo
  (GPT: `codex/…`; Claude: `claude/…`); o Claude verifica e junta ao main.
- **Medido pelo Claude [V]:** os dois defeitos da n.º 54 verde já estão no índice (relva verde-claro = cor do
  papel; a mesma peça no laranja não os tem); a face herda-os. Régua nova `tools/diagnostico/extracao/face_formas.py`
  (cavidades/espigões mais estreitos do que um disco de 0,7 mm; troços côncavos ≥ 50° a mais do que 2 por encaixe +
  1 por buraco), limiares escolhidos nos 133 recortes manuais: manuais 0 estreitos e 1 curva a mais em 133; face
  em 12 folhas (550 peças) 8 estreitos em 7 peças e 45 curvas a mais em 36 peças; índice 27 em 25 e 227 em 146.
- **Limite dito ao Tiago:** a regra «curvas consistentes» não vê um troço inteiro deslocado. A n.º 54 em papel
  laranja (peça 11 de `lote2_laranja_p2`) perde ≈ 1,5–2 mm do lóbulo preto ao longo de ≈ 10 mm (impressão preta do
  lado da sombra tomada por sombra); é a causa do RMS 1,3 mm deste par. «Lado reto = reto» só serve às 218 peças de
  borda.
- **PC do Tiago:** passado para o main com autorização dele; as alterações do GPT por guardar ficaram no stash
  «GPT 2026-12-18 extracao-contraste» e em `scratch/copia_gpt/` (já estavam todas no main `70748e9`).

## 2026-12-18 — debugger interativo da face; o Claude assume as afinações

- **Pedido do Tiago (13:51):** o Claude continua as afinações da face que o GPT começou; primeiro o debugger
  interativo de `docs/prompts/2026-12-18-claude-debugger-face.md`, depois os recortes, com prioridade às peças
  verdes em papel verde. A face continua desligada da importação, do desenho e das sugestões.
- **Configuração única:** os 59 valores de `src/scan_face.py` passaram para `FaceParams` (imutável) e seguem por
  chamada (`params=`); `PARAMS` é a única fonte dos valores iniciais. Prova de que nada mudou: 550 peças nas 12
  folhas contra o código de `5c1c84f`, 0 diferenças em contorno, motivos, classe e índice [V].
- **Etapas:** `probabilidade → limiar → reparo → refino`; o debugger guarda cada etapa por sessão e peça e refaz
  só a partir da primeira que um valor alterado toca. Os valores da faixa de treino ficam fixos: mexer num
  controlo nunca treina; o modelo treina-se uma vez no primeiro arranque de uma pasta de trabalho vazia.
- **Segurança da ferramenta:** só 127.0.0.1; a API só aceita folhas, peças e nomes de experiência conhecidos;
  caches em `.npz` com `allow_pickle=False` e modelos `.yml`; nada é escrito no projeto nem na pasta de dados;
  guardar uma experiência não muda `PARAMS`. `equivalencia.py` lê os `.pkl` que o `face_verificar` escreveu
  nesta máquina (ficheiros locais de confiança), o servidor nunca.
- **Candidatos reversíveis:** uma experiência guardada é só um JSON na pasta de trabalho; mudar os valores
  iniciais do programa fica para depois de o Tiago aprovar.
- **Publicação:** o trabalho do GPT que estava só no main local do PC (`90cfbe3`, `59259aa`, `5c1c84f`) foi
  para o GitHub junto com esta ronda (regra do projeto: o que está pronto vai para o main); o documento do GPT
  pedia para não publicar sem autorização, dito ao Tiago.

## 2026-12-18 — face sem sombra: ajuste local do limiar no debugger (2.ª ronda)

Pedido do Tiago (15:09): o debugger não está pronto enquanto não conseguir ajustar um recorte até ficar perto de perfeito.
- Medido: nas 133 arestas pintadas, das 103 mordidas > 0,3 mm, 80 perdem-se no limiar da probabilidade e 23 fora da semente;
  nenhuma na proteção, no reparo ou no refino. O melhor de 30 combinações de valores escolhido peça a peça só leva o erro médio
  de 0,096 a 0,088 mm e não deixa nenhuma peça perto da pintura: valores globais não chegam, nem por peça.
- Decidido (pelo Claude, ferramenta de diagnóstico): ajuste LOCAL do limiar (gaussiana à volta de pontos, a borda continua a
  ser a iso-linha da probabilidade, segue a imagem); no debugger, pincel «+ peça / − peça» e «Ajustar à pintura». Desligado
  sem ajustes (550 peças, 0 diferenças). Não muda o programa nem os valores iniciais; os ajustes ficam nas experiências.
- Medido com o ajuste automático à pintura: média 0,096 → 0,057 mm, p95 0,261 → 0,150 mm, 78 de 132 arestas perto de perfeito
  (p95 ≤ 0,15 mm e nenhum ponto > 0,25 mm; antes 0).
- Rejeitado: regra automática «zonas largas de hesitação com grão de impressão» (quase todas essas zonas são sombra; o pó
  no vidro imita o grão; ganho nulo). O nível certo por troço não se prevê com lado da sombra, luminância ou croma.
- Não resolvido na raiz: o programa continua sem saber sozinho o limiar certo de cada troço; os ajustes recolhidos peça a peça
  são o material para treinar essa regra.


## 2026-12-18 — estudo: recorte a crescer do centro («tinta/balão») com regras de forma

Pedido do Tiago (15:57): estudar se funciona fazer a deteção crescer do centro da peça até às bordas, com as bordas
dadas pelas regras de forma (retas, curvas sem ondinhas, dimensões), com prioridade a encaixes e buracos. Só estudo,
nada no código. Medido nas 133 arestas pintadas (modelo fora da dobra; guiões descartáveis, cv2 + numpy):

| variante | média mm | p95 mm | falta > 0,3 | sobra > 0,3 |
|---|---|---|---|---|
| face de hoje | 0,096 | 0,263 | 53 | 127 |
| balão só pela cor contra o papel (ΔE 20, com tensão) | 0,896 | 2,17 | 1 | 133 |
| balão sobre a probabilidade, limiar 0,43 (tensão 0/1/2) | 0,091 / 0,091 / 0,090 | 0,252 / 0,248 / 0,243 | 69 / 70 / 74 | 120 / 120 / 115 |
| balão, limiar 0,30 / 0,20 | 0,116 / 0,154 | 0,298 / 0,356 | 40 / 15 | 132 / 133 |
| face + vetor (`vetor.poligono`) | 0,097 | 0,260 | 54 | 124 |
| vetor só nos troços firmes (gradiente da probabilidade) | 0,096 | 0,256–0,260 | 52–55 | 122–124 |
| vetor só onde a face está certa (ORÁCULO, < 0,12 / < 0,2 mm) | 0,092 / 0,094 | 0,269 / 0,254 | 79 / 47 | 119 / 116 |
| vetor da própria pintura (o que as regras conseguem representar) | 0,030 | 0,104 | 17 | 5 |
| ajuste local à pintura (ronda anterior, 132) | 0,057 | 0,150 | 11 | 29 |

- Crescer do centro = a componente ligada do limiar: é o que já se faz. Sem modelo, a tinta enche a sombra
  (0,9 mm). A tensão (não entrar em ondinhas) quase não muda nada [V].
- As ondinhas não são o erro da face: rugosidade (desvio à própria curva alisada a 0,5 mm) 0,058 mm na face e
  0,059 mm na pintura. O erro é local e largo: por direção da normal a média é ±0,04 mm e o desvio 0,14–0,19 mm
  (não é um desvio constante que uma regra de sombra corrija).
- As regras de forma representam uma peça real a 0,03 mm, mas ajustadas à evidência não a melhoram, nem com
  oráculo: o problema é a evidência estar no sítio errado em troços de vários mm, não ruído à volta do sítio certo.
- Encaixes e buracos são a parte pior da face (erro na curva 0,166 mm, p95 0,37; retas 0,145; cantos 0,155).
- Não testado [NT]: usar a gémea ou a vizinha já digitalizadas (o mesmo corte com a sombra do outro lado) como
  regra de forma; é a única fonte de informação nova que as «regras de como a peça é feita» dão. Imagem:
  `/mnt/project-files/face-debugger/estudo_balao.jpg`.

## 2026-12-18 — face sem sombra: um lado de cada vez no debugger (ideia do Tiago, 17:08)

Medido (`docs/diagnostico/segmentacao/FACE_DEBUGGER.md`, secção «Um lado de cada vez»): um valor do limiar por lado,
escolhido com a pintura, leva o erro de 0,104 para 0,087 mm (0,080 com a lateral e o encaixe/buraco à parte); o pincel
chega a 0,057. Sem a pintura não há regra: o melhor valor por lado não se prevê (correlações ≤ 0,16; regra geral
0,104 → 0,101). Decisão: entra só como ferramenta manual do debugger («Um lado», `POST /api/trocos`), feita com os
ajustes locais que já existem; nada muda no programa nem nos valores iniciais.

## 2026-12-18 — estudo: a gémea e as vizinhas para saber onde fica a borda escondida pela sombra

Pedido do Tiago («Avança», 16:51) à proposta do estudo anterior. Só estudo, nada no código. 116 peças pintadas no
tabuleiro (cópia do projeto do PC, poses `render.register_piece` sem imagem), 73 pares com a gémea e 192 com uma
vizinha (25 % do contorno coberto por vizinhas). Face de cada parceiro pelo motor do debugger (fora da dobra quando
o parceiro também está pintado); direção da sombra por folha sem verdade (índice menos face: em todas as 39 folhas
para baixo e à esquerda); parceiro alinhado à face da peça por ICP rígido só nos pontos iluminados dos dois. Erro
médio por ponto contra a pintura (mm):

| onde | face da peça | gémea | vizinha |
|---|---|---|---|
| peça à sombra, parceiro iluminado | 0,125 / 0,117 | 0,297 | 0,235 |
| os dois iluminados | 0,098 / 0,089 | 0,123 | 0,103 |
| nas mordidas da face (> 0,3 mm) à sombra | — | 0,43 (< 0,15 em 17 %) | 0,32 (< 0,15 em 23 %) |
| contorno juntado (parceiro só onde a peça está à sombra) | 0,107 | 0,136 | 0,121 |

Controlo com as pinturas do Tiago nos dois lados, alinhadas com a verdade no contorno/lado inteiro: a gémea fica a
0,123 mm da pintura da peça e a vizinha a 0,132 mm (9 % dos pontos > 0,3 mm). Ou seja, mesmo perfeitos, os dois
cortes só coincidem a ≈ 0,12–0,13 mm, mais do que o erro da face hoje (≈ 0,10); alinhados só nos troços iluminados
(o caso real) ficam a 0,25–0,31 mm nos troços à sombra. Conclusão [V]: a gémea e a vizinha não dizem onde está a
borda com a precisão que falta; não se liga. Continuam úteis para o encaixe e as sugestões (onde já são usadas),
não para o recorte. O que resta para as pontas e cantos é a correção à mão no debugger (pincel / «Ajustar à
pintura») ou mais arestas pintadas para o modelo. Guiões descartáveis em `/home/user/wk/estudo/gemea*.py`.

## 2026-12-18 — estudo: duas digitalizações da mesma peça (verde + laranja) valem a pena?

Pergunta do Tiago (18:35–18:37): com «Outro papel» a peça aparece bem recortada; juntar os dois recortes dá o
recorte certo, e as sugestões mudam? Só estudo, nada no código.

- **Recorte contra as pinturas [V, n pequeno]:** não há pinturas nas folhas dos sacos 2/5; mediu-se com as 22 peças
  pintadas digitalizadas duas vezes noutra rotação (`same_as`, as duas em verde). Face da peça 0,102 mm; a outra
  digitalização alinhada 0,153; juntadas (troços à sombra trocados pela outra quando lá estão iluminados, 8 % do
  contorno) 0,102; união das duas 0,130 (menos comida, 15 → 8 peças com > 0,3 mm, mas sobra em todas). Sem ganho.
  O laranja contra pinturas fica [NT].
- **Sugestões (molde dos buracos, cópia do projeto do PC, 193 buracos, 159 peças dos sacos 2/5 verdes):** forma
  das 159 trocada e o resto igual. Recorte de hoje (corte aprendido) → face só verde: 28 de 51 buracos com a mesma
  1.ª candidata; face verde → face verde + laranja: 47 de 55, cartões com estas peças 8 de 9 iguais, afetação 48
  de 55 igual; união: 48 de 54. Classe das 159 igual; cordas mudam mediana 0,08 mm (p90 0,17). As peças estão
  soltas: diz-se o que muda, não se o que muda acerta [NT]. Leitura: o laranja mexe em ≈ 1 em 7 sugestões destas
  peças, a troca do recorte de hoje pela face mexe em ≈ metade.
- Decisão: não se propõe digitalizar duas vezes. Guiões descartáveis `dupla.py`, `sugest.py`, `sug_an.py`.

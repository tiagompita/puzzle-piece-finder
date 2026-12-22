# Diagnóstico do céu (2026-11-30, só medição)

Porque é que o programa não dá sugestões para o resto do céu (filas 1–14), com 369 de 896 lugares colocados e, segundo o Tiago, 90–95 % das peças do céu digitalizadas (lote 10 incluído). Continua `CEU.md` (2026-11-26) e `PI_ALTO.md` (2026-11-28) com o estado de hoje; não repete o que lá está medido, atualiza os números e acrescenta o funil, a simulação do avanço e dois defeitos do programa.

Medido numa cópia de `projects/alpes` (`tools/diagnostico/gui/guarda.py`, `copytree` para `%TEMP%/ppf_ceu1130`), com as alterações não commitadas do Tiago incluídas (o estado real de hoje). `projects/alpes/log.jsonl` real com o mesmo sha1 no início e no fim (`0467be06…`) [V]. Nenhuma mudança em `src/`. Estado: 1492 peças (715 colocadas, 565 soltas + 2 emparelhadas = 567 no pool, 205 em secção = 133 segundos scans + 72 em 31 grupos soltos, 5 descartadas); calibração do perfil `t_abs` 2,6656, `margin_min` 1,5. Rótulos: [V] verificado com número, [NT] não testado, [F] testado e falha.

Critérios fixados antes de medir no cabeçalho de `tools/diagnostico/ceu/d1130_funil.py` (ordem do funil, regras V0–V3, regra da simulação). Acrescentado depois da 1.ª corrida e dito como tal: as variantes «c» (afetação só entre os lugares mostráveis, por causa do defeito do §5.1) e, no funil por peça, «1.ª de um buraco alta tirada pela afetação» antes de «1.ª só com 1 vizinha» (mudou 1 peça: P1471). As regras V0–V3 e a ordem do funil por lugar não mudaram.

Guiões (raiz do repo, `PYTHONPATH=.`), por esta ordem: `python -m src.encaixe.query --project <cópia>` (fetch fresco), `tools/diagnostico/ceu/r1128_rank.py`, `r1128_pi.py` (LOO e π, 128 s), `d1130_zona.py` (zona de cada peça, 498 s com 6 processos), `d1130_funil.py` (funil + simulação, 20 s), `d1130_loo.py` (precisão por variante), `d1130_termos.py` (forma contra imagem), `d1130_mapas.py` (mapas). Números em `docs/diagnostico/ceu/d1130/*.json`; mapas `d1130/mapa_*.jpg`.

## 0. Resposta curta

1. **A premissa do Tiago confirma-se** [V como contagem; [NT] fisicamente]: há 547 peças soltas com aspeto de céu (pela imagem contra a arte), mais 18 em grupos soltos, para 527 lugares vazios do céu; colocadas + soltas + em grupos dá 934 contra 896. A mistura dos buracos reais dá π = 0,78 [0,59; 0,92] (era 0,73). O céu não parou por falta de peças.
2. **Parou por geometria e pela regra** [V]: 449 dos 527 lugares vazios (85 %) não têm nenhuma peça montada ao lado (filas 7–14 inteiras, salvo a borda); 65 têm só 1 vizinha (a regra nunca mostra 1 vizinha); 11 têm 2+ vizinhas com candidatas parecidas; os 2 últimos têm uma sugestão «alta» que a afetação conjunta deu a outro lugar. Hoje o Montar mostra **0** sugestões pelo encaixe no céu (e 0 no tabuleiro todo) e **0** pela gémea.
3. **Defeito 1 (afetação, §5.1)** [V]: as 2 únicas «alta» do tabuleiro, (3,51) com 4 vizinhas e (6,15) com 3, perdem a peça para um lugar de **1 vizinha «sem»**, que nunca é mostrado, por uma diferença de custo de 0,01–0,1. Teste `tests/test_ceu_afetacao.py` (xfail estrito).
4. **Defeito 2 (peça colocada sem pose, §5.2)** [V]: P0099 em (5,60) não é vizinha de nenhum buraco: (6,60) fica «sem vizinha» e (5,59) com 1 vizinha em vez de 2. Teste no mesmo ficheiro (xfail estrito).
5. **Simulação** [NT: aceita as sugestões como certas]: com a regra de hoje o céu não avança (0; 6 com a afetação corrigida); mostrar também 1 vizinha com margem ≥ 1,5 enche **68** lugares (precisão estimada 0,99); margem ≥ 1,3 enche **142** (0,96–0,99); top-3 em todos enche 335 mas com ~1 em 4 errada a 1 vizinha (0,72). Todas encalham nas filas 8–10.
6. **O que limita a margem com 1 vizinha** (além do pedido, §6) [V]: a forma de um lado só quase não discrimina (top-1 10 %, margem ≥ 1,5 em 2 %, igual para legado e lotes); quem decide é a imagem, e a tira de imagem das peças de lotes é muito mais fraca do que a das peças do legado **nas mesmas filas** (filas 1–3: margem ≥ 1,5 só pela imagem 37 % contra 91 %), e não é por ser outra folha (mesma folha 33 %). É a maior alavanca, mas a causa está por medir [NT].

## 1. Premissa: quantas soltas são do céu (passo 0)

Dois classificadores, validados nas 715 colocadas (zona conhecida pela célula) [V]:

| método | céu detetado | não-céu dado como céu | notas |
|---|---|---|---|
| **imagem**: `locate.cell_scores` (RMS ΔE contra cada célula da arte, 4 rotações alinhadas ao corpo), zona da melhor célula | 368/369 | **0/346** (montanha 0/30, vale 0/26, relva 0/290) | não é treinado: validação direta; limite: só 30 colocadas de montanha |
| cor: kNN k = 7 no Lab médio (o de `PI_ALTO.md`), leave-one-out | 364/369 | 9/346 (montanha 6/30) | confunde nuvem da montanha com céu |

| onde | n | céu pela imagem | céu pela cor |
|---|---|---|---|
| soltas (pool) | 567 | **547** | 557 (545 nos dois) |
| em grupos soltos (31 grupos, fora do pool) | 72 | 18 | 51 |
| segundos scans (`same_as`, em secção) | 133 | — (não contam) | — |
| descartadas | 5 | — (nenhuma do céu) | — |

- **Contra os 527 lugares vazios do céu:** 547 + 18 = 565 com aspeto de céu fora do tabuleiro (107 %); colocadas + soltas + grupos = 369 + 547 + 18 = **934 contra 896** [V como conta]. O excesso (~38) são peças de outras zonas com céu (a zona é por filas; a montanha tem céu entre os picos) ou duplicados não marcados (1 par solta–solta e 1 solta–colocada por forma, `PI_ALTO.md`; hoje os mesmos) [NT por peça].
- **π (peça certa no pool) atualizado** com `r1128_pi.py` (mistura nos 65 buracos do céu de 1 vizinha): **0,78 [0,59; 0,92]** (presente = todas), 0,76 [0,55; 0,93] (só lotes) [V como estimativa]. Era 0,73 em 2026-11-28.
- **Onde pertencem** [V como contagem; fila pela imagem certa a ±2 filas em só 70 % das colocadas do céu]: a melhor célula pela imagem das 547 soltas do céu cai nas filas 7–14 em 415 (76 %), 5–6 em 44, 1–4 (cheias, logo erro) em 88. A maioria das peças que faltam é das filas sem vizinha.

**Conclusão do passo 0:** a premissa é verdadeira como contagem: não faltam peças do céu no programa. [NT fisicamente: a única verdade é a mesa.]

## 2. Funil por lugar vazio do céu (passo 1)

78 buracos no céu (65 com 1 vizinha, 10 com 2, 3 com 3+), os mesmos 78 de `CEU.md` mas noutros lugares [V]. Primeiro motivo que bloqueia, por lugar (`d1130/funil.json` → `lugares`; mapa `d1130/mapa_hoje.jpg`):

| motivo (ordem fixada) | lugares | notas |
|---|---|---|
| mostrado no Montar | **0** | nem pelo encaixe nem pela gémea |
| sem vizinha montada | **449** | 448 sem nenhuma colocada ao lado; 1 com P0099 colocada sem pose (§5.2) |
| 1 vizinha | **65** | 17 «média» (margem ≥ 1,5 e custo ≤ `t_abs`, escondida na GUI nova), 48 «sem» |
| 2+ vizinhas, margem < 1,5 | **11** | |
| custo da 1.ª > `t_abs` | 0 | |
| a 1.ª foi dada a outro lugar | **2** | (3,51) e (6,15), as duas «alta» do tabuleiro (§5.1) |
| pausa do contador «alta» | 0 | contador 70/70, janela 0 falhas em 20 [V] |
| tapado por um grupo solto | 0 | 6 lugares do céu estão sob um grupo mostrado, todos já «sem vizinha» |
| outro | 0 | |

Por fila [V]: fila 5 = 23 de 1 vizinha + 4 margem baixa; fila 3 = 1 afetação; fila 6 = 27 sem vizinha + 6 de 1 vizinha + 1 margem baixa + 1 afetação; filas 7–8 = 81 sem vizinha + 26 de 1 vizinha + 2 margem baixa; filas 9–14 = 341 sem vizinha, 10 de 1 vizinha, 4 margem baixa.

- **Caminho da gémea** [V]: a célula gémea (filas 34–43) está vazia em **523 dos 527**; nas 4 com gémea colocada (filas 43 e 45) não há proposta (nenhuma solta passa forma + imagem). O caminho da gémea só volta a ajudar o céu quando o vale (filas 34–43) for montado.
- **Se a regra mudasse, hoje** [V]: 1 vizinha + margem ≥ 1,5 + custo ≤ `t_abs`: **17** lugares (todos coerentes com a afetação); top-3 em todos os lugares com custo ≤ `t_abs`: **77** (65 de 1 vizinha).
- Fetch fresco = fetch do projeto real (`python -m src.encaixe.query` na cópia: 31 entradas, todas secções por fixar, e 2 propostas suprimidas, iguais às do `fetch.json` de 2026-11-29) [V]: o «Vai buscar» não está desatualizado.

## 3. Funil por peça solta do céu (passo 2)

As 547 soltas com aspeto de céu pela imagem (`d1130/funil.json` → `pecas`). Porque não aparecem no Montar, primeiro motivo:

| motivo | peças | |
|---|---|---|
| aparece no Montar | 0 | |
| fora do ranking (sem forma / lados) | 0 | todos os lotes 1–10 entram a 100 % [V] |
| num par sem lugar | 2 | P1224, P1389 |
| 1.ª de um lugar «alta» que a afetação deu a outro | 2 | P1471 (3,51), P1342 (6,15) (§5.1) |
| 1.ª só em lugares de 1 vizinha | 75 | |
| 1.ª num lugar de 2+ vizinhas com margem baixa | 11 | |
| rejeitada antes (seria a 1.ª sem a rejeição) | 0 | P0940 seria a 1.ª em (6,29) sem a rejeição, mas já é 1.ª noutro lugar |
| no top-3 de algum lugar, nunca 1.ª | 94 | |
| **em nenhum top-3** | **363 (66 %)** | o lugar dela não tem vizinha montada (§1: 76 % pertencem às filas 7–14) |

Sem suspeitas de recorte nas soltas do céu (0) e sem duplicados no pool (os 133 segundos scans estão fora) [V]. Os 18 do céu em grupos soltos estão fora do pool por desenho (os grupos têm lugar pela imagem do legado, margem baixa: `PI_ALTO.md` §1).

## 4. Simulação do avanço (passo 3)

Do tabuleiro de hoje: cada ronda calcula todos os buracos do tabuleiro (reais + peças postas pela simulação, como vizinhas, na pose do ranking; convenção lado/direção verificada em 78/78 colocadas do céu [V]), aplica a regra e a afetação, **aceita todas as sugestões mostradas como certas** [NT] e repete até nenhuma ser mostrada. Precisão de cada variante pelo leave-one-out nas colocadas do céu de lotes (cada vizinha sozinha, m = 1, 447 amostras de 136 peças; cada par, m = 2, 540 de 134; sem a afetação), a π = 0,78 (presente) / 0,5 e 0,9 nos extremos; IC de Wilson por amostra (correlacionadas por peça) [V como estimativa; [NT] fisicamente].

| variante | regra | céu +lugares | rondas | tabuleiro + | precisão m = 1 (π 0,5 / 0,73 / 0,9) | precisão m = 2 | certas esperadas no céu |
|---|---|---|---|---|---|---|---|
| V0 | hoje: 2+ vizinhas, margem ≥ 1,5 | **0** | 0 | 0 | — (nunca mostra) | 0,997 / 0,999 / 1,00 | 0 |
| V0c | V0 com a afetação corrigida | 6 | 3 | 6 | — | idem | 6 |
| V1 | + 1 vizinha com margem ≥ 1,5 | **68** | 10 | 70 | 0,971 / 0,989 / 0,997 | idem | ≈ 68 |
| V1c | V1 com a afetação corrigida | 68 | 10 | 72 | idem | idem | ≈ 68 |
| V2 | margem ≥ 1,3, qualquer m | 140 | 11 | 145 | 0,90 / 0,96 / 0,98 | 0,97 / 0,99 / 1,00 | ≈ 137 |
| V2c | V2 com a afetação corrigida | **142** | 11 | 154 | idem | idem | ≈ 139 |
| V3 | top-3 por lugar (qualquer margem) | 335 | 7 | 566 | 0,52 / 0,72 / 0,85 (certa no top-3) | 0,56 / 0,78 / 0,92 | ≈ 258 (≈ 77 erradas) |

- Parâmetros do LOO (lotes, m = 1) [V]: a regra V1 mostra 29,5 % dos casos com a peça presente, acerta 100 % dos que mostra [0,97; 1,00], mostra 0,9 % com a peça ausente; V2 mostra 44,7 %, acerta 99,5 %, mostra 4,7 % ausente; V3 mostra sempre, top-3 93,1 %, e com a peça ausente mostra 80 % (por isso depende tanto de π).
- **Onde encalha** (mapas `d1130/mapa_V*.jpg`) [V]: V1 pára com 383 sem vizinha, 52 de 1 vizinha com margem < 1,5 e 24 de 2+ vizinhas com margem < 1,5; enche sobretudo as filas 5–7 (21 + 21 + 17). V2c pára com 303 / 49 / 33 e chega às filas 8–9 (25 + 9) e às colunas 2–6 até à fila 14. V3 gasta 566 das 567 soltas no tabuleiro todo (não é realista: põe peças de outras zonas no céu) e deixa 32 lugares sem candidata.
- O que a simulação não modela [NT]: um erro aceite contamina os lugares à volta (a vizinha errada passa a ser molde); a precisão por variante é a de um lugar isolado.

## 5. Verificações do programa (passo 4)

| verificação | resultado |
|---|---|
| caches | 1 peça com tiras e lados por calcular (P0099, a única colocada sem pose); nenhuma cache desatualizada [V] |
| `fetch.json` | igual a uma consulta fresca (entradas e suprimidas) [V] |
| pausa do contador «alta» | não: 70 acertos / 0 falhas, janela 0 em 20 [V] |
| rejeições | 44 no total (24 buraco, 10 gémea, 10 teste); 17 no céu, só 2 ainda vivas (peça solta, lugar vazio); 1 lugar do céu onde a rejeitada seria a 1.ª (P0940 em (6,29)) [V]: não pesa |
| lotes fora do ranking | nenhum: lotes 1–10, 567/567 no ranking [V] |
| peças sem forma no pool | 0 [V] |

### 5.1 Defeito: a afetação conjunta deixa um lugar que nada mostra tirar a peça a um «alta» [V]

`fit.assign` dá cada peça ao lugar onde o custo é mais baixo, olhando para o número de vizinhas só no desempate. Um lugar de 1 vizinha (custo = 1 lado) tem custos mínimos mais baixos e mais ruidosos do que um de 4 vizinhas (média de 4 lados), por isso «rouba» peças, e é um lugar que a regra nunca mostra:

| lugar «alta» | vizinhas | 1.ª | custo | margem | afetada a | lá: vizinhas, confiança, custo |
|---|---|---|---|---|---|---|
| (3,51) | 4 | P1471 | 1,076 | 1,71 | (7,20) | 1, «sem», 1,065 |
| (6,15) | 3 | P1342 | 1,314 | 1,77 | (7,18) | 1, «sem», 1,205 |

Resultado: o Montar não mostra nenhuma sugestão pelo encaixe hoje. Com a afetação só entre lugares mostráveis (V0c) aparecem as 2 e, em cascata, 6 no céu. Reproduzido por `tests/test_ceu_afetacao.py::test_alta_nao_perde_a_peca_para_um_buraco_que_nada_mostra` (`xfail(strict=True)`); o mecanismo por `::test_afetacao_hoje_da_a_peca_ao_buraco_de_uma_vizinha`. Não corrigido (ronda só de medição).

### 5.2 Defeito: uma peça colocada sem pose não é vizinha de nenhum buraco [V]

P0099 foi posta em (5,60) a 2026-11-08 a partir de uma posição conhecida sem pose (`placed` com `theta_deg` null). O tabuleiro desenha-a (registo pelos cantos), mas o molde do buraco lê a pose por `render.initial_theta`, que só usa o `theta_deg` do log: (6,60) fica «sem vizinha» e (5,59) conta 1 vizinha em vez de 2. Já estava no `CEU.md` §5.4 como `posicao_conhecida`; hoje é `colocada` e o efeito continua. Reproduzido por `tests/test_ceu_afetacao.py::test_toda_colocada_tem_pose_para_o_molde` (`xfail(strict=True)`, lê uma cópia de `projects/alpes`). Peso: 2 lugares.

## 6. Além do pedido: com 1 vizinha, o que limita a margem é a imagem das peças de lotes

Leave-one-out nas colocadas do céu, cada vizinha sozinha, pool = soltas + a peça; o custo do programa separado em forma (`rms/1,1 + penalização da corda`), imagem (`ΔE/10`) e as duas (`d1130_termos.py`, `d1130/termos.json`; margem sem `t_abs`) [V]:

| peça (fonte) e filas | n | só forma: top-1 / margem ≥ 1,5 | só imagem: top-1 / margem ≥ 1,5 (mediana) | as duas: top-1 / margem ≥ 1,5 |
|---|---|---|---|---|
| legado, filas 1–3 | 461 | 0,12 / 0,02 | 0,97 / 0,91 (7,36) | 0,99 / 0,94 |
| lotes, filas 1–3 | 226 | 0,09 / 0,04 | 0,67 / 0,37 (1,24) | 0,82 / 0,47 |
| legado, filas 4–5 | 215 | 0,14 / 0,03 | 0,94 / 0,88 | 0,97 / 0,89 |
| lotes, filas 4–5 | 141 | 0,07 / 0,01 | 0,48 / 0,19 | 0,82 / 0,24 |
| legado, filas 6–14 | 157 | 0,13 / 0,03 | 0,79 / 0,57 | 0,93 / 0,63 |
| lotes, filas 6–14 | 80 | 0,15 / 0,01 | 0,45 / 0,13 | 0,83 / 0,28 |
| lotes, vizinha na mesma folha | 68 | 0,00 / 0,03 | 0,67 / 0,33 | 0,83 / 0,33 |
| lotes, vizinha noutra folha | 379 | 0,11 / 0,02 | 0,54 / 0,25 | 0,82 / 0,35 |

Leitura: (1) **a forma de um só lado não decide** com 567 soltas (mesmo nas peças do legado); (2) **a imagem decide**, e a das peças de lotes é muito pior **nas mesmas filas** (não é o céu mais pálido) e **mesmo na mesma folha** (não é só a fotometria entre folhas); (3) com a imagem das peças de lotes como a do legado, a regra V1 mostraria a maior parte dos lugares de 1 vizinha com a peça no pool (margem ≥ 1,5 em ≈ 0,88 dos casos em vez de ≈ 0,3) e o avanço deixaria de encalhar. Causa [NT]: hipóteses por separar: tira tirada da orla do recorte solto (sombra/orla verde que no legado não existe por as peças estarem encostadas na folha), fotometria por lote, ou o recorte das peças de lotes. Tiras válidas em todas as soltas (mediana 12/12 pontos) [V].

## 7. Causas ordenadas por quantos lugares desbloqueiam

| causa | lugares hoje | o que desbloqueia (simulação) |
|---|---|---|
| sem vizinha montada (filas 7–14) | 449 | só se desfaz avançando a frente; com V1 +68, V2c +142 |
| 1 vizinha nunca mostrada | 65 (17 «média») | V1: os 17 + cascata = 68 |
| margem < 1,5 com 1 vizinha (imagem fraca das peças de lotes, §6) | 48 hoje, 52 no fim de V1 | V2c +74 sobre V1; corrigir a imagem: maior ganho, por medir |
| 2+ vizinhas com margem < 1,5 | 11 | V2c |
| afetação conjunta (§5.1) | 2 | V0c +6 |
| peça colocada sem pose (§5.2) | 1 (+1 lugar com 1 vizinha a menos) | 2 |
| gémea | 523 sem gémea montada | nada até o vale (filas 34–43) ser montado |
| pausa, rejeições, caches, lotes, grupos | 0 | — |

## 8. Correções propostas (ordenadas por ganho esperado e risco)

| # | correção | ganho esperado (céu) | risco |
|---|---|---|---|
| 1 | **Afetação só entre lugares que a regra mostra** (ou «alta» primeiro) | +2 hoje, +6 em cascata; necessária para qualquer regra nova | baixo; teste xfail pronto |
| 2 | **Mostrar 1 vizinha com margem ≥ 1,5 e custo ≤ `t_abs`** (V1), rotulado «a confirmar», com contador e pausa próprios | +68, ≈ 68 certas (precisão 0,97–0,997 para π 0,5–0,9) | baixo; nunca testado na mesa a 1 vizinha: as primeiras 20 decidem |
| 3 | **Medir e corrigir a tira de imagem das peças de lotes** (§6) | potencialmente a maior parte dos 449 + 65, por medir | investigação; mexe no `fit.py` (molde): verify completo, LOO antes/depois |
| 4 | Baixar a margem para 1,3 (V2c), depois de 2 ter histórico | +142 (+74 sobre V1), ≈ 3 erradas | médio: 1 em 25 errada a 1 vizinha com π 0,73; um erro contamina vizinhas |
| 5 | Pose da P0099 (o molde usar a pose registada quando o log não a tem) | 2 lugares | baixo |
| 6 | «Peças a experimentar» (top-3) no painel do lugar, como lista e nunca como sugestão — já existe desde a F6 ao tocar num lugar vazio | 0 automático; ajuda manual | nenhum; mostrá-lo como sugestão (V3) não: ~1 em 4 errada |
| 7 | Grupos soltos com margem pela forma (proposta 4 de `PI_ALTO.md`) | 18 peças do céu em grupos | não simulado [NT] |

## 9. O que não foi feito

- Nenhuma confirmação física (a simulação aceita tudo como certo) [NT].
- O efeito de um erro em cascata não foi modelado.
- A causa da imagem fraca das peças de lotes (§6) não foi separada.
- A variante «forma dá margem aos grupos soltos» não foi simulada.

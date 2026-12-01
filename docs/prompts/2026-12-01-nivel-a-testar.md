# 2026-12-01 — Buracos óbvios sem sugestão + nível «a testar»

## Porquê

Desde 2026-11-30 20h o log tem «alta» 45/45, «uma_vizinha» 17/18 (falha P0127 em (13,60), forma) e cartões de grupo 3/3. Ao montar, o Tiago viu buracos com 3 e 4 vizinhas sem nenhuma sugestão (hoje no céu: (5,33), (8,11), (9,62), com 3 vizinhas). Antes de mudar regras: diagnosticar porquê (ponto A); depois, um nível «a testar» abaixo das sugestões atuais, só em zonas com `dE_p90` calibrado (ponto B).

## Decisões

### Fixado ANTES de medir (escrito antes de correr o leave-one-out e a contagem por faixa)

**Faixas do nível «a testar»** (só zonas com `dE_p90`, hoje o céu; sempre «a confirmar por ti»; depois dos níveis atuais; contador e pausa próprios por faixa, ≥ 3 rejeições nas últimas 20):

| faixa | vizinhas | custo | margem (d2/d1) |
|---|---|---|---|
| `testar_2a` | m ≥ 2 | d1 ≤ `t_abs` | 1,30 ≤ margem < `margin_min` (1,5) |
| `testar_2b` | m ≥ 2 | d1 ≤ `t_abs` | 1,15 ≤ margem < 1,30 |
| `testar_2c` | m ≥ 2 | d1 ≤ `t_abs` | margem < 1,15 |
| `testar_1a` | m = 1 | d1 ≤ `t_abs` | 1,30 ≤ margem < `margin_one` (1,5) |
| `testar_1b` | m = 1 | d1 ≤ `t_abs` | 1,15 ≤ margem < 1,30 |

- m = 1 com margem < 1,15: nenhuma faixa (o diagnóstico do céu deu ≈ 1 em 4 errada já no top-3 a 1 vizinha; não vale o tempo do Tiago).
- Fronteiras 1,30 e 1,15 como valores por omissão no código (`FitCalibration`), lidos do perfil se existirem (`calibration.buraco.testar`); o `puzzle.json` não muda nesta ronda (mudá-lo invalida as caches de tiras e lados).
- **Critério de ligar uma faixa** (por omissão): precisão estimada no leave-one-out (peças de lotes, mistura com π = 0,78 como na regra (a)) ≥ 0,70. Uma faixa abaixo fica desligada e vai para as decisões pendentes (a pausa a 3 em 20 pararia uma faixa assim quase logo).
- **Afetação por camadas:** alta → uma_vizinha → `testar_2a` → `testar_2b` → `testar_2c` → `testar_1a` → `testar_1b` → resto. As camadas novas vêm depois das duas atuais, por isso as sugestões `alta` e `uma_vizinha` não mudam (teste). Um cartão «a testar» só aparece quando a 1.ª do buraco sobrou das camadas de cima e a afetação lha dá (a mesma regra de hoje: nunca se mostra a 2.ª no lugar da 1.ª).

**Ponto A(3) (frase «provavelmente ainda não foi digitalizada»):** a frase aparece no painel de um lugar do céu (zona com `dE_p90`) com m vizinhas quando a 1.ª tem d1 > `t_abs` (ou nenhuma candidata), só para os m em que o leave-one-out der P(d1 > `t_abs` | peça presente) ≤ 10 %.

**Ponto A(4):** buracos com m ≥ 3, d1 ≤ `t_abs` e margem < `margin_min`: se a precisão do top-1 no leave-one-out (peça presente) for ≥ a da «alta» no mesmo leave-one-out, ficam sempre com cartão (a regra de ligar a faixa não os desliga); senão seguem a regra das faixas.

## Prompt verbatim

Ronda: buracos óbvios sem sugestão + nível «a testar». Ficheiro: docs/prompts/2026-12-01-nivel-a-testar.md.

Contexto [V, log desde 2026-11-30 20h]: alta 45/45, uma_vizinha 17/18 (falha P0127 (13,60), forma), cartões de grupo 3/3.

A. Primeiro, diagnóstico (antes de mudar regras). O Tiago viu, ao montar, buracos com 4 vizinhas (e 3) sem nenhuma sugestão. Hoje no céu: (5,33), (8,11), (9,62) com 3 vizinhas. (1) Para estes e para cada momento do log desde 2026-11-30 20h (replay), listar os buracos do céu com ≥ 3 vizinhas sem cartão e o motivo de cada um (d1 > t_abs = peça provavelmente ausente; margem; peça noutra camada/afetação; peça em grupo; peça rejeitada antes; defeito). (2) Se for defeito: teste que falha e correção. (3) Se for peça ausente: o painel do lugar diz em palavras simples «A peça deste lugar provavelmente ainda não foi digitalizada» (com o critério medido no leave-one-out das colocadas: com que frequência d1 > t_abs com a peça presente). (4) Buraco com ≥ 3 vizinhas e 1.ª com d1 ≤ t_abs nunca fica sem cartão por causa da margem sozinha: medir no leave-one-out se a 1.ª com ≥ 3 vizinhas e margem < margin_min acerta; se a precisão ≥ a da alta, passa a ser mostrada.

B. Nível «a testar» abaixo das sugestões atuais, só em zonas com dE_p90 calibrado (hoje o céu): (i) m ≥ 2, d1 ≤ t_abs, margem < margin_min; (ii) m = 1, d1 ≤ t_abs, margem < margin_one. Cada um em 2–3 faixas de margem com fronteiras fixadas ANTES e escritas no ficheiro da ronda (contar quantas sugestões cada faixa dá hoje numa cópia e o top-1 em leave-one-out). Cartões «a testar» (sempre «a confirmar por ti», faixa em palavras simples, depois dos níveis atuais), afetação por camadas (as faixas só recebem peças que sobram). Contador por faixa, pausa a ≥ 3 rejeições nas últimas 20 por faixa, reativar e números no Diagnóstico. Teste: alta e uma_vizinha dão as mesmas sugestões que antes.

Regras do CLAUDE.md (cópia para medir, esperas/timeouts, verify completo (toca fit.py), suite uma vez no fim, prova da GUI, graphify, commits sem co-author). HANDOFF «Para o Tiago testar»: como usar o nível «a testar» e o que observar. Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

## Resultado para o Tiago

**Consegui**
- Percebi porque é que alguns lugares do céu com três peças à volta não tinham sugestão: não é um erro do programa. Em quase todos, nenhuma peça digitalizada se destaca, e as contas sobre as peças que já puseste mostram que isso acontece quase só quando a peça certa ainda não foi digitalizada. Num deles a peça certa existia, mas o programa dava-a a outro lugar que nem sequer mostrava. Isso ficou corrigido.
- O «Montar» tem um nível novo, «a testar», no fim da fila: lugares onde uma peça encaixa mas outra fica perto. Cada cartão diz porquê em palavras simples, por exemplo «encaixa nas peças ao lado, mas há outra quase tão boa», e é sempre para confirmares na mesa. Hoje são cerca de 19, todos no céu.
- Só ficaram ligados os dois tipos que, pelas contas, acertam em mais de 9 em cada 10. Os três tipos mais fracos ficam desligados.
- Cada tipo tem o seu contador de acertos e falhas, para sozinho se 3 das últimas 20 falharem e pode ser reativado no Diagnóstico. As sugestões que já tinhas não mudaram nada.
- Num lugar do céu onde nenhuma peça digitalizada encaixa, o painel do lugar diz «A peça deste lugar provavelmente ainda não foi digitalizada».

**Não consegui / ficou por fazer**
- Dois dos três lugares que viste, linha 5 · coluna 33 e linha 9 · coluna 62, continuam sem sugestão. Nenhuma peça se destaca lá, e as contas dizem que, nesse caso, a peça certa quase sempre ainda não foi digitalizada. O terceiro, linha 8 · coluna 11, passa a ter uma sugestão «a testar».
- Ainda não se sabe se o nível «a testar» acerta na mesa: só o teu teste o confirma.
- Uma das sugestões novas parece duvidosa ao olho: na linha 14 · coluna 54, a arte mostra um bocado de monte e a peça proposta é toda clara.
- Peças que estão em grupos que montaste não aparecem como «a testar».

**Onde verificar**
- `docs/prompts/2026-12-01-nivel-a-testar.md`
- `docs/decisoes.md` (entrada de 2026-12-01, nível «a testar»)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/ceu/d1201/` (resultados das contas e a folha com as sugestões novas lado a lado com a arte)

**Precisa de ti**
- Reiniciar o programa e testar na mesa pelo menos 20 sugestões «a testar» (passo a passo no HANDOFF), dizendo quantas encaixaram de cada tipo.
- Se encontrares num saco a peça da linha 5 · coluna 33 ou da linha 9 · coluna 62, diz ao Claude: serve para confirmar que lá falta mesmo a peça.

## Resultado técnico

**Commits:** `494034e` (faixas e critérios fixados antes de medir); o commit do projeto (trabalho na mesa do Tiago) e o do código desta ronda vêm a seguir no `git log`.

**Verificações:** verify `--rapido` no início: código 0 (53,4 s) [V]. Suite completa uma vez, com a árvore parada: 1295 passaram, 1 saltado, 0 falharam (26 min) [V]. Prova da GUI: código 0, 56 capturas em %TEMP%/ppf_prova_gui/prova_gui/20261201-041718 (fora do repo). Vi a captura do Diagnóstico › Rejeições e acertos: alta 115/0, 1 vizinha 17/1 e o cartão «a testar»; o Montar mostra 21 [V]. O verify completo corre no pre-commit do commit do código (toca `src/fit.py`).

**sha1 do `projects/alpes/log.jsonl` real:** `5fe8317604a0f521a39c4a936c353221df387bd0` no início. Nada escrito no projeto real: todas as medições foram feitas em cópias feitas com `guarda.copytree`.

**A(1): diagnóstico** (`tools/diagnostico/ceu/d1201_sem_cartao.py`, código de `5853fdd`; 65 momentos desde 2026-11-30 20h, `docs/diagnostico/ceu/d1201/replay.json`) [V]:

| buraco | m | d1 | margem | 1.ª | motivo | momentos sem cartão |
|---|---|---|---|---|---|---|
| (5,62) | 3 | 1,12 | 1,41 | P1329 (= a peça que lá acabou) | afetação (a 1.ª foi para outro buraco da camada «resto»), depois margem | 49 + 8 |
| (8,11) | 3 | 1,41 | 1,35 | P1477 | margem | 55 |
| (5,33) | 3 | 1,20 | 1,20 | P1115 | margem | 40 |
| (9,62) | 3 | 1,13 | 1,29 | P1163 | margem | 16 |

- Nenhum buraco do céu com 4 vizinhas ficou sem cartão desde as 20h. Nenhum defeito: as vizinhas do molde são as ocupadas em 233/233 linhas, nenhuma 1.ª é peça de grupo, nenhuma peça certa estava rejeitada no lugar e nenhuma regra esteve em pausa [V].
- A(2): nada a corrigir como defeito. O caso de (5,62) é um efeito da afetação por camadas (um buraco que nada mostra competia pela peça certa) e fica resolvido pelo nível novo: no replay com o código novo, (5,62) tem cartão «a testar» com P1329 em 57 momentos e (8,11) em 55; a afetação deixa de ser motivo; ficam (5,33) e (9,62) por margem (`replay_novo.json`) [V].

**Leave-one-out** (`tools/diagnostico/ceu/d1201_loo.py`; 197 peças de lotes colocadas no céu, 2179 subconjuntos das vizinhas reais com m = 1–4; pool atual 486 + a peça; `loo.json`) [V como estimativa]:
- A(3): P(d1 > `t_abs` | presente) = 0/677, 0/878, 0/511, 0/113 (m = 1/2/3/4; IC sup. 0,6 % / 0,4 % / 0,7 % / 3,3 %). P(d1 > `t_abs` | ausente) = 14 %, 17 %, 22 %, 27 %. Todas as peças: 0,3 % / 0,3 % / 0,1 % / 0 %. Critério (≤ 10 %) cumprido para todos os m → `AUSENTE_MIN_M` = 1. Hoje a frase aparece em 1 lugar do céu (m = 2).
- A(4): m ≥ 3, d1 ≤ `t_abs`, margem < 1,5: top-1 30/30 com a peça presente [0,886; 1], mas P(mostra | presente) 1,4 % contra P(mostra | ausente) 22 % (por amostra total; entre os buracos m ≥ 3: 4,8 % contra 77 %). Precisão 0,18 a π 0,78, contra 0,999 da «alta» → não promovido. Leitura: com 3 vizinhas a margem baixa é sobretudo sinal de peça ausente.
- B, por faixa (peças de lotes; mostra/certo com a peça presente; precisão a π 0,78; contagem hoje = buracos com a regra / mostrados coerentes com a afetação, com o nível todo ligado, `faixas.json`):

| faixa | top-1 se mostra | P(mostra) pres. / aus. | precisão π 0,78 | hoje (regra / mostrados) | ligada |
|---|---|---|---|---|---|
| `testar_2a` (m ≥ 2, 1,30–1,5) | 127/127 [0,971; 1] | 5,8 % / 1,5 % | 0,93 | 14 / 14 | sim |
| `testar_2b` (m ≥ 2, 1,15–1,30) | 49/49 [0,927; 1] | 2,2 % / 9,6 % | 0,45 | 9 / 9 | não |
| `testar_2c` (m ≥ 2, < 1,15) | 20/23 [0,68; 0,96] | 1,1 % / 44 % | 0,07 | 4 / 4 | não |
| `testar_1a` (m = 1, 1,30–1,5) | 94/96 [0,927; 0,994] | 4,4 % / 1,0 % | 0,92 | 6 / 6 | sim |
| `testar_1b` (m = 1, 1,15–1,30) | 75/84 [0,81; 0,94] | 3,9 % / 4,7 % | 0,66 | 15 / 14 | não |

- Referência no mesmo LOO: «alta» 1219/1219, precisão 0,999; «1 vizinha» 273/274, 0,988.
- **Alta e 1 vizinha iguais** [V]: na cópia, as sugestões (buraco, peça) de «alta» (2) e «1 vizinha» (0 hoje) são idênticas com o nível desligado, ligado por omissão e todo ligado (`faixas.json`, `alta_uma_iguais`); prova sintética em `tests/test_nivel_testar.py` (30 casos aleatórios).
- **Montar na cópia** (`Gui.montar_json`) [V]: 21 cartões = 2 «alta» + 14 `testar_2a` + 5 `testar_1a`. O 6.º `testar_1a`, P0160 em (8,22), fica de fora por ser membro do grupo G0105 do Tiago.
- **Folha de contacto** (`docs/diagnostico/ceu/d1201/testar_folha.jpg`: arte do lugar e peça na pose proposta) [V a olho]: cor e textura coerentes na maioria; duvidosa (14,54) `testar_2a` P1146 (a arte do lugar e da vizinhança mostra um monte castanho em baixo, a peça é toda clara).
- [NT]: nenhuma sugestão «a testar» foi confirmada na mesa. O π 0,78 é o da mistura medida para m = 1 e foi usado também para m ≥ 2. O LOO não modela a afetação.

**O que mudou, por ficheiro:**
- `src/fit.py`: `TESTAR_RULES`, `TESTAR_LABELS`, `RULE_LABELS`, `SUGGESTION_RULES` com as faixas; `FitCalibration.testar_cuts` (1,30, 1,15) e `testar_off` (por omissão 2b, 2c, 1b; perfil `calibration.buraco.testar`); `testar_band`; `suggestion_rule` devolve a faixa ligada; `absent_hint` + `AUSENTE_MIN_M`; `rank_all` aplica a zona a todas as regras exceto a «alta» e põe `ausente_provavel` em cada buraco; `_assign_tier` por faixa; `report` / `format_counter` com as faixas. `FIT_VERSION` e as chaves das caches não mudaram.
- `src/server.py`: `ORIGIN_TXT_TESTAR`, `testar_json`, `alta_json(regra=faixa)` (com `faixa_txt` e as razões «a testar»), `buracos_testar` em `/api/fetch`, `GET /api/holes/testar`, `resumo.testar` / `resumo.ausente_provavel`, `_hole_row.ausente_provavel`, `cell_json.ausente_provavel` (`_absent_hint`, lê só o ranking em cache), `montar_json` passa `testar=`.
- `src/montar.py`: `fila(..., testar=)`, `em_pausa_testar`, `n_testar`.
- `src/web/novo/novo.js`: `#m-testar` no cartão, `#p-ausente` no painel do lugar. `src/web/novo/diagnostico.js`: um cartão de contador por faixa ligada (`#dg-testar_*`).
- Testes: `tests/test_nivel_testar.py` (novo), `tests/test_gui_novo_testar.py` (novo, `slow`), `tests/test_fit.py` (+2, 1 ajustado: as margens abaixo de 1,5 caem numa faixa), `tests/test_montar.py` (+1), `tests/test_server_alta.py` (+2), `tests/test_gui_novo_f5b.py` (+1 asserção).
- Medição: `tools/diagnostico/ceu/d1201_sem_cartao.py`, `d1201_loo.py`, `d1201_faixas.py`; resultados em `docs/diagnostico/ceu/d1201/`.

**Decisões pendentes (técnicas):**
1. Frase mais fraca para m ≥ 3 com margem baixa («pode ser que a peça ainda não tenha sido digitalizada»): o LOO dá cerca de 82 % de ausência a π 0,78, mas o critério fixado antes só cobria d1 > `t_abs`; não foi feito.
2. `testar_1b` (0,66) está perto do limiar de 0,70: religar se o teste na mesa de `testar_1a` der ≥ 19/20.
3. Os cartões «a testar» de peças de grupos do Tiago não viram cartão de grupo (hoje P0160 / G0105). Estender `grupo_cards` às faixas ligadas?
4. O π 0,78 de m = 1 foi usado para m ≥ 2. Medir o π por m com a mistura (`r1128_pi.py`) se a mesa contradisser as faixas.
5. Ordem dos cartões «a testar»: depois de todos os cartões dos níveis atuais, por saco. Alternativa: dentro de cada saco, depois dos «1 vizinha» (menos trocas de saco).

# 2026-11-30 — Diagnóstico do céu (só medição)

## Porquê

O Tiago diz ter 90–95 % das peças do céu digitalizadas (lote 10 incluído), mas o céu (filas 1–14) tem 369 de 896 lugares colocados: filas 1–4 cheias, 5–6 a meio, 7–14 só a borda. Quer saber porque é que o programa não dá sugestões para o resto. Continua `docs/diagnostico/ceu/CEU.md` e `PI_ALTO.md` (2026-11-26 e 2026-11-28) com o estado de hoje.

## Decisões

- Só medição: nenhuma mudança em `src/`, nenhuma escrita em `projects/alpes` (cópia por `tools/diagnostico/gui/guarda.py`).
- Critérios fixados antes de medir, no cabeçalho de `tools/diagnostico/ceu/d1130_funil.py` (ordem do funil, variantes, regra da simulação); não ajustados depois. Acrescentado depois da 1.ª corrida, e dito no relatório: as variantes «c» (afetação só entre lugares mostráveis, por causa do defeito encontrado) e, no funil por peça, «1.ª de um buraco alta tirada pela afetação» antes de «1.ª só com 1 vizinha» (muda 1 peça).
- Zona de cada peça pela imagem contra a arte (classificador sem treino, validado nas colocadas) como método principal; a cor (kNN de `PI_ALTO.md`) como segundo, por confundir nuvem da montanha com céu.
- Os dois defeitos encontrados ficam descritos e com teste `xfail(strict=True)` em `tests/test_ceu_afetacao.py`; nenhuma correção nesta ronda.

## Prompt verbatim

Ronda: diagnóstico do céu (só medição, nenhuma mudança em src/). Ficheiro da ronda: docs/prompts/2026-11-30-diagnostico-ceu.md.

Porquê: o Tiago diz ter 90–95 % das peças do céu digitalizadas (lote 10 incluído), mas o céu (filas 1–14) tem 369/896 lugares colocados. Filas 1–4 cheias, 5–6 a meio, 7–14 só a borda. Ele quer saber porque é que o programa não dá sugestões para o resto. Começa por ler docs/diagnostico/ceu/CEU.md e PI_ALTO.md e os guiões r1128_*: não repitas o que já está medido, atualiza os números com o estado de hoje e vai além disso.

Regras: graphify query antes de ler código (e no prompt de qualquer subagente); trabalhar numa cópia de projects/alpes feita com tools/diagnostico/gui/guarda.py; sha1 do log.jsonl real igual no início e no fim; `python -m tools.verify --rapido` no início e no fim; comandos longos com timeout dentro do comando, sem ciclos à espera de ficheiros; [V]/[NT]/[F] em cada afirmação; critérios fixados antes de medir e não ajustados. Pára só se a cópia não puder ser feita.

Passos:
0. Verificar a premissa: quantas peças soltas (fora do tabuleiro, sem descartadas nem repetidas) são do céu? Usa a consistência de imagem contra as células do céu ou a cor, com o método e o erro declarados. Calcula colocadas + soltas do céu contra 896. Se a premissa do Tiago for falsa, isso é o primeiro resultado.
1. Funil por lugar vazio do céu (527): atribuir a cada lugar um único motivo, o primeiro que bloqueia, por esta ordem:
   - sem vizinha montada;
   - 1 vizinha (nunca «alta»; «média» escondida na GUI nova);
   - ≥ 2 vizinhas mas margem < margin_min;
   - custo da 1.ª > t_abs;
   - peça ganha noutro buraco pela afetação conjunta;
   - pausa do contador «alta» ativa;
   - tapado por um grupo solto;
   - outro (descrever).
   Junta: o caminho da gémea (célula gémea nas filas 34–47 vazia?) e quantos lugares teriam sugestão se a regra mudasse (1 vizinha + margem alta; top-3).
2. Funil por peça solta do céu: porque é que não aparece no «Montar»? Por exemplo:
   - não é a 1.ª em nenhum lugar;
   - é a 1.ª mas com confiança não mostrada;
   - foi rejeitada antes, e a rejeição ainda conta;
   - está suspeita ou com o recorte mau;
   - é duplicado;
   - está num grupo ou num par sem lugar;
   - o filtro do Montar a exclui (coloca_agora / guarda_posicao).
3. Simulação do avanço: a partir do tabuleiro atual, aceita as sugestões que o programa mostraria hoje, como se estivessem certas (marcado [NT]), re-ordena e repete até parar. Conta quantos lugares enche e onde encalha. Repete com 2–3 variantes de regra (ex.: 1 vizinha com margem ≥ X; top-3 por lugar; forma a dar margem aos grupos soltos). Valida cada variante com leave-one-out nas peças do céu já colocadas e dá a precisão estimada da variante.
4. Verificar o próprio programa: caches desatualizadas, pausa do contador, rejeições antigas a esconder candidatas, lotes cujas peças não entram no ranking. Qualquer bug encontrado fica descrito e com teste que o reproduz, mas sem correção nesta ronda.

Saídas:
- docs/diagnostico/ceu/DIAGNOSTICO.md com: tabela do funil (lugares e peças), causas ordenadas por quantos lugares desbloqueiam, resultado da simulação por variante, lista de correções propostas ordenadas por ganho esperado e risco.
- Um mapa do céu (imagem) com cada lugar vazio colorido pelo motivo, e o mesmo mapa depois de cada variante simulada. O Tiago percebe melhor com imagens.
- Guiões reprodutíveis em tools/diagnostico/ceu/.
- Commits em português, sem co-author; `graphify update .` no fim. Atualizar HANDOFF.md e FUNCIONALIDADES.md.

Resposta final ao Tiago (copiada palavra por palavra para o «Resultado para o Tiago»), sem nomes de código nem números técnicos:
- Consegui: em palavras simples, porque é que o céu parou e quanto cada causa pesa.
- Não consegui / ficou por fazer.
- Onde verificar: caminhos dos ficheiros.
- Precisa de ti: as escolhas de regra, com o que ganha e o que arrisca cada uma, e o teste na mesa, se for preciso.

## Resultado para o Tiago

**Consegui**
- Confirmei que tens razão: as peças do céu estão quase todas digitalizadas. Pela imagem, há tantas peças soltas com cara de céu como lugares vazios no céu.
- O céu parou por três razões, por ordem de peso:
  1. Em quase todos os lugares vazios (449 de 527, praticamente as filas 7 a 14 inteiras) não há nenhuma peça montada ao lado, e o programa só sugere pelo encaixe onde já há peças à volta. Estes lugares só se desbloqueiam avançando a frente, fila a fila.
  2. Em 65 lugares há só uma peça ao lado, e o programa nunca os mostra como sugestão (só vês candidatas se tocares no lugar). Em 17 deles a peça certa destaca-se bem.
  3. Em 11 lugares há duas ou mais peças ao lado, mas as melhores candidatas são demasiado parecidas.
- Encontrei dois defeitos. O primeiro: as duas únicas sugestões seguras que havia no tabuleiro desapareciam porque o programa reservava a peça para outro lugar onde nunca a ia mostrar; é por isso que hoje a lista não tem nenhuma sugestão pelo encaixe. O segundo: a peça que puseste na linha 5, coluna 60, ficou sem rotação no programa e não conta como vizinha, o que tapa dois lugares.
- Simulei o que aconteceria se aceitasses as sugestões, ronda a ronda, com regras diferentes: com a regra de hoje o céu não avança nada; mostrando também os lugares com uma peça ao lado quando uma peça se destaca muito, enchem-se cerca de 70 lugares do céu; sendo um pouco menos exigente, cerca de 140; com uma lista de 3 peças em todos os lugares, mais de 300, mas com muitas erradas. Em todas, a frente pára por volta das filas 8 a 10. Os mapas mostram, lugar a lugar, onde enche e onde pára.
- Descobri porque é que a frente pára: com uma só peça ao lado, a forma não chega para escolher; quem decide é a cor junto ao corte, e a cor das peças dos sacos encaixa muito pior do que a das folhas antigas, mesmo no mesmo sítio do céu. Corrigir isso é o que mais lugares desbloquearia.

**Não consegui / ficou por fazer**
- Não corrigi os dois defeitos nem mudei regras: esta ronda era só para medir.
- Ainda não sei porque é que a cor das peças dos sacos encaixa pior; fica para uma próxima ronda.
- A simulação supõe que todas as sugestões estão certas; uma peça errada posta na mesa engana também os lugares à volta, e isso não está contado.

**Onde verificar**
- `docs/diagnostico/ceu/DIAGNOSTICO.md`
- `docs/diagnostico/ceu/d1130/mapa_hoje.jpg` e os mapas da simulação `docs/diagnostico/ceu/d1130/mapa_V0.jpg`, `mapa_V0c.jpg`, `mapa_V1.jpg`, `mapa_V1c.jpg`, `mapa_V2.jpg`, `mapa_V2c.jpg`, `mapa_V3.jpg`
- `tools/diagnostico/ceu/d1130_zona.py`, `d1130_funil.py`, `d1130_loo.py`, `d1130_termos.py`, `d1130_mapas.py`
- `tests/test_ceu_afetacao.py`
- `docs/prompts/2026-11-30-diagnostico-ceu.md`

**Precisa de ti**
- Escolher a regra para os lugares com uma peça ao lado:
  - (a) mostrar só quando uma peça se destaca muito: cerca de 70 lugares do céu, praticamente sem erros; arrisca pouco.
  - (b) ser um pouco menos exigente: cerca de 140 lugares; mais ou menos 1 errada em cada 30 a 50, e uma errada posta engana os lugares à volta.
  - (c) uma lista de 3 peças para experimentar em cada lugar: chega a muitos mais lugares, mas em cerca de 1 em cada 4 nenhuma das 3 é a certa, e isso gasta tempo na mesa.
  - A minha recomendação: (a) primeiro, com os dois defeitos corrigidos; passar a (b) se as primeiras 20 baterem certo.
- Teste na mesa, depois da escolha: as primeiras 20 sugestões novas, com «Encaixa» ou «Não encaixa».

## Resultado técnico

Rótulos [V]/[NT]/[F]; pormenor e tabelas em `docs/diagnostico/ceu/DIAGNOSTICO.md`.

- **Commits:** ver `git log` (commit «diagnóstico do céu …» desta ronda).
- **sha1 de `projects/alpes/log.jsonl` real:** `0467be060addc9286db20860de54c1d639cd145d` no início e no fim [V]. Cópia em `%TEMP%/ppf_ceu1130/alpes` por `guarda.copytree` (inclui as alterações não commitadas do Tiago).
- **Verify `--rapido`:** início código 0 (54 s) [V]; fim código 0 (55 s) [V].
- **Suite completa** (`.venv`, uma vez no fim): 1212 passed, 1 skipped, 2 xfailed em 24 min 49 s [V].
- **Passo 0 [V]:** zona pela imagem (`locate.cell_scores`, 4 rotações, zona da melhor célula): 368/369 céu, 0/346 não-céu nas colocadas; cor kNN 364/369, 9/346. Soltas: 547/567 céu (imagem), 557 (cor); em grupos soltos 18/72 (imagem). 369 + 547 + 18 = 934 contra 896; 565 contra 527 vazios. π (mistura, 65 buracos m = 1) 0,78 [0,59; 0,92]. Melhor célula das soltas do céu: 76 % nas filas 7–14 (fila certa a ±2 só em 70 % das colocadas).
- **Passo 1 [V]:** 78 buracos no céu (65 m = 1, 10 m = 2, 3 m ≥ 3); funil dos 527: mostrado 0, sem vizinha 449 (1 por P0099), 1 vizinha 65 (17 «média»), margem baixa 11, custo alto 0, afetação 2, pausa 0, grupo 0, outro 0. Gémea vazia em 523/527, as 4 com gémea colocada sem proposta. Regra mudada hoje: m = 1 margem ≥ 1,5 → 17; top-3 com d1 ≤ t_abs → 77.
- **Passo 2 [V]:** 547 soltas do céu: Montar 0, fora do ranking 0, par 2, «alta» tirada pela afetação 2, 1.ª só em m = 1 75, 1.ª com margem baixa 11, rejeitada 0, top-3 sem ser 1.ª 94, nenhum top-3 363.
- **Passo 3 [NT, aceita tudo]:** V0 +0; V0c +6; V1 +68 (10 rondas); V1c +68; V2 +140; V2c +142 (11 rondas); V3 +335 (gasta 566/567 soltas). LOO (lotes): V1 m = 1 mostra 0,295, acerta 1,00 [0,97; 1,00], ausente 0,009 → precisão 0,971/0,989/0,997 (π 0,5/0,73/0,9); V2 m = 1 0,90/0,96/0,98; V3 m = 1 (certa no top-3) 0,52/0,72/0,85. Convenção lado/direção das peças virtuais verificada em 78/78 colocadas do céu.
- **Passo 4 [V]:** caches ok (só P0099 por calcular), `fetch.json` igual a uma consulta fresca, contador 70/0 sem pausa, 17 rejeições no céu (2 vivas), lotes 1–10 a 100 % no ranking. Defeitos: (1) `fit.assign` dá a 1.ª de (3,51) (m = 4, alta, P1471 J 1,076) a (7,20) (m = 1, sem, J 1,065) e a de (6,15) (m = 3, P1342) a (7,18) → 0 sugestões «alta»; (2) P0099 colocada com `theta_deg` null, ignorada por `hole_queries` (`render.initial_theta`). Testes: `tests/test_ceu_afetacao.py` (1 passa, 2 `xfail(strict=True)`).
- **Além [V]:** com 1 vizinha a forma de um lado não discrimina (top-1 ≈ 0,1 em legado e lotes); a imagem decide e a das peças de lotes é pior nas mesmas filas (filas 1–3, margem ≥ 1,5 só pela imagem 0,37 contra 0,91) e na mesma folha (0,33); causa [NT].
- **Ficheiros:** `docs/diagnostico/ceu/DIAGNOSTICO.md`, `docs/diagnostico/ceu/d1130/` (8 mapas + `funil.json`, `zona.json`, `pi.json`, `loo_variantes.json`, `termos.json`), `tools/diagnostico/ceu/d1130_{zona,funil,loo,termos,mapas}.py`, `tests/test_ceu_afetacao.py`, `docs/HANDOFF.md`, `docs/FUNCIONALIDADES.md`, `docs/decisoes.md`, este ficheiro.
- **Decisões pendentes (técnicas):** correção da afetação (só lugares mostráveis, ou «alta» primeiro); pose registada no molde quando o log não a tem; investigar a tira de imagem das peças de lotes (orla do recorte solto, fotometria por lote, recorte); rótulo e contador próprios para a regra de 1 vizinha; grupos soltos com margem pela forma (não simulado). **Pelo Tiago:** a regra (a/b/c do «Precisa de ti»).

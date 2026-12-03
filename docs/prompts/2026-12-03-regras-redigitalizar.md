# 2026-12-03 — Ligar A, C, D e o «fim do céu» sem a pior faixa; «Digitalizei esta peça de novo»

## Porquê

A ronda «o que o registo de ontem ensina» (`docs/prompts/2026-12-03-registo.md`, `docs/diagnostico/registo/RESULTADOS.md`)
deu quatro propostas. O Tiago escolheu ligar A (R2a, resgate das cordas), C (R4, pausa por lugar) e D (R5, recusa que
expira), não ligar B (R2c), reativar o «fim do céu» sem a faixa m = 1 / margem < 1,15 e fazer «Digitalizei esta peça de
novo» (proposta §7, pontos 1–8) para a peça do saco 7 · nº 1 (P1184, R0039). Em paralelo, outro implementer mede se
«pensar à frente» separa os erros melhor do que a margem (secção «Análise: pensar à frente», preenchida pelo gestor).

## Decisões

### Do Tiago (aprovação do plano)

1. **A é exatamente a R2a medida** (`RESULTADOS.md` §2b, critério C2a de `2026-12-03-registo.md`): m ≥ 3 numa zona com
   `dE_p90`; só quando o ranking normal não dá regra porque d1 > `t_abs` ou nenhuma candidata é finita; o ranking desse
   buraco é refeito com `chord_cut = None` em todos os lados; d1 ≤ `t_abs` e margem ≥ 1,30. Confirmar contra
   `tools/diagnostico/registo/p2_regras.py`; se diferir, medir C2a de novo antes de ligar.
2. **Contorno manual depois de `piece_rescanned`:** vale para a folha em que foi desenhado; deixa de valer depois de
   «Digitalizei esta peça de novo», e o desfazer repõe-no (exceção escrita na convenção do `CLAUDE.md` e em
   `docs/decisoes.md`). Prova: numa cópia sem `piece_rescanned` a saída das regras `manual_*` do `tools.verify` fica igual
   à de antes; um teste afirma-o.
3. **Na substituição, `free_dist`, classe e cordas só avisam, nunca bloqueiam.** Quem decide é o Tiago, a ver as duas
   imagens.
4. D fica «ligado por escolha do Tiago com C5 [F], por falta de casos» (1 acerto, 0 incómodos; C5 pedia ≥ 3).
5. Pausa por regra tirada ao `fim_zona` e ao `testar_3` (a pausa por lugar cobre-as); fica nas outras regras.

### Critérios fixados antes de medir (este commit é a data deles; nada se ajusta depois)

**Igualdade.** Com os interruptores novos de `calibration.buraco` desligados (por omissão), o ranking (`fit.rank_all`,
`tools/diagnostico/gui/rank_iguais.py`) e o `holes_json` + `/api/montar` (`tools/diagnostico/ceu/d1202_c1_montar.py`)
ficam iguais byte a byte (tirados só os campos de relógio que o guião já tira) entre `cd50d29` (worktree temporário) e o
código novo, cada um numa cópia nova da MESMA base feita por `guarda.py`; o sha1 do log da cópia fica registado.

**A (confirmação da definição).** O guião `p2_regras.py --so R2a` corrido de novo com a função do produto no lugar do
código em linha dá as mesmas propostas distintas (lugar, peça) com o mesmo d1 e margem (6 casas) nos mesmos estados que
`docs/diagnostico/registo/p2_regras.json`. Se diferir: C2a medido de novo com a definição do produto, antes de ligar.

**C4b — R4 com «pool mudou»** (o que o código liga; `fit.place_pauses`), medido no log inteiro como o `p4_pausas.py`:

- *Recusas em pé de um lugar H:* `hole_rejected` de qualquer origem não desfeitas por `rejection_undone`.
- *Última vizinha nova de H:* o último `placed` / `section_anchored` que pôs uma peça numa célula ortogonal a H.
- *H em pausa* (num prefixo do log) quando tem ≥ 2 recusas em pé depois da última vizinha nova **e**, depois da última
  dessas recusas (r), não houve: (a) nenhum `piece_added` (peça nova no pool); (b) nenhum `placed` / `section_anchored`
  noutra célula de uma das 3 primeiras candidatas de H no momento de r (campo novo `top3` do evento; para o passado, o
  último estado do registo de previsões com `log_n` ≤ índice de r; sem nenhum dos dois, só (a)).
- *Decisões:* `hole_confirmed` / `hole_rejected` de origem `buraco` não desfeitas (as mesmas do `p4`, R4a); bloqueada =
  o lugar estava em pausa no prefixo antes dela; certa = `hole_confirmed`.
- **(i)** as decisões bloqueadas têm precisão ≤ 1/3, com n ≥ 5;
- **(ii)** das decisões certas que a R4 sem «pool mudou» bloqueava (as 4 do `p4`), a nova bloqueia no máximo 2;
- **(iii)** pausas de regra na simulação do `p4` (V0) sem as decisões bloqueadas pelo lugar e sem pausa no `fim_zona` e no
  `testar_3`: no máximo 3 (as de hoje).

**D.** C5 já fixado e medido [F]; nada novo a medir.

**«Digitalizei esta peça de novo» (P1184, numa cópia).** Com a folha `images/pieces/saco 7 n1 corrigida.jpg`: «Usar a
nova» deixa a peça com o mesmo id, saco, nº, estado e célula, a forma nova (área +≈ 29,5 mm², encaixe esquerdo inteiro,
visto na imagem) e o registo no tabuleiro refeito; «Desfazer» repõe a forma antiga (cordas, classe e contorno iguais aos
de antes) e, se a peça tinha contorno manual, esse contorno volta a ser o lido. Repetir a mesma folha não cria scan novo.

## Prompt verbatim

> Agente: implementer. Skills: piece-fit-matching, systematic-debugging, verification-before-completion (invoca-as pela ferramenta Skill antes de começar).
>
> Trabalhas na árvore principal D:\DEKSTOP\puzzle_piece_finder (main, HEAD cd50d29; verify --rapido 0 corrido pelo gestor agora; servidor do Tiago fechado; log real sha1 53d9d1d11981687214fa4364e9078bf6156b1c6e, 4971 linhas). Outro implementer faz uma análise em paralelo num worktree (D:\DEKSTOP\ppf_wt\wt-lookahead): não lhe toques. Faz até ao fim sem perguntas; decisões pendentes numa lista no fim. Exceção: ação irreversível sobre projects/alpes ou images/ → parar e dizer.
>
> O plano aprovado pelo Tiago (lê-o inteiro, a tua parte é «Implementer 1» + «Ajustes do Tiago»): C:\Users\tiago\.claude\plans\agente-implementer-skills-piec-purrfect-gosling-of-00a21704-6904-491d-a8ae-0b7d3b84f600.md
>
> Ler primeiro: docs/HANDOFF.md, CLAUDE.md, docs/diagnostico/registo/RESULTADOS.md (§2b, §4, §5, §7), docs/prompts/2026-12-03-registo.md (critérios), docs/APRENDIDO.md. Regra: `graphify query "<pergunta>"` antes do primeiro grep ou leitura de código.
>
> Pontos essenciais (o plano manda):
> - A = exatamente a R2a medida (m ≥ 3, zona com dE_p90, só se a ranking normal não dá regra por d1 > t_abs ou nenhuma finita, ranking do buraco refeito com chord_cut=None, d1 ≤ t_abs e margem ≥ 1,30); confirma contra tools/diagnostico/registo/p2_regras.py; se diferir, mede C2a de novo antes de ligar. Regra «a testar» resgate_cordas com contador e pausa próprios.
> - C = pausa por lugar (≥ 2 recusas em pé desde a última vizinha nova; sai com vizinha nova OU pool mudou), critério C4b fixado e commitado antes de medir; pausa por regra tirada ao fim_zona e ao testar_3 (interruptor pausa_regra_off), mantida nas outras.
> - D = R5 tal como definida, uma vez por (peça, lugar), frase «já recusaste esta peça aqui; agora tem mais peças à volta»; registar «ligado por escolha do Tiago com C5 [F]».
> - fim_faixas_off desliga a faixa m = 1 margem < 1,15; reativação do fim_zona SEM escrever no log real (efeito de tirar a pausa por regra).
> - «Digitalizei esta peça de novo»: ação piece_rescanned (desfazível, um evento), free_dist/classe/cordas só avisam e nunca bloqueiam, contorno manual deixa de valer depois e o desfazer repõe-no (escrever a exceção na convenção «Contorno manual do Tiago = verdade de terreno» do CLAUDE.md e em decisoes.md; provar numa cópia sem piece_rescanned que a saída das regras manual_* do tools.verify é igual à de antes, com teste). GUI «Mais opções › Digitalizei esta peça de novo» com as duas imagens lado a lado, aviso do manual, «Usar a nova», «Desfazer». Testar numa cópia com P1184 e images/pieces/«saco 7 n1 corrigida.jpg»; NÃO aplicar no projeto real, NÃO importar; R0039 fica aberto.
> - Interruptores em calibration.buraco desligados por omissão; com eles desligados ranking e /api/montar iguais byte a byte no mesmo estado (rank_iguais.py, d1202_c1_montar.py; mesma cópia por guarda.py; cd50d29 num worktree temporário contra o código novo; dizer o sha1 do log da cópia). Ao remover um worktree temporário: se lhe criaste junção .venv, `cmd /c rmdir .venv` primeiro.
> - Ligar no projects/alpes/puzzle.json real só no fim, confirmando imediatamente antes que nenhum processo python do servidor corre (se corre: parar e dizer); commit só do perfil; medir numa cópia do estado real cartões por regra/faixa, lugares em pausa e peças que voltam por D.
> - Playwright 1366×768 e 390×844 (cartão D e ecrã de redigitalizar), sem esperas fixas.
>
> Regras: só tocar em projects/alpes no commit do perfil; medições só em cópias (tools/diagnostico/gui/guarda.py); critérios antes de medir, nunca ajustados depois; comandos longos com run_in_background e timeout dentro (suite `timeout 2400`, verify `timeout 900`, prova `timeout 600`); nunca ciclos à espera de um ficheiro; nunca correr suite/verify enquanto editas (exit 6). Durante a ronda só os testes da área; no fim, com a árvore parada: suite completa uma vez (`.venv/Scripts/python.exe -m pytest tests/`), `python -m tools.verify` completo, `python -m tools.gui.prova` uma vez, `graphify update .`. Commits em português, sem co-author, nunca --no-verify. [V]/[NT]/[F].
>
> Docs (és o dono): docs/prompts/2026-12-03-regras-redigitalizar.md (Porquê / Decisões / Prompt verbatim / Resultado para o Tiago / Resultado técnico; deixa uma secção «Análise: pensar à frente» com «(o gestor preenche)»), docs/decisoes.md, docs/FUNCIONALIDADES.md, docs/HANDOFF.md («Para o Tiago testar / decidir»: o que testar na mesa para A, C, D e o «fim do céu» reativado, e o passo a passo do «Digitalizei esta peça de novo» com o saco 7 nº 1; tirar a escolha das propostas que já foi feita), CLAUDE.md (só a exceção da convenção). Não edites docs/APRENDIDO.md (o gestor junta a parte da análise).
>
> Relatório final ao gestor: commits, igualdade byte a byte (sha1 da cópia), C2a/C4b/C5 com [V]/[NT]/[F], medição no estado real, testes/suite/verify/prova, sha1 do log real no fim (tem de ser o mesmo, esta ronda não escreve eventos), decisões pendentes.

## Análise: pensar à frente

Implementer em worktree próprio (`ronda/2026-12-03-lookahead`, junto a main pelo gestor); só leitura do projeto real, cópia congelada com o log sha1 `53d9d1d1…` e `previsoes.jsonl` `dae29e25…`. Pormenor em `docs/diagnostico/previsoes/LOOKAHEAD.md`.
- **Números do relatório de `src/previsoes.py` [V]:** 358 amostras prospetivas, 45 erros (fim_zona 29; rejeições 34/34); na população do critério 353/40. Estimativas iguais às das 02:50 (ΔL +0,022, C −0,497, ΔL2 +0,005, margem+ciclo +0,059). **Os IC não batem [V]:** com o código, a semente 20261201 e o mesmo log, margem+ciclo dá IC [+0,006; +0,110] → «pronto para decidir» pelo critério do ponto 4 (20 sementes: limite inferior +0,002 a +0,007). Origem dos IC das 02:50 por explicar.
- **Ponto 1 [V]:** dos 40 erros, 19 são peças cujo lugar certo ainda não tinha vizinhas (ou por pôr), 6 peça certa fora do pool (G0069, P0836), 4 peça certa mal lida (P1013), 4 peças das filas 15–17, 4 afetação, 1 quase-empate, 2 outros; 0 de rotação; 18 dos 40 em 7 lugares. No fim_zona o ΔL separa melhor (AUC 0,929 contra 0,784, só informação).
- **Ponto 2 [V]:** propagação limitada (X 1,5, N 4) não vale a pena: mP não bate margem+ΔL (−0,051 [−0,099; +0,001]), ΔT pior do que a margem; 0,08–0,26 s por estado. Profundidade 3 não medida (a 2 já não acrescentava).
- **Ponto 3 [V/NT]:** o critério já passa com os dados de hoje; potência simulada 69 % (efeito observado), 80 % com ≈ 57 erros, 88 % com ≈ 76; esperar pela próxima zona não ajuda (fora do fim_zona os erros são raros). Uso proposto, estreito: ΔL só no fim_zona, com contador próprio, medido na mesa (decisão pendente).
- Desvio de regra: o agente usou uma vez um ciclo `until grep` (com timeout, acabou normalmente); as figuras correram com o Python do sistema (matplotlib).

## Resultado para o Tiago

**Consegui**
- As três regras que escolheste estão ligadas: (A) nos lugares com três ou quatro peças à volta onde nada encaixava, o programa volta a tentar e mostra a melhor peça «a testar» com a frase «um lado não mede o que devia»; (C) um lugar onde recusaste duas peças desde a última peça que ganhou ao lado fica em pausa sozinho (o painel do lugar e o Diagnóstico dizem quantas recusas), em vez de parar o tipo de cartão inteiro; (D) uma peça recusada pode voltar uma única vez, com um aviso no cartão, quando o lugar ganha peças à volta e ela passa a ser a melhor.
- O «fim do céu» volta a dar cartões sem precisares de o reativar, menos os do tipo que mais falhava (uma peça só ao lado e encaixe duvidoso).
- Antes de ligar, confirmei com os teus dados de sempre que cada regra faz o que prometia: a A dá exatamente as duas peças que tinham ficado escondidas; a C teria escondido sobretudo cartões errados e nenhuma pausa geral; a D é a única que ainda não tem casos que cheguem para ter certeza.
- «Digitalizei esta peça de novo» no painel da peça (no lugar e solta), em «Mais opções»: escolhes a folha nova, vês a peça antes e depois lado a lado, e a peça passa a usar a nova no mesmo lugar, com o mesmo saco e número. Se tinha um recorte corrigido à mão, o programa avisa que esse recorte deixa de ser usado; «Desfazer» volta a tudo como estava, também ao recorte à mão. Experimentei com a peça do saco 7 · nº 1 numa cópia: o encaixe que estava comido aparece inteiro.

**Não consegui / ficou por fazer**
- Não apliquei a folha nova à peça do saco 7 · nº 1 no teu projeto (fica para ti, passo a passo no HANDOFF); o report dela fica aberto até confirmares.
- A regra D só tem um caso em todo o registo: ligada porque a escolheste, mas só a mesa diz se ajuda.

**Onde verificar**
- `docs/prompts/2026-12-03-regras-redigitalizar.md` (este ficheiro, «Resultado técnico»)
- `docs/decisoes.md` (entrada de 2026-12-03, regras e «Digitalizei esta peça de novo»)
- `docs/HANDOFF.md` («Para o Tiago testar / decidir», os dois primeiros pontos)
- `docs/diagnostico/registo/p8_c4b.json`, `docs/diagnostico/registo/p8_resgate.json`
- `src/rescan.py`, `src/fit.py`, `tests/test_regras_1203.py`, `tests/test_redigitalizar.py`

## Resultado técnico

**Commits:** `485e60e` (critérios, antes de medir), `ce352f6` (código + testes + guiões e resultados de medição; interruptores desligados por omissão), `8b539b3` (só `projects/alpes/puzzle.json`: os interruptores ligados), mais o commit desta documentação.

**Igualdade [V].** Interruptores desligados: `rank_iguais.py` «IGUAIS» e `d1202_c1_montar.py --comparar` «IGUAIS» (tirados só `gerado_em`, `segundos`, `src`, `t`) entre `cd50d29` (worktree temporário, removido; sem junção `.venv`) e o código final, cada um numa cópia nova da mesma base (`guarda.py`); sha1 do log da cópia `53d9d1d11981687214fa4364e9078bf6156b1c6e` (= o real no início).

**A [V].** `tools/diagnostico/registo/p8_resgate.py` (os 353 estados do registo desde 2026-12-02 01:36, `fit._chord_rescue` no lugar do código em linha): as mesmas 2 propostas que `p2_regras.json` (P1029 (8,17) d1 1,531 margem 1,745; P1013 (14,56) d1 1,649 margem 1,777; as duas certas), d1/margem iguais à 6.ª casa → «IGUAIS». C2a não foi medido de novo (o critério só o pedia se diferisse). Saída `docs/diagnostico/registo/p8_resgate.json`.

**C4b [V], critérios de `485e60e`.** `tools/diagnostico/registo/p8_c4b.py` com as funções do produto (`rejection_history`, `place_pause`, `previsoes_top3`): R4 sem saídas = 13 bloqueadas, 4 certas (reproduz o `p4`); R4b = 11 bloqueadas, 2 certas → (i) precisão 0,18 ≤ 1/3 com n = 11 ≥ 5, passa; (ii) bloqueia 2 das 4 certas da R4 (P0921 (5,35) e P1438 (6,31); liberta P1483 (7,14) e P1454 (6,6)), ≤ 2, passa; (iii) 0 pausas de regra na simulação V0 sem as bloqueadas e sem pausa em `fim_zona`/`testar_3` (hoje 3), passa. Saída `docs/diagnostico/registo/p8_c4b.json`.

**D.** C5 [F] (medido na ronda anterior: 1 disparo em 94 recusas); ligada por escolha do Tiago. No produto o `chain_open` aplica-se depois da R5 (diferença para a medição).

**Estado real com os interruptores ligados (cópia, mesmo log) [V].** 184 buracos, 31 soltas: Montar 0 → 1 cartão (`fim_zona` (14,15), estava em pausa pela regra; `em_pausa_testar` ['fim_zona'] → []); lugares em pausa 1 ((16,61), 4 recusas desde a vizinha de i=3564); `resgate_cordas` 0; recusas expiradas (D) 0. Ranking quente 2,5–3,1 s com e sem interruptores; o primeiro depois de mudar o perfil refaz a cache dos lados (chave com `_profile_sha`), medido 67 s com a CPU partilhada [NT sozinho].

**«Digitalizei esta peça de novo» [V em cópia].** P1184 com `images/pieces/saco 7 n1 corrigida.jpg`: 1 peça na folha; área 386,06 → 415,59 mm² (+29,53), BTTT → BTTT, cordas alinhadas Δ +0,25/+0,19/+0,02/+0,11 mm, free distance 1,82 mm (aviso, não bloqueia); recortes vistos lado a lado: na folha antiga o encaixe da direita está cortado, na nova os dois inteiros; `theta_deg` 4,04 → −87,34 (rot do registo rígido 91,38°), registo no tabuleiro pelos cantos 4,07 → −87,39, IoU das silhuetas no tabuleiro 0,883 (a nova é maior); `stale_assets` sem a P1184, 0 registos em falta, invariantes OK; contorno manual de demonstração (criado só na cópia): ativo → inativo → ativo; desfazer: campos iguais (θ exato 4,0394), IoU no tabuleiro 1,0; o mesmo ficheiro outra vez = `reusar` (sem folha nova), depois `igual`. Os contornos manuais lidos e as regras `manual_indice_da_linha`/`manual_aresta_no_indice`/`manual_indice_na_banda` na cópia: JSON igual byte a byte entre `cd50d29` e o código novo.

**Testes.** Da área: `tests/test_regras_1203.py` (12), `tests/test_redigitalizar.py` (5), `tests/test_server_redigitalizar.py` (3), `tests/test_gui_novo_redigitalizar.py` (4, Playwright 1366 × 768 e 390 × 844, sem esperas fixas), mais 122 de estado/overrides/render/ingest/relot e 100 de fit/montar/servidor, todos a passar. Suite completa com a árvore parada (`.venv/Scripts/python.exe -m pytest tests/`): 1436 passed, 1 skipped em 28 min 56 s [V]. `tools.verify` completo: código 0 no pre-commit de `ce352f6` (269 s) e de novo depois do perfil (270 s; o pre-commit de `8b539b3` correu o rápido, código 0) [V]. `tools.gui.prova`: código 0, 56 capturas (`%TEMP%/ppf_prova_gui/prova_gui/20261203-040729`) [V]. `graphify update .` feito.

**Perfil real.** Confirmado antes de escrever que nenhum processo Python do servidor corria; `calibration.buraco` ganhou `resgate_cordas: true, pausa_por_lugar: true, pausa_regra_off: [fim_zona, testar_3], recusa_expira: true, fim_faixas_off: [m1_lt115]` (`fit.calibration(...).switches()` lê os cinco). O `fim_zona` volta sem escrever nada no log (a pausa de regra deixa de se aplicar).

**sha1 do log real no fim:** `53d9d1d11981687214fa4364e9078bf6156b1c6e` (igual ao do início; nada escrito no log real).

**Decisões pendentes (técnicas):**
1. A camada de `resgate_cordas` na afetação ficou depois de `testar_3` e antes do resto; se se quiser antes das faixas «a testar», é uma linha em `TESTAR_RULES`.
2. A cache dos lados invalida-se em qualquer mudança do perfil (também nos interruptores, que não mudam os lados); tirar os interruptores da chave poupa um ranking a frio por mudança.
3. `ARCHITECTURE.md` e a tabela de módulos do `CLAUDE.md` não têm ainda `src/rescan.py` (o prompt limitava o `CLAUDE.md` à exceção da convenção).
4. Uma folha nova com várias peças: usa-se a mais parecida e as outras ficam em `indices_ignorados` (não viram peças); importar essas peças exige importar a folha como saco (recusado pelo sha256). Sem caso real.

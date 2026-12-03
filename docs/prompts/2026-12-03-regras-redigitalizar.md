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

(o gestor preenche)

## Resultado para o Tiago

(no fim da ronda)

## Resultado técnico

(no fim da ronda)

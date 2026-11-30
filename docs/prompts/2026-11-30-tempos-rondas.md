# 2026-11-30 — Porque é que as rondas demoram (e a tarefa das ~2 h)

## Porquê

As rondas estão a demorar muito, e pouco antes desta ronda uma tarefa esteve quase 2 horas a correr sem voltar, com ar de estar presa. O Tiago pediu para encontrar essa tarefa e medir onde vai o tempo de uma ronda típica nos históricos do Claude Code. Pediu também para verificar as causas prováveis com números e propor mudanças sem as aplicar.

## Decisões

- Ronda só de investigação: nenhuma mudança a código, testes, hooks ou regras; só este ficheiro e uma linha no HANDOFF.
- As propostas ficam para o Tiago escolher (bloco «Precisa de ti»); nada foi aplicado.
- Fonte: `C:\Users\tiago\.claude\projects\D--DEKSTOP-puzzle-piece-finder\12d46b36-450e-474c-8785-c162a12a30e9.jsonl` (sessão principal de 2026-11-29 e 2026-11-30) e os subagentes em `…\12d46b36-…\subagents\agent-*.jsonl`, lidos com scripts Python (tool_use → tool_result e `<task-notification>` pelo `tool-use-id`). A outra sessão destes dias (`cdec8ab8…`) não tem prompts depois de 2026-11-28 20h.

## Prompt verbatim

---
Problema: as rondas demoram muito e há pouco tempo uma tarefa (provavelmente uma verificação) esteve quase 2 horas a correr sem retornar; parecia presa.
1. Encontra a tarefa das ~2 h: lê o histórico das sessões do Claude Code deste repositório (os .jsonl em ~/.claude/projects/ da pasta do projeto) das últimas rondas (2026-11-29 e 2026-11-30): que comando era, quanto tempo correu, se terminou, porque parou ou ficou preso (teste pendurado, servidor/browser à espera, processo de fundo esquecido, espera por um ficheiro, outro).
2. Mede o tempo de uma ronda típica a partir desse histórico: tempo total, e quanto foi em suite, tools.verify (início, fim, pre-commit), tools.gui.prova, graphify, subagente vs sessão principal, e trabalho real (ler/escrever código). Tabela por ronda.
3. Verifica as causas prováveis, com números:
   - pytest sem limite de tempo por teste (não há pytest-timeout): um teste Playwright pendurado bloqueia para sempre;
   - testes em série (não há pytest-xdist): quanto ganharia correr em paralelo, e quais testes não aguentam paralelo (portas, servidores, ficheiros partilhados);
   - verificações repetidas por ronda (verify completo no início e no fim + pre-commit + suite completa com slow + prova), mesmo quando a mudança só toca a GUI;
   - processos que ficam vivos (servidores, browsers, python) entre comandos;
   - os 10 testes mais lentos da suite (pytest --durations) e o que demora no tools.verify completo.
4. Propõe mudanças com o ganho previsto e o risco de cada uma (ex.: limite de tempo por teste e por comando; correr só os testes da área tocada durante a ronda e a suite completa uma vez no fim; verify --rapido no início; paralelismo; matar processos órfãos), sem as aplicar. Diz quais protegem contra o bloqueio de 2 h e quais só aceleram.
5. Ficheiro da ronda em docs/prompts/ com os dois «Resultado»; não mexer no HANDOFF além de uma linha a apontar para o relatório. Commit só da documentação.
---

## Resultado técnico

### 1. A tarefa das ~2 h [V]

- **Qual:** subagente «F5 parte 2 Diagnóstico» (`agent-a679adbed39509496`), tarefa de fundo `b6b7vdu8j`, descrita como «Wait for verify to finish». Comando (00:39:45 UTC de 2026-11-30):
  `until [ -s "$TEMP/verify_inicio.txt" ] && grep -q "EXIT\|código\|exit" "$TEMP/verify_inicio.txt"; do sleep 5; done; tail -30 …` (parâmetro `timeout=600000`).
- **Quanto correu:** de 00:39:45 a 02:26:14, **6388 s (1 h 46 min)**, sem nunca terminar sozinho; acabou com `status: stopped` («stopped by main session») às 02:26:14. O subagente correu de 00:30:44 a 02:26:18 (**1 h 56 min**), e por isso parecia «quase 2 horas».
- **Porque ficou preso (espera por um ficheiro com uma condição que nunca se cumpre):**
  1. o comando que corria o verify (00:35:07) era `tools.verify > "$TEMP/verify_inicio.txt" 2>&1; echo EXIT $?`: o `echo EXIT` vai para a saída do terminal, **não para o ficheiro**, por isso «EXIT» nunca aparece lá;
  2. o verify escreve a última linha na codificação da consola do Windows (cp1252): o ficheiro tem `tools.verify: c\xF3digo 0 em 307.5 s` (`ó` num só byte, 118 bytes no total, verificado no ficheiro que ainda existe), e o `grep "código"` procura o `ó` em UTF-8 (dois bytes), por isso também não casa;
  3. «exit» em minúsculas também não aparece.
  O verify em si terminou bem às 00:40:17 (código 0, 307,5 s). Só a espera ficou presa.
- **Porque não morreu ao fim de 10 min:** a ferramenta Bash passa um comando para segundo plano aos ~180 s («Command was moved to the background … after running for 180s»), e o `timeout=600000` deixa de valer a partir daí. Sem um `timeout N` dentro do próprio comando, o ciclo `until … sleep 5` corre para sempre. O agente continuou o trabalho e esqueceu a espera. Entregou o relatório às 02:02:01 e ficou em «waiting on its own background work» mais 24 min, até ao `stop` das 02:26:14.
- **Não foi** um teste pendurado, nem um servidor ou browser: nenhum dos processos do projeto ficou vivo (ver §3.4). Nos 6 subagentes das duas rondas e nos 12 da sessão anterior, este é o único comando com mais de 1700 s.
- **O mesmo padrão já tinha aparecido sem consequência:** a F5 parte 1 lançou 26 esperas («until grep -q "^exit"…», 56,8 min em primeiro plano). 18 passaram para segundo plano e empilharam-se: 8 terminaram juntas às 20:00:11–23, quando a suite escreveu `exit`. Aí a condição cumpria-se, por isso não ficaram presas.

### 2. Tempo por ronda [V, dos transcripts]

Minutos. «Total» vai do prompt do Tiago à resposta final na sessão principal e inclui a espera pela aprovação do plano. Os tempos da suite, do verify e da prova são os que as próprias ferramentas imprimiram. «Esperas» é o tempo do agente parado em ciclos de espera ou à espera de uma notificação de fundo. «Modelo» é o tempo do modelo a pensar e escrever (inclui escrever código). «Trabalho» é modelo + ler/escrever + bash de trabalho.

| Ronda | Total | Subagente | Aprovar plano | Suite completa | verify início | verify fim | pre-commit | prova | graphify | pytest parcial | Esperas | Trabalho |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 29 grupos soltos | 63 | 53 | 7 | 20,7 (1 falha) | 1,0 (rápido) | 4,4 | 1,9 | 1,4 | 0,7 | 6,6 | 21 | ≈ 19 |
| 29b imagem do grupo | 48 | 46 | 0 | 19,3 (1 falha) | 0,9 (rápido) | 4,5 | 1,0 | 1,4 | 0,7 | 0,8 | 20 | ≈ 20 |
| 29c rotação deitada | 37 ativos (+79 pausa do PC) | 38 ativos | 0 | 19,6 | 4,4 (completo, código 6) | 4,8 | 1,0 | 1,4 | 0,8 | 0,9 | 17 | ≈ 14 |
| 29d F3 | 61 | 54 | 6 | 20,7 | 0,9 (rápido) | 4,4 | 1,9 | 1,7 | 0,7 | 1,2 | 24 | ≈ 27 |
| 29e F5 parte 1 | 110 | 98 | 8 | 22,6 (6 falhas) + 25,4 (1 falha) | 5,0 (completo, código 6) | 6,5 + 1,3 | 1,5 | 2,1 + 2,1 | 1,4 | 8,5 | 57 | ≈ 28 |
| 30 F5 parte 2 | 103 (+24 preso) | 116 | 11 | 27,0 (3 falhas) | 5,1 (completo) | 5,3 + 1,1 | 1,2 | 3,1 + 3,0 | 1,4 | 11,3 | 32 + 24 preso | ≈ 38 |

Leitura:
- Em todas as rondas, **suite + verify + prova ≈ 27–40 min** (mais de 60 min na 29e, com duas suites). Isto é 40–60 % do tempo do subagente; o trabalho real anda pelos 14–38 min.
- A **suite completa cresceu de 19,3 min (1128 testes) para 27,0 min (1191 testes)** em dois dias. Hoje, na medição desta ronda, deu 23,7 min (1193 testes).
- **Todas as suites completas tiveram 1 a 6 falhas que passam quando se correm sozinhas** (ex.: 29 `test_m3_pointerup_perdido_nao_mata_o_tabuleiro`, 29b `test_lista_de_grupos_com_miniaturas_carregadas_em_fundo`, 29e `test_phone_layout_panels`, 30 `test_painel_do_grupo_corrigir_recorte…`). Cada uma obriga a reexecuções e, na 29e, a uma segunda suite inteira (25 min).
- Em 29c e 29e o **verify do início correu enquanto o agente já editava** `src/`, e deu código 6 («árvore mudou»): 4–5 min deitados fora, sem prova do estado inicial.
- A sessão principal (Sonnet) gasta pouco: 1–3 min em agentes Explore e ≈ 30 s de verificação final por ronda. O resto do «Total» é o subagente mais a espera pela aprovação do plano (6–11 min, tempo do Tiago).

### 3. Causas, com números

**3.1 Sem limite de tempo por teste [V].** O `.venv` tem `pytest 9.2.0` e `playwright 1.64.1`, mas não tem `pytest-timeout` nem `pytest-xdist` (`pip list`). `pytest.ini` só tem `addopts = -p pytester`. Os agentes já defendem parte disto com `timeout 3600`/`timeout 1500` antes do pytest (29, 29e), mas não sempre: as suites das rondas 29b, 29c e 30 e todos os ciclos de espera correram sem `timeout`. **Nestas rondas nenhum teste ficou pendurado** [V]; o risco existe, mas não foi o que aconteceu.

**3.2 Em série; quanto ganharia em paralelo.** Medição desta ronda (`pytest tests/ --durations=40 --junitxml`, HEAD `b5190ba`, árvore limpa, nenhum outro agente): **1419 s (23,7 min), 1193 passed, 1 skipped, 1 failed** [V]. A soma dos tempos por teste no junit dá 1415 s, quase igual ao tempo total: o tempo está nos testes e nos seus fixtures, não em arranque escondido. 893 s (63 %) são testes de GUI/Playwright e a prova. A máquina tem 16 núcleos.
- Repartição por ficheiro (`--dist loadfile`, para manter os fixtures de módulo juntos): com 4 processos, o mínimo é 354 s (5,9 min); com 8, 177 s (2,9 min), limitado pelo ficheiro mais longo (`test_prova_gui.py`, 170 s). Estimativa realista com 8 processos: **≈ 5–8 min** [NT: os browsers em paralelo disputam CPU; não medido].
- Testes que podem não aguentar o paralelo [NT, por leitura]: os de tempo ou CPU com limite fixo: `test_server_idle.py` (CPU parada < limite; já tem o modo «shared»), `test_gui_novo_f4.py` critério 14 (0 frames > 25 ms), `test_concorrencia.py`, `test_seqlock*.py`, `test_ceder.py`, `test_detalhe_prioridade.py`/`test_gui_detalhe_prioridade.py`, `test_desempenho_cache.py`, `test_placements_completo.py`, e mais 9 ficheiros GUI com asserts de tempo. As portas não são problema: todas vêm de `bind(("127.0.0.1", 0))` (16 ficheiros). Os testes que leem `projects/alpes` (10 ficheiros) só leem, ou copiam para uma pasta temporária. Os `test_githook_precommit*.py` (48 s) usam o git do repositório e devem ficar no mesmo processo.
- **Falha desta medição:** `test_gui_novo_f4.py::test_f4b_a_candidato_invalido_nao_aparece` com `net::ERR_NO_BUFFER_SPACE` no `Page.goto`, ou seja, o Windows sem buffers de socket depois de ~20 min de servidores e browsers no mesmo processo (590 ligações em TIME_WAIT logo a seguir). Sozinho: 1 passed em 9,3 s; o ficheiro inteiro: 64 passed em 108,9 s [V]. É uma explicação plausível para as falhas intermitentes de todas as rondas, que aparecem sempre na suite longa e nunca sozinhas [NT para as anteriores: a mensagem não foi recolhida]. Partir a suite em vários processos também a encurtaria.

**3.3 Verificações repetidas por ronda [V].** Rotina típica de uma ronda que só mexe na GUI:
- verify no início: 0,9 min (rápido) ou 4,4–5,1 min (completo);
- suite completa com `slow`: 19–27 min, às vezes 2× (29e);
- `tools.gui.prova`: 1,4–3,1 min, às vezes 2×. Atenção: `tests/test_prova_gui.py::test_prova_inteira_numa_copia` já corre a prova inteira dentro da suite (170 s, o teste mais lento): **a prova corre 2 a 3 vezes por ronda**;
- verify completo no fim: 4,4–6,5 min;
- pre-commit: o verify `--rapido` (53–78 s) por cada commit que toque `src/`, `projects/` ou `tools/verify/`; 2–3 commits por ronda, 1,0–1,9 min no total.
O **verify completo** (medido em `ppf_verify_out\verify\20261130-015325\metricas.json`): 320,9 s, dos quais segmentação das 31 folhas 175,3 s (2,1–9,2 s por folha, em série), molde em leave-one-out 98,5 s, E-real-2 11,3 s, quadrados 11,2 s, E-sym 7,7 s, e ≈ 17 s de cópia, regras e arranque simulado. O `--rapido`: 65,2 s (5 folhas 19,6 s + matching 29,9 s). Numa ronda que só toca `src/web/` e `src/server.py`, o verify completo volta a segmentar 31 folhas que o código da ronda não tocou.

**3.4 Processos que ficam vivos [V].** Antes e depois da medição: nenhum processo do projeto (nenhum `python` do `.venv`, `chrome-headless`/`ms-playwright` ou `uvicorn`). Só existem os processos do Claude (MCP blender e context7) e processos de outros projetos do Tiago: um `node` do Sanity com ≈ 1 GB e um `deepl-falso.mjs` de outra sessão, este arrancado às 00:47, durante a F5 parte 2. Vigilância antes/depois: scans 40 / pieces 40 / overlays 40; `git status` limpo. O único «órfão» das duas rondas foi o ciclo de espera de §1. Possível concorrência de CPU com sessões de outros projetos a correr ao mesmo tempo [NT: não medido; poderia explicar parte da subida 19 → 27 min].

**3.5 Os 10 testes mais lentos (fase `call`) [V]:**
1. `test_prova_gui.py::test_prova_inteira_numa_copia` 169,7 s
2. `test_server_ingest_legado.py::test_montado_e_blocos_iguais_ao_cli` 41,6 s
3. `test_remendo_concorrencia.py::test_remendos_durante_escritas_e_igual_a_frio_no_fim` 18,9 s
4. `test_server_ingest_legado.py::test_sem_fixar_automaticamente_e_validacao` 16,2 s
5. `test_server_idle.py::test_idle_sse_costs_no_cpu_and_events_arrive_fast` 11,1 s (+ 10,0 s no teardown)
6. `test_gui_novo.py::test_undo_visible_after_colocar_aqui[vp1]` 10,2 s
7. `test_gui_novo.py::test_undo_visible_after_colocar_aqui[vp0]` 10,2 s
8. `test_seqlock_leitores.py::test_rank_all_escritas_seguidas_publica_logo_que_param` 9,5 s
9. `test_concorrencia.py::test_compose_in_a_loop_while_placing_unplacing_and_resegmenting` 9,2 s
10. `test_twin_real.py::test_ereal2_find_twin` 8,7 s (setup)

Por ficheiro: `test_prova_gui` 170 s, `test_gui_novo_f4` 107 s (64 testes), `test_server_ingest_legado` 58 s, `test_regiao_remendo` 49 s, `test_gui_novo_p0` 49 s, `test_gui_novo` 46 s, `test_gui_novo_f4_correcoes` 46 s. O peso não está em meia dúzia de testes: há 1193 testes de 1–10 s e uma longa cauda Playwright.

**3.6 Esperas mal feitas [V].** Os agentes gastam muito tempo em ciclos `for … sleep 30; grep …` com limites de 150–180 s, que a ferramenta ou corta ou passa para segundo plano: 29b 19,7 min, 29d 23,7 min, 29e 56,8 min, 30 32,1 min. A ferramenta já avisa quando a tarefa de fundo acaba, por isso estes ciclos não aceleram nada, gastam pedidos ao modelo e criaram a tarefa presa.

### 4. Propostas (nenhuma aplicada)

| # | Proposta | Ganho previsto | Risco | Protege do bloqueio? |
|---|---|---|---|---|
| P1 | Regra para os agentes: **nunca** fazer ciclos de espera por um ficheiro; lançar o comando longo com `run_in_background` e esperar pela notificação. Se for mesmo preciso esperar, usar sempre `timeout N` dentro do comando e esperar pelo fim do processo, nunca por um texto num ficheiro. | Acaba com casos como o das 2 h (−24 min de «preso» na 30) e com 20–57 min de esperas por ronda em primeiro plano, que viram tempo de trabalho ou de espera passiva | Nenhum no código; é uma regra no `CLAUDE.md` e no prompt do agente | **Sim** (causa direta) |
| P2 | Prefixo obrigatório `timeout` em todos os comandos longos (suite 2400 s, verify 900 s, prova 600 s), porque o `timeout` da ferramenta deixa de valer ao fim de 180 s | 0 min no caso normal; limita qualquer pendurado ao teto | Um teto baixo demais mata uma suite boa (hoje 24–27 min: o teto tem de ser ≥ 40 min) | **Sim** |
| P3 | Instalar `pytest-timeout` com limite por teste (ex. 300 s; o mais lento hoje tem 170 s) em `pytest.ini` e `requirements` | 0 min no caso normal; um teste Playwright pendurado falha ao fim de 5 min em vez de bloquear a suite | Uma dependência nova; num teste lento numa máquina carregada pode dar falso «timeout» (margem 1,8× sobre o mais lento) | **Sim** (testes pendurados; não teria apanhado o caso das 2 h) |
| P4 | Antes de entregar o relatório, o agente lista as suas tarefas de fundo e pára as que ainda correm | Evita os 24 min de «waiting on its own background work» | Nenhum | **Sim** (limpeza) |
| P5 | Durante a ronda, só os testes da área tocada (ex. `tests/test_gui_novo*.py tests/test_server*.py` numa ronda de GUI); a suite completa **uma vez**, no fim, com a árvore parada | 0–25 min por ronda quando hoje se repete a suite (29e); menos reexecuções | Um teste fora da área que parte só se vê no fim; a suite completa continua no fim | Não (só acelera) |
| P6 | `verify --rapido` no início (o completo só no fim) e o verify do início **antes** de começar a editar | 3,5–4 min por ronda; acaba com o código 6 deitado fora (29c, 29e) | O completo do início dizia o estado do projeto antes da ronda; o rápido cobre menos (sem molde nem as 31 folhas) | Não |
| P7 | Ronda que não toca `src/segmentation.py`, `shape.py`, `fit.py`, `twin.py` nem `projects/`: verify `--rapido` também no fim (como já faz o pre-commit) | ≈ 4–5 min por ronda | O completo do fim apanha regressões de CV indiretas (ex. um `render.py` que mude o golden); o pre-commit continua | Não |
| P8 | Não correr `tools.gui.prova` à parte quando a suite já correu `test_prova_gui` (ou tirar esse teste da suite e manter a prova manual) | 1,5–3 min por ronda (às vezes 6) | Quem lê as capturas precisa da pasta de saída do comando à parte; o teste não a guarda | Não |
| P9 | `pytest-xdist` com `-n 8 --dist loadfile`, deixando em série (`-p no:xdist` ou marca própria) os testes de tempo e CPU de §3.2 e os do githook | Suite 24 → ≈ 5–8 min [NT] (−16 a −19 min por suite completa); provavelmente menos falhas `ERR_NO_BUFFER_SPACE` (processos mais curtos) | Testes de tempo instáveis sob carga; mais memória (8 browsers); fazer numa ronda própria com 3 corridas antes/depois | Não |
| P10 | Verify: segmentar as 31 folhas do golden em paralelo (`ProcessPoolExecutor`, 8 processos) | Verify completo 321 → ≈ 170 s [NT] (−2,5 min por corrida, ×2–3 por ronda) | Mexe em `tools/verify/`: exige provar resultados iguais byte a byte | Não |
| P11 | Matar órfãos do projeto no início e no fim (python do `.venv`, `chrome-headless`, `uvicorn` com a linha de comando do projeto) | 0 hoje (não havia órfãos) | Matar o servidor que o Tiago tem aberto: filtrar pela linha de comando do `.venv` e nunca o `src.server` do projeto real | Pouco (hoje não era a causa) |
| P12 | Tratar a falha intermitente como bug: investigar o `ERR_NO_BUFFER_SPACE` (sockets/servidores que os testes não fecham) | Evita 1 reexecução por ronda (2–25 min) | Ronda própria de depuração | Não |

Protegem contra o bloqueio das 2 h: **P1, P2, P4** (a causa real) e **P3** (o caso vizinho dos testes pendurados). As outras só aceleram. Ganho somado provável de P1+P5+P6+P7+P8 numa ronda de GUI, sem mexer em código: **≈ 15–35 min por ronda**. Com P9, mais ≈ 16–19 min por suite completa.

### 4b. Escolha do Tiago (2026-11-30)

Aplicadas como regras (sem código): P1, P2, P5, P6, P7, P8 (`CLAUDE.md`, agentes, `docs/decisoes.md`). Ficam de fora: P3, P4, P9–P12.

### 5. Commit

Só documentação: este ficheiro e uma linha no `docs/HANDOFF.md`. O pre-commit não corre o verify (nenhum caminho vigiado).

## Resultado para o Tiago

**Consegui**
- Encontrei a tarefa das quase 2 horas. Não era a verificação nem um teste. Era o agente a esperar que aparecesse uma palavra num ficheiro, e essa palavra nunca ia aparecer: uma linha foi escrita no sítio errado e uma letra acentuada estava gravada noutro formato. A verificação em si tinha acabado bem em 5 minutos. A espera ficou a correr sozinha até alguém a parar, e o agente ficou mais meia hora à espera dela depois de já ter entregue o trabalho.
- Medi as últimas seis rondas. Em cada uma, entre 27 e 40 minutos vão só em verificações automáticas (a bateria inteira de testes, a verificação do projeto e as capturas do ecrã), e às vezes repetem-se. A bateria de testes passou de 19 para 27 minutos em dois dias. O trabalho propriamente dito anda pelos 15 a 40 minutos por ronda.
- Também vi que a bateria de testes falha sempre em 1 a 6 testes que passam quando se repetem sozinhos. Isso obriga a repetições e, numa ronda, a correr tudo duas vezes.
- Não ficou nenhum programa esquecido a correr no computador, nem antes nem depois das minhas medições.

**Não consegui / ficou por fazer**
- Não mudei nada: esta ronda era só para medir e propor.
- Não confirmei quanto se ganharia a correr os testes vários ao mesmo tempo. É uma estimativa que tem de ser medida numa ronda própria.

**Onde verificar**
- `docs/prompts/2026-11-30-tempos-rondas.md` (este ficheiro: achado, tabela por ronda, números e propostas)
- `docs/HANDOFF.md` (linha a apontar para este ficheiro)

**Precisa de ti**
Escolhe quais destas mudanças queres. As três primeiras são as que impedem outra tarefa presa:
1. **Proibir os agentes de ficarem à espera de um ficheiro.** Passam a esperar pelo aviso de fim que o programa já dá. Impede outra espera de 2 horas e poupa 20 a 55 minutos de espera por ronda.
2. **Pôr um teto de tempo em cada comando longo** (testes, verificação, capturas). Se algo pendurar, morre sozinho em vez de ficar horas a correr. Não poupa tempo quando corre bem.
3. **Pôr um teto de tempo em cada teste** (5 minutos; o mais lento demora 3) e **obrigar o agente a fechar o que deixou a correr antes de entregar.** Um teste pendurado deixa de prender a bateria inteira. Poupa até meia hora quando o agente se esquece de algo.
4. **Correr a bateria inteira de testes só uma vez, no fim da ronda**, e durante o trabalho só os testes da parte mexida. Poupa até 25 minutos nas rondas em que hoje se repete.
5. **Verificação rápida no início da ronda, antes de mexer em ficheiros, e também no fim quando a ronda só mexe no ecrã.** Poupa cerca de 8 minutos por ronda. Desvantagem: a verificação completa apanha mais coisas, e fica só para as rondas que mexem no reconhecimento das peças.
6. **Não tirar as capturas do ecrã duas vezes** (a bateria de testes já as tira). Poupa 2 a 6 minutos por ronda.
7. **Correr os testes vários ao mesmo tempo** (o computador tem 16 núcleos). A bateria inteira pode passar de cerca de 24 para 5 a 8 minutos. Tem de ser feito com cuidado numa ronda própria, porque alguns testes medem a velocidade e podem falhar com a máquina ocupada.
8. **Uma ronda para corrigir as falhas intermitentes da bateria de testes**, que parecem vir de o Windows ficar sem ligações livres depois de muitos testes seguidos. Poupa uma repetição por ronda, de 2 a 25 minutos.

As 1, 2, 4, 5 e 6 não mexem no programa e, juntas, devem poupar 15 a 35 minutos por ronda.

# 2026-11-30 — F5 parte 2 da GUI nova (Diagnóstico) e preparação da F6

## Porquê

A GUI nova (`/novo/`) ainda mandava para a antiga em quatro sítios: o menu («Diagnóstico (interface completa)» e «Atividade do programa» abriam `/`), o ecrã vazio («Abrir a interface completa»), a linha da pausa («Ver no Diagnóstico») e, por falta de ecrã, a página «Buracos», os Reports, as Suspeitas, a atividade e a ordem da fila de importação (▲/▼). A mudança de saco e a importação de folhas de montadas e de blocos só existiam na linha de comandos. O objetivo era pôr tudo isto na GUI nova e fechar o inventário da F0 com um destino para cada elemento, sem remover a GUI antiga nem mudar a de omissão (isso é a F6, depois do OK do Tiago).

## Decisões

- Plano aprovado: `C:\Users\tiago\.claude\plans\pasted-content-id-069f-agente-modular-thacker-of-12d46b36-450e-474c-8785-c162a12a30e9.md`; plano de execução do implementer: `…-agent-a679adbed39509496.md` (mesma pasta). As propostas da exploração foram todas aceites:
  - «Mudar de saco» move a folha inteira e mostra antes quantas peças mudam (o saco é da folha: invariante «lote da peça = lote do scan»);
  - a inversa repõe os números antigos com `numbers=` (uma renumeração de volta não os repõe quando a folha não era a última do saco);
  - «Mudar de saco» não aparece em peças do legado (sem saco);
  - a importação do legado pelo servidor reconsulta a fila no fim (o CLI não o faz);
  - o desfazer de «Anular» volta a gravar a rejeição original (mesmo tipo de evento, mesma meta; nenhuma ação nova no log);
  - «Reconstruir ativos» só entraria se o servidor já tivesse o caminho: não tem (só no arranque), por isso não há botão.
- (c) A lupa fica como está.
- A importação de montadas/blocos só se testa em cópias; no HANDOFF o Tiago só vê os tipos de folha e a explicação, sem importar.
- Pormenor em `docs/decisoes.md` (2026-11-30).

## Prompt verbatim

---
Repo D:\DEKSTOP\puzzle_piece_finder. Lê e executa até ao fim o plano aprovado em C:\Users\tiago\.claude\plans\pasted-content-id-069f-agente-modular-thacker-of-12d46b36-450e-474c-8785-c162a12a30e9.md (F5 parte 2 da GUI nova e preparação da F6). Segue o CLAUDE.md do projeto (regras de commits, verify, vigilância, .venv, uma árvore = um agente, comunicação com o Tiago). Regra graphify: com graphify-out/graph.json, corre `graphify query "<pergunta>"` antes do primeiro grep/leitura de código; lê ficheiros só nas linhas que o grafo ou uma leitura anterior localizou; `graphify update .` no fim.

Pontos que mandam:
- No início, corre `python -m tools.verify`. Se projects/alpes estiver sujo do uso do Tiago, faz um commit próprio de dados antes do código e diz isso no relatório.
- A importação de montadas/blocos só se testa em cópias, nunca no projeto real. No HANDOFF, o item de teste do Tiago para isto é só «Importar › Mais opções: ver os tipos de folha e a explicação, sem importar», porque as folhas já estão importadas e importar de novo duplicava peças.
- Não removas a GUI antiga e não mudes a GUI de omissão (isso é a F6).
- Faz tudo sem parar para perguntar; as decisões pendentes vão para o fim.

Devolve:
- os commits e os ficheiros alterados (caminhos absolutos);
- os resultados da suite (.venv, com slow), da prova (vê as capturas), do verify e da vigilância no início e no fim;
- a ida e volta do «Mudar de saco»;
- o teste em cópia de montadas/blocos comparado com o CLI;
- o resumo do inventário: quantos elementos estão feitos e quais faltam, com o porquê;
- as decisões pendentes;
- o «Resultado para o Tiago» escrito no ficheiro da ronda.

(Depois do plano: «O modo de plano acabou e o plano está aprovado: podes editar, correr comandos e fazer commits. Executa agora até ao fim o plano aprovado […]. A secção «Achados da exploração» já tem as tuas propostas e todas foram aceites: […] Devolve tudo o que o pedido original pedia.»)
---

## Resultado para o Tiago

**Consegui**
- A interface nova tem agora o seu próprio «Diagnóstico», no menu (três barras), e já não manda para a interface antiga em lado nenhum. A interface antiga continua a funcionar e continua a ser a que abre por omissão.
- No Diagnóstico ficam os números de cada sugestão (de uma peça, pelo saco e número, ou de um lugar, pela linha e coluna), o registo do programa e a fila de importação inteira, os problemas que reportaste, as peças suspeitas e as rejeições. Também lá estão os buracos com as três peças candidatas e o estado do programa. Os números técnicos só aparecem aqui, nunca nos outros ecrãs.
- Nos problemas reportados podes fechar, reabrir, eliminar e restaurar um report, com uma nota. Nas peças suspeitas podes marcar um falso alarme e restaurá-lo.
- Nas rejeições («esta peça não vai neste lugar») podes anular uma, e o programa volta a poder sugeri-la. O contador das sugestões pelo encaixe também está lá, com «Reativar» quando estiverem em pausa.
- Em todas estas ações, «Desfazer» no topo repõe o que estava.
- Na fila de importação há setas para pôr um saco antes de outro, tanto em «Importar scan» como no Diagnóstico.
- «Mudar de saco», no painel de uma peça (solta ou no tabuleiro) em «Mais opções». Como o saco é de cada folha, mudam todas as peças dessa folha. Antes de confirmares, o programa diz quantas são e qual o número novo desta peça. «Desfazer» devolve o saco e os números de antes, mesmo quando a folha estava no meio do saco.
- Em «Importar scan › Mais opções» já se escolhe o tipo de folha: peças soltas, peças já montadas (vista explodida) ou blocos soltos. Nas duas últimas indicas a página e se o programa deve fixar logo no tabuleiro os grupos de que tem a certeza. Experimentei numa cópia do projeto, com uma folha de montadas e uma de blocos: deu exatamente o mesmo que a linha de comandos.

**Não consegui / ficou por fazer**
- Algumas coisas pequenas continuam só na interface antiga e ficam para a mudança final, porque não são precisas para montar:
  - ver no tabuleiro como uma peça candidata encaixa num buraco;
  - os números dos lugares candidatos dos grupos soltos;
  - o menu do botão direito para copiar ou guardar a imagem de uma peça;
  - a lista dos pares de peças soltas que rejeitaste.
- Não importei folhas de montadas nem de blocos no projeto verdadeiro: já estão todas lá, e importá-las outra vez criava peças repetidas.

**Onde verificar**
- `docs/prompts/2026-11-30-f5b-diagnostico.md` (este ficheiro, com o resultado técnico)
- `docs/decisoes.md` (entrada de 2026-11-30)
- `docs/gui/redesenho/F0_INVENTARIO.md` (coluna «GUI nova (2026-11-30)»)
- `docs/HANDOFF.md` («Para o Tiago testar / decidir», item 1)
- `docs/gui/screenshots/2026-11-30/`

**Precisa de ti**
- Experimentar o Diagnóstico, as setas da fila e «Mudar de saco» (com «Desfazer»), e ver os tipos de folha em «Importar › Mais opções» sem importar. A lista passo a passo está no HANDOFF, item 1.
- Dizer se ainda usas alguma coisa que só exista na interface antiga. Depois do teu OK, a interface nova passa a ser a única.
- No «Ajustar posição»: rodar até 15 graus chega, ou às vezes precisas de mais?

## Resultado técnico

**Commits:** `6edaea9` (código, servidor, GUI e testes); o commit de documentação desta ronda vem a seguir. Antes do código, `projects/alpes` estava limpo (`git status` vazio em `bd59977`): não houve commit de dados.

**Ficheiros novos:** `src/diagnostico.py`, `src/web/holes_core.js`, `src/web/novo/diagnostico.js`, `src/web/novo/saco.js`, os ícones Lucide `package`/`chevron-up`/`chevron-down`, e os testes `tests/test_gui_novo_f5b.py`, `tests/test_server_relot.py`, `tests/test_server_rejeicoes.py`, `tests/test_server_ingest_legado.py`, `tests/test_novo_sem_links_antigos.py`.

**Ficheiros alterados:** `src/state.py` (`lote_plan`, `set_lote(numbers=)`), `src/confirm.py` (`relot(numbers=)`, `confirm(redo_reject=)`), `src/import_queue.py` (`tipo`/`pagina_legado`/`auto_anchor`), `src/server.py`, `src/web/holes.js`, `src/web/index.html`, `src/web/novo/{index.html,novo.js,novo.css,importar.js,pecas.js,icons/LEIAME.md}`, `tests/test_gui_novo.py` (o `#m-completa` já não tem `href="/"`), `tools/gui/prova.py`.

**Servidor**
- `GET /api/relot/previsao` e `acao: relot` de `/api/confirm`: `Gui._relot` chama `confirm.relot`. A resposta traz `inversa` com os números antigos e `numeros`.
- `acao: redo_reject`. O `undo_reject` passa a trazer `inversa`.
- `GET /api/rejeicoes`: cache pela versão do log, ordem pela posição no log.
- `POST /api/ingest`: campos `tipo`, `pagina` e `auto_anchor`; o `lote` só é obrigatório nas soltas.
- `Gui._legacy_sheet`, `job_name` e `LEGACY_KINDS`.
- O `/api/fetch` serve o saco e o nº atuais da peça.
- Nenhuma ação nova no log. O `job_added` das soltas fica igual byte a byte.

**Testes**
- Suite `.venv/Scripts/python.exe -m pytest tests/ -m "slow or not slow"`, com o código desta ronda: 1191 passed, 3 failed, 1 skipped, em 27 min. As 3 falhas:
  - `test_montar.py::test_novo_icons_local_and_licensed`: a regex `ico\("…"\)` apanhava `abrirDiagnostico("numeros")`. Corrigido com o nome `abrirDiag`.
  - `test_server_rejeicoes.py::test_lista_anular_e_repor`: duas rejeições no mesmo segundo empatavam na ordem por `t`. Corrigido com a ordem pela posição no log; 4 corridas verdes.
  - `test_gui_novo_f4.py::test_painel_do_grupo_corrigir_recorte_e_algo_esta_errado_em_cada_peca`: timeout de 60 s à espera de `body[data-ready]` com a suite carregada. Sozinho passa; o ficheiro inteiro passa (91 passed com `test_montar.py` e `test_lint.py`). [V] que passa isolado; a causa é carga [NT].
- Depois das correções [V]: `test_gui_novo_f5b.py` (12), `test_novo_sem_links_antigos.py` (2), `test_server_relot.py` (3), `test_server_rejeicoes.py` (3) e `test_server_ingest_legado.py` (2, slow) verdes. A suite completa não voltou a correr depois das duas correções (só os ficheiros afetados).
- Prova `python -m tools.gui.prova`: código 0, 50 capturas (25 ecrãs × 2 larguras, incluindo os novos `reports` → Diagnóstico, `diag_numeros`, `diag_rejeicoes`, `diag_buracos`, `diag_atividade`, `importar_mais` e `mudar_saco`). Sem erros de consola, sem HTTP ≥ 500, sem scroll a 390 px. Vi as capturas; o único ajuste foi o cabeçalho «Passa», que partia a 390 px (`white-space: nowrap`). [V] Cópia em `docs/gui/screenshots/2026-11-30/`.
- `tools.verify`, sempre com vigilância 40/40/40:
  - início, completo: código 0;
  - fim, completo, antes dos commits: código 0;
  - `--rapido` no pre-commit: código 0.
  - `projects/alpes` não foi escrito.
- `graphify update .` feito.

**Ida e volta do «Mudar de saco»** [V] (`tests/test_server_relot.py::test_relot_ida_e_volta`)
- Projeto sintético: S0001 no saco 3 (nº 1–3), S0002 e S0003 no saco 3 (nº 4–7), S0004 no saco 4 (nº 1).
- S0002 (nº 4, 5) vai para o saco 4 com os nº 2 e 3; a previsão é igual ao resultado.
- Voltar por renumeração daria os nº 8 e 9.
- A inversa repõe os nº 4 e 5: o `(lote, n_no_lote)` de todas as peças é igual ao de antes, `replay(log)` é igual ao modelo e as invariantes estão OK.
- Pela GUI (`test_gui_novo_f5b.py::test_mudar_de_saco_e_desfazer`, 1366 e 390 px com toque): igual, e também na peça no lugar (`test_mudar_de_saco_na_peca_no_lugar`).

**Montadas e blocos em cópia, comparados com o CLI** [V] (`tests/test_server_ingest_legado.py`, projetos novos em pasta temporária com o perfil real; o teste recusa `projects/alpes`)
- `montado_p01`: 43 peças, 7 grupos, 3 fixados.
- `blocos_p01`: 28 peças, 11 grupos, 0 fixados.
- Pelo CLI e pela fila do servidor saem iguais: peças (id, scan, índice, classe, estado, célula, grupo, `same_as`), contornos, grupos (`to_dict`: células locais, candidatos, notas, âncora), scans e tabuleiro.
- Com `auto_anchor` desligado nenhum grupo fica fixado, igual ao CLI com `--no-auto-anchor`.
- A mesma página outra vez: trabalho `falhado` com «já importada» e 0 eventos novos.
- Validação: tipo inválido, página inválida e soltas sem saco dão 400.

**Inventário** (`docs/gui/redesenho/F0_INVENTARIO.md`): 141 linhas; 127 sem falta e 14 com uma parte em falta, com o porquê:
- T10: R####, S#### e «buracos» na lupa (decisão c);
- B13, VB26 e H3: a pré-visualização do encaixe no tabuleiro (camada própria, moderado);
- VB14: o chip «conflito: gémea diz»;
- ME1 e ME2: filtro e confiança da lista dos grupos;
- ME5 e ME9: números dos candidatos e notas da ingestão dos grupos;
- RP2: miniaturas dos reports;
- RJ1: pares rejeitados (não estão em `model.rejections`);
- X5: menu do botão direito PNG;
- ED11: RMS da gémea;
- SV3: «É aqui», da F6.
- Feito nesta ronda por ser pequeno: «Sugestões não mostradas», gémea e vizinhas do lugar, legenda completa, gestos e teclas, nota dos ficheiros, histórico dos reports, linhas por lado dos buracos, «Limpar a vista».

**Decisões pendentes (técnicas)**
1. As 14 faltas do inventário: fazer na F6 ou deixar na interface antiga até ela sair. Proposta: a pré-visualização do encaixe e os números dos grupos antes da F6; o menu PNG só se o Tiago o usar.
2. Os pares rejeitados não aparecem nas rejeições: juntar à lista um `pair_rejected` → `pair_unrejected` (o caminho já existe)?
3. O `test_gui_novo_f4.py` falhou uma vez por timeout de 60 s na suite completa; subir o timeout do `body[data-ready]` nesse ficheiro?
4. O «Mudar de saco» numa folha do legado está escondido e o servidor recusa-o; dar um saco a folhas do legado não está previsto.

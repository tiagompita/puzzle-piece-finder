# 2026-12-15 — Diagnóstico reorganizado

## Porquê
O Tiago achou o Diagnóstico desorganizado: secções de rondas antigas («Não encaixa» que deste, Validar juntas, Validar recortes, Escolher recortes) à mistura com as do dia a dia.

## Decisões
- Levantamento pelos registos do PC: Validar juntas 1 resposta (2026-12-06); Validar recortes 25 respostas (2026-12-10/11); Escolher recortes 170 votos (último 2026-12-15 03:08); «Não encaixa» anulado 4 vezes, o último a 2026-12-02.
- Três blocos: «Precisa de ti» (reports, suspeitas, escolher recortes), «Consultar» (procurar peça ou lugar, buracos, atividade), «Manutenção» (+ «Não encaixa» que deste fechado lá dentro; `abrirDiag("rejeicoes")` abre-o).
- Saem do ecrã e do servidor: Validar juntas e Validar recortes (GUI `validacao.js`/`recortes_val.js`, endpoints `/api/validacao_juntas*` e `/api/validacao_recortes*`, os testes deles). Ficam `src/validacao.py` e `src/validacao_recortes.py` (usados por `src/recortes_voto.py`) e os ficheiros de respostas do projeto.
- «Escolher recortes» fica sempre visível (pedido da thread da sombra: o Tiago também o usa para ver uma peça nas várias versões); `src/recortes_voto.py` e `src/recorte_aprendido.py` não mudam.

## Prompt verbatim
«Há coisas no diagnóstico que já não são dadas há algum tempo. Vou dar um exemplo. Não encaixa que deste, validar juntas, validar recortes, escolher recortes. Isto tudo foi com base em certas sessões, certo? Ou isto sai daqui, ou fica adaptado para algo mais bem organizado. O diagnóstico está um pouco desorganizado. Talvez a melhor maneira ou a melhor solução para isto seria reorganizar a janela do diagnóstico.»

## Resultado para o Tiago
**Consegui:** o Diagnóstico tem três blocos: «Precisa de ti», «Consultar» e «Manutenção». «Não encaixa» que deste está dentro de Manutenção. «Validar juntas» e «Validar recortes» saíram; as respostas que deste continuam guardadas.
**Onde verificar:** `src/web/novo/diagnostico.js` (DG_GRUPOS, dgManutencao), `docs/FUNCIONALIDADES.md`, `docs/HANDOFF.md`.

## Resultado técnico
- Testes da área no contentor (Linux, Playwright): test_gui_novo_f5b, f6, suspeitas, recortes_voto, test_server_rejeicoes, test_validacao, test_recortes_voto, test_server: 104 passed [V]; test_lint, test_validacao_analise, test_novo_sem_links_antigos, test_gui_novo_previsoes: 34 passed [V].
- Suite completa e `tools.verify` não correram no contentor (sem pieces/overlays: o verify dá código 2 aqui) [NT]; prova da GUI (`tools.gui.prova`) adaptada (diag_juntas → diag_votos, diag_rejeicoes abre dentro de Manutenção), não corrida aqui [NT].
- Removidos: src/web/novo/validacao.js, recortes_val.js; endpoints /api/validacao_juntas*, /api/validacao_recortes*; tests test_gui_novo_validacao, test_gui_novo_recortes_val, test_server_validacao, test_validacao_recortes (só endpoints). CSS vj-/vr- fica (recortes_voto.js usa essas classes).

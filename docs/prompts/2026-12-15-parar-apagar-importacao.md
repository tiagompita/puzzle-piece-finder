# 2026-12-15 — Parar e apagar uma importação

## Porquê

O Tiago perguntou como cancelar uma importação ou apagá-la por completo. Só existia «Cancelar» para uma importação ainda
na fila; uma a correr não parava, e apagar só peça a peça («Não é uma peça / está repetida»). Pior: uma folha já
importada é reconhecida e ignorada, por isso pôr as peças de lado e importar de novo não fazia entrar nada.

## Decisões

- O Tiago aprovou «Parar» e «Apagar esta importação» como propostos; não apagar nenhum saco agora.
- «Apagar» não apaga ficheiros do disco: põe as peças de lado (o registo nunca apaga nada) e a folha deixa de contar como
  importada; desfazível («Desfazer» do aviso, ou «Repor» na linha).
- Recusado com peças no tabuleiro ou num grupo («tira-as primeiro»): não se tira nada do tabuleiro às escondidas.
- «Parar» pára no fim da folha em que vai (a segmentação de uma folha não se interrompe a meio); as folhas feitas ficam.

## Prompt verbatim

> Como cancelo uma importaçao ou apago a importaçao por completo?
>
> Avança, nao quero que apagues nenhum saco de momento

## Resultado para o Tiago

**Consegui**
- Na fila de importação, uma importação a correr tem agora «Parar»: acaba a folha em que vai e pára; as folhas já feitas
  ficam, e «Continuar» acaba o resto.
- Uma importação acabada (ou parada) tem «Apagar»: pergunta na própria linha quantas peças vai pôr de lado, e depois
  aparece «Desfazer». Na linha ficam «Repor» e «Importar de novo» (as mesmas folhas voltam a entrar).
- Se alguma peça dessa importação já estiver no tabuleiro ou num grupo, não apaga e diz para a tirares primeiro.

**Não consegui / ficou por fazer**
- Os ficheiros não saem do disco (de propósito: assim dá para desfazer).
- Só se apaga a partir da fila (Importar, ou Diagnóstico › Atividade para as mais antigas); importações feitas antes da
  fila existir não têm linha.

**Onde verificar**
- `src/state.py` (`remove_scans`, `restore_scans`), `src/import_queue.py`, `src/server.py` (`_apagar_importacao`,
  `_job_scans`, `_run_job`), `src/web/novo/importar.js`; testes `tests/test_apagar_importacao.py`,
  `tests/test_server_apagar_importacao.py`, `tests/test_gui_novo_apagar_importacao.py`.

## Resultado técnico

- Estado: ações novas `scan_removed {scan, pieces, antes}` e `scan_restored {scan, pieces, desfaz}` (checkouts antigos
  deixam de ler um log que as tenha, mesmo preço de `piece_rescanned`). `remove_scans` = `piece_discarded` (razão
  `importacao_apagada`, com `scan`) por peça viva + `scan_removed`; o `antes` guarda estado, célula e falsos alarmes
  para o `restore_scans` não refazer o replay por peça. `scan_by_sha256` ignora folhas `removida`; `restore_scans`
  recusa se a mesma folha voltou a ser importada. `undiscard` partilha `_undiscard_target`.
- Fila: eventos `job_stop_requested` e `job_stopped` (fica `cancelado` com `parado`); `recover` acaba como parado um
  trabalho com «Parar» pedido antes de um reinício; `retry(concluido=True)` só quando as folhas do trabalho foram
  apagadas («Importar de novo»).
- Servidor: `POST /api/import_queue/{id}/parar`; `POST /api/confirm` `acao: apagar_importacao | repor_importacao`
  {job} ou {scans}, com `inversa`, reconsulta incremental das peças; `queue_json` junta `scans`/`apagada`/`n_vivas`;
  `proximo_saco` ignora folhas apagadas.
- GUI: botões «Parar» (ícone Lucide `square`), «Apagar» (`trash`, confirmação na linha), «Repor», «Importar de novo»,
  «Continuar».
- Testes: 4 de estado, 3 de servidor, 1 Playwright; área (fila, ingest, estado, peças, F3, F5b, ajustes) verde [V].
  Verify não corre no contentor (sem `pieces/` do projeto real) [NT].

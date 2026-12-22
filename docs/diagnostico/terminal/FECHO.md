# Terminal do servidor: «Exception in callback … ConnectionResetError [WinError 10054]» (2026-12-03)

## Sintoma
O terminal de `python -m src.interface.server` mostrou várias vezes «Exception in callback … ConnectionResetError: [WinError 10054]
Foi forçado o fecho de uma ligação existente pelo anfitrião remoto». O registo de atividade não os tinha. Não há texto do
terminal guardado.

## Causa
- O traceback tem a forma do `ProactorEventLoop` do Windows (o `asyncio` por omissão, e o que o uvicorn 0.54 usa em
  `win32`): `_ProactorBasePipeTransport._call_connection_lost` chama `self._sock.shutdown(socket.SHUT_RDWR)` num `finally`,
  sem `except`; se o par já repôs a ligação (telemóvel que sai do Wi-Fi, separador fechado com dados a caminho) o
  `shutdown` levanta `ConnectionResetError` [WinError 10054] dentro de um *callback*, que o `asyncio` imprime em
  «Exception in callback …» através do logger `asyncio` (stderr, sem passar pelo registo de atividade).
- Código lido em `Lib/asyncio/proactor_events.py` da 3.12.6 (a do `.venv`) [V].
- **Reproduzido por injeção, não por um par real [V a injeção / NT o gatilho natural]:** com `socket.socket.shutdown` a
  levantar `ConnectionResetError(10054, …)` a partir de uma função compilada com o nome de ficheiro de
  `proactor_events.py`, uma ligação aberta e fechada ao `/api/status` produz no logger `asyncio` exatamente o registo
  «Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)» com o traceback
  `events.py _run → proactor_events.py _call_connection_lost → shutdown` e `ConnectionResetError` com errno 10054
  (`tests/test_server_ligacao_fechada.py::test_control_default_handler_prints_the_traceback`).
- **Não reproduzido com um cliente real:** servidor real (`serve`, `Gui` sobre o projeto sintético de
  `tests/test_consistency.py`, Windows, 3.12.6), clientes com `SO_LINGER 0` (RST) sobre `/api/events` com eventos a
  sair a 50 Hz, sobre `/api/status` em keep-alive, 30 SSE em simultâneo reiniciados de uma vez e `/api/board.jpg` a
  meio da transferência, 4 corridas: stderr vazio. Em `asyncio` puro (servidor com `pause_reading` + `close` tardio e com
  20 MB por escrever, cliente a repor a ligação) também 0 exceções. O que faz o `shutdown` falhar no telemóvel (RST a
  chegar numa fase precisa do fecho) não está identificado: **[NT] telemóvel real**. Também não se confirmou se o
  keep-alive de 75 s tem papel; só se sabe que mais tempo de ligação ociosa dá mais oportunidades de a ligação ser
  reposta pelo par antes de o servidor a fechar (hipótese, **[NT]**).

## Correção (`src/interface/server.py`)
- `ClientClosed`: *handler* de exceções de *callbacks* do loop (`loop.set_exception_handler`). Só apanha
  `ConnectionResetError` / `ConnectionAbortedError` / `BrokenPipeError` cuja última frame do traceback é do pacote
  `asyncio`; escreve uma linha calma, nível info, no registo de atividade (tipo `servidor`): «ligação fechada pelo
  telemóvel/browser», a primeira logo e depois no máximo uma por 60 s (`CLIENT_CLOSE_LOG_EVERY_S`) com a contagem do que
  saltou. Tudo o resto vai para `loop.default_exception_handler` (traceback como antes).
- `make_server(app, gui, host, port)` (extraído de `serve`, que o chama): o `uvicorn.Server` com o Ctrl+C de sempre e o
  `serve()` assíncrono a instalar o handler no loop em que corre. `serve()` mantém o comportamento.
- Não houve mudanças em `src/projeto/activity.py` (a linha usa `activity.get("servidor")`; sem `setup` fica em silêncio, como
  o resto).

## Teste (`tests/test_server_ligacao_fechada.py`, 5 testes, sem esperas fixas: `threading.Event` e condições)
1. Controlo: servidor uvicorn simples + `shutdown` a falhar com 10054 → o traceback chega ao logger `asyncio`.
2. Com `make_server`: a mesma injeção dá uma linha `ppf.servidor` em info e nenhum «Exception in callback» no logger
   `asyncio`; `client_closed.total ≥ 1`.
3. Uma exceção verdadeira num *callback* (`RuntimeError`) e um `ConnectionResetError` levantado por código da aplicação
   (frame fora do `asyncio`) continuam a aparecer com traceback; o contador não sobe.
4. `matches` rejeita outros tipos, ausência de exceção e resets levantados fora do `asyncio`.
5. Limite de uma linha por 60 s, com a contagem («3 desde a última linha»), relógio falso.

## Limites
- A injeção usa um nome de ficheiro de `asyncio` para a função falsa: simula a frame interior de um `shutdown` em C.
- Se no telemóvel o traceback vier de outro sítio (ex.: `_loop_writing`, `accept`), o filtro cobre-o desde que a última
  frame seja do `asyncio` e o tipo seja um dos três; senão continua a aparecer. **[NT]** no telemóvel real: se voltar a
  aparecer um traceback, guardar o texto em `docs/diagnostico/terminal-AAAA-MM-DD.txt`.

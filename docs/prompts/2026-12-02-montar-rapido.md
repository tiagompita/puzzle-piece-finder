# 2026-12-02 — «Encaixa» rápido e sem cliques perdidos (frente B)

## Porquê

No registo do servidor de 2026-12-02 (`projects/alpes/logs/servidor-20261202.log`) há 212 «pedido lento GET /api/montar»,
mediana ≈ 9 s, máx. ≈ 15 s, quase sempre aos pares (ou a três). O «Encaixa» só é instantâneo quando o estado
especulativo (`src/especular.py`) já está pronto; senão o Tiago espera ≈ 10 s, o clique seguinte perde-se, e às vezes
o browser (Brave no iPhone, por LAN) diz «load fail» sem erro no servidor. Os erros `window.ethereum…` e «Script error.»
vêm da carteira do Brave e enchem o registo.

## Decisões

Critérios fixados ANTES de medir (commitados antes de qualquer medição; não se ajustam depois):

- **C1 cliques nunca perdidos:** numa cópia do projeto, Playwright (Chromium), 50 pares de «Encaixa» seguidos com
  < 2 s entre os dois cliques a 1366 × 768 e 10 pares a 390 × 844: cada clique dá exatamente um evento
  `hole_confirmed` no log da cópia, pela ordem dos cliques (0 perdidos, 0 a mais, 0 trocados). Cada clique tem
  retorno visual em ≤ 150 ms (o cartão marca «registado»).
- **C2 respostas iguais:** `GET /api/montar` com as mudanças é igual campo a campo à resposta calculada pelo caminho
  antigo (`Gui.montar_json` sem cache) em ≥ 20 estados seguidos de uma cópia (escritas «Encaixa» / «Não encaixa»
  alternadas, com e sem saco) e em pedidos concorrentes; guião `tools/diagnostico/gui/montar_iguais.py`.
- **C3 nenhum pedido duplicado:** depois de um «Encaixa» num só browser, até o cartão seguinte estar no ecrã e o
  servidor sossegar, no máximo 1 `GET /api/montar`, 1 `GET /api/board` e 1 `GET /api/ghosts` por escrita (contados
  no servidor de teste); e no servidor, pedidos `GET /api/montar` iguais em simultâneo calculam uma só vez.
- **C4 tempos (antes/depois, mesma cópia, mesma máquina, sem outro trabalho):**
  clique «Encaixa» → cartão seguinte no ecrã, com especulativo pronto: ≤ 0,3 s (mediana);
  sem especulativo pronto: mediana ≤ 3,0 s;
  `GET /api/montar` repetido na mesma versão (quente): mediana ≤ 0,1 s.
  Mede-se também o `GET /api/montar` decomposto por passo (antes), sem critério.
- **C5 rede:** um pedido de escrita que falha por rede repete-se sozinho e grava uma só vez (o servidor reconhece
  a repetição pelo identificador do pedido); se falhar de vez, o cartão diz-o em palavras simples, nunca «load fail»
  nem «Failed to fetch».
- **C6 «load fail»:** reproduzir em WebKit (Playwright) e dizer a causa.

## Prompt verbatim

> Agente: implementer. Skills: systematic-debugging, verification-before-completion. Frente B de uma ronda com 4
> frentes em paralelo: «Encaixa» rápido e sem cliques perdidos.
>
> (…onde trabalhar, ler primeiro, regras comuns: ver o prompt do gestor da ronda de 2026-12-02…)
>
> ## A frente B
> Evidência (`D:\DEKSTOP\puzzle_piece_finder\projects\alpes\logs\servidor-20261202.log`): 212 «pedido lento GET
> /api/montar» hoje, mediana ≈ 9 s, máx. ≈ 15 s, quase sempre aos pares. O «Encaixa» só é instantâneo quando o estado
> especulativo (src/especular.py) já está pronto; senão o Tiago espera ≈ 10 s, não consegue registar o clique seguinte,
> e às vezes o browser dá «load fail» (Brave em iPhone, por LAN; o servidor não registou erro). Os erros cliente
> `window.ethereum…` e «Script error.» são da carteira do Brave: filtrar do registo.
> Fazer:
> 1. Medir antes (cópia, servidor de teste, critérios commitados antes): clique «Encaixa» → cartão seguinte, com e sem
>    especulativo pronto; /api/montar decomposto por passo; origem dos pedidos duplicados.
> 2. Causa dos ≈ 10 s e dos duplicados (systematic-debugging); corrigir sem mudar a resposta (igual campo a campo,
>    guião como os `tools/diagnostico/gui/*_iguais.py`).
> 3. Cliques nunca perdidos: o clique em «Encaixa»/«Não encaixa» fica registado no momento (retorno visual imediato),
>    entra numa fila no browser aplicada por ordem, o cartão seguinte aparece logo que exista; dois «Encaixa» seguidos
>    em < 2 s ficam ambos gravados, por ordem, desfazíveis um a um. Pedido falhado por rede repete-se sozinho
>    (idempotente no servidor); se falhar de vez, o cartão diz-o em palavras simples, nunca «load fail».
> 4. Reproduzir o «load fail» e dizer a causa.
> Critérios mínimos (valores fixados antes): 0 cliques perdidos em 50 pares rápidos numa cópia; respostas do
> /api/montar iguais; nenhum pedido duplicado; tempos antes/depois. Playwright também a 390 × 844.
> Ficheiro da ronda: `docs/prompts/2026-12-02-montar-rapido.md` (…). Deixa lá uma secção vazia «Frente D (telemóvel,
> cartão do Montar)» para o helper preencher.

## Resultado para o Tiago

**Consegui**
- Carregar em «Encaixa» (ou «Não encaixa», «Colocar aqui») muda o cartão no mesmo instante: ou já aparece a peça seguinte, ou o cartão diz «Registado» com «A preparar a próxima peça…» até ela chegar. Nenhum clique se perde: duas peças seguidas ficam as duas gravadas, pela ordem, e desfazem-se uma de cada vez.
- A peça seguinte chega muito mais depressa: quando o programa já a tinha preparado aparece logo; quando não, em cerca de 1 a 3 segundos (antes podia passar dos 6, e no teu telemóvel dos 10).
- O «load fail» do iPhone tem causa encontrada (o computador fechava a ligação parada ao fim de 5 segundos e o telemóvel mandava o clique por ela). O computador passou a manter a ligação aberta muito mais tempo, o telemóvel tenta outra vez sozinho e o computador nunca grava o mesmo clique duas vezes. Se mesmo assim não conseguir, o cartão diz «Não ficou gravado… Sem ligação ao computador» com «Tentar de novo».
- Dois toques muito rápidos no mesmo sítio contam como um (para um toque duplo sem querer não pôr também a peça seguinte).
- Os avisos da carteira do Brave deixaram de encher o registo.

**Não consegui / ficou por fazer**
- Não testei num iPhone a sério nem no Brave: o «load fail» foi reproduzido no simulador do Safari no computador.
- Quando o programa não preparou a peça seguinte, a lista ainda é pedida duas vezes (a segunda quando as sugestões acabam de ser recalculadas); é preciso, mas não é instantâneo.

**Onde verificar**
- `docs/prompts/2026-12-02-montar-rapido.md` (este ficheiro, «Resultado técnico»)
- `docs/decisoes.md` (entrada de 2026-12-02, «Encaixa» rápido)
- `docs/HANDOFF.md` (item novo em «Para o Tiago testar / decidir»)
- `src/server.py`, `src/web/core.js`, `src/web/novo/novo.js`
- `tests/test_montar_rapido.py`, `tests/test_gui_novo_fila.py`
- `tools/diagnostico/gui/montar_rapido.py`, `tools/diagnostico/gui/montar_iguais.py`

## Resultado técnico

**Commits:** `f510dc1` critérios antes de medir; `7a78889` guiões de medição; `547426f` a correção (servidor + browser + testes); `13a3d9b` guarda do toque duplo só entre dois cliques seguidos (saltar, motivo e desfazer reiniciam), `--frio` no guião, documentação; o commit seguinte só fecha esta secção.

**Causa dos ≈ 10 s [V]** (systematic-debugging; perfis em processo numa cópia do estado de 2026-12-02 01:36, `base_0136` = log real cortado em 3 389 201 B + `src.query`): o `GET /api/montar` custa 0,1 s numa versão já vista, mas o 1.º depois de uma escrita ≈ 1,4 s de CPU (`alta_json` × 5 regras com os contadores, `fetch.json`, `grupo_cards` com `likely_place`/`rotation_check` dos grupos soltos) e cada pedido calculava-o de novo. Cada página pedia-o 2 vezes por escrita (recarga do `board_changed` + 350 ms depois o `holes_changed` especulativo; uma 3.ª pelo `afterWrite` se o POST respondesse > 2 s depois do SSE), em paralelo com `/api/board`, `/api/ghosts`, as previsões (o `_prev_schedule` arranca logo quando o ranking é reaproveitado), as suspeitas e a especulação do cartão novo, tudo no mesmo GIL. No registo do Tiago os pedidos vêm a 3–4 (PC + iPhone abertos) → ≈ 10 s.

**Origem dos pedidos duplicados [V]:** por escrita e por página: `reloadNow(v)` do `board_changed` + `scheduleReload` do `holes_changed` (o ranking reaproveitado sai no mesmo instante) + `reloadNow(null)` do `afterWrite` quando a resposta do POST chegava > 2 s depois do SSE. Pilhas JS registadas pelo guião (`pilhas_montar`).

**Causa dos cliques perdidos [V]:** `act()` mantinha `S.busy` até a recarga acabar; o cartão especulativo aparecia com botões de ar ativo e `doEncaixa` saía em silêncio. Antes: 10/10 pares com o 2.º clique perdido.

**Causa do «load fail» [V reproduzido; o gatilho no iPhone NT]:** `timeout_keep_alive` do uvicorn = 5 s; o WebKit manda o POST numa ligação parada no instante em que o servidor a fecha → `TypeError: Load failed`, o pedido não chega (nada no registo). Playwright WebKit + proxy de 40 ms: 6/21 POSTs a 4,90–4,95 s de pausa falham; Chromium 0/21; 78/84 POSTs chegaram ao servidor. Ligação fechada sem resposta: «Load failed» (WebKit) / «Failed to fetch» (Chromium). Guiões em `%TEMP%\ppf_b\scripts\loadfail2.py` (fora do repositório).

**Correções:** ver `docs/decisoes.md` 2026-12-02 (Montar uma vez por estado + semeado pelo especulativo; `versao` na resposta das escritas; fila de cliques no browser com guarda de toque duplo 350 ms; `api()` com repetição e `X-Pedido`; middleware `Idempotent` (só respostas < 400); `KEEP_ALIVE_S` 75; `cli_err_alheio`). `/api/status.montar` conta calculadas / cache / partilhadas / semeadas.

**Medições** (mesma máquina, cópia `base_0136`, servidor de teste noutra porta, Chromium 1366 × 768; antes = export de `fb824b2`, depois = `547426f`; `tools/diagnostico/gui/montar_rapido.py`):

| | antes | depois |
|---|---|---|
| clique → cartão seguinte no ecrã, com especulativo (mediana, 5) | 2,2 ms (botões mortos até à recarga) | 2,3 ms (botões vivos) |
| idem, sem especulativo no browser (o servidor tinha-o) | 6 297 ms (5 474–6 598) | 979 ms (873–1 132) |
| idem, sem especulativo em lado nenhum (`--frio`) | 2 721 ms (2 695–2 999) | 2 741 ms (2 663–2 812) |
| `GET /api/montar` por escrita (browser) | 2 | 1 (2 no `--frio`: o 2.º quando o ranking novo acaba) |
| duração de cada `/api/montar` depois de uma escrita (mediana) | 3,0 s com / 5,3 s sem | 0,14 s (uma de 3,7 s numa mudança de saco) |
| `/api/board` e `/api/ghosts` por escrita | 1 e 1 | 1 e 1 |
| `GET /api/montar` repetido na mesma versão (mediana de 20) | 0,088 s | 0,002 s |
| pares «Encaixa» < 2 s | 10/10 com o 2.º perdido | 0 perdidos |

**Critérios:**
- C1 [V]: 60 pares a 1366 × 768 (50 na `base_0136`, que são 5 corridas da mesma sequência de 10 pares, determinística; 10 na `base_1218`, 9 rápidos e 1 sem 2.º cartão de buraco) + 10 a 390 × 844: 0 perdidos, 0 a mais, todos pela ordem; 2.º clique 0,46–0,47 s depois do 1.º (o guião espera 0,45 s: < 350 ms seria um toque duplo); retorno visual ≤ 9,5 ms (máx.). Desfazer um a um: `tests/test_gui_novo_fila.py` (1366 e 390).
- C2 [V]: `montar_iguais.py` na `base_1201` (log real cortado antes de 2026-12-01 00:00): 20 estados seguidos, 0 diferenças campo a campo (versão incluída), 10 deles com a resposta semeada pelo especulativo, cada estado logo depois da escrita e depois do ranking, com e sem saco, mais 4 pedidos concorrentes; também 18 estados na `base_0136` e 16 na `base_1218` (aí os cartões de buraco acabaram antes de 20), 0 diferenças.
- C3: 1 `/api/montar`, 1 `/api/board`, 1 `/api/ghosts` por escrita com e sem especulativo no browser [V]; no `--frio` 2 `/api/montar` [F no critério literal: o 2.º traz o ranking novo, não é repetido]; contados no browser (o único cliente), não no servidor como estava escrito; no servidor 6 pedidos iguais em simultâneo → 1 cálculo e 5 partilhados (`tests/test_montar_rapido.py`) [V].
- C4 [V]: com especulativo 2,3 ms (≤ 0,3 s); sem especulativo 0,98 s, sem em lado nenhum 2,74 s (≤ 3,0 s); quente 0,002 s (≤ 0,1 s).
- C5 [V]: `tests/test_gui_novo_fila.py`: 1.ª tentativa cortada → repetida com o mesmo `X-Pedido`, 1 evento; cortada sempre → «Sem ligação ao computador: não ficou gravado…», nenhum «Load failed/Failed to fetch/TypeError» no ecrã, «Tentar de novo» grava 1 vez; `tests/test_montar_rapido.py`: repetição devolve a mesma resposta sem escrever, recusa (409) não fica guardada, 2 pedidos iguais em simultâneo correm 1 vez. WebKit de ponta a ponta [NT].
- C6 [V]: reproduzido (acima).

**Testes:** área (`tests/test_gui_novo*.py tests/test_server*.py tests/test_especular.py tests/test_gui_detalhe_prioridade.py tests/test_montar_rapido.py tests/test_montar.py`): 501 passaram, 1 falhou (`test_gui_novo_saco.py::test_encaixa_segue_o_mesmo_saco_sem_especulacao`: o `S.busy` não contava as ações gravadas à espera da recarga; corrigido) e depois saco + fila + especular + gui_novo + rodar + f2f + ajustes: 55 passaram; a repetição da área inteira deu 501 passaram e 1 falhou (`test_gui_novo.py::test_nao_encaixa_reason_and_ctrl_z`: o teste faz «Não encaixa» → motivo → Ctrl+Z → S → N em < 350 ms e a guarda do toque duplo engolia o N; corrigido em `13a3d9b`: saltar, motivo e desfazer reiniciam a guarda), depois `test_gui_novo.py` + `test_gui_novo_fila.py` 25 passaram e `test_gui_novo.py` + saco + especular 22 passaram 2 vezes seguidas. Suite completa e prova da GUI: não corridas (o gestor faz no fim).

**Verify:** início `--rapido` exit 0 (depois de duas tentativas sem efeito: exit 2 com o Python do checkout principal, exit 6 porque eu fiz um commit a meio da corrida); o pre-commit do `547426f` exit 6 na 1.ª tentativa (o `projects/alpes` do worktree não tem `pieces/` nem `overlays/`, ignorados pelo git) e exit 0 depois de copiar essas duas pastas do checkout principal para o worktree (cópia, só leitura do principal; o log do worktree é igual byte a byte ao real); fim: o pre-commit do `13a3d9b` (o código final) `--rapido` exit 0 em 240 s. Junção `.venv` → `D:\DEKSTOP\puzzle_piece_finder\.venv` no worktree (como nos outros worktrees; ignorada pelo git).

**Projeto real:** `log.jsonl` 3 697 381 B, sha1 `fee49233df18ab35891e86ff59a3436abc0a4c00` no início e no fim (igual); nada escrito em `D:\DEKSTOP\puzzle_piece_finder\projects\alpes` nem `images\`.

**Decisões pendentes (técnicas):**
- O 1.º `/api/montar` depois de uma escrita sem especulativo custa ≈ 1,4–1,9 s (contadores das regras, cartões de grupo): dá para guardar por conteúdo em vez de por versão; não feito.
- As previsões arrancam logo depois de uma escrita com ranking reaproveitado e competem com a recarga e com a especulação do cartão seguinte; dar-lhes prioridade mais baixa do que a especulação não foi feito.
- A semente do Montar só serve quando o saco pedido na recarga é o do especulativo; numa mudança de saco calcula-se (3,7 s medido uma vez).
- `KEEP_ALIVE_S` 75 s não foi medido num iPhone; a repetição com `X-Pedido` cobre o resto.

## Frente D (telemóvel, cartão do Montar)


**Consegui.** No telemóvel o «localizar» deixou de estar escondido na faixa: fica à esquerda da seta ▲, na mesma linha; no cartão aberto fica logo por baixo da seta ▼, encostado, na mesma coluna à direita, sem altura vazia a mais. Há um só «localizar» por cartão (no telemóvel o da linha do lugar sai e entra na coluna da seta; no PC fica onde estava).

**Resultado técnico.** Commit `3504cb2`. `botaoMais(cur, loc)` (`novo.js`) devolve, só com `TEL_MQ`, uma `div.tel-col` com a seta e o localizar; `grupos.js` (cartão de grupo) igual. CSS: na faixa `.tel-col` é `display: contents` e a grelha ganha a coluna/área `loc` (4 colunas, nas variantes guardar, rotação ambígua e ≤ 380 px); aberto é uma coluna flex. DOM do PC inalterado: `tests/data/telemovel_pc_1366.json` não foi regenerada e os 5 testes `test_pc_igual_*` passam. Testes novos em `tests/test_gui_novo_telemovel.py`: `test_localizar_ao_lado_da_seta_na_faixa_e_por_baixo_no_cartao_aberto` (390×844 e 360×740: mesma linha, à esquerda e encostado; aberto: por baixo e alinhado à direita; um só) e `test_localizar_no_pc_fica_na_linha_do_lugar` (1366×768). `tests/test_gui_novo*.py tests/test_server*.py`: 462 passed, 1 failed: `test_gui_novo_f4.py::test_arrastar_com_um_dedo_o_grupo_escolhido_cdp` (falha igual no HEAD sem as minhas alterações, `vb` muda no pan; não é desta frente). Verify `--rapido` do pre-commit: código 0. O verify do início não valeu (código 6: lancei-o em fundo e editei durante a corrida).

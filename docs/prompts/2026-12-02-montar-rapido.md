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

(por preencher no fim da frente B)

## Resultado técnico

(por preencher no fim da frente B)

## Frente D (telemóvel, cartão do Montar)


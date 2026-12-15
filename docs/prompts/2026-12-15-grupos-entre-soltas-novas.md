# 2026-12-15 — grupos entre peças soltas novas (saco amarelo)

## Porquê

O Tiago vai digitalizar sacos novos separados por tom (escuras, verdes, amarelas). O saco amarelo (> 200 peças) é sobretudo folhagem amarela do vale, em casas sem vizinhas montadas: espera que só 1 a 10 de 50 peças encaixem no tabuleiro. O valor está em juntar soltas com soltas. Pergunta: o programa já o faz? Se não, preparar antes de ele digitalizar, medir às cegas e dizer se começa com 50 peças ou com o saco inteiro.

## Decisões

- Não existia no produto (só um guião de 2026-11-10 corrido uma vez). Feito como propostas «Peças soltas que encaixam entre si» em «Grupos soltos», pelo caminho das propostas F4b (`tenho`/`diferente`/`nao_tenho`), num módulo novo `src/soltas.py` que só lê `src/fit.py` (nada mudou no molde nem na calibração; combinado com a thread «Atenuar a sombra do scanner em baixo», dona do corte aprendido).
- Regra: custo ≤ 0,8, margem ≥ 1,1, máximo 8 peças por proposta (constantes do módulo; fora do `puzzle.json` para não mudar a chave das caches do encaixe).
- Recomendação ao Tiago: o saco amarelo inteiro aos poucos, não só 50.

## Prompt verbatim

Do coordenador (nota): «Contexto: o Tiago vai digitalizar sacos novos (11, 12 e 13) separados por tom: escuras, verdes e amarelas. O saco amarelo tem mais de 200 peças, sobretudo folhagem amarela em zonas do tabuleiro ainda sem vizinhas. Sugeri começar com 50 peças só do saco amarelo, para haver vizinhas entre elas. Ele espera que só 1 a 10 dessas peças encaixem no tabuleiro atual. Por isso o valor está em o programa ajudar a formar grupos só com peças soltas (solta com solta), que depois entram no tabuleiro quando chegarem as vizinhas. Primeiro passo: confirmar no código e com dados se o programa hoje sugere encaixes entre duas peças soltas que ainda não têm lugar, e não só peça→tabuleiro ou grupo do legado→tabuleiro. […] Se não existir, ou for fraco, prepara isso antes de ele digitalizar. Mede às cegas com as ligações entre peças já colocadas […] usando o corte aprendido que já está nas sugestões. […] Diz-lhe também se, com isto, continua a fazer sentido começar com 50 peças só do saco amarelo, ou se é melhor digitalizar o saco amarelo inteiro aos poucos.»

Do Tiago: «Sim, quero que confirmes isso. E uma coisa a adicionar é que as peças que eu tenho amarelas não são 100% das montanhas. A maior parte delas é folhagem amarela, ou seja, zonas do tabuleiro onde ainda não há vizinhas. Por isso, é muito provável que das 50 peças que eu destalize, apenas haja uma ou duas, talvez 10 no melhor caso, onde vai encaixar nas peças que já há do tabuleiro.»

## Resultado para o Tiago

**Consegui**
- O programa passa a sugerir peças soltas que encaixam umas nas outras, mesmo sem lugar no puzzle: aparecem em «Grupos soltos», no bloco «Peças soltas que encaixam entre si», com a imagem das peças juntas e «Encaixam» / «Só algumas» / «Não encaixam» (tudo com Desfazer). O Montar avisa quando há grupos destes para experimentar.
- No teste às cegas quase todas as sugestões estavam certas (céu e montanha); na relva não sugere nada, em vez de sugerir mal.

**Não consegui / ficou por fazer**
- Juntar uma peça solta a um grupo que já confirmaste: ainda não sugere (é o passo seguinte).
- A folhagem amarela não tem peças no tabuleiro para medir: o teste usou a montanha e o vale como aproximação.

**Onde verificar**
- `docs/diagnostico/soltas/CEGO.md`, `src/soltas.py`, `tools/diagnostico/soltas/cego.py`, `docs/decisoes.md` (2026-12-15 noite).

## Resultado técnico

- `src/soltas.py` (novo, puro): `custos`, `ligacoes` (melhor mútuo, corte, margem, recusadas com custo ∞), `agrupar` (Kruskal com `layout`, máx. `MAX_PECAS`), `propostas`, ids `J-<peça>.<lado>-<peça>.<lado>~…` refeitos por `proposta_de_id`; `ligacoes_recusadas` lê os «Não encaixam» do modelo.
- `src/propostas.py`: `procurar` (ficheiro ou id `J-`); `src/confirm.py` e `src/server.py` usam-no. `src/server.py`: `_soltas_pass` logo a seguir ao ranking dos buracos (mesma `_Cache`), `_soltas`/`_soltas_prev`, SSE `grupos_changed` quando a lista muda, `GET /api/grupos/propostas` com `origem`/`custo` e o bloco `soltas`. GUI: `grupos.js` (bloco e palavras próprias), `novo.js` (linha no Montar e no ecrã vazio).
- Medição: `docs/diagnostico/soltas/CEGO.md` [V]; testes `tests/test_soltas.py` (6), `tests/test_server_soltas.py` (2), `tests/test_gui_novo_soltas.py` (1) e `test_server_f4b.py`/`test_propostas.py` verdes [V].
- `tools.verify --rapido` na nuvem: código 2 só por ambiente (sem `.venv`, sem `hooksPath`, sem `pieces/` no clone) [ambiente].
- No projeto de hoje: 0 propostas (só 2 soltas); 24 s a frio fora do servidor, no servidor a cache já está quente.

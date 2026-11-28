# 2026-11-28 (2): modo «Testar encaixes» na GUI nova

## Porquê

As páginas de imagens da ronda anterior (`MEDIR_PI`, `M15_59`) obrigavam o Tiago a escrever as respostas à mão. O Tiago pediu um modo na mesa de montagem para testar sugestões de pouca certeza e o resultado ficar registado sozinho, para depois medir π e a precisão por posição, zona e fonte.

## Decisões

- Plano aprovado com três ajustes do Tiago: «Mudar resposta» em cada lugar (aberto ou já testado) além da faixa «Desfazer»; candidatas sem saco dizem onde estão em palavras de mesa (folha do legado e nº) e ficam à parte no «Ir buscar»; candidatas indisponíveis ficam esbatidas com o motivo, sem botões. Sessão confirmada em Opus.
- Sem ação nova no log: as respostas são os eventos do molde do buraco com origem `teste` (pormenor em `docs/decisoes.md`, 2026-11-28 «Testar encaixes»).
- Conjuntos fixos (mesma amostra das páginas); o conjunto «todos os lugares do céu com 1 vizinha» fica preparado e inativo.

## Prompt (verbatim)

> Agente: implementer. Skills: piece-fit-matching, graphify.
>
> Segue a regra de comunicação do CLAUDE.md («Sessões»). Funcionalidade nova pedida pelo Tiago: modo «Testar encaixes» na GUI nova (/novo/), para ele testar na mesa sugestões de pouca certeza e o resultado ficar registado sem ele ter de o escrever.
>
> 1. Onde: separador/ecrã «Testar encaixes» ao lado do Montar (menu e, a 390 px, utilizável com uma mão no telemóvel).
> 2. O que mostra, por lugar: o lugar no tabuleiro (localizar + recorte da arte), as peças montadas ao lado, e as 3 candidatas (saco, nº, imagem rodada como fica no tabuleiro; «ver mais» até 10 na montanha). Lista agrupada por saco («Saco 9: nº 28, nº 51»), para ir buscar cada saco uma vez.
> 3. Botões por candidata: «Encaixa» (coloca a peça, como «Pôr aqui») e «Não encaixa»; por lugar: «Nenhuma encaixa». Tudo desfazível pela faixa «Desfazer». Lugar resolvido sai da lista; contador «N de M testados».
> 4. Registo: cada resposta fica no log como teste (com o rank, a confiança e a origem do conjunto), de forma a medir depois π e a precisão por zona e por fonte (lote/legado) a partir do log. As rejeições de teste NÃO contam para o contador nem para a pausa das sugestões «alta» (M11_CRITERIOS §8) nem tiram a peça de outros lugares; só «essa peça não vai neste lugar».
> 5. Conjunto inicial: os 15 lugares de docs/diagnostico/ceu/MEDIR_PI (mesma semente, lista fixa para a medição não ficar enviesada) e os lugares de docs/diagnostico/montanha/M15_59. Deixa preparado para acrescentar conjuntos depois (ex.: todos os lugares de 1 vizinha), sem os ativar.
> 6. Comando/relatório que lê o log e dá: acertos por posição (1.ª/2.ª/3.ª), «nenhuma», π estimado e precisão, por zona e por fonte. Sem mudar ainda as regras das sugestões normais.
> 7. Testes (incluindo Playwright a 1366 e 390 px), python -m tools.gui.prova, suite com o .venv, python -m tools.verify. graphify query antes de ler código; graphify update . no fim.
> 8. Ficheiro da ronda com os dois «Resultado». No HANDOFF, secção «Para o Tiago testar / decidir»: substituir os testes das páginas MEDIR_PI e M15_59 por «usar o modo Testar encaixes», e atualizar a lista dos grupos soltos (o feedback de 2026-11-28 já foi dado; a lista nova vem depois do prompt dos grupos).

## Resultado para o Tiago

**Consegui**
- Na mesa de montagem há um separador novo, «Testar», ao lado de «Montar» (também no menu, como «Testar encaixes»).
- Tem os 15 lugares do céu e os 7 da montanha que estavam nas páginas. Para cada lugar mostra a arte, as peças já montadas ao lado e as peças para experimentar, com saco e número, rodadas como ficam no tabuleiro. Na montanha, «Ver mais» mostra até 10.
- Tocas «Encaixa» (a peça fica no lugar), «Não encaixa», ou «Nenhuma encaixa» para o lugar. Tudo fica guardado sozinho e não mexe nas sugestões normais.
- Podes desfazer a última resposta, ou abrir um lugar já testado e mudar a resposta.
- «Ir buscar» junta as peças por saco, para ires buscar cada saco uma vez. As peças que já não estão disponíveis aparecem esbatidas, com o motivo.
- No telemóvel funciona com uma mão: botões grandes e o lugar logo à vista.
- O programa faz a conta no fim: quantas vezes encaixou a 1.ª, a 2.ª ou a 3.ª peça, quantas vezes nenhuma, e a estimativa de quantas peças em falta já estão digitalizadas.

**Não consegui / ficou por fazer**
- Ainda não testei contigo na mesa.
- A lista «todos os lugares do céu com uma só peça ao lado» está preparada mas desligada: só se liga depois de vermos o resultado destes 15.

**Precisa de ti**
- Testar os 15 lugares do céu e os 7 da montanha no separador «Testar» (passo a passo em `docs/HANDOFF.md`).

**Onde verificar**
- `docs/prompts/2026-11-28-testar-encaixes.md` (este ficheiro, «Resultado técnico»)
- `docs/decisoes.md` (2026-11-28, «Testar encaixes»)
- `docs/HANDOFF.md` («Para o Tiago testar / decidir»)
- `docs/FUNCIONALIDADES.md`
- `src/testes.py`, `src/web/novo/testes.js`, `projects/alpes/testes/conjuntos.json`

## Resultado técnico

Commit `cd830f1` (código, testes e `projects/alpes/testes/conjuntos.json`), mais o dos docs desta ronda. `tools.verify --rapido` código 0 no hook [V].

1. **Motor** [V]: `Project.hole_confirm`/`hole_reject(origin=)` com `HOLE_ORIGINS = (buraco, teste)`; `HOLE_META` + `conjunto`, `zona`, `fonte_viz`, `nenhuma`; `confirm(hole_origin=)` (colocação origem `teste`, sem eventos de gémea). Nenhuma ação nova no log.
2. **`src/testes.py`** [V]: `congelar` (amostra da página, `theta_deg`/`J` recalculados pelos mesmos `joint_costs`/`theta_for` do ranking; no projeto real 0 avisos e `J` igual ao da página), `definir_regra`/`congelar_regra` (este por chamar), `estado`, `respostas`, `onde_encontrar` (saco · nº ou «Folha do legado «…» · nº»), `relatorio`/`format_relatorio`, CLI `--congelar/--regra/--listar/--relatorio` (`--project` obrigatório: «alpes» fora do código, `tests/test_simetria.py`).
3. **Servidor** [V]: `GET /api/testes`; `teste_encaixa`/`teste_nao`/`teste_nenhuma`/`teste_mudar` em `POST /api/confirm` (mesmo `wlock`, `_after_write` e SSE), resposta com `inversa`; SSE `testes_changed`.
4. **GUI** [V em Chromium headless; NT com o Tiago, telemóvel real NT]: separador «Testar» + menu «Testar encaixes» (`src/web/novo/testes.js`, CSS); a 390 px os separadores ficam só com texto e «Ir buscar» começa fechado. Capturas da prova: `testar_1366.png`, `testar_390.png` (12 ecrãs, código 0).
5. **Projeto real** [V]: `projects/alpes/testes/conjuntos.json` com `medir_pi_1128` (15 lugares, 3 candidatas, `p_topk` 0,94), `montanha_15_59` (7 lugares, 10 candidatas, mostra 3), `ceu_1vizinha` (regra céu/m = 1, inativo, sem lugares); log com o mesmo sha1 antes e depois de congelar.
6. **Testes** [V]: `tests/test_testes.py` (8: congelar, «Não encaixa» só exclui deste lugar e não mexe no `alta_counter`/`_hole_events`/`track_record`, «Encaixa» + desfazer igual ao estado antes, mudar resposta e o seu desfazer, «Nenhuma», recusas e conjunto inativo, indisponível por segundo scan, folha do legado, CLI); `tests/test_gui_novo_testes.py` (3, Playwright 1366 e 390: responder, desfazer, mudar, indisponível, sem scroll horizontal, botões ≥ 44 px, menu, Ctrl+Z). Suite completa com `.venv` (com `slow`): 1094 passed, 1 skipped, 2 failed (os dois desta ronda: lista `ECRAS` da prova e `--project` por omissão com «alpes»), corrigidos e os 4 ficheiros desses testes repassados (35 passed) [V]. `graphify update .` feito.

Decisões técnicas pendentes: ativar `ceu_1vizinha` depois do céu; propostas de PI_ALTO.md §5.

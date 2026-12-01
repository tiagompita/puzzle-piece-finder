# Ronda 2026-12-01 — grupos montados pelo Tiago entre peças soltas (F4b)

## Porquê

Os 17 quadrados 2×2 de `docs/diagnostico/grupos_soltos/QUADRADOS.md` (`quadrados_17.json`) foram montados fisicamente pelo Tiago (17/17, `docs/decisoes.md` 2026-11-11 e 2026-11-12), mas nunca registados no estado: as 62 peças estavam todas `solta`, o Montar mandou buscar P1284 (saco 8 · nº 26, quadrado 11) e «Grupos soltos» só mostrava as secções do legado. É a F4b que ficou por fazer.

## Decisões

- Plano aprovado pelo Tiago com alterações ao passo 6 (`C:\Users\tiago\.claude\plans\agente-implementer-skills-piec-wondrous-cupcake-of-d8484507-37de-46e2-89d0-d1f941620887.md`): o fallback é obrigatório (as peças dos grupos confirmados continuam no ranking dos buracos como individuais; a vitória de uma converte-se na âncora do grupo, validada); o bloco de confirmação só fica visível com o fallback ligado; a origem «grupo» conta à parte; o 6a completo só se passar o 6c.
- Nenhum grupo é registado sem a resposta do Tiago; o único ficheiro novo no projeto real é `projects/alpes/grupos_propostos.json`.
- Ações novas no log e o preço para checkouts antigos: `docs/decisoes.md` 2026-12-01.
- O 6a completo não entrou (passou o 6c, mas muda a afetação de todos os buracos; fica para decidir).

## Prompt verbatim

> Ronda: grupos montados pelo Tiago entre peças soltas passam a existir no programa. Ficheiro da ronda: docs/prompts/2026-12-01-grupos-entre-soltas.md. Problema [V]: os 17 quadrados 2×2 de docs/diagnostico/grupos_soltos/QUADRADOS.md (quadrados_17.json) foram montados fisicamente pelo Tiago (17/17, decisoes.md 2026-11-11 e 2026-11-12), mas nunca foram registados no estado. As 62 peças estão todas `solta`, sem par nem secção. O Montar mandou-o buscar P1284 (saco 8 · nº 26), que está no quadrado 11. «Grupos soltos» só mostra secções do legado, por isso os quadrados não aparecem. É a F4b que ficou por fazer.
> Objetivo: 1. O Tiago confirma na GUI nova que grupos tem hoje na mesa. Propõe os grupos já unidos por peças partilhadas (1+12; 7+8+16+17; os restantes independentes) e, para cada um, mostra a imagem e o saco · nº de cada peça. Respostas possíveis: «Tenho assim», «Não tenho / desmanchei», e uma saída simples para «Está diferente» (ex.: escolher as peças que estão juntas). Cada confirmação tem desfazer. 2. Um grupo confirmado passa a grupo solto como os do legado: secção com posições relativas e rotações, visível em «Grupos soltos», com «Mostrar», «Mover», «Rodar» e «Fixar aqui», e o filtro «grupo» em Peças. Reutiliza o que já existe (secções, mesa.jsonl, grupos.py); não cries um mecanismo paralelo. 3. Uma peça que pertence a um grupo nunca aparece sozinha no Montar. Quando o programa tem lugar para uma peça de um grupo, o cartão propõe o grupo inteiro nesse lugar e na rotação certa, com a verificação de junções do «Fixar». «Encaixa» fixa o grupo todo. 4. Peças já colocadas antes da correção (ex.: P1284 e companheiras, se o Tiago as puser esta noite com «Pôr uma peça aqui»): o grupo trata-as como colocadas, sem conflito nem duplicados. 5. Verificar também se os grupos soltos do legado continuam visíveis depois do commit e13a071. O Tiago diz que «os grupos nem aparecem». Pode ser só o ponto acima, mas confirma com uma captura. 6. Os grupos ficam contados no diagnóstico do céu (peças em grupo por confirmar / confirmadas). 7. Lista «Grupos soltos» (GUI nova): um botão pequeno com o ícone Lucide de ordenar (três riscas de comprimentos diferentes, ex. «arrow-down-wide-narrow» / «arrow-up-narrow-wide»), ao lado do título da lista. Ordena pelo número de peças do grupo: 1.º clique ascendente, 2.º descendente, e alterna daí em diante. O ícone mostra o sentido atual e tem aria-label/tooltip («Ordenar por nº de peças»). Antes do 1.º clique a ordem é a de hoje. A escolha fica guardada por aparelho. Aplica-se também aos grupos confirmados do ponto 1–2. Teste Playwright para as duas ordens.
> Regras: graphify query antes de ler código (e no prompt de subagentes); o plano diz que eventos novos entram no log e como se desfazem; teste que falha antes de cada correção; trabalhar numa cópia de projects/alpes para medir; o projeto real só muda pelas confirmações do Tiago na GUI; não registar nenhum grupo sem a confirmação dele. Seguir as esperas, timeouts, verify e suite do CLAUDE.md; prova da GUI no fim (1366×768 e 390×844). Commits em português, sem co-author; `graphify update .` no fim; atualizar HANDOFF.md (secção «Para o Tiago testar»: o passo a passo da confirmação dos grupos) e FUNCIONALIDADES.md. Resposta final ao Tiago nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti, sem nomes de código nem números técnicos.

## Resultado para o Tiago

**Consegui**
- Em «Grupos soltos» aparece no topo «Grupos que montaste: confirma», com os grupos que montaste em novembro com peças soltas. Os que partilham peças vêm juntos: ficam 13 grupos (um de 7 peças, um de 11 e onze de 4). Cada um mostra a imagem do grupo montado e o saco e número de cada peça, com três respostas: «Tenho assim», «Está diferente» (marcas as peças que estão juntas) e «Não tenho / desmanchei». Cada resposta tem «Desfazer». Ao lado de «Grupos soltos» aparece quantos faltam confirmar.
- Um grupo que confirmas passa a ser um grupo solto como os antigos: aparece na lista com «montado por ti», podes pré-visualizá-lo, movê-lo, rodá-lo e fixá-lo, e as peças dele aparecem em «Peças», no filtro dos grupos soltos.
- Uma peça de um grupo nunca aparece sozinha no «Montar». Quando o programa encontra lugar para uma peça de um grupo, o cartão passa a ser do grupo inteiro, já na rotação certa, com as casas todas marcadas no tabuleiro. «Encaixa» pede a mesma confirmação do «Fixar aqui» e põe o grupo todo; «Não encaixa» tira a sugestão; os dois têm «Desfazer». Experimentei numa cópia com o grupo da peça do saco 8 · nº 26: o lugar que hoje é sugerido para ela dá agora um cartão do grupo inteiro, e no tabuleiro o grupo assenta certo.
- Se confirmares todos, numa cópia de hoje dois grupos já têm lugar no «Montar»: o da peça do saco 8 · nº 26 e o grupo grande de 11 peças. No grupo grande, o encaixe e a imagem apontam para o mesmo sítio, cada um por si.
- Antes de ligar isto, medi com os grupos antigos que já estão fixados: em todas as vezes que uma peça de um desses grupos ganhou um lugar, o grupo inteiro ficava no sítio certo.
- Se puseres peças destes grupos à mão antes de confirmar, o programa deixa-as onde estão, o resto do grupo vai à volta delas e não há peças repetidas.
- A lista «Grupos soltos» ordena-se pelo número de peças com um botão ao lado do título (do mais pequeno para o maior, depois ao contrário); a escolha fica guardada neste aparelho.
- O diagnóstico do céu passa a contar as peças em grupos por confirmar e já confirmados.
- Os grupos antigos continuam visíveis: estão todos na lista, e no tabuleiro aparecem os que já tinhas mostrado ou mexido. Os outros não se desenham sozinhos porque nenhum tem lugar provável; não é um defeito novo.

**Não consegui / ficou por fazer**
- Não ficou guardado no histórico de versões: o programa recusa guardar enquanto o teu trabalho da mesa destes dias não estiver guardado. O trabalho está todo no computador, pronto a guardar.
- Nada foi registado no teu projeto: os grupos só passam a existir quando tu os confirmares.
- Fica por decidir uma versão mais completa, em que o programa guarda logo o espaço do grupo inteiro quando escolhe as sugestões.

**Onde verificar**
- `docs/prompts/2026-12-01-grupos-entre-soltas.md`
- `docs/decisoes.md` (entrada de 2026-12-01)
- `docs/HANDOFF.md` («Para o Tiago testar», ponto 0)
- `docs/FUNCIONALIDADES.md`
- `docs/diagnostico/grupos_soltos/f4b/`
- `docs/gui/screenshots/2026-12-01/`

**Precisa de ti**
- Confirmar na interface nova os grupos que tens na mesa, pelo passo a passo do `docs/HANDOFF.md` (ponto 0), e dizer se o grupo do saco 8 · nº 26 ficou certo no tabuleiro.
- Guardar o teu trabalho da mesa destes dias (ou dizer ao Claude que o pode guardar), para esta ronda poder ser guardada a seguir.

## Resultado técnico

**Commits:** ver «Estado do commit» no fim (bloqueado pelo pre-commit).

**sha1 de `projects/alpes/log.jsonl`:** início `ab1126c18a0e0c69e7d0f76ec238f5806e784156`, fim `ab1126c18a0e0c69e7d0f76ec238f5806e784156` (o log já tinha alterações do Tiago por commitar antes da ronda; esta ronda não lhe tocou). Único ficheiro novo no projeto real: `projects/alpes/grupos_propostos.json`.

**Verificações:** verify `--rapido` no início: código 0 (53 s). Verify completo no fim: código 0 (280 s; passos 1–3 sem regressões: E-sym 20/20 nas 3 direções, E-real-2 sem aceite em negativos, quadrados 40/40, molde top-1 214/226 e «alta» 132 com 0 erradas; regras absolutas 0). Uma 1.ª corrida a meio da ronda deu 6 («árvore mudou»: editei documentos durante a corrida); repetida com a árvore parada. Suite completa (uma vez, 28 min): 1 failed, 1255 passed, 1 skipped; a falha foi `tests/test_prova_gui.py::test_prova_inteira_numa_copia` (com o rótulo longo «Grupos soltos · 31 · 13 a confirmar» no comutador; causa provável o texto cortado/scroll a 390 px [NT, o pormenor não ficou]); corrigido com o distintivo numérico e repetido só esse teste: 6 passed; depois do ajuste, `tests/test_gui_novo_f4b.py`, `test_gui_novo_f4.py`, `test_gui_novo.py`, `test_montar.py`: 108 passed. Prova da GUI: código 0, 56 capturas sem falhas (corrida pelo `test_prova_gui` no código final; capturas copiadas para `%TEMP%/ppf_prova_gui/20261201-f4b/`, fora do repositório). Capturas próprias da F4b em `docs/gui/screenshots/2026-12-01/` (`tools/gui/f4b_capturas.py`).

**Ficheiros:**
- `src/state.py`: `Section.rot_local`/`proposta`/`fonte` (omitidos quando vazios), `register_section(rot_local=, proposta=, fonte=, aceitar_colocadas=)`, ações `section_dissolved`, `group_proposal_declined`, `group_proposal_restored` (`dissolve_section`, `decline_proposal`, `restore_proposal`, `Model.propostas_recusadas`), `unanchor_section(desfaz=)`, `undone_decisions` com as âncoras de origem `grupo`, `HOLE_ORIGINS` + `grupo` (e `grupo`/`ancora` em `HOLE_META`), `unplace` de uma peça de grupo do Tiago volta a `em_seccao`, invariantes (uma peça num só grupo; `rot_local` = peças do grupo; `em_seccao` no seu grupo; propostas recusadas = replay).
- `src/propostas.py` (novo, puro): fundir os quadrados, ler as propostas, estado de cada uma a partir do log, disponíveis, validar «Está diferente», layout, secção hipotética, contagem.
- `src/render.py`: `layout_theta`, `section_theta` (pose de cada peça pelo `rot_local`; o legado igual), `initial_theta` usa-o.
- `src/grupos.py`: `group_theta` → `section_theta`; `section=` em `group_placements`/`group_rgba`; `is_tiago`, `tiago_member`, `member_anchor`, `implied_anchor`, `group_candidates`, `ORIGEM_GRUPO`.
- `src/mesa.py`: `is_loose` falso com todas as peças colocadas à mão; `check_position` aceita a célula da própria peça colocada.
- `src/fit.py`: `pool_ids` (fallback: as peças dos grupos do Tiago no ranking como individuais), usado por `pool_items` e `_Cache.involved`.
- `src/confirm.py`: `grupo=` (`tenho`, `diferente`, `nao_tenho`, `repor`, `dissolver`, cada um com a `inversa`), «Tirar do lugar» de uma peça de grupo colocada à mão, `unanchor` com `desfaz`.
- `src/montar.py`: cartões `tipo: grupo` (`fila(grupos=)`), origem `grupo` no `track_record`/«quase certo»/traços/ações.
- `src/server.py`: `GET /api/grupos/propostas`, `GET /api/grupos/propostas/{id}.png`, `acao: grupo` no `/api/confirm`, `Gui.grupo_cards` (+ `grupos_caidos`), `grupo_fixar(body)` com o lugar de um cartão, `POST /api/grupos/{gid}/rejeitar`, `montado_por_ti`/`proposta` em `/api/grupos`, `_alta_still_valid` e `hole_action` com peças de grupo.
- `src/web/novo/grupos.js`, `novo.js`, `novo.css`, `icons/` (2 SVG Lucide + `LEIAME.md`): bloco de confirmação, ordenação, cartão de grupo, contador no comutador.
- `tools/diagnostico/grupos_soltos/`: `propostas.py` (gera o JSON), `propostas_juntas.py` (prova visual), `f4b_ponta.py` (ponta a ponta pela API), `f4b_6c.py` (6c); `tools/gui/f4b_capturas.py`; `tools/diagnostico/ceu/d1130_funil.py` (contagem dos grupos).
- Testes novos: `tests/test_grupos_tiago.py` (17), `tests/test_propostas.py` (8), `tests/test_server_f4b.py` (4), `tests/test_gui_novo_f4b.py` (4, Playwright).
- Provas: `docs/diagnostico/grupos_soltos/f4b/` (`folha_propostas.png`, `propostas_juntas.json`, `6c.json`, `ponta.json`, `q11_antes.jpg`, `q11_fixado.jpg`); capturas em `docs/gui/screenshots/2026-12-01/`.

**Medições:**
- [V] Fusão: 13 propostas (Q01+Q12 = 7 peças, Q07+Q08+Q16+Q17 = 11, 11 de 4; 62 peças); as 68 ligações dos 17 quadrados ficam viradas para a parceira no referencial fundido.
- [V] Pose por peça (prova visual, 13 propostas, 66 juntas): todas as silhuetas fecham, folga de cantos mediana 0,63 mm, p95 1,13 mm, máx. 1,71 mm; [F] contra o limite de 1,5 mm fixado antes numa junta (Q03, P1210|P0982); uma rotação errada daria ≈ 9 mm. Legado bit a bit igual (teste).
- [V] Ponta a ponta numa cópia (API): antes, cartões de P1123 (5,42) e P1284 (5,41); depois de «Tenho assim» do Q11 e do Q01+Q12: 0 peças dos grupos sozinhas, 1 cartão de grupo (G0101, âncora (5,42) rot 90, vizinhas «confirmam») que cobre os dois lugares; 0 caídos; «Encaixa» = 4 peças nas células certas, `confianca` «confirmado»; desfazer e desfazer das respostas = replay igual ao início; invariantes 0. Imagem do tabuleiro antes/depois: o grupo assenta, tabs nos encaixes, cor contínua.
- [V] Com as 13 propostas confirmadas numa cópia (`f4b/ponta_todas.json`): antes 3 cartões de peças dos grupos (P1284 (5,41) `alta`, P1295 (5,46) `alta`, P1123 (5,42) `uma_vizinha`); depois 2 cartões de grupo, 0 caídos, 0 peças sozinhas: o do Q11 (âncora (5,42) rot 90, cobre P1284 e P1123) e o do grupo de 11 peças (âncora (8,46) rot 270 a partir de P1295), que é exatamente o lugar provável que a cor deu sozinha a esse grupo (dois sinais independentes de acordo); vizinhas «confirmam» nos dois.
- [V] Tempo: `GET /api/montar` numa cópia com os 13 grupos confirmados, com os cartões de grupo recalculados 0,16–0,45 s, da cache 0,06 s (medido com a suite a correr ao lado: valores por cima); «Tenho assim» 1,8 s no servidor real sobre uma cópia (inclui os candidatos por cor e a reconsulta).
- [V] 6c (critério antes: precisão das conversões ≥ precisão da regra nos mesmos buracos): 38 secções do legado, 57 sugestões em 18 das 38 secções (28 `alta`, 29 `uma_vizinha`), regra 57/57, conversões 57/57 (Wilson 0,88–1,0), 0 caídas → passa. Ressalva: `rot_local` tirado da pose no tabuleiro.
- [V] Candidatos por cor depois de «Tenho assim» das 13 propostas (numa cópia, `docs/diagnostico/grupos_soltos/f4b/candidatos_cor.json`, ≈ 1 s por grupo): margens 1,00–1,30 em 12 (sem lugar provável); só o grupo de 11 peças tem lugar provável (margem 1,66, (8,46) rot 270) [NT se está certo]. O 1.º candidato do Q11 é (5,43) rot 90, a uma coluna da âncora que o encaixe dá ((5,42) rot 90): no céu a cor não chega, o cartão vem do fallback.
- [V] Ponto 5: `GET /api/grupos` em `e13a071` e agora, numa cópia: 31 grupos, 72 peças, 6 no tabuleiro, 0 com lugar provável, ≈ 0,8 s. Os grupos do legado aparecem na lista; no tabuleiro só os que têm posição (decisão F4b a). Não é um bug.
- [V] Diagnóstico do céu: `d1130_funil.py` corrido numa cópia com as 13 propostas confirmadas: `verificacoes.grupos_tiago` = 0 por confirmar, 62 confirmadas em grupo solto; numa cópia sem respostas, 62 por confirmar em 13 propostas.
- [NT] Telemóvel real, Firefox/Safari; OpenCV 5.0 (só há o `.venv` 4.11); na mesa, que os 13 grupos estão como o programa os desenha.

**6a completo:** não entrou. Passou o 6c, mas: (1) a restrição de rotação é automática para uma peça sozinha (qualquer rotação da peça dá uma rotação inteira do grupo); (2) o bloco na afetação muda `fit.assign` para todos os buracos (o caminho «alta» com 70/70 na mesa) — fica para decidir com números.

**Decisões pendentes (técnicas):**
1. 6a completo (bloco do grupo na afetação conjunta) — passou o critério; vale a pena?
2. Pôr também as peças dos grupos do legado no ranking dos buracos como individuais (hoje só os do Tiago): daria lugar a grupos do legado sem lugar provável (PI_ALTO §1).
3. «Está diferente» uma só vez por proposta (as peças que sobram ficam soltas; outra parte junta não se regista daqui).
4. A página «Buracos» e «Testar encaixes» mostram peças de grupos como candidatas; «Encaixa» lá recusa com a frase (só o cartão do Montar põe o grupo).
5. Descartar uma peça de um grupo confirmado: a peça fica no grupo (descartada); não tratado.
6. Um grupo com rotação «de lado» (célula não quadrada) na imagem: a risca fina conhecida da F4.
7. As linhas do `CLAUDE.md` (tabela de módulos) foram atualizadas pelo implementer a pedido do gestor; confirmar que fica.

**Estado do commit:** nada commitado. `git commit` com o stage só dos ficheiros da ronda (src, testes, ferramentas, `projects/alpes/grupos_propostos.json`) foi recusado pelo `tools/githooks/pre-commit`: «commit recusado: o verify lê o disco e o stage não é tudo o que está no disco. Alterados e fora do stage: projects/alpes/board.json, fetch.json, fetch.md, log.jsonl, scans/S0005, S0007, S0008, S0028, S0030, S0032, S0034, S0038, S0039, S0040 .json» (alterações do Tiago, anteriores à ronda). Sem `--no-verify` nem stash (regra). O stage foi desfeito (`git restore --staged`, só o índice). Para commitar: primeiro o trabalho do Tiago em `projects/alpes` (um commit «projeto: …» como o `a7f6d99`), depois esta ronda; os documentos (`docs/…`, `CLAUDE.md`) podem ir num commit à parte.

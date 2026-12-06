# 2026-12-06 — Teste de imagem por zona (montanha e vale) e plano de calibração na mesa

## Porquê

O céu está quase fechado (885 de 896 lugares). Na montanha e no vale a imagem «não decide» (sem `dE_p90`): nenhuma gémea
chega a `aceite` e só os cartões `alta` aparecem. A ronda 7 mostrou que a imagem discrimina nessas zonas, mas que um
limiar absoluto de ΔE não serve (com 50 passam 84 % das células ao acaso da montanha) e que um p90 por zona não se fixa
com 13–16 positivos.

## Decisões

- Teste por posto (rank) em vez de limiar absoluto: a peça contra as outras células da mesma zona; falsos ≈ q por
  construção, a verdade de terreno só mede a cobertura. Critérios fixados antes: `docs/diagnostico/imagem/ZONAS_CRITERIOS.md`.
- Variante V1 (ΔE píxel a píxel, o `cell_scores` que já existia), q = 0,02 na montanha e no vale, estado `a_testar`
  (cartões sempre «a confirmar», regra própria `imagem_zona`); `calibrada` só depois de ≥ 30 respostas com Wilson inf. ≥ 0,80.
- Ligado no perfil real neste ramo; não há push para `main` nem PR sem o Tiago dizer.
- Recusado: ligar a relva (fora do pedido, apesar de AUC 0,999); mudar as zonas por filas (decisão do Tiago, ver Precisa de ti).

## Prompt verbatim

> No repo puzzle-piece-finder, a regra do teste de imagem das sugestões só existe para o céu, por isso na montanha e no
> vale nenhuma sugestão chega a 'aceite'. Desenha e implementa um teste de imagem por zona (a montanha tem textura) e um
> plano de calibração com algumas dezenas de respostas na mesa. Lê docs/HANDOFF.md e CLAUDE.md primeiro. Pergunta antes
> de fazer push para main ou abrir PR. Responde em pt-PT.

(Texto da proposta do projeto; o Tiago carregou em «Começar».)

## Resultado para o Tiago

**Consegui**
- O programa já consegue confirmar pela imagem na montanha e no vale: compara a peça com o sítio proposto e com todos os
  outros sítios da mesma zona, e só deixa passar quando o sítio proposto é dos melhores. Nas peças que já puseste, a peça
  certa fica no topo em quase todas (montanha 97 %, vale 100 %), e uma peça ao calhas quase nunca passa.
- A textura da montanha ajuda em vez de atrapalhar: é ela que distingue as peças.
- Ficou ligado em modo «a testar»: aparecem cartões novos com a frase «zona nova: … ainda estamos a aprender esta zona:
  experimenta na mesa». Numa cópia de hoje são 16, todos no céu entre os picos (linhas 15 a 17). Nada mudou no resto.
- O mesmo teste trava 14 propostas de peças de céu para lugares do vale e da borda da montanha (o tipo de erro que
  recusaste a 2 de dezembro).

**Não consegui / ficou por fazer**
- Na montanha a sério e no vale ainda não há cartões: quase não há peças soltas dessas zonas digitalizadas.
- O vale tem poucas peças postas para medir (26): o resultado lá é promissor mas não está provado.
- As gémeas continuam sem passar a «aceite» nessas zonas até a mesa confirmar.

**Precisa de ti**
1. Diz se posso juntar isto ao programa principal (está num ramo à parte).
2. Responde aos cartões «zona nova» como aos outros. Com 30 respostas por zona (de preferência 40) sabe-se se a imagem
   chega: 29 em 30 certas liga a zona a sério; 24 ou menos em 30 desliga-a.
3. Digitaliza sacos de peças da montanha e do vale (umas 60 a 80 de cada) para haver cartões lá.
4. Decide se as linhas 15 a 17 (céu entre os picos) passam a ser uma zona à parte, para as respostas de lá não decidirem
   a montanha.

**Onde verificar**
- `docs/diagnostico/imagem/ZONAS_CRITERIOS.md`, `docs/diagnostico/imagem/ZONAS_RESULTADOS.md`
- `src/imagerank.py`, `src/fit.py` (`zone_gate`, `REGRA_ZONA`, `zone_rank_report`), `src/twin.py`, `src/profile.py`
- `tests/test_imagerank.py`

## Resultado técnico

Ver `docs/diagnostico/imagem/ZONAS_RESULTADOS.md` (números com [V]/[NT]) e `docs/decisoes.md` 2026-12-06.
- Código: `src/imagerank.py` (novo: `rank_test`, `rank_pct`, `zone_mask`, cache LRU 4096); `src/profile.py`
  (`image_zones[z].rank_q/rank_estado/rank_blur_px`, `zone_rank`, `zone_image_decides`, `without_fit_neutral`);
  `src/fit.py` (`REGRA_ZONA = "imagem_zona"` no fim de `TESTAR_RULES`, `ZONA_MAX_FALHAS` 8, `FitCalibration.zonas_rank`,
  `rule_enabled`, `zone_gate`, `zone_rank_check`, `zone_rank_report` + linha no `--relatorio`, `_profile_sha` sem as
  chaves `rank_*`); `src/twin.py` (zona com teste por posto: `aceite` só em `calibrada`; `image.rank`).
- Perfil real: `rank_q` 0,02 + `rank_estado` `a_testar` na montanha e no vale; chave das caches do encaixe igual à de
  antes [V] (`test_real_profile_keeps_the_fit_cache_key`).
- Efeito numa cópia: 16 cartões novos (todos filas 15–17), 14 travados, 0 mudanças fora da montanha/vale [V].
- Testes: `tests/test_imagerank.py` (15) [V]. Suite completa (contentor Linux, PLAYWRIGHT_BROWSERS_PATH com o Chromium 1243): 1440 passam, 22 saltam, 12 falham; 9 já falhavam em `2fa599c` neste ambiente (test_guarda ligação, f4 critério 14, 5× telemovel pc_igual, 2× server_ligacao_fechada), 2× test_gui_layout top_bar falham também em `2fa599c` (corrido num worktree), test_gui_novo_f4::test_m1_recarga… intermitente (falha/passa sozinho). Nenhuma toca no código mudado.
- `tools.verify` completo: código 6 só por ambiente (vigilância: `pieces/`/`overlays/` não existem no clone da nuvem; árvore: editei docs durante a corrida); regressões 0, passos 1–3 sem regressões (E-sym 20/20, E-real-2 sem aceite em negativos, quadrados 40/40, molde LOO 254/266, «alta» 0 erradas), regras absolutas 0 [V].
- Pendentes técnicos: grupos (`grupos.likely_place`) e o traço «imagem» do `montar` ainda só leem `dE_p90`; o
  `cell_scores` corre sobre a arte inteira (≈ 0,3 s) para usar só as células de uma zona (recortar as filas da zona
  baixaria o custo); servidor não arrancado nesta ronda (o cartão novo usa o caminho genérico «a testar») [NT na GUI].

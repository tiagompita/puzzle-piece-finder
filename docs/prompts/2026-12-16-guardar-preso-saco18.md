# 2026-12-16 — «Guardar» preso no recorte manual; saco 18 apagado; miniaturas lentas em «Peças»

## Porquê
O Tiago guardou um recorte manual e o botão ficou em «A guardar…» até refrescar a página. Em «Peças» o saco 18
mostrava as peças nº 1–51 (importação apagada) como «postas de lado» e a importação nova começava no nº 52. As
miniaturas de «Peças» carregavam devagar no 1.º scroll.

## Decisões
- O recorte GRAVOU (registo do servidor: `piece_resegmented P1734` às 04:59:34); a resposta só chegou às 05:03:31
  (239 s) porque a 1.ª escrita depois do pull refez a lista «Vai buscar» inteira (regras novas, 609362f) dentro do
  clique e debaixo do bloqueio de escrita. Corrigido na raiz: o servidor nunca refaz a lista inteira dentro de um
  clique (`pr.rules_full = False`); refá-la em fundo numa cópia especulativa (`Gui._relista_start`).
- Ids `P####` NÃO se renumeram (estão no log, grupos, recortes manuais, caches). O que se renumera é o nº no saco
  (`n_no_lote`), pelo evento `lote_changed` que já existe e é desfazível. Uma importação apagada liberta os seus
  números; «Peças» esconde as peças das importações apagadas (continuam no log e voltam com «Repor»).
- Miniaturas: regressão de hoje (b8c2b44, a miniatura passou a desenhar a peça final: 1–4 s a frio, 206 pedidos
  lentos hoje contra 0 ontem). Ficam em disco (`render/gui/miniaturas/`), com a mesma chave da cache em memória.

## Prompt verbatim
Mensagem do Tiago (2026-12-16 05:09), 1.ª parte, encaminhada pelo coordenador: «Estava a fazer um recorte manual na
peça. Cliquei em guardar e aquilo ficou sempre a dizer que estava a guardar. […] Na página de peças aparece a peça
número 1 a 51 do saco 18 como posta de lado. […] Idealmente, essas peças teriam sido apagadas, e até o número delas,
para que a peça que está neste momento ser a peça 1 e não a 52. […] a pré-visualização das peças cortadas está um
pouco lenta.»

## Resultado para o Tiago
**Consegui**: guardar um recorte volta logo ao ecrã (a lista de sugestões, quando as regras mudam, refaz-se sozinha
em fundo); as peças de uma importação apagada deixam de aparecer em «Peças» e libertam os números do saco; «Mudar de
saco» para o mesmo saco renumera a folha; as miniaturas de «Peças» ficam guardadas e só demoram a primeira vez.
**Não consegui / ficou por fazer**: renumerar o saco 18 é um clique teu (não mexi nos números sem ti); a lista
inteira de sugestões continua a demorar uns minutos quando é refeita (agora em fundo).
**Onde verificar**: este ficheiro, `docs/decisoes.md` (2026-12-16, guardar preso), `src/server.py`
(`_relista_start`, `_thumb_path`), `src/state.py` (`scan_removed`).

## Resultado técnico
- `src/query.py`: `run_query` com `rules_full` falso no projeto fica incremental e grava a lista com a assinatura
  antiga. `src/especular.py`: `SpecProject.rules_full` copia o da base.
- `src/server.py`: `_open_project` põe `rules_full = False`; `_relista_start`/`_relista_worker` (arranque, depois do
  tabuleiro): consulta completa numa `SpecProject` fora do bloqueio, grava sob `wlock` e reconsulta incremental das
  peças/células dos eventos que entraram entretanto, `_after_write`. Sem `fetch.json` não corre.
- `src/state.py`: `scan_removed`; `lote_plan`, invariante do nº único e `ingest` ignoram folhas apagadas;
  `restore_scans` renumera a folha reposta depois do último nº quando os números foram tomados (`renumeradas`).
  `/api/relot/previsao`: `igual` só com o mesmo saco E os mesmos números; `saco.js` mostra «Renumerar».
  `/api/pieces/lookup` prefere a peça viva. `/api/pecas` esconde peças de folhas apagadas.
- `Gui.piece_png`: pose «scan» guardada em `render/gui/miniaturas/<pid>_<sha1 da chave>.png` (write_atomic).
- Testes novos: `test_query.py::test_servidor_nao_refaz_a_lista_dentro_de_um_clique`,
  `::test_servidor_refaz_a_lista_em_fundo_com_regras_novas`, `test_apagar_importacao.py::test_importacao_apagada_liberta_os_numeros_do_saco`,
  extensões em `test_server_apagar_importacao.py` e `test_server.py` (miniatura em disco).
- NT no PC: tempo real do passe em fundo (≈ 4 min de CPU, compete com o ranking no arranque); `tools.verify` não
  corre no contentor (sem `pieces/`).

## 2.ª volta (18:49) — «pré-load das peças»
Pedido: «Nao seria possivel colocar o programa dar pre-load das peças? é que ao abrir a pagina de peças eu tenho
sempre de esperar que elas carreguem». Registo do PC: a cache em disco funcionava (354 ficheiros, 1 por peça), mas
só se enchia com as peças que ele via; às 18:48 vieram 214 peças novas, cada uma 1–4 s a frio. Correção: depois do
pré-aquecimento do arranque, `Gui._warm_thumbs` faz em fundo (a ceder à GUI, sem encher a memória das peças do
tabuleiro: `piece_png(background=True)`) as miniaturas de todas as peças vivas pela ordem de «Peças»; todas as
listas pedem o mesmo tamanho (128 px: grupos, lupa e Diagnóstico estavam em 112/120 e faziam outra imagem).
Teste: `test_server.py::test_fetch_cell_pieces_sheets_ghosts_lots` (todas as miniaturas em disco, nenhuma em
memória, igual à desenhada na hora). NT no PC: tempo do 1.º enchimento (≈ 1600 peças × 0,5–4 s em fundo).

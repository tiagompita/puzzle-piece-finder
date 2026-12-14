# 2026-12-14 — «Escolher recortes»: o Tiago vota o recorte mais parecido com a peça

## Porquê
O corte pela cor nas curvas dos encaixes (manhã de 2026-12-14) comeu cor nas peças e foi desligado. O Tiago pediu um teste visual no Diagnóstico: o programa mostra 3 a 5 recortes da mesma peça, uns menos e outros mais agressivos, e ele vota o que está mais próximo da peça real, para afinar os recortes.

## Decisões
- Os níveis são variações do bloco `calibration.desenho` do perfil, desenhadas pelo mesmo caminho do tabuleiro (uma vista do projeto com o bloco trocado): com a sombra, corte leve (só o 1.º deslocamento), o de hoje, hoje + cor nas curvas, hoje + cor em toda a volta. Nada de números do puzzle no código.
- Níveis que dão o mesmo desenho numa peça aparecem uma só vez; o voto conta para todos os níveis que esse desenho representa.
- Às cegas: letras A a E em ordem baralhada (fixa por peça), para o voto ser pela imagem e não pelo nome. O significado só aparece no resumo «Os teus votos até agora».
- Trocar no mesmo sítio (botões ou teclas 1 a 5) em vez de 5 imagens lado a lado: as diferenças são de décimas de milímetro e só se veem a alternar.
- «Votar de 1 a 5» foi lido como «escolher o melhor» (um clique), mais «Nenhum está bom» (que oferece o Corrigir recorte: o recorte manual é a verdade de terreno).
- A amostra (60 peças sem recorte manual, repartidas pelas zonas e pelas peças fora do tabuleiro) cria-se sozinha no 1.º pedido; as peças com report aberto «o recorte está mal» passam para a frente.
- Os votos ficam fora do log e do git (`recortes_voto.jsonl`), só a acrescentar, com desfazer. Nenhum voto liga nada sozinho.

## Prompt verbatim
Mensagem do Tiago de 2026-12-14 14:32 na thread «Atenuar a sombra do scanner em baixo» (/prompt).

## Resultado para o Tiago
**Consegui:** no Diagnóstico há uma secção nova, «Escolher recortes». Mostra uma peça de cada vez com 3 a 5 recortes diferentes (letras A a E); trocas entre eles com os botões ou as teclas 1 a 5 e a imagem muda no mesmo sítio; escolhes o melhor ou dizes «Nenhum está bom». As peças que reportares como mal recortadas aparecem primeiro. Tem desfazer.
**Não consegui / ficou por fazer:** isto ainda não melhora nenhum recorte: só recolhe os teus votos. O corte que comia cor continua desligado. Afinar o recorte com os votos é a ronda seguinte.
**Onde verificar:** `src/recortes_voto.py`, `src/web/novo/recortes_voto.js`, `src/server.py` (`/api/recortes_voto*`), `tests/test_recortes_voto.py`, `tests/test_gui_novo_recortes_voto.py`.

## Resultado técnico
- `src/recortes_voto.py`: `NIVEIS`, `desenho_de`, `_Vista` (projeto com outro `desenho`, só leitura), `opcoes` (≈ 0,5–1,3 s por peça, LRU de 6 peças; iguais < 12 px juntam-se), `gerar_amostra`, `pecas` (reportadas à frente), `votar`/`votos`/`resumo`, `imagem` (scan com a linha + peça sobre magenta, via `validacao_recortes.imagem_de`, extraído de `imagem`). CLI `python -m src.recortes_voto --project … [--gerar]` imprime o resumo.
- Numa cópia de `projects/alpes`: 14 peças → 6 com 3 opções, 5 com 4, 3 com 5 [V].
- Servidor: `GET /api/recortes_voto`, `GET /api/recortes_voto/{pid}`, `GET /api/recortes_voto/img/{pid}/{letra}.jpg`, `POST /api/recortes_voto/votar` (sob `val_lock`, `inversa`, SSE `validacao_changed`).
- Testes: `tests/test_recortes_voto.py` (8) e `tests/test_gui_novo_recortes_voto.py` (1, Playwright) [V]; ecrã visto com as peças reais a 1366 × 768 e 390 × 844, sem erros de consola nem scroll horizontal [V]. Suite completa e `tools.gui.prova` não corridas [NT].
- O pull no PC do Tiago faz-se por bundle (o PC não chega ao GitHub a partir da sessão remota).

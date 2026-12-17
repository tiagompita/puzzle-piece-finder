# 2026-12-17 — peças não detetadas e recortes maus no saco 2

## Porquê
O Tiago importou mais peças nos sacos 2 e 5: na folha 1 do saco 2 faltavam 2 peças e quase todos os recortes estavam
muito maus; no saco 5 alguns recortes também.

## Decisões
Corrigir a estimativa do fundo (causa do saco 2). O recorte das peças verde-claras (saco 5) é outra causa: só diagnóstico.

## Prompt verbatim
«Adicionei mais peças, uns ao lote 2 e uns ao lote 5, e no lote 2 o programa falhou a detectar 2 peças. Tenho aqui as
peças assinaladas com um quadrado roxo e quero que analises porque é que o programa falhou a detectar estas peças. E já
agora procura por casos parecidos, mas eu penso que não haja.» (+ lista de peças mal recortadas nos sacos 2 e 5)

## Resultado técnico
Ver `docs/decisoes.md` 2026-12-17 «fundo da folha errado numa folha cheia».

## Resultado para o Tiago
A folha 1 do saco 2 estava tão cheia que o programa confundiu a cor das peças com a cor do papel; isso estragou todos
os recortes dessa folha e fez perder 2 peças. Corrigido; é preciso apagar e voltar a importar o saco 2. No saco 5 a
causa é outra (peças com relva quase da cor do papel) e ainda não está resolvida.

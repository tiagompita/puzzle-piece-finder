# 2026-12-18 — papel laranja nos sacos 2 e 5

## Porquê
A correção de 2026-12-17 não chegou: no saco 2 a n.º 54 continuava comida e a n.º 71 apanhava a tira branca. O Tiago
digitalizou os sacos 2 e 5 em papel laranja e quer que o programa os leia.

## Decisões
Aceitar outro papel saturado (fundo medido por folha); corte aprendido só no papel em que foi treinado; não apresentar
o laranja como resolvido onde não está (arte laranja).

## Prompt verbatim
«Alguma coisa não está bem. … o verde parece não ser o papel ideal … A peça 54 está completamente comida. A peça 71 até
está bem distinguida, mas está a ser detectada o risco branco. … tu vais ter que conseguir com que o programa detecte as
peças com o fundo rosa. … "lote2_folha_laranja.pdf" "lote 5 - folha laranja.pdf" … Fiz a digitalizaçao com laranja pois
pareceu me ser a que trás melhor constraste.»

## Resultado técnico
Ver `docs/decisoes.md` 2026-12-18 «papel laranja nos sacos 2 e 5».

## Resultado para o Tiago
O programa lê as folhas laranja: encontra todas as peças dos dois sacos e o desenho no tabuleiro fica limpo. A 54 e a
71 ficam certas. O laranja não é perfeito: peças com arte laranja/amarela (árvores de outono do saco 5) ainda podem
perder um bocado. É preciso apagar as importações verdes dos sacos 2 e 5 e importar os PDFs laranja.

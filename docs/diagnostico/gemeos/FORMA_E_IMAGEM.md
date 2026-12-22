# Gémeas: forma e imagem juntas (2026-12-22)

Guião: `python -m tools.diagnostico.gemeos.forma_e_imagem --project projects/alpes --pool todas|soltas --regra nova|antiga`. Verdade de
terreno: as 696 perguntas dos pares de gémeas já postos (a exceção c32|c33 fica de fora). `falsa sem gémea` = o que se propõe quando a gémea
não está entre as candidatas.

## Porque é que uma gémea em seis não aparecia

1. **O filtro das cordas** deitava fora 14 % das gémeas verdadeiras: o canto arredondado desliza ao longo do lado, o comprimento lido muda mais de
   1 mm e o contorno é o mesmo.
2. **Só a primeira candidata** era comparada com a arte: uma primeira errada escondia a segunda certa.

## Regra nova (zonas com `twin_tmax`)

As cordas deixam de filtrar; as candidatas da mesma classe até `twin_tmax` (0,70 mm) comparam-se com a arte na célula da gémea, da mais
parecida para a menos; as que a imagem contradiz saem; `aceite` = d1 ≤ t95, a imagem confirma e nenhuma outra restante fica a menos de
`margin_min` × d1.

| candidatas = todas as peças do puzzle | antes | agora |
|---|---|---|
| gémea certa proposta | 577 (82,9 %) | 679 (97,6 %) |
| proposta errada | 12 | 2 |
| proposta sem a gémea estar lá | 44 | 27 |
| `aceite` certas / erradas / falsas | 221 / 1 / 1 | 502 / 0 / 0 |

(as linhas de baixo são da 1.ª medição, 676 certas; a pontuação com as cores do scanner deu mais 3)

## Uma peça, um lugar

Cada solta só é proposta a um lugar, e quem fica com ela é decidido pela prova, não pela ordem das perguntas (5 peças da lista real estavam no
lugar pior; P2506 a 0,40 mm de uma gémea e 0,18 mm da outra). P1644 e P1849 passaram para o lugar certo.

## Corte c32|c33

26 pares medidos nas filas 6 a 42: o corte também não é simétrico aí. A exceção do perfil passou a cobrir a coluna inteira.

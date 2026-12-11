# 2026-12-11 — O céu reconhecido pela imagem, não pelas filas

## Porquê

O Tiago viu que ainda havia peças de céu soltas que o programa nunca sugeria. O diagnóstico (só leitura, mesma thread) mostrou 28 peças por colocar e 0 cartões em 184 lugares: as 17 claras são céu amarelo do horizonte (filas 15–17), que o perfil tratava como «montanha» por estar abaixo da fila 14, e aí as regras de uma vizinha estão desligadas.

## Decisões

- O Tiago aprovou a correção na raiz: «as peças não deviam estar limitadas a filas».
- A zona «céu» passa a vir da arte (mapa por casa em `projects/alpes/zonas.json`); as outras zonas ficam pelas filas (não ligam regra nenhuma). Pormenor em `docs/decisoes.md` 2026-12-11.

## Prompt verbatim

> Verifica quantas peças de todos saco faltam colocar, ainda há peças que pertencem ao ceu, mas o programa por alguma razao ainda nao as recomendou para serem colocadas

> Sim corrige, as peças nao deviam estar limitadas a filas, embora provavelmente tenha ajudado a montar o ceu, nao é esse o objetivo final do projeto

## Resultado para o Tiago

**Consegui:** o programa passa a reconhecer o céu pela imagem do puzzle, incluindo o céu amarelo entre e acima das montanhas. Na cópia do projeto aparecem 10 cartões novos para peças claras dos sacos 3, 4, 5, 8, 9 e 10; antes não aparecia nenhum. No céu de cima nada mudou.

**Não consegui / ficou por fazer:** as peças escuras (montanha e floresta) continuam sem cartões com uma só peça ao lado, de propósito: aí a imagem ainda não chega para decidir.

**Onde verificar:** `docs/decisoes.md` (2026-12-11), `src/zonas.py`, `src/profile.py`, `projects/alpes/zonas.json`, `tests/test_zonas.py`.

## Resultado técnico

Ver `docs/decisoes.md` 2026-12-11 (mapa, contagens antes/depois, decisões passadas afetadas). Testes: `tests/test_zonas.py` (novo), `tests/test_profile_zones.py` (adaptado). Commit e verify na mensagem final da thread.

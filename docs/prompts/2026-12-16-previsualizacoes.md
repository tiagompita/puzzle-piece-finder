# 2026-12-16 — pré-visualizações rápidas e a peça final no painel

## Porquê
O Tiago: «coloco uma peça e tenho que esperar imenso tempo para que as pré-visualizações das peças carreguem» e «a peça
que aparece pré-visualizada no ecrã, na janela ao lado, onde tem os botões, é diferente da peça que se vê no final».

## Decisões
Ver `docs/decisoes.md` 2026-12-16.

## Resultado para o Tiago
Consegui: o cartão mostra a peça exatamente como fica no tabuleiro; depois de «Encaixa» / «Não pertence aqui» o
programa grava e atualiza tudo muito mais depressa. Ficou por fazer: o cálculo antecipado do cartão seguinte continua
pesado. Onde verificar: `docs/decisoes.md` (2026-12-16).

## Resultado técnico
Gravação 8,2 → 1,6–1,9 s; grupos entre soltas 4,6 → 0,4 s por escrita (igual bit a bit); reload 1,1–1,3 s; tudo assenta
3–5 s depois do clique (antes ≈ 15 s) [V, cópia do projeto em Linux]. Testes da área: 142 + GUI passaram; verify não
corre no contentor (corre no PC).

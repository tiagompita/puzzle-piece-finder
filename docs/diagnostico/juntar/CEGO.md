# Crescer e juntar grupos soltos: medição às cegas (2026-12-17)

`tools/diagnostico/juntar/cego.py` sobre uma cópia de `projects/alpes` do PC do Tiago (2026-12-17 manhã, `2fa3c69`).

**Montagem.** Por zona (céu; montanha + vale; relva), uma região ligada de 300 células colocadas, uma amostra de 100
peças; cerca de metade forma grupos falsos (componentes ligadas da amostra no tabuleiro, 2 a 6 peças, disposição e
rotação verdadeiras), o resto fica solto. O monte real de hoje (369 soltas + membros dos grupos soltos) entra também; as
soltas reais podem ser sugeridas e contam como erradas. Custos = os do produto (`soltas.custos`, forma das sugestões).
Uma sugestão é certa quando todas as ligações dela são verdadeiras no tabuleiro.

## Escolha da regra (semente 17, 4 repetições por zona, todas as ligações melhor-mútuas guardadas)

Precisão das sugestões sem conectoras (uma solta a um grupo, ou dois grupos) por corte de custo × margem mínima (certas/total):

| zona | 0,8 / 1,1 (regra dos grupos entre soltas) | 0,8 / 1,3 | 1,2 / 1,3 | 1,2 / 1,5 | 1,0 / 1,5 |
|---|---|---|---|---|---|
| céu | 21/28 | 15/18 | 20/26 | 14/16 | 13/14 |
| montanha + vale | 10/16 | 6/11 | 9/16 | 9/9 | 8/8 |
| relva | 0/0 | 0/0 | 6/6 | 3/3 | 0/0 |

O que separa as certas das erradas é a margem (a 2.ª candidata muito pior do que a 1.ª), não o custo: uma ligação
sozinha a um grupo é pouca prova, e a peça certa quase nunca está no monte (na montanha 31 dos erros eram soltas reais
que ficaram em 1.º lugar). **Regra adotada: custo <= 1,2 e margem >= 1,5 em cada ligação** (`juntar.CUSTO_MAX`,
`juntar.MARGEM_MIN`), igual em todas as zonas. Com ela, todos os tipos: 27/29 certas.

## Validação noutra amostra (semente 29, 4 repetições, regra fixa)

| zona | crescer | juntar dois grupos | conectora | possíveis (soltas que tocam num grupo + pares de grupos que se tocam) |
|---|---|---|---|---|
| céu | 26/27 | 2/2 | 0/0 | 39 + 8 |
| montanha + vale | 9/12 | 2/2 | 0/1 | 40 + 12 |
| relva | 2/2 | 1/1 | 0/0 | 68 + 28 |

Total 42/47 certas (89 %); céu 97 %, montanha + vale 73 %, relva 3/3. Apanha ≈ 60 % das possíveis no céu, ≈ 20 % na
montanha + vale, ≈ 3 % na relva. As 5 erradas: uma ligação só, margem 1,5–1,8, custo 0,94–1,02 (2 são soltas reais).
Conectoras: 1/1 (semente 17) + 0/1 (semente 29): poucas para dizer alguma coisa [NT].

## Nos dados do Tiago (hoje)

13 grupos soltos, 369 soltas: **0 sugestões**. As duas ligações com margem >= 1,5 (P1794 e P1903 com o G0118) ligam
peças que o Tiago deixou de fora do grupo em «Só algumas»: contam como recusadas (`recusadas_dos_grupos`). As
sugestões aparecem com sacos novos.

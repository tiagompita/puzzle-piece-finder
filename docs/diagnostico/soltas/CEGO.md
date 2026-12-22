# Grupos entre peças soltas: medição às cegas (2026-12-15)

_Só leitura do projeto: correu numa cópia do projeto do PC do Tiago (log de 2026-12-15, 5359 linhas, modelo do corte aprendido `aprendido-2`). Guião: [`tools/diagnostico/soltas/cego.py`](../../../tools/diagnostico/soltas/cego.py). Resultados da validação: [`cego_semente11.json`](cego_semente11.json)._

> **Atualização 2026-12-22:** com as cores do scanner na arte, os grupos vêm sobretudo dos lugares sugeridos pela imagem: 49 em 49 certos às
> cegas fora do céu (`docs/diagnostico/imagem/LOCALIZAR.md` §5). O que se segue mede só o encaixe entre soltas.

## Pergunta

O programa sugere encaixes entre duas peças soltas que ainda não têm lugar? **Não sugeria** (o molde do buraco só sugere peça → lugar com vizinha montada; as gémeas entre soltas são a mesma forma, não vizinhas; os 17 quadrados 2×2 de 2026-11-10 saíram de um guião corrido uma vez, `tools/diagnostico/grupos_soltos/loose.py`). O saco amarelo que o Tiago vai digitalizar é sobretudo folhagem do vale: pela arte, ≈ 370 casas vazias amarelas, só 29 com vizinha colocada. Sem encaixe solta com solta quase nenhuma dessas peças dá sugestão.

## Método

Peças **colocadas** fingem-se soltas: numa zona escolhe-se uma região ligada de até 300 casas colocadas (a «zona do saco»), tira-se uma amostra de n peças ao acaso (o «saco digitalizado»), junta-se o monte real de hoje (2 soltas + 47 membros de grupos soltos) como distratores, e corre-se o caminho do produto (`src/encaixe/soltas.py`: custo de lado do molde do buraco, `fit.side_costs`; ligações melhor-mútuas com custo ≤ c e margem ≥ m; grupos coerentes pela ordem do custo, no máximo 8 peças). Uma ligação é certa quando as duas peças são vizinhas no tabuleiro com esses lados virados um para o outro; uma proposta é certa quando todas as ligações o são. Peças com contorno manual ficam de fora (o corte aprendido foi treinado com elas). Forma: a das sugestões (`fit.calibration`, corte aprendido).

Limite: quase não há peças colocadas no vale (11) nem na montanha (73); a folhagem amarela não tem verdade de terreno. Montanha + vale (84 peças, todas na amostra) é o substituto mais próximo de arte com textura; a relva é o pior caso (escura, sombra).

## 1. Primeiro olhar (semente 0, ligações sem regra de grupo)

Posição do parceiro verdadeiro entre todos os lados do monte (top-1), por lado com parceiro presente, n = 200:

| zona | índice | corte aprendido |
|---|---|---|
| céu | 75 % | 94 % |
| relva | 35 % | 45 % |

Montanha + vale (n = 84, semente 2, peso da cor 1): top-1 87 %. Na relva a cor junto ao corte muda muito (ΔE mediano 13 nas ligações certas contra 4 no céu): o custo das ligações certas fica em 1,7 contra 0,7 no céu. Baixar o peso da cor na relva sobe o top-1 de 38 para 59 %, ainda fraco; não foi mudado.

## 2. Regra escolhida e validação (semente 11, amostras novas; média por corrida, 3 corridas)

Regra do produto: **custo ≤ 0,8, margem ≥ 1,1, máximo 8 peças por proposta** (custo e margem escolhidos na semente 0; o máximo de 8 porque no céu denso saíam propostas de 49 peças, 83 % certas, e uma ligação errada estraga a proposta inteira).

| zona | n | pares vizinhos na amostra | ligações certas / propostas | propostas certas / total | peças em propostas certas / total |
|---|---|---|---|---|---|
| céu | 50 | 13 | 9,7 / 11,3 (85 %) | 6,3 / 7,7 (83 %) | 15 / 19 |
| céu | 100 | 63 | 44 / 48 (91 %) | 14,7 / 17,7 (83 %) | 49 / 63 |
| céu | 200 | 246 | 161 / 169 (95 %) | 31 / 35 (88 %) | 148 / 174 |
| montanha + vale | 50 | 21 | 4,0 / 4,3 (92 %) | 3,0 / 3,3 (90 %) | 6 / 8 |
| montanha + vale | 84 | 51 | 9 / 9 (100 %) | 8 / 8 (100 %) | 17 / 17 |
| relva | 50–200 | 24–238 | 0 / 0 | 0 / 0 | 0 |

Com corte 1,0 (margem 1,1): mais ligações mas menos certas (céu 50: 63 % das propostas; montanha + vale 84: 20/24 ligações, 73 % das propostas); na relva 12/12 certas a n = 200 só com corte 1,0. Ficou 0,8: menos sugestões e quase todas certas; uma proposta errada custa tempo na mesa.

[V] nos números acima; [NT] em peças amarelas reais.

## 3. O que isto diz sobre digitalizar 50 peças ou o saco inteiro

O número de pares vizinhos dentro do que está digitalizado cresce com o quadrado das peças: com n peças tiradas de R casas há ≈ 2R·(n/R)² pares (R ≈ 370 casas amarelas: 50 peças → ≈ 14 pares, 200 → ≈ 216). Na montanha + vale a regra apanhou ≈ 1 em 5 dos pares presentes. Com 50 peças amarelas: espera-se ≈ 3 propostas de 2 peças. Com o saco inteiro (> 200): dezenas. Recomendação: digitalizar o saco amarelo inteiro, aos poucos (as sugestões crescem a cada folha), em vez de parar nas 50.

## 4. O que falta

- **Crescer um grupo confirmado**: hoje só se propõe entre duas peças soltas; uma solta que encaixe num grupo já confirmado não é proposta (as peças do grupo deixam de ser soltas). É o passo seguinte.
- A cor junto ao corte na arte com textura (relva): a regra não erra, mas quase não sugere.
- Quando a thread do recorte trocar o modelo para «+ textura», repetir este guião.

## Mínimo de 4 peças por sugestão (pedido do Tiago, 2026-12-15 noite)

`python tools/diagnostico/soltas/cego.py <cópia> --ns 50,100,200 --reps 3 --cortes 0.8,1.0,1.2 --margens 1.0,1.1 [--min-pecas 4|3]`
(semente 11, corte aprendido `aprendido-2`; média por corrida). Regra do produto (custo ≤ 0,8, margem ≥ 1,1):

| zona | n | todas (certas / total) | 4+ (certas / total) | certas escondidas pelo 4 | 3+ (certas / total) |
|---|---|---|---|---|---|
| céu | 50 | 6,3 / 7,7 | 0,3 / 0,7 | 6,0 | 2,0 / 2,3 |
| céu | 100 | 14,7 / 17,7 | 4,7 / 6,7 | 10,0 | 9,3 / 12,3 |
| céu | 200 | 31,0 / 35,3 | 19,7 / 22,7 | 11,3 | 23,3 / 27,3 |
| montanha+vale | 51 (todas) | 8,0 / 8,0 | 0 / 0 | 8,0 | 1,0 / 1,0 |
| relva | 50–200 | 0 | 0 | 0 | 0 |

Leitura: o mínimo de 4 tira quase tudo com 50 peças e na montanha/vale (aproximação da folhagem amarela: só há 51
colocadas lá), onde as ligações certas formam pares e trios, não cadeias; com 200 peças do céu fica com 2/3 das certas.
Afrouxar os limiares para chegar a grupos de 4 não serve (montanha+vale c ≤ 1,0: 1 certa em 3). A precisão das de 4+ no
céu com n 100 é 70 % (uma ligação errada estraga o grupo inteiro). Produto: `soltas.MIN_PECAS = 4`.

## Grupos a partir das sugestões de lugar (2026-12-15 noite, pergunta do Tiago)

O Tiago viu na zona amarela muitos lugares vizinhos com sugestão («lugar provável», tracejado) e nenhum grupo sugerido.
Causa: essas sugestões são gémeas «ambíguas» (a forma aceita a gémea, mas há 2–3 candidatas e a imagem não decide no
vale) e o cálculo dos grupos entre soltas não as lia: só procurava lados que fossem o melhor um do outro entre todas as
soltas. Agora `soltas.ligacoes_previstas` junta duas sugestões em células vizinhas quando os lados virados um para o
outro encaixam (custo ≤ `CUSTO_PREVISTO` 2,0; nas colocadas, lado previsto: certas ≤ 2,0 céu 99,6 %, montanha 91 %,
relva 64 %; falsas 0,6–2 %).

Nos dados do PC (log 5754 linhas, 73 sugestões com lugar: 58 vale, 10 montanha, 5 relva; aglomerados de 16, 12 e 6
células): 37 pares de sugestões vizinhas com pose. Custo mediano 2,72 (p25 2,26); só 7 ≤ 2,0, nenhum grupo de 4.
Decomposto: forma rms mediana 0,51 mm (vizinhas verdadeiras 0,32–0,45) e cor ΔE 23 (verdadeiras 4–14). As peças
sugeridas lado a lado, em geral, NÃO encaixam umas nas outras: a maioria destas sugestões de gémea está provavelmente
na candidata errada (das 2–3 que passam a forma). Guião: `tools/diagnostico/soltas/vizinhas_sugeridas.py`.

### Validação das sugestões pelas vizinhas sugeridas (2026-12-15 noite, pedido do Tiago)

`soltas.pares_previstos` + `validacao_vizinhas`: cada cartão sem peça ao lado leva as sugestões vizinhas que encaixam
nele (custo ≤ 2,0) e as que não encaixam (custo maior ou lado impossível). Só com «não encaixa» e nenhum «encaixa», o
cartão desce para o fim dos «sem peça ao lado» e diz porquê; nenhum sai (não se sabe qual das duas está errada). Nos
dados do PC: 73 sugestões com lugar, 35 sem vizinha sugerida, 25 só com vizinhas que não encaixam (descem), 10 mistas,
3 só com vizinhas que encaixam.

### Contactos que nenhuma ligação cobre (2026-12-16)

O G0118 do Tiago tinha P1794 e P1810 lado a lado com dois encaixes frente a frente: `layout` só testava as ligações.
Agora `agrupar(contacto=soltas.contacto_de(...))` recusa uma ligação que ponha lado a lado duas peças que não podem
encaixar. `cego.py` (5 repetições; `--sem-contactos` = antes): céu n100 propostas certas 17,0/19,8 → 17,4/20,0; n200
com 4+ peças 18,4/20,6 → 18,0/20,4; montanha+vale e relva iguais. Nos dados do PC (6 propostas respondidas):
2 inteiras certas, 4 «está diferente», 14 das 23 ligações mantidas.


## 2026-12-16 (2.ª volta): grupos que cabem no tabuleiro pelos lados lisos

`cego.py --sem-lisos` = antes. 5 repetições, corte 0,8 margem 1,1: céu n100 propostas certas 15,6/19,8 → 16,2/19,6
(79 → 83 %); céu n200 4+ peças 15,4/19,6 → 15,4/19,2; montanha+vale (6/6) e relva (0) iguais. Nenhuma certa perdida.

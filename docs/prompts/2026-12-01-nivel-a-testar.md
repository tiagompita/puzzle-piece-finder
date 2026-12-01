# 2026-12-01 — Buracos óbvios sem sugestão + nível «a testar»

## Porquê

Desde 2026-11-30 20h o log tem «alta» 45/45, «uma_vizinha» 17/18 (falha P0127 em (13,60), forma) e cartões de grupo 3/3. Ao montar, o Tiago viu buracos com 3 e 4 vizinhas sem nenhuma sugestão (hoje no céu: (5,33), (8,11), (9,62), com 3 vizinhas). Antes de mudar regras: diagnosticar porquê (ponto A); depois, um nível «a testar» abaixo das sugestões atuais, só em zonas com `dE_p90` calibrado (ponto B).

## Decisões

### Fixado ANTES de medir (escrito antes de correr o leave-one-out e a contagem por faixa)

**Faixas do nível «a testar»** (só zonas com `dE_p90`, hoje o céu; sempre «a confirmar por ti»; depois dos níveis atuais; contador e pausa próprios por faixa, ≥ 3 rejeições nas últimas 20):

| faixa | vizinhas | custo | margem (d2/d1) |
|---|---|---|---|
| `testar_2a` | m ≥ 2 | d1 ≤ `t_abs` | 1,30 ≤ margem < `margin_min` (1,5) |
| `testar_2b` | m ≥ 2 | d1 ≤ `t_abs` | 1,15 ≤ margem < 1,30 |
| `testar_2c` | m ≥ 2 | d1 ≤ `t_abs` | margem < 1,15 |
| `testar_1a` | m = 1 | d1 ≤ `t_abs` | 1,30 ≤ margem < `margin_one` (1,5) |
| `testar_1b` | m = 1 | d1 ≤ `t_abs` | 1,15 ≤ margem < 1,30 |

- m = 1 com margem < 1,15: nenhuma faixa (o diagnóstico do céu deu ≈ 1 em 4 errada já no top-3 a 1 vizinha; não vale o tempo do Tiago).
- Fronteiras 1,30 e 1,15 como valores por omissão no código (`FitCalibration`), lidos do perfil se existirem (`calibration.buraco.testar`); o `puzzle.json` não muda nesta ronda (mudá-lo invalida as caches de tiras e lados).
- **Critério de ligar uma faixa** (por omissão): precisão estimada no leave-one-out (peças de lotes, mistura com π = 0,78 como na regra (a)) ≥ 0,70. Uma faixa abaixo fica desligada e vai para as decisões pendentes (a pausa a 3 em 20 pararia uma faixa assim quase logo).
- **Afetação por camadas:** alta → uma_vizinha → `testar_2a` → `testar_2b` → `testar_2c` → `testar_1a` → `testar_1b` → resto. As camadas novas vêm depois das duas atuais, por isso as sugestões `alta` e `uma_vizinha` não mudam (teste). Um cartão «a testar» só aparece quando a 1.ª do buraco sobrou das camadas de cima e a afetação lha dá (a mesma regra de hoje: nunca se mostra a 2.ª no lugar da 1.ª).

**Ponto A(3) (frase «provavelmente ainda não foi digitalizada»):** a frase aparece no painel de um lugar do céu (zona com `dE_p90`) com m vizinhas quando a 1.ª tem d1 > `t_abs` (ou nenhuma candidata), só para os m em que o leave-one-out der P(d1 > `t_abs` | peça presente) ≤ 10 %.

**Ponto A(4):** buracos com m ≥ 3, d1 ≤ `t_abs` e margem < `margin_min`: se a precisão do top-1 no leave-one-out (peça presente) for ≥ a da «alta» no mesmo leave-one-out, ficam sempre com cartão (a regra de ligar a faixa não os desliga); senão seguem a regra das faixas.

## Prompt verbatim

Ronda: buracos óbvios sem sugestão + nível «a testar». Ficheiro: docs/prompts/2026-12-01-nivel-a-testar.md.

Contexto [V, log desde 2026-11-30 20h]: alta 45/45, uma_vizinha 17/18 (falha P0127 (13,60), forma), cartões de grupo 3/3.

A. Primeiro, diagnóstico (antes de mudar regras). O Tiago viu, ao montar, buracos com 4 vizinhas (e 3) sem nenhuma sugestão. Hoje no céu: (5,33), (8,11), (9,62) com 3 vizinhas. (1) Para estes e para cada momento do log desde 2026-11-30 20h (replay), listar os buracos do céu com ≥ 3 vizinhas sem cartão e o motivo de cada um (d1 > t_abs = peça provavelmente ausente; margem; peça noutra camada/afetação; peça em grupo; peça rejeitada antes; defeito). (2) Se for defeito: teste que falha e correção. (3) Se for peça ausente: o painel do lugar diz em palavras simples «A peça deste lugar provavelmente ainda não foi digitalizada» (com o critério medido no leave-one-out das colocadas: com que frequência d1 > t_abs com a peça presente). (4) Buraco com ≥ 3 vizinhas e 1.ª com d1 ≤ t_abs nunca fica sem cartão por causa da margem sozinha: medir no leave-one-out se a 1.ª com ≥ 3 vizinhas e margem < margin_min acerta; se a precisão ≥ a da alta, passa a ser mostrada.

B. Nível «a testar» abaixo das sugestões atuais, só em zonas com dE_p90 calibrado (hoje o céu): (i) m ≥ 2, d1 ≤ t_abs, margem < margin_min; (ii) m = 1, d1 ≤ t_abs, margem < margin_one. Cada um em 2–3 faixas de margem com fronteiras fixadas ANTES e escritas no ficheiro da ronda (contar quantas sugestões cada faixa dá hoje numa cópia e o top-1 em leave-one-out). Cartões «a testar» (sempre «a confirmar por ti», faixa em palavras simples, depois dos níveis atuais), afetação por camadas (as faixas só recebem peças que sobram). Contador por faixa, pausa a ≥ 3 rejeições nas últimas 20 por faixa, reativar e números no Diagnóstico. Teste: alta e uma_vizinha dão as mesmas sugestões que antes.

Regras do CLAUDE.md (cópia para medir, esperas/timeouts, verify completo (toca fit.py), suite uma vez no fim, prova da GUI, graphify, commits sem co-author). HANDOFF «Para o Tiago testar»: como usar o nível «a testar» e o que observar. Resposta final nos blocos Consegui / Não consegui / Onde verificar / Precisa de ti.

## Resultado para o Tiago

(por preencher)

## Resultado técnico

(por preencher)

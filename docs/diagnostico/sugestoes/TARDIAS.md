# Sugestões que só aparecem tarde (2026-12-21)

Pedido do Tiago: peças digitalizadas há dias (saco 11; grupo só com peças dos sacos 1 e 5) só apareceram como
sugestão depois de importar outro saco, num lugar onde nada mudou. Dados: o `log.jsonl`, o `previsoes.jsonl`, a
`import_queue.jsonl` e os registos do servidor de 14–21/12 copiados do PC dele (ramo temporário
`claude/project-thread-rzp1tn`, `diag/2026-12-21/`, apagado no fim).

Linha do tempo das importações: saco 11 a 16/12 00:06; saco 1 (extra) a 16/12 22:29; sacos 2 e 5 a 17/12 19:43;
saco 3 a 21/12 15:11. Cada importação corre a consulta completa.

## Causa 1: gémea sem peça montada ao lado = «guardar à parte» (desenho, não falha)

Uma gémea cuja célula não tem nenhuma vizinha montada fica `guarda_posicao` (`src/encaixe/query.py` `fetch_group`): no
Montar é um cartão «Colocar aqui, por confirmar» no fim da fila, e sai da fila com o interruptor «Só onde já há peças
ao lado» (`novo-so-encaixe`). Passa a cartão normal no momento em que a célula ao lado recebe uma peça. Do log
(`fetch_listed`, `encaixe: nao_testado` = sem vizinha):

| peça (saco) | célula | sugerida desde | cartão normal | causa (colocação ao lado) |
|---|---|---|---|---|
| P1872 (11) | (41,15) | 16/12 00:11 | 17/12 00:39:27 | P1975 (saco 1) em (42,15) às 00:39:27 |
| P2137 (5) | (42,45) | 17/12 19:49 | 21/12 15:27:03 | P2205 (saco 3) em (43,45) às 15:27:02 |
| P1725 (12) | (41,45) | 15/12 19:23 | 21/12 15:27:21 | P2137 (saco 5) em (42,45) às 15:27:20 |

[V] nos dados do Tiago. Não se mexeu nesta regra: é a regra do Tiago (`fetch_group`, «nenhuma exceção por origem»).

## Causa 2: gémea com uma só candidata escondida até chegar uma rival pior (falha, corrigida)

Regra de 2026-11-01 (`src/encaixe/twin.py`): se só uma peça solta passa classe + cordas, a gémea não é proposta (`sem`,
`fetch.json` → `suprimidas`). Uma peça nova pior que também passe dá uma «margem» e a mesma peça passa a ser proposta.
O grupo G0129 (P1993, P2001, P2158, P1971): P2001/P2158/P1971 eram gémeas sugeridas para (37,6), (36,6), (37,7) desde
16–17/12, ligadas pelo lugar (3 peças, abaixo do mínimo de 4 de `soltas.MIN_PECAS`); a P1993 para (38,6) só entrou na
lista na consulta completa de 21/12 15:17 → 4 peças → grupo mostrado (registo do servidor: 0 → 2 propostas às 15:19).

Reproduzido numa cópia do projeto no PC (código `e6e2cd4`, log cortado antes de 15:31) [V]:

* consulta da gémea de P1205 (10,59) → (38,6) com o saco 3: 2 passam classe + cordas, P1993 d1 0,608 mm (imagem ΔE
  15,2) e P2169 (saco 3) d1 0,926 mm → margem 1,52 → `ambigua`, proposta;
* sem as peças do saco 3: só P1993 passa → «candidata única, não proposta» → suprimida. A forma da P1993 é a mesma.
* Mais 3 com o mesmo padrão nesse dia: P1999 (saco 1) para (35,35) d1 0,337; P1670 (saco 12) para (33,55) d1 0,300;
  P1773 (saco 12) para (34,52) d1 0,334. Nenhuma proposta anterior mudou de peça. No `fetch.json` desse momento ainda
  havia 4 suprimidas por candidata única.

Correção (`src/encaixe/twin.py` `LONE_PROPOSED`, `find_twin(lone=)`): uma candidata única passa a `ambigua` (nunca `aceite`,
não há margem), com o teste de imagem como as outras; `candidata_unica: true`; `single_candidate` fica None (nada a
suprime). `lone=False` dá a regra antiga. Entra na assinatura das regras da lista (`query.regras_assinatura`), por isso
a primeira consulta depois de atualizar refaz a lista inteira.

Medido nos testes de verdade de terreno [V]:

* E-real-2 (188 peças, 10 608 pares negativos + 4 950 céu-céu): propostas em pares negativos com a regra nova: 0
  (`tests/test_twin_real.py::test_ereal2_find_twin`, `negative_with_lone`); nenhuma proposta antiga muda;
* BE(5,5): a candidata única `f1p1 #6`, confirmada fisicamente como a forma certa (EREAL2.md), passa a `ambigua` com
  ΔE 10,8; nenhum outro BE ganha proposta;
* E-sym A1→B2: 6 candidatas únicas com d1 ≤ t95, todas a gémea certa (top-1 20/20).

## Registo novo para o próximo caso

* `projects/<id>/historico_sugestoes.jsonl` (fora do git, só acrescentar, só quando muda): `tipo: lista` (cartões com
  `ao_lado`, escondidas com o motivo) depois de cada consulta, e `tipo: grupos` (grupos mostrados e pequenos, ligações)
  depois de cada passagem dos grupos entre soltas (`src/encaixe/historico.py`).
* `python -m src.encaixe.historico --project projects/alpes P1993 [--grupo G0129]`: a linha do tempo da peça (entrada, cada
  mudança na lista com «guardar à parte»/«cartão normal» e a colocação ao lado que a causou, escondida e porquê,
  grupos pequenos/mostrados, primeiro estado em que é a 1.ª de um buraco nas previsões e o que mudou). Funciona já para
  o passado só com o log (sem escondidas nem grupos pequenos, que antes não eram guardados).

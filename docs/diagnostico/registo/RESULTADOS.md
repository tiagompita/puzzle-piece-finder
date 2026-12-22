# O que o registo de 2026-12-02 ensina — resultados (ronda 2026-12-03)

Critérios das regras propostas: `privado/prompts/2026-12-03-registo.md` (commit `7b4f6cb`, antes de qualquer medição de
regra). Guiões em `tools/diagnostico/registo/` (só leitura; o que corre o ranking correu em cópias
`%TEMP%\ppf_registo\alpes` e `alpes_b`, log sha1 `53d9d1d1…`, 4971 linhas, igual ao real). JSON ao lado deste ficheiro.

**Período.** O registo do servidor tem arranques às 01:36, 12:55 e **21:58:24** de 2026-12-02 (não às 14:46); o log não
tem eventos entre 13:08:15 e 22:02:03. Período = 21:58:24 → 00:09:21 (eventos 4010–4970) [V].

**Contagens do pedido confirmadas [V]:** 277 `hole_confirmed` (alta 117, testar_2a 57, fim_zona 51, testar_1a 25,
uma_vizinha 20, testar_3 7) e 33 `hole_rejected` (fim_zona 30; alta, uma_vizinha, testar_2a 1 cada; uma delas, P1389
(14,6) às 22:21:43, desfeita às 22:21:49 e repetida às 22:22:48); 36 `rejection_noted` (33 «forma», 3 «imagem»); 280
`placed` (277 buraco + 3 manual); 9 `section_anchored`; 1 `holes_alta_resumed` (23:04:17, regra `fim_zona`); 1 report
(R0039). **Correção:** dos 9 grupos, 7 foram fixados por um **cartão de grupo** do Montar (`anchor.origem: grupo`: uma peça
de um grupo do Tiago ganhou um buraco `alta`/`uma_vizinha`); só G0074 e G0069 (grupos do legado, folhas de blocos) foram
fixados à mão no painel do grupo.

Convenção: «cartão possível» = no estado do registo de previsões a peça é a 1.ª, o buraco tem regra, a afetação dá-lha e
a regra não está em pausa (o servidor não grava o cartão no ecrã: é um limite superior).

## 1. Tempo até preencher (`p1_tempo.py`, `p1_tempo.json`)

306 lugares preenchidos no período (não desfeitos), todos no céu (284 nas filas 1–14, 22 nas filas 15–17). Tempo em
minutos de relógio desde que o lugar ficou com o nº de vizinhas que tinha ao ser preenchido (início cortado às 21:58 quando
era anterior), e peças postas entretanto. Mediana / p90 / máx. [V]:

| vizinhas ao preencher | n | espera (min) | peças entretanto | desde a 1.ª do ranking (min) | desde «cartão possível» (min) | sem cartão antes |
|---|---|---|---|---|---|---|
| 4 | 12 | 8,1 / 117,8 / 126,0 | 27 / 299 / 305 | 4,3 / 17,5 / 17,5 | 4,3 / 17,5 / 17,5 | 3 |
| 3 | 62 | 0,9 / 8,2 / 26,7 | 2 / 27 / 46 | 1,1 / 9,8 / 26,7 | 1,1 / 9,8 / 26,7 | 4 |
| 2 | 151 | 1,8 / 24,6 / 128,0 | 3 / 70 / 326 | 1,9 / 21,0 / 102,9 | 1,5 / 16,0 / 99,2 | 14 |
| 1 | 81 | 4,3 / 46,0 / 97,7 | 10 / 137 / 224 | 2,8 / 41,8 / 97,7 | 2,1 / 23,7 / 97,7 | 9 |

| via | n | espera (min) | peças entretanto | desde «cartão possível» (min) |
|---|---|---|---|---|
| alta | 117 | 0,9 / 8,9 / 17,7 | 1 / 21 / 55 | 1,0 / 9,5 / 17,7 |
| uma_vizinha | 20 | 1,1 / 6,0 / 7,9 | 2 / 16 / 23 | 1,1 / 6,0 / 6,2 |
| testar_2a | 57 | 2,5 / 17,4 / 43,5 | 6 / 46 / 95 | 2,4 / 17,4 / 35,3 |
| testar_1a | 25 | 1,4 / 41,0 / 64,2 | 2 / 104 / 167 | 1,0 / 3,7 / 35,7 |
| testar_3 | 7 | 1,4 / 13,3 / 13,3 | 3 / 13 / 13 | 1,4 / 13,3 / 13,3 |
| fim_zona | 51 | 15,6 / 52,7 / 88,9 | 43 / 137 / 309 | 6,1 / 23,9 / 76,7 |
| cartão de grupo (membros) | 19 | 11,0 / 97,7 / 102,9 | 28 / 224 / 276 | 7,7 / 97,7 / 99,2 |
| grupo fixado à mão (membros) | 7 | 28,0 / 128,0 / 128,0 | 88 / 326 / 326 | nunca |
| peça à mão | 3 | 117,8 / 126,0 / 126,0 | 299 / 305 / 305 | nunca |

Por zona: filas 1–14 (n 284) 2,2 / 36,2 / 128,0; filas 15–17 (n 22) 0,4 / 17,6 / 64,1, 9 sem cartão antes (sem `dE_p90`
na montanha: só `alta` dá lá cartão).

Leitura: o que tem cartão sai depressa (mediana ≈ 1 min desde o cartão nas regras seguras); o `fim_zona` espera mais porque
vem no fim do saco e esteve 42 + 11 min em pausa; os lugares de 4 vizinhas esperam pouco **quando** o programa tem a peça
(mediana 4 min) e esperam a noite inteira quando não a tem (as 3 peças à mão, ponto 2). «Sem cartão antes» das regras
seguras (alta 11) são sobretudo lugares preenchidos sem nenhum estado gravado no meio (o registo de previsões só grava os
estados publicados; com a especulação um clique pode saltar um estado) [V, limite do registo].

**Os 10 piores (m ≥ 2, por espera) [V]:**

| lugar | peça | via | m | espera (min) | peças entretanto | o que se passou (tempo por motivo, s) |
|---|---|---|---|---|---|---|
| (14,8) | P0836 | grupo à mão (G0074) | 2 | 128,0 (desde o arranque) | 326 | peça fora do pool o tempo todo (membro de um grupo do legado: nunca proposta sozinha) |
| (14,56) | P1013 | à mão | 4 | 126,0 (desde o arranque) | 305 | nunca no top 3 (custo infinito: corte duro das cordas num lado, ponto 2) |
| (8,17) | P1029 | à mão | 4 | 117,8 | 299 | nunca no top 3 (custo infinito: corte duro das cordas, ponto 2) |
| (11,13) | P0170 | cartão de grupo G0102 | 2 | 102,9 | 276 | cartão possível 96 min (peça de grupo do Tiago: o Tiago fixou o grupo mais tarde), 3 min noutro cartão, 3 min em pausa |
| (8,25) | P1323 | fim_zona | 2 | 88,9 | 309 | 56 min em 2.º lugar, 10 min em pausa, 23 min com cartão possível |
| (14,7) | P0837 | grupo à mão (G0074) | 2 | 87,0 | 229 | fora do pool (grupo do legado) |
| (7,27) | P1227 | fim_zona | 2 | 76,7 (desde o arranque) | 306 | 41 min em pausa do `fim_zona`, 35 min com cartão possível |
| (11,14) | P1063 | cartão de grupo G0102 | 2 | 76,2 | 192 | 76 min com cartão possível (grupo fixado mais tarde) |
| (8,31) | P1359 | fim_zona | 2 | 52,7 | 121 | 33 min em 2.º lugar (a 1.ª era P1095, recusada aqui às 23:10), 19 min com cartão |
| (8,43) | P1005 | cartão de grupo G0106 | 2 | 48,0 | 103 | 37 min afetação noutro buraco, 9 min com cartão |

## 2. O que o Tiago resolveu à mão (`p2_mao.py`, `p2_mao.json`, figuras `p2/`)

Estado imediatamente antes de cada colocação, ranking completo do lugar sem excluir rejeitadas [V]:

| peça | lugar | m | posição da peça certa | porquê | a 1.ª do servidor |
|---|---|---|---|---|---|
| P1029 | (8,17) | 4 | **custo infinito** | na rotação certa (θ 138,9° contra 136,2° do Tiago) o lado N tem corda 15,80 mm (erodida) contra 17,97 da vizinha P1439: \|Δ\| 2,16 > corte duro 2,0 mm; os outros três lados batem bem (custo 1,09 / 1,21 / 0,93). A peça mede 18,1 / 18,4 / **16,7** / 19,3 mm (figura `p2/p2_P1029.png`). | P1009, d1 3,97 > `t_abs` 2,67: «sem» |
| P1013 | (14,56) | 4 | **custo infinito** | rotação certa (θ −178,7° contra −178°): lado S \|Δ\| 2,14 mm > 2,0 (N 1,40, só penalização). A peça é mais larga do que alta no índice (17,0 / 20,4 / 16,4 / 20,6 mm, figura `p2/p2_P1013.png`) e as vizinhas N/S têm 18,1 / 17,4. Peça irregular ou cantos mal lidos: [NT, ver na mesa]. | P0969 (recusada às 23:50), depois P1432 d1 3,17 > `t_abs` |
| P1291 | (8,24) | 4 | **1.ª, J 1,14, margem 2,9 para a 2.ª** — mas **excluída**: recusada nesse lugar em 2026-12-01 17:52 (`uma_vizinha`, m = 1, margem 1,66) | a recusa nunca expira | P1481, d1 3,34 > `t_abs` |

Grupos fixados à mão [V]: **G0074** (2 peças, folha de blocos) e **G0069** (5 peças): grupos do legado, membros fora do
pool do ranking (só os grupos do Tiago entram como peças individuais, F4b); os 3 candidatos guardados pelo solve do legado
não incluem a âncora que o Tiago fixou (G0074: 1.º (10,8) margem 1,07; G0069: 1.º (13,20) margem 1,03), e
`grupos.likely_place` dá «sem lugar» (margem < 1,5). Os 7 grupos dos cartões também tinham candidatos do legado errados e
margem 1,00–1,13: foram apanhados porque uma peça deles ganhou um buraco (F4b).

### 2b. Regras (critérios C2a / C2c fixados antes; `p2_regras.py`, `p2_regras.json`)

- **R2a «resgate das cordas»** (356 estados do registo de previsões desde 2026-12-02 01:36): **2 propostas distintas, 2
  certas** — P1029 em (8,17) desde o 1.º estado do registo (m = 3, d1 1,53, margem 1,74; o Tiago pô-la à mão ≈ 22 h depois)
  e P1013 em (14,56) às 23:50 (m = 4, d1 1,65, margem 1,78; à mão às 00:04). **C2a passa [V]** (apanha 2 das 3; precisão
  1,0 ≥ 0,5), com n = 2: pouca evidência, mas 0 cartões errados a mais no período.
- **R2c «grupos do legado no pool»** (58 estados do período, 1 em 5, + os antes das fixações; 62 membros do legado): 13
  propostas distintas de membros do legado, 7 com verdade, **3 certas** (P0836 e P0837 de G0074 nos lugares certos desde o
  início do período, ≈ 2 h antes da fixação à mão; P0861 em (15,48)), 4 erradas, 6 em lugares ainda vazios; tira 12
  cartões de outras peças, 2 deles certos (P1097 (13,50), P1400 (9,23)) e 5 errados (P1100, P1250, P1293, P1321 em
  (14,7)/(14,8), substituídos pelas peças certas de G0074). Apanha G0074; não apanha G0069. **C2c [F]**: precisão 3/7 =
  0,43 < 0,5 (as outras duas condições passam).

## 3. Recusas (`p3_recusas.py`, `p3_recusas.json`)

32 recusas em pé no período (+1 desfeita). Motivo anotado: «forma» 30, sem nota 2 [V].

- **Destino das peças recusadas no fim do log [V]:** noutro lugar 26, ainda por pôr 6, **no mesmo lugar 0** (nenhum erro
  na mesa nem acerto tardio no período). As 26 ficaram a 2–35 células do lugar recusado (mediana 10); nenhuma na gémea.
- **O lugar certo da peça recusada já era buraco?** Não em 16 das 26 (o lugar dela ainda não tinha vizinhas: o programa
  não a podia propor lá) + 6 ainda por pôr = **22 de 32**. Em 10 sim, e em **7 delas a peça recusada era a 1.ª no seu
  próprio lugar**, mas a afetação mandou-a para o lugar errado (todos com margem baixa; 5 dessas 7 são P1001 ×3 e P1095 ×2,
  cujo lugar certo é (15,39)/(15,40), filas 15–17, fora do `fim_zona`: peças de céu entre picos a competir no céu de cima).
- **Quem ficou no lugar recusado:** no estado da recusa a peça certa era 2.ª em 7, 3.ª em 7, fora do top 3 em 15, lugar
  ainda vazio em 3.
- **Outras causas procuradas [V]:** nenhuma vizinha do lugar foi rodada ou tirada depois (0/32: nada de «vizinha mal
  posta»); nenhuma peça recusada foi re-segmentada; 1 com report (não). Rotação: 0 `piece_rotated` em confirmações do
  `fim_zona`. **Sombra S/O:** não medido aqui [NT].
- **Peças e lugares repetidos:** P1001 recusada 3 vezes (3 lugares), P1107 e P1095 2 vezes; (7,38) e (13,27) 3 recusas
  cada, (8,41), (10,50), (13,47) 2.

**«Fim do céu» 64 % contra o teto (51/80 confirmados, 29 recusas em pé) [V]:**

| faixa (`FIM_FAIXAS`) | mesa (acertos / falhas) | precisão (IC 95 %) | teto B2 |
|---|---|---|---|
| m = 2, margem < 1,30 | 26 / 4 | 0,87 (0,70–0,95) | 1,00 |
| m = 1, margem 1,15–1,30 | 14 / 5 | 0,74 (0,51–0,88) | 0,86 |
| m = 1, margem < 1,15 | 11 / 20 | **0,35** (0,21–0,53) | 0,77 |

Porquê: (1) **não é a mistura de faixas**: a pior faixa pesa 31/80 = 39 % na mesa contra 82/192 = 43 % nas células
correspondentes de B2; a diferença está **dentro** de cada faixa (viés de seleção, já escrito antes da medição B2: os
lugares que sobram são os que as outras regras não quiseram, mais difíceis do que os de B2 com a mesma margem); (2) **o mundo não
estava fechado**: B2 tirava 30 peças de lugares da fronteira e todas as peças tiradas tinham o seu lugar como buraco; na
mesa 22 das 32 recusas eram peças cujo lugar ainda não era buraco (ou ainda por pôr), e 5 eram peças das filas 15–17 que o
`fim_zona` não cobre: «todas as peças da zona estão digitalizadas» não quer dizer «o pool só tem peças dos buracos da
zona»; (3) com m = 1 e margem < 1,15 o 2.º candidato está a menos de 15 % e há muitas peças parecidas no céu.

## 4. Pausas (`p4_pausas.py`, `p4_pausas.json`)

Pausas no log inteiro (refeitas com `fit.rule_counter`) [V]:

| regra | disparo | janela no disparo | reativada | 20 decisões seguintes | «justa»? (< 1 − k/20) |
|---|---|---|---|---|---|
| testar_3 | 2026-12-02 01:58:41 | 4 / 7 (as 3 falhas no mesmo lugar (14,56)) | 12:58:07 | 11 / 11 certas | não |
| fim_zona | 22:21:43 (desfeita 22:21:49), 22:22:48 | 11 / 20 | 23:04:17 | 15 / 20 certas (0,75 > 0,55) | não |
| fim_zona | 23:58:26 | 11 / 20 | (em pausa no fim) | — | — |

- **Depois do «reativar» das 23:04 [V]:** `fim_zona` 31 certas / 16 recusas (0,66); no mesmo intervalo `alta` 68/1,
  `testar_2a` 25/1, `testar_1a` 4/0, `testar_3` 4/0, `uma_vizinha` 2/1.
- **Justa ou sensível?** Com a precisão real do `fim_zona` (0,637), a probabilidade de uma janela de 20 ter ≥ 9 falhas é
  0,28: a pausa dispara quase por acaso a cada 20 cartões; o k = 9 foi tirado do teto de B2 (0,768). Não houve uma causa
  a corrigir (depois de reativada a precisão manteve-se). A pausa do `testar_3` foi local: 3 recusas no mesmo lugar e
  depois 11/11 noutros. Conclusão: **demasiado sensível**, e sensível à coisa errada (repetições num lugar).
- **R4 «pausa pela causa»** (critério C4): (a) 13 decisões no log inteiro em lugares com ≥ 2 recusas desde a última
  vizinha: 4 certas, 9 erradas (0,31 ≤ 1/3, n ≥ 5) → **(i) passa [V]**; (b) pausas de regra no log inteiro: hoje 3, R4 0 →
  **(ii) passa [V]**; nenhuma pausa de hoje foi «justa» → **(iii) passa (vacuamente) [V]**. Nota: as 4 certas que (a)
  bloquearia vieram depois de peças novas digitalizadas ou de outras candidatas saírem (o lugar não ganhou vizinha); R4
  atrasá-las-ia.

## 5. Recusa que expira (`p5_expira.py`, `p5_expira.json`)

Log inteiro: 94 recusas em pé (61 buraco + 33 teste); em 38 o lugar ganhou vizinhas depois da recusa com a peça ainda no
pool [V].

- **R5 disparou 1 vez: acerto 1, incómodo 0 [V].** P1291 em (8,24): recusada em 2026-12-01 17:52 (m = 1, `uma_vizinha`,
  margem 1,66); às 18:07 o lugar tinha 2 vizinhas e P1291 era a 1.ª com regra `alta`, d1 1,09, margem 2,07. Na realidade
  o Tiago pô-la à mão 30 horas depois (2026-12-03 00:03).
- Das 94 recusas, 2 peças acabaram no lugar recusado (P1291, e P0127 em (13,60), cujo lugar nunca ganhou vizinha antes de
  ela lá ser posta: R5 não a podia apanhar).
- **C5 [F]:** pede ≥ 3 acertos; houve 1 (e 0 incómodos). A regra não incomodou ninguém, mas não há casos suficientes para
  a dar por boa pelo critério fixado.

## 6. O céu que ainda não é sugerido (`p6_ceu.py`, `p6_ceu.json`; estado no fim do log)

- **Filas 1–14: 11 lugares vazios [V]**, quase todos no canto (12–14, 2–5) e (14,14)/(14,15): 3 sem vizinha, 7 com
  d1 > `t_abs` (nenhuma peça digitalizada encaixa: a peça certa provavelmente não está no pool, ou está mal lida como
  P1029/P1013), 1 (14,15) com cartão `fim_zona` mas a regra está **em pausa** (desde as 23:58).
- **Filas 15–17 (arte de céu): 23 lugares vazios [V]**: 9 sem vizinha, 13 com candidata razoável mas sem regra (zona
  montanha sem `dE_p90`: «a imagem ainda não decide»; várias com margem 1,7–2,5), 1 d1 > `t_abs`.
- **Peças por pôr [V]:** 31 soltas no pool (pela cor média, a célula vazia mais parecida é de céu 1–14 em 6, céu 15–17 em
  2, outra arte em 23; heurística grosseira), 0 em grupos do Tiago por fixar, **55 em grupos do legado por fixar** (27
  grupos, fora do pool; vários com candidatos guardados nas filas 15–17: G0071, G0073, G0080, G0084–G0089).
- **O que falta:** (a) no céu de cima, ≈ 7–8 lugares sem peça que encaixe: digitalizar (ou encontrar) as peças que faltam,
  ou ver se estão mal lidas; (b) reativar o `fim_zona` (ou a regra R4); (c) no céu entre picos, as peças estão sobretudo em
  grupos do legado e há sugestões boas bloqueadas só pela zona: ligar lá o `fim_zona` (decisão do Tiago, pendente) e/ou a
  regra R2c.

## 7. Saco 7 nº 1 (P1184, R0039) (`p7_p1184.py`, `p7/`)

- **Folha original [V, visto]** (`images/pieces/lotes/lote07_20261108_162123_lote7.jpg`, peça 0 de S0034): há um
  retângulo verde pintado por cima do encaixe esquerdo (figura `p7/p7_original_recorte.jpg`); o contorno guardado segue o
  verde e o encaixe desaparece (`p7/p7_original_contorno.jpg`).
- **Folha nova [V, visto]** (`images/pieces/saco 7 n1 corrigida.jpg`, não importada, só segmentada em memória): 1 peça,
  escala e fundo sem aviso, encaixe inteiro (`p7/p7_nova_0_contorno.jpg`).
- **Comparação [V]:** classe BTTT nas duas; área 386,1 → 415,6 mm² (+29,5 mm²: o encaixe que faltava); cordas antigas
  17,67 / 17,99 / 17,07 / 18,32 contra novas 18,44 / 17,92 / 18,18 / 17,09 (ordem dos lados pode diferir); depois do registo
  rígido, distância da nova à antiga mediana 0,39 mm, p95 2,28 mm, máx. 4,13 mm (no encaixe), `free_dist` 1,82 mm
  (`p7/p7_sobreposicao_0.png`: vermelho = antiga, azul = nova).
- **Proposta «substituir a digitalização de uma peça» (para uma ronda com /plan, não implementada):**
  1. Entrada: a peça (P####) e uma folha nova com **uma** peça (ou a folha e o índice da peça nela). A folha entra como
     scan novo (sha256, `kind: substituicao`), sem criar peça nova e sem `n_no_lote` novo.
  2. Verificação antes de gravar: a forma nova tem de ser a mesma peça (`free_dist` contra a antiga abaixo de um limiar,
     ou o Tiago confirma vendo as duas lado a lado); aviso se a classe ou uma corda mudar > 0,3 mm.
  3. Um só evento novo no log, `piece_rescanned` {piece, scan_novo, index_in_scan, antes: {scan_id, index_in_scan,
     contour, cls, chords, area, bbox, crop}, depois: {…}}: a peça mantém id, saco, nº, estado, célula e pose (`theta_deg`;
     a pose manual, se houver, fica); muda `scan_id`/`index_in_scan`/contorno/forma/recorte. O replay aplica-o como o
     `piece_resegmented` aplica um contorno.
  4. Desfazer: o mesmo evento com `desfaz: true` repõe o «antes» (ou a inversa no histórico da GUI).
  5. Ativos: `rebuild_piece` refaz npz, recorte, `render/clean`, tiras e lados do molde (chaves de cache mudam sozinhas
     com o recorte), e o registo da pose no tabuleiro (`register_missing`); suspeitas e ranking recalculam.
  6. Contorno manual: se a peça tem um, pergunta-se se fica (o manual é verdade de terreno da folha antiga; numa folha
     nova não se aplica) — decisão do Tiago no plano.
  7. Checkouts antigos deixam de ler um log com a ação nova (mesmo preço das ações novas anteriores).
  8. GUI: «Mais opções › Digitalizei esta peça de novo» no painel da peça, com a folha nova, as duas imagens lado a lado e
     «Usar a nova» / «Desfazer». R0039 fecha-se depois de usada.

## 8. `docs/APRENDIDO.md`

Escrito (linguagem simples + secção técnica).

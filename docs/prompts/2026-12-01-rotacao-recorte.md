# 2026-12-01 — Rotação ambígua a 1,30 e o recorte de P0955 (saco 3 nº 47)

## Porquê

Continuação de `2026-12-01-defeitos-tarde.md`. O Tiago escolheu a regra mais larga para mostrar as duas orientações (`MROT_AMBIGUA` 1,15 → 1,30) e levantou uma hipótese: os encaixes de P0955 (9,58) que ficam encostados a P1135 (8,58) eram visivelmente diferentes na mesa, mas no programa pareciam iguais, «talvez porque o recorte da peça não é 100 % rigoroso».

## Decisões

### Do Tiago

- `MROT_AMBIGUA` = 1,30 (a recomendação da ronda anterior).

### Fixado ANTES de medir (ponto 2)

**2a. O recorte.** Mede-se, por direção da normal NO SCAN (N, E, S, O), quanto o contorno do índice fica fora da face da peça (borda da face = último ponto, vindo de dentro, com ΔE ≤ 18 à cor mediana da peça; só se confia nas peças claras, L\* ≥ 80). Conclusão (a) «o recorte está errado» se, em P0955 e P1135, um dos lados que decidem a rotação tem o contorno ≥ 0,5 mm mais fora do que o lado homólogo (diferença maior do que a repetibilidade de ≈ 0,3 mm); conclusão (b) se a diferença for < 0,3 mm.

**2b. A imagem como desempate da rotação com m = 1.** Para cada peça de lote colocada no céu e cada uma das 4 rotações (θ colocado + k·90°), ΔE médio do recorte contra a arte da célula (`locate.de_cell`, como o teste da gémea). Amostras = as do leave-one-out da ronda anterior com m = 1 e a 1.ª certa (`docs/diagnostico/ceu/d1201t/rot_amostras.json`). A imagem «decide» entre as 2 melhores rotações da forma quando |ΔE₁ − ΔE₂| ≥ 1,0. Liga-se só a ordem das duas orientações no cartão ambíguo (a da imagem primeiro, a outra continua ao lado) se, nas amostras ambíguas (margem de rotação < 1,30), a imagem acertar em mais amostras do que a forma entre as que decide (e em ≥ 80 % delas). A imagem tira a ambiguidade (cartão normal, uma orientação) só se acertar em ≥ 98 % das que decide com Wilson inferior ≥ 95 % e decidir ≥ 50 % das ambíguas. Nenhuma das duas → nada se liga.

**2c. Erosão anisotrópica (protótipo, NÃO se liga nesta ronda).** Se 2a der (a) e sistemático, mede-se no mesmo leave-one-out (m = 1 e m = 2, céu) a erosão do molde dependente da direção no scan (média e amplitude medidas em 2a) contra a isotrópica de 0,60 mm: rotação errada e 1.ª certa. Muda a forma lida pelo ranking (módulo crítico, `src/fit.py`): pede plano e decisão, fica como proposta com os números.

## Prompt verbatim

Pedido do Tiago (em resposta à escolha entre a regra atual 1,15 e a mais larga 1,30 para mostrar as duas orientações):
«Podemos ir pela tua recomendação, só que a peça 347, os encaixes dela não eram iguais. Visivelmente, fisicamente, os encaixes não são iguais. Embora no puzzle digital pareça que sejam iguais e a imagem parece que tinha encaixado, mas não eram iguais. E isso se calhar deve-se ao facto de que o recorte da peça não é 100% rigoroso, entendes?»
(«peça 347» = saco 3 nº 47 = P0955, em (9,58), rodada 180° hoje por piece_rotated; a única vizinha na altura era P1135 (8,58).)

Tarefas (do gestor):
1. Decisão do Tiago: subir MROT_AMBIGUA de 1,15 para 1,30 (a recomendação). Atualizar testes; dizer quantos cartões ambíguos isso dá hoje numa cópia e o efeito no leave-one-out (já medido: com 1,30 apanha P0955 e mais 2; confirma).
2. Investigar a hipótese do Tiago: os lados de P0955 que, rodada 180°, ficam encostados a P1135 (e os do lado oposto) são fisicamente diferentes, mas no contorno digital parecem iguais. Verifica com imagens e números: recorte/scan de P0955 (folha, contorno do índice, sombra, tabs, flags `suspeita_recorte`/`contacto`), perfis dos lados N e S (e E/W) em mm, custo do molde nas duas rotações, e compara com a gémea de P0955 (célula twin de (9,58) pelo perfil) se estiver digitalizada/colocada: a gémea dá a forma «verdadeira» dos lados. Conclui com evidência: (a) o recorte está errado (onde, quanto em mm, porquê — sombra, tab comido, fundo) → se for defeito da segmentação reproduzível, teste que falha e correção, com antes/depois no E-sym/verify; se for caso isolado, diz e propõe correção pelo contorno manual (não a faças no real); ou (b) o recorte está certo e a diferença física é pequena demais para a forma (dizer em mm vs repetibilidade ~0,3 mm), e então a imagem é que tem de decidir: medir se o teste de imagem da pose (ΔE por rotação na célula) separava as duas rotações para P0955 e nos 8 erros de rotação do leave-one-out; se separar, propõe (e, se os números o justificarem, com critério fixado antes no ficheiro da ronda, liga) o uso da imagem como desempate de rotação com m = 1. Guarda as imagens de prova em docs/diagnostico/ceu/d1201t/ (ou rotacao/) e olha para elas antes de afirmar.

## Resultado para o Tiago

**Consegui**
- Os cartões com as duas orientações passam a usar a regra mais larga que escolheste: a peça do saco 3 · nº 47 teria aparecido assim. Hoje não há nenhum cartão destes; quando houver, serão cerca de 1 em cada 25 cartões de uma peça ao lado (ontem escrevi «1 em cada 4»: estava errado, contei mal).
- Quando a imagem da peça bate claramente melhor com a arte numa das duas maneiras, essa passa a vir em 1.º no cartão. Nos casos antigos em que a imagem decidia, acertou sempre; a outra maneira continua ao lado para confirmares.
- Tinhas razão sobre o recorte: nas peças claras, o contorno que o programa guarda apanha a sombra do scanner em dois lados de cada peça (os que ficam em baixo e à esquerda na folha) e fica justo nos outros dois. Na peça do saco 3 · nº 47, o encaixe certo estava no lado justo e o errado no lado com sombra; a sombra deformou os dois de maneiras diferentes e o programa achou o errado mais parecido com o vazio da peça de cima. Os dois encaixes são diferentes também no programa, mas a sombra trocou qual parecia melhor.

**Não consegui / ficou por fazer**
- Corrigir a sombra no cálculo do encaixe: experimentei, a peça do saco 3 · nº 47 ficava certa, mas no total as sugestões pioravam. Precisa de uma ronda própria.
- Na peça do saco 3 · nº 47 a imagem também não ajudava (o céu claro é quase igual nas duas maneiras): com a regra nova o cartão mostrava as duas e tu escolhias.
- Não deu para comparar com a gémea dessa peça: ainda não foi digitalizada.

**Onde verificar**
- `docs/prompts/2026-12-01-rotacao-recorte.md`
- `docs/decisoes.md` (entrada de 2026-12-01 noite)
- `docs/diagnostico/ceu/d1201t/rotacao/` (imagens da peça e da vizinha com o contorno e a borda real, perfis dos encaixes, contas)
- `docs/HANDOFF.md` e `docs/FUNCIONALIDADES.md`

**Precisa de ti**
- Nada de novo para testar além do que já está no topo do HANDOFF; quando aparecer um cartão «Confirma a orientação», diz se a 1.ª maneira era a certa.
- Decidir se queres uma ronda para tirar a sombra do recorte das peças (melhora o encaixe de todas, mas mexe em muita coisa e tem de ser medida com cuidado).

## Resultado técnico

**Commits:** `4f80509` (critérios de 2a/2b/2c fixados antes de medir), `92821b3` (código: `MROT_AMBIGUA` 1,30, `fit.rot_ambiguous`, `fit.orient_by_image` + `ROT_IMG_DELTA`/`ORIENT_TOP`, testes, guiões e medições; pre-commit verify completo código 0, 272,7 s), `c8e8435` (comentário de `MROT_AMBIGUA` com as contagens certas + `d1201r_lados.py`; pre-commit verify completo código 0, 269,7 s), os de docs a seguir. Nada escrito em `projects/alpes` (só cópias em `%TEMP%/ppf_rotrec/alpes`, via `guarda.copytree`).

**1. `MROT_AMBIGUA` = 1,30 [V].** LOO da ronda da tarde (`rot_amostras.json`, m = 1, 1.ª certa, 828): ambíguas (margem de rotação < limiar e 2.ª rotação finita) 14 com 1,15 (4 das 8 rotações erradas), 32 com 1,30 (7 das 8: + P0955 1,236, P1462 1,218, P0106 1,295), 56 com 1,50 (8). Fora das ambíguas com 1,30 sobra P0129 (P0119, margem 1,316). **Correção da ronda da tarde:** o `resumo_rot` de `d1201t_rot.py` contava `margem_rot` None (203 amostras sem 2.ª rotação finita: nunca dão cartão, `rot_ambiguous` devolve False) no grupo «< limiar»: 217/235 estavam errados, o «1 em cada 4 cartões» do HANDOFF também (corrigido no HANDOFF; o código sempre esteve certo). Hoje numa cópia (`rank_all`): 13 sugestões (uma_vizinha 1, testar_2a 7, testar_1a 2, testar_3 3), **0 com a 1.ª de rotação ambígua**, com 1,15 ou 1,30. Testes: `tests/test_rotacao.py::test_rot_ambiguous_threshold_is_1_30` (falha no HEAD anterior: sem `rot_ambiguous`, limiar 1,15).

**2a. O recorte [V].** `tools/diagnostico/ceu/d1201r_sombra.py`: desvio contorno do índice − face da peça (último ponto, vindo de dentro, com ΔE ≤ 18 à cor mediana), por direção da normal no scan. 264 peças de lotes colocadas no céu; nas 104 claras (L\* ≥ 80) medianas N 0,10 / E 0,15 / S 1,25 / O 1,02 mm (p90 0,50 / 0,35 / 1,35 / 1,27); nas escuras o critério confunde-se com a sombra (N/E 0,4–0,6). P0955 N 0,05 E 0,10 S 1,30 O 0,85; P1135 N 0,05 E 0,10 S 1,28 O 1,00. Imagens vistas: `rotacao/P0955_scan.jpg` (contorno, cantos, lados: 0T 19,67 E; 1B 18,64 S; 2T 18,81 O; 3B 17,82 N), `P0955_borda.jpg` e `P1135_borda.jpg` (contorno magenta fora da face vermelha em baixo e à esquerda, justo em cima e à direita), `p0955_perfis.png`. Flags: P0955 sem `contacto`/`suspeita_recorte`; P1135 `contacto` (alta, conectividade, não alterado). Molde (9,58) só com P1135 (lado 3B, corda 19,08, no N do scan): rotação certa = lado 0 (E no scan, justo): rms 0,644 mm, dL 0,35, dE 3,25, custo 0,910; errada = lado 2 (O no scan, com sombra): rms 0,411, dL 0,48, dE 3,63, custo 0,736 (`rotacao/p0955.json`). Com os lados crus (sem a erosão de 0,60): certa 0,825, errada 1,030 → a erosão isotrópica é que troca a ordem. Lados opostos de P0955 entre si: T/T corda 19,67/18,81, RMS do perfil 0,66 mm, máx. 1,72, altura do tab 5,91/5,34; B/B RMS 1,34 mm. Gémea: célula (39,7) vazia; forma livre mais perto 0,67 mm (P0611, não gémea) [NT]. Nos 8 erros de rotação, o lado escolhido fica no lado com sombra do scan em 4 (P0955 O, P0106 S, P0129 S e O) e no lado justo em 4 (P1138 E, P1282 E, P1462 N; `d1201r_lados.py`): a sombra explica P0955 mas não é a causa geral.

**2b. Imagem [V].** `tools/diagnostico/ceu/d1201r_imagem.py` (`rotacao/imagem.json`): ΔE (`locate.de_cell`) nas 4 rotações θ colocado + k·90. Nas 32 ambíguas: decide (|Δ| ≥ 1,0) 20, imagem certa 20/20 (Wilson 0,839–1,0), forma certa 17/20; sem limiar a imagem acerta 32/32. Nas 828: decide 548, imagem certa 536 (97,8 %), forma certa 544 (a forma é melhor fora das ambíguas: a imagem só entra nas ambíguas). Os 8 erros: a imagem acerta nos 8, decide em 4 (P0129 ×2, P1282, P1451); P0955 9,90 / 9,99 (indecisa). Critério 2b: ordem pela imagem LIGADA (20 > 17 e ≥ 80 %); tirar a ambiguidade NÃO (Wilson inf. 0,839 < 0,95). `fit.orient_by_image` no fim de `rank_all` (todas as chamadas: servidor, especulação, CLI, testes): só rank 1 ambíguo; +0,17 s por `rank_all` quente, +0,46 s a frio (arte). Hoje: 0 cartões afetados (nenhum ambíguo). Teste `test_orient_by_image_orders_the_two_orientations`.

**2c. Protótipo anisotrópico [F, não ligado].** `tools/diagnostico/ceu/d1201r_aniso.py` (`rotacao/aniso.json`): erosão por ponto 0,63 + 0,575·n_y − 0,435·n_x mm (das 4 medianas das peças claras) em vez de 0,60 isotrópica, LOO do céu na cópia: m = 1 1.ª certa 829 → 817 / 936, rotação errada 8 → 10 (fora das ambíguas 1 → 2), P0955 passa a certa (custo 0,748 contra 0,825); m = 2 1.ª certa 1252 → 1244 / 1256, rotação errada 0 → 4. Pior no conjunto: não se liga; corrigir a sombra pede uma ronda própria com plano (por folha/scanner, peças escuras, recalibrar `t_abs`/`RMS_SCALE`/erosão; ou na segmentação, o modelo de sombra adiado do M3, que muda o índice inteiro).

**Testes da área:** `tests/test_fit.py tests/test_fit_alta.py tests/test_rotacao.py tests/test_server_alta.py tests/test_nivel_testar.py tests/test_montar.py tests/test_especular.py`: 109 passed; `tests/test_lint.py tests/test_gui_novo_rodar.py`: 11 passed. GUI não mudou (sem prova).

**Verificações do fim:** verify completo código 0 (269,7 s, no pre-commit de `c8e8435`, o código final; regras absolutas 0, E-sym, E-real-2, quadrados e molde LOO sem regressão); suite completa uma vez: 1333 passed, 1 skipped, 1 failed, 1 error (26 min 4 s): `tests/test_gui_novo_b_grupos_png.py::test_b1a_ver_muda_pelo_meio` (failed) e `tests/test_gui_search.py::test_search_placed_piece_or_cell_opens_cell_drawer[p1]` (error), ambos Playwright e fora da área tocada; repetidos sozinhos: 9 passed [V]. Não provei que não dependem do tempo a mais do `rank_all` (+0,2–0,5 s) [NT]; `graphify update .` feito.

**Decisões pendentes (técnicas):**
1. Sombra do scanner no contorno (S/O do scan, ≈ 1 mm nas peças claras): ronda própria com plano (onde corrigir: molde ou segmentação; o protótipo simples piorou).
2. `ROT_IMG_DELTA` 1,0 fixado antes, n = 20 decididas; rever com as respostas do Tiago aos cartões «Confirma a orientação» (campo `orientacao` no `hole_confirmed`; `orient_imagem` não vai para o evento: acrescentar se se quiser medir).
3. A imagem é melhor do que a forma nas ambíguas (32/32 sem limiar): com mais dados, poderá tirar a ambiguidade (hoje Wilson inf. 0,84).
4. `d1201t_rot.py::resumo_rot` conta `margem_rot` None como «< limiar»: o `rot.json` da tarde fica como está (histórico); os números certos estão aqui.

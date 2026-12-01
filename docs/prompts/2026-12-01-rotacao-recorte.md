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

(por preencher)

## Resultado técnico

(por preencher)

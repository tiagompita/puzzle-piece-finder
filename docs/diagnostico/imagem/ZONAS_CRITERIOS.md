# Teste de imagem por zona (montanha e vale) — critérios fixados ANTES de medir (2026-12-06)

## Porquê

Hoje a imagem só «decide» no céu (`image_zones.ceu.dE_p90` = 50). Na montanha e no vale (`dE_p90` null):
- uma gémea nunca chega a `aceite` (`src/encaixe/twin.py`, «a imagem não decide»);
- as regras do molde que não são `alta` (`uma_vizinha`, «a testar», «fim do céu») ficam desligadas (`fit.uma_zone_ok`);
- o lugar provável de um grupo solto e o traço «imagem» do cartão também.

A ronda 7 (`docs/diagnostico/gemeos/R7_RESULTADOS.md` §2 H3) mediu que a imagem **discrimina** em todas as zonas
(AUC 0,96 montanha, 0,99 vale) mas que um **limiar absoluto** de ΔE é quase vazio (com 50 passam 84 % das células
aleatórias da montanha) e que um p90 por zona não se fixa com n = 13–16 positivos. O problema não é a imagem, é a forma do
teste: um ΔE absoluto depende do brilho e da textura de cada sítio da arte (a textura da montanha dá ΔE altos mesmo na
célula certa, porque um desvio de 1 px de registo pesa muito num padrão fino).

## Desenho (a medir)

**Teste por posto (rank).** Para uma peça P numa pose θ e uma célula alvo X: `s(Y)` = ΔE RMS da peça renderizada contra a
janela da célula Y (`locate.cell_scores`, uma correlação por `filter2D` sobre a arte inteira, mínimo em ±JIT px). O
estatístico é

    pct(P, θ, X) = fração das células Y da MESMA zona, com arte, fora da vizinhança 3×3 de X, com s(Y) <= s(X)

e o teste passa se `pct <= q_zona`. Sob a hipótese nula («P não é de X, X é uma célula qualquer da zona»), `pct` é
≈ uniforme, por isso **a taxa de falsos «passa» é ≈ q por construção**, em qualquer zona, sem verdade de terreno; a
verdade de terreno só é precisa para a **cobertura** (quantas peças certas passam). Uma zona muito homogénea faz o teste
falhar do lado seguro (a célula certa fica com posto pior: menos cobertura, não mais falsos).

Variantes do score (mede-se as três, escolhe-se pelos critérios abaixo):
- **V1** ΔE RMS por píxel (o `cell_scores` atual: cor + textura);
- **V2** o mesmo depois de um desfoque gaussiano σ = 1,5 px de arte (≈ 1,1 mm) na peça e na arte (textura robusta a 1 px de registo);
- **V3** só a cor média (ΔE das médias Lab; cego à textura: o controlo).

Pose: a da peça colocada (`render.initial_theta` + `snap_theta`, como na ronda 7) e, à parte, o mínimo das 4 rotações em
todas as células (o caso sem pose).

## Conjuntos

- **Positivos:** peças colocadas com recorte, forma e pose, célula com arte, por zona (céu, montanha, vale, relva; a
  relva e o céu são controlo). Partição S_T / S_V por **peça** (semente 20261206, metade/metade dentro de cada zona),
  porque na montanha e no vale as folhas são poucas.
- **Negativos N1 (célula errada):** a mesma peça em 8 células ao acaso da mesma zona, fora da vizinhança 3×3 da sua.
- **Negativos N2 (peça errada, célula certa: o caso real do molde do buraco):** até 8 outras peças colocadas da mesma
  zona na célula da peça, com o mínimo das 4 rotações (dá vantagem aos negativos: conservador), excluindo a gémea e as
  peças das 8 células vizinhas.

## Critérios (fixados antes)

1. **Discriminação:** AUC(positivos contra N1) do `pct` ≥ 0,95 na montanha e no vale, com a variante escolhida.
2. **Escolha da variante:** a de maior AUC média montanha+vale em S_T; empate (< 0,01) → a mais simples (V1).
3. **Ponto de operação:** q ∈ {0,02; 0,05; 0,10}: o menor q com cobertura ≥ 80 % em S_T da zona.
4. **Validação em S_V:** cobertura ≥ 80 % (ponto) e falsos N1 ≤ 2q e falsos N2 ≤ 10 %.
5. **Montanha/vale com < 20 positivos em S_V:** o resultado da zona fica [NT] mesmo que passe; a zona entra no perfil só
   no estado **«a testar»** (cartões sempre «a confirmar», contados à parte), nunca `aceite` nem `uma_vizinha` direto.
6. **Céu:** não muda nesta ronda (o p90 = 50 com 37+ confirmações físicas fica). Mede-se o rank no céu só como controlo.
7. **Efeito na lista real (cópia):** contar quantos cartões novos aparecem na montanha e no vale; nenhuma sugestão
   existente no céu ou na relva pode mudar (comparação campo a campo).

## Calibração na mesa (o que fecha a zona)

Com a zona no estado «a testar», cada resposta («Encaixa» / «Não encaixa») a um cartão nessa zona é uma etiqueta. A zona
passa a **calibrada** (as regras `uma_vizinha` e `aceite` das gémeas ligam-se lá) quando houver **n ≥ 30 respostas com
o limite inferior de Wilson 95 % ≥ 0,80** (o mesmo critério do «quase certo», `src/interface/montar.py`: 29/30, 37/40, 46/50; recomenda-se juntar 40), contadas só depois do ligar e sem as desfeitas.
Se ao fim de 30 respostas o limite inferior ficar < 0,65 (≤ 24/30, ≤ 32/40), a zona volta a desligada e mede-se porquê.

_Nota (antes dos resultados, por tempo de cálculo: ≈ 0,4 s por render no `cell_scores`): o céu e a relva, que são só
controlo, ficam numa amostra de 120 peças cada (semente 20261206); a montanha e o vale entram todas. Os negativos N2 saem
das peças da amostra._

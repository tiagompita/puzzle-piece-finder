# 2026-12-03 — Juntas: validação humana do desenho (A recorte × B pintar)

## Porquê

As três rondas das juntas (desenho, posição, relevo) falharam os critérios e ficaram desligadas. O defeito de método foi avaliar o recorte contra medidas do próprio programa. Os 37 contornos manuais do C3a já estão «vistos», e a correção de registo de hoje diz que a faixa escura pode ser sombra real no papel em parte das peças; nas escuras e nas verdes nada se sabe. Esta ronda obtém verdade de terreno nova — os olhos do Tiago — sobre duas versões do desenho, com critérios fixados aqui antes de gerar qualquer imagem.

**Nada se liga em `projects/alpes`.** Entram lá só `validacao_juntas/` (imagens pré-calculadas + `amostra.json`) e, quando o Tiago responder, `validacao_juntas.jsonl` (escrito pelo servidor). Log, índice, `placements.json`, tabuleiro e sugestões não mudam.

## Decisões

### As versões (fixadas antes de gerar imagens; código em `tools/diagnostico/juntas/validacao/variantes.py`)

- **Hoje:** `render.piece_ready(face=False)`, o desenho atual.
- **A (recorte):** `render.piece_ready(face=True)` + `render.draw_pose` (face-2 de `src/face.py`, tal como está, nada afinado). As vizinhas também em A.
- **B (pintar):** o tuplo de hoje com silhueta, pose e `s = None` intactos; só o RGB dos píxeis `alfa > 0 ∧ ¬face` muda para a cor da face: `_fill_transparent(alfa ∧ face, BAND_MM / mmpp)` (o mesmo do bleed da face), desfoque gaussiano σ = 0,15 mm só dentro da faixa, `ext` refeito com `_bleed_rgba` (alfa do `ext` igual ao de hoje, verificado por `assert` em cada peça). Peças com aresta pintada e peças sem face: iguais a hoje. As vizinhas também em B. B não entra em `src/`: só se promove se passar.
- Composições: `compose_board(region = 3 × 3 à volta da célula, layers = ("art", "pieces"), ready = …)` a 300 dpi × 2. Por peça: `hoje.jpg`, `A.jpg`, `A_linha.jpg` (A com a linha da face da peça do meio e das vizinhas, fio de 1 px ciano), `B.jpg`.

### Amostra (`tools/diagnostico/juntas/validacao/amostra.py`, semente 20261203; cópia em `docs/diagnostico/juntas/validacao/amostra.json`)

- Só peças colocadas. Excluídas: peças do C3a (`latest_arestas`), contorno manual, pose manual, filas sem arte (`rows_with_art`).
- Classe pela mediana Lab da face erodida 2 mm: **clara** = L\* ≥ 75 (o `light` do `face.py`), senão **verde** = a\* ≤ −6, senão **escura**.
- Estratos disjuntos, por esta ordem, 6 peças cada: dúvida (ao acaso no top 10 % de irregularidade = IQR + máximo do recuo silhueta → face por ponto, `recess_on_ray`), céu com nuvens (zona céu e 15–85 % dos píxeis da face com L\* ≥ 88 e croma ≤ 20), claras, escuras, verdes. 30 peças + 3 repetições escondidas (sorteadas entre os itens da 1.ª metade, postas na 2.ª metade); ordem baralhada com a mesma semente.

**Dois desvios ao plano, decididos antes de gerar imagens (os números são da cópia do projeto, log `f65378c3…`):**

1. **Nuvens: croma ≤ 20 em vez de ≤ 10.** Com ≤ 10 havia 0 candidatas no céu (as zonas brancas do scan têm b\* ≈ 10). Relaxei só o croma, em passos de 5, até haver ≥ 12 candidatas (2 × o estrato): 15 → 9, 20 → 25 (24 livres depois do estrato dúvida).
2. **Ordem da classe: clara antes de verde.** O plano tinha verde (a\* ≤ −6) → clara → escura. Com essa ordem, 333 das 852 peças do céu (ciano claro, L\* 84–97) eram «verdes» e metade das nuvens sorteadas caía em «verdes», contra o próprio plano («claras (inclui as nuvens)»). Com clara primeiro: claras 552 (517 céu), escuras 278 (220 céu), verdes 335 (207 relva, 115 céu escuro). A regra continua calculável e é a mesma da face (`light`).

Outros pormenores de implementação:
- As respostas guardam-se por **item** (`i01`…`i33`), não por peça: as 3 repetições têm a mesma peça e precisam de resposta própria. Cada linha leva também o `pid`.
- `validacao_juntas/` e `validacao_juntas.jsonl` ficam fora do git (como `previsoes.jsonl`); o resultado da análise vai para `docs/`.

### Critérios (fixados aqui, nunca ajustados depois)

**Unidade.** Uma resposta por peça e por versão (itens originais; as repetições só medem consistência).
- **Bom:** A «recorte certo»; B «bom».
- **Mau:** A «corta», «sombra» ou «fundo» (aparece o fundo entre peças); B «linha falsa».
- «Não sei» e sem resposta são **neutros**: fora do denominador.

**Tipos de decisão:** claras (inclui as nuvens), escuras, verdes. As peças de «dúvida» contam no tipo da sua classe e são também relatadas à parte.

1. **Passa num tipo:** bons + maus ≥ 6 e bons / (bons + maus) ≥ 0,85. Maus tolerados:

   | Respostas não neutras | Maus tolerados |
   |---|---|
   | 6 | 0 (5/6 = 0,83 falha) |
   | 7–13 | 1 |
   | 14–19 | 2 |

   Os limites (6 com 1 má; 7 com 1; 13 com 1; 14 com 2) são testados em `tests/test_validacao_analise.py`.
2. **Sem decisão num tipo:** < 6 respostas não neutras, ou neutros > ⅓ das peças do tipo (em qualquer das versões). Diz-se ao Tiago e não se escolhe.
3. **Escolha por tipo:** só uma versão passa → essa; as duas passam → a que tem mais bons, em empate **B** (não mexe na pose nem nas medidas); nenhuma passa → fica o desenho de hoje nesse tipo.
4. **Resultado global:** a mesma versão nos três tipos → essa versão; versões diferentes → **mistura por tipo** (pela regra de classe acima); hoje em todos → nada muda. Um tipo sem decisão → sem decisão global.
5. **Ressalvas** (não mudam a escolha; ditas antes de qualquer proposta de ligar): a versão escolhida tem ≥ 2 maus entre as peças de dúvida do tipo → «rever as peças de dúvida antes de ligar»; as nuvens têm < 0,85 bons numa versão que passa nas claras → «as nuvens falham».
6. **Consistência:** nas 3 repetições, se em ≥ 2 a resposta da mesma versão muda de bom para mau (ou ao contrário), o resultado é «inconsistente» e não se propõe ligar nada; mostra-se ao Tiago.
7. **Diagnóstico** (só relatado): em A, as contagens de «corta», «sombra» e «fundo», cada uma à parte e por tipo. As notas livres são listadas.
8. **Texto do resultado** (`analise.py`), por tipo e versão: o intervalo de Wilson a 95 % da proporção de bons, seguido da frase «chega para escolher o desenho (reversível); não prova que a versão está certa em geral».

**Ligar** fica sempre para uma ronda seguinte, com decisão do Tiago. Esta ronda não liga nada.

## Prompt verbatim

Pedido do gestor (o plano aprovado com as alterações do Tiago está em `C:\Users\tiago\.claude\plans\agente-implementer-skills-cv-v-glittery-brook-of-9dc0fa00-db9c-4abe-b137-6dd6dd4aef7a.md`, fora do repositório; o essencial está acima):

> Executa ATÉ AO FIM o plano aprovado no ficheiro C:\Users\tiago\.claude\plans\agente-implementer-skills-cv-v-glittery-brook-of-9dc0fa00-db9c-4abe-b137-6dd6dd4aef7a.md (lê-o inteiro; é a especificação, incluindo as alterações do Tiago: resposta A «fundo» = mau, tabela exata do critério 1, Wilson 95 % + frase no texto do resultado). Sem perguntas a meio; decisões pendentes numa lista no fim.
>
> Restrições duras: NADA se liga em projects/alpes; só escreve lá projects/alpes/validacao_juntas/ (imagens+amostra) e nada mais (o jsonl é criado pelo servidor ao responder; não crie respostas reais). Log, índice, placements.json, puzzle.json iguais por sha antes/depois. […] Qualquer ação irreversível sobre projects/alpes ou images/: para e pergunta.

## Resultado para o Tiago

(por preencher no fecho)

## Resultado técnico

(por preencher no fecho)

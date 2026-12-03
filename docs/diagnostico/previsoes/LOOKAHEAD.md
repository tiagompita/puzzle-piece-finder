# Olhar mais longe? Erros prospetivos do registo de previsões (ronda 2026-12-03)

Só análise: nada se liga, nada em `src/` muda. Guiões em `tools/diagnostico/previsoes/` (`comum.py`, `confirmar.py`,
`estado.py`, `erros.py`, `propagar.py`, `potencia.py`, `figuras.py`); tudo corre sobre uma cópia congelada de
`projects/alpes` (`%TEMP%/ppf_lookahead/alpes`, feita com `guarda.copytree`): log sha1 `53d9d1d1…` (4971 linhas),
`previsoes.jsonl` sha1 `dae29e25…` (356 linhas), iguais ao projeto real logo depois da cópia.

## Critérios (fixados e commitados ANTES de medir os pontos 2 e 3)

### Ponto 2 — olhar mais longe (propagação limitada)

Não se mede a profundidade 3: a profundidade 2 (ΔL2) já não acrescenta nada à 1 (+0,005 contra +0,022 sobre a margem)
e o custo cresce ×3 (feixe) por nível. Mede-se a **propagação limitada**, em duas formas, sobre os estados prospetivos
gravados (o estado é refeito do prefixo do log `eventos[:log_n]`, sem futuro; formas e tiras de hoje: retrospetivo no
cálculo, por isso nunca conta para o critério do ponto 4; verificado que a top-1 e o d1 recalculados batem com os
gravados).

Regras comuns da propagação (parâmetros primários fixados aqui): a partir do estado, repetir até **N = 4** passos:
entre as células vazias a distância de Chebyshev ≤ **2** do buraco H (H excluído), com **≥ 2 lados** colocados (reais
ou postos em memória), escolher a de maior margem; se margem ≥ **X = 1,5** (`margin_min`) e d1 ≤ `t_abs`, pôr lá em
memória a melhor peça (com a sua rotação), tirá-la da pool e continuar; senão parar. Pool de cada célula = pool do
estado menos as peças já usadas e menos as recusadas nessa célula (como o ranking).

- **mP «margem depois de preencher à volta»** (sem hipótese em H): propaga-se no estado (H vazio); depois, em H com os
  lados reais + os postos em memória, mP = (menor custo das outras peças) / custo de P (P = top-1 gravada). P usada
  pela propagação noutra célula ou custo infinito → mP = 0,001. Sinal = log(mP) (maior = mais provável certo).
- **ΔT «custo total da propagação, P contra a 2.ª»**: para Z ∈ {P, P2} (top-1 e top-2 gravadas, com a rotação
  gravada): Z posta em H, propagação como acima com pool sem Z; T(Z) = custo de Z em H + Σ d1 das peças postas +
  Σ min(d1, 2·`t_abs`) das células a ≤ 2 de H com ≥ 2 lados, pelo menos um de uma peça em memória, que ficaram por
  preencher. Sinal = T(P2) − T(P). Indefinido sem P2.

**Critério C2 (por sinal S ∈ {mP, ΔT})**, na população do ponto 4 (prospetiva, definitiva, d1 ≤ `t_abs`, margem > 0),
linhas onde S está definido, bootstrap pareado por estado (2000 réplicas, semente 20261201, percentis 2,5 / 97,5):

- (a) AUC(S) − AUC(margem) > 0 com o limite inferior do IC 95 % > 0, **ou** o mesmo para a combinação(margem, S)
  (média das ordens percentuais, como a do ponto 4);
- (b) AUC(combinação(margem, S)) − AUC(combinação(margem, ΔL)) > 0 com o limite inferior do IC 95 % > 0, nas linhas
  onde S e ΔL estão definidos (tem de bater o que já se grava);
- (c) custo acrescentado por estado (todos os buracos com d1 ≤ `t_abs` do estado, ctx já quente, um processo, sem
  servidor a correr), em 40 estados espaçados: mediana ≤ 0,5 s e p90 ≤ 1,0 s.

«Vale a pena gravar S» só com (a), (b) e (c). Senão: «não vale a pena», dizendo o que falhou.
Só informação (multiplicidade dita, não corrigida): grelha X ∈ {1,3; 1,5; 2,0} × N ∈ {2, 4, 8}; o subconjunto
`fim_zona`; o bootstrap por lugar em vez de por estado.

### Ponto 3 — quantos erros faltam para decidir a combinação margem + ciclo

1. Sensibilidade do IC à semente: o critério do ponto 4 para a combinação com as sementes 20261201 … +19 (quantas
   dão limite inferior > 0).
2. Bootstrap por lugar (as rejeições seguidas no mesmo lugar contam uma vez como cacho), só informação.
3. Potência por simulação: dados futuros = estados reamostrados com reposição da população prospetiva de hoje (supõe
   que o futuro se parece com hoje: o efeito verdadeiro = o observado, otimista), k × n estados com k ∈ {1; 1,5; 2;
   3; 4}; 200 conjuntos por k, critério com 500 réplicas; potência = fração com limite inferior > 0. Mais a
   aproximação normal (EP ∝ 1/√erros) para um efeito verdadeiro de metade do observado.
4. «Vale a pena esperar pela próxima zona» decide-se com: potência ≥ 0,8 a menos de 2× os erros de hoje = esperar
   pouco; senão, e se os erros novos vierem de outra zona (outra mistura de regras), dizer que o critério mede outra
   coisa e o que fazer.

## Resultados

(por preencher depois das medições)

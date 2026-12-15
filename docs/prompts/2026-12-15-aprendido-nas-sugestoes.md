# 2026-12-15 — O corte aprendido ligado nas sugestões (molde do buraco)

## Porquê
Depois do teste às cegas (`docs/prompts/2026-12-15-aprendido-teste-as-cegas.md`), o Tiago escolheu «Sugestões primeiro» no cartão «Ligar o corte aprendido onde?» (2026-12-15 12:00). O desenho do tabuleiro fica como está.

## Decisões
- Exceção «ML fora de âmbito» alargada por decisão do Tiago: a forma lida no corte aprendido passa a alimentar o molde do buraco (`src/fit.py`), e só ele. Gémeas (`twin.py`), Suspeitas (`consistency.py`), registo do desenho (`render.py`) e grupos continuam na forma do índice.
- Interruptor e afinação própria no perfil: `calibration.buraco.aprendido = {erosion_mm, t_abs, testar_desligadas, ...}`. `fit.calibration(project)` só o aplica com esse bloco E com o modelo treinado (`recorte_aprendido.pronto`); `ligado: false` desliga. Sem modelo (clone, golden, verify) tudo fica valor a valor como antes.
- `recorte_aprendido.forma(project, pid)`: aresta pintada do Tiago (verdade de terreno) → máscara aprendida → corte traçado de hoje; sem 4 cantos devolve None e `_Cache.shape` usa a forma do índice. Contornos em `render/recorte_aprendido_formas.npz` (chave: recorte da peça + modelo); as tiras de cor levam a forma na chave; os lados erodidos já têm a forma na chave.
- Afinação (leave-one-out das 1351 colocadas, caminho do produto, `tools/diagnostico/vetor_cego/cartoes.py`): erosão 0,0 mm (a melhor na varredura do teste às cegas); `t_abs` 1,8 (com 2,43 a cobertura das peças certas é a de hoje, mas os falsos com a peça ausente sobem; com 1,8 há mais cartões certos E menos falsos do que hoje); `testar_3` desligada neste modo (0 certos / 804 falsos no cenário ausente; hoje 39 / 838). Margens (1,5 / 1,30 / 1,15) iguais. Aviso: `t_abs` foi escolhido nos mesmos dados em que se mede (1 parâmetro; viés pequeno mas existe).

## Prompt verbatim
Cartão de decisão respondido pelo Tiago em 2026-12-15 12:00: «Sugestões primeiro».

## Resultado para o Tiago
**Consegui:** as sugestões de peças passam a usar o corte aprendido com os teus recortes. No teste às cegas dá cerca de metade mais cartões certos e menos cartões errados do que hoje. Há um interruptor para voltar atrás.
**Não consegui / ficou por fazer:** no tabuleiro de hoje não aparece nenhum cartão novo, porque não há peças soltas que encaixem; a diferença só se vê quando digitalizares mais um saco. O primeiro arranque depois de atualizar demora mais uns minutos, e os seguintes cerca de meio minuto a mais até as sugestões aparecerem.
**Onde verificar:** `docs/prompts/2026-12-15-aprendido-nas-sugestoes.md`, `docs/diagnostico/vetor_cego/cartoes-2026-12-15.json`, `docs/decisoes.md` (2026-12-15 tarde), `src/fit.py` (`calibration`, `_Cache.shape`), `src/recorte_aprendido.py` (`forma`).

## Resultado técnico
- Cartões no leave-one-out (7535 perguntas: lugar inteiro, cada vizinha sozinha, um par; pool = 1351 colocadas; «ausente» = sem a peça nem a gémea no pool, qualquer cartão é falso):

| | cartões (peça presente) | certos | falsos (peça ausente) |
|---|---|---|---|
| hoje (índice, e 0,6, t 2,67) | 2803 | 2745 (97,9 %) | 1157 |
| aprendido, t 2,43 (mesma cobertura) | 4140 | 4114 (99,4 %) | 1273 |
| **aprendido, t 1,8** | 4104 | 4079 (99,4 %) | 898 (com `testar_3`; sem ela menos) |

- Por regra, precisão a π = 0,78 (hoje → aprendido t 1,8): alta 0,992 → 0,995; uma vizinha 0,940 → 0,978 (cartões 464 → ≈ 1300); testar_1a 0,854 → 0,881; testar_2a 0,949 → 0,843 (n 100 presentes; fica ligada, acima do corte 0,70); «fim do céu» m1 0,72 → 0,88 e m2 0,87 → 0,91 com a peça presente. [V]
- Mediana do custo da peça certa: 1,10 → 0,80.
- Tabuleiro de hoje (cópia dos dados do PC): 183 buracos, 0 cartões nas duas formas (não há soltas que encaixem). `rank_all` a frio 76 s (índice) / 194 s (aprendido, 1.ª vez: máscaras de ≈ 1400 peças); com as caches 34,6 s (a análise das formas aprendidas não fica em cache: ≈ 25 ms por peça). [V]
- Limites: retrospetivo, pool só de colocadas (os falsos «ausente» estão inflacionados nas duas formas); [NT] com peças soltas reais; a regra «fim do céu» mantém a tabela de precisões medida na forma antiga; contadores e pausas por regra continuam a contar juntos as respostas de antes e de depois (os eventos novos levam `calib.forma`).
- Testes: `tests/test_recorte_aprendido.py::test_encaixe_so_le_o_corte_aprendido_com_bloco_no_perfil_e_modelo`; área e verify completo no commit.

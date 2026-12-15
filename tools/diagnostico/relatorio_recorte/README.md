# Validação do relatório externo sobre o recorte (2026-12-15)

Guiões só de leitura; correr numa CÓPIA do projeto com `pieces/` (o `exp5` precisa dos contornos das peças):
`PYTHONPATH=.:tools/diagnostico/relatorio_recorte PPF_SCRATCH=/tmp/scr python tools/diagnostico/relatorio_recorte/<guião>.py <cópia>`.

- `verifica.py`: as contagens do relatório (exemplos, origem da base, área do recorte manual fora da silhueta, gémeas, vizinhas, pares).
- `exp1.py`: abordagem 1 (o corte aprendido sem `& sil`, com e sem vetor, faixa 0,4/0,8 mm), validação agrupada por folha e por peça.
- `exp2.py`: abordagem 2 (curva contínua por programação dinâmica ao longo das normais; `EXP2_LAM`, `EXP2_DESV`).
- `limites.py`: abordagens 3 e 4 (limite físico: gémeas e vizinhas com recorte manual dos dois lados).
- `exp5.py`: abordagem 5 com as re-digitalizações da mesma peça (`same_as`).

Resultados: `docs/diagnostico/relatorio_recorte/RESULTADOS.md`.

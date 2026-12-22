# Validação do relatório externo sobre o recorte (2026-12-15)

Guiões só de leitura; correr numa CÓPIA do projeto com `pieces/` (o `exp5` precisa dos contornos das peças):
`PYTHONPATH=.:tools/diagnostico/relatorio_recorte PPF_SCRATCH=/tmp/scr python tools/diagnostico/relatorio_recorte/<guião>.py <cópia>`.

- `verifica.py`: as contagens do relatório (exemplos, origem da base, área do recorte manual fora da silhueta, gémeas, vizinhas, pares).
- `exp1.py`: abordagem 1 (o corte aprendido sem `& sil`, com e sem vetor, faixa 0,4/0,8 mm), validação agrupada por folha e por peça.
- `exp2.py`: abordagem 2, 1.º ensaio (normais da silhueta; `EXP2_LAM`, `EXP2_DESV`); `curva2.py` 2.ª tentativa (raios curtos da máscara aprendida, verificação λ = 0); `curva3.py` retas do vetor só nos lados lisos / ombros / cantos.
- `limites.py`: abordagens 3 e 4 (limite físico: gémeas e vizinhas com recorte manual dos dois lados).
- `exp5.py`: abordagem 5 com as re-digitalizações da mesma peça (`same_as`).
- `pescocos.py`: os ensaios dos pescoços da relva da outra IA (5 sementes, controlo, 8 recortes novos); `pescocos_img.py` desenha as 3 versões (atual, + textura, + pescoços e textura) ampliadas nos pescoços das peças novas.
- `ondas.py`: ondas pequenas no desenho alisado (pedido do Tiago, P0535): conta inflexões curtas no corte «+ textura» passado pelo vetor, com várias regras de suavidade, contra as arestas do Tiago.

Resultados: `docs/diagnostico/relatorio_recorte/RESULTADOS.md`.

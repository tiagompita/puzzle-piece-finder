# Recorte aprendido com os recortes manuais do Tiago (2026-12-14)

Guiões de medição (só leitura; correr numa CÓPIA do projeto com os ativos): `PYTHONPATH=. python tools/diagnostico/recorte_aprendido/<guião>.py <cópia do projeto>`; saídas em `$PPF_SCRATCH`.

- `dados.py`: por peça com aresta pintada, a silhueta do índice, o corte traçado, o suporte e a verdade (`auto.pkl`). Correr primeiro.
- `onde.py`: onde o desenho de hoje come ou deixa sobra, por direção da normal e por parte da peça.
- `larg.py`, `orac.py`: largura da sombra por peça (O e S) e o teto de um deslocamento por peça (oráculo).
- `aprende.py`: floresta aleatória (`cv2.ml.RTrees`) por píxel da faixa junto à borda, 5 partes por peça (treina em 80, testa em 20).
- `junta.py`, `junta_img.py`: o vetor contra as arestas na passagem do lado para o encaixe/buraco (`JUNTA_RECUO_MM`).
- `votos2.py`: os votos de «Escolher recortes» frente a frente.
- `apr_img.py`: imagem hoje / aprendido / recorte do Tiago.

Resultados: `privado/prompts/2026-12-14-afinar-com-votos-e-recortes.md`.

# 2026-12-15 — Votos da ronda relva/vale e teste às cegas do encaixe com o corte aprendido (só medição)

## Porquê
O Tiago votou a ronda de 40 peças de relva e vale e, no cartão «Ligar o corte aprendido no desenho do tabuleiro?», escreveu que o recorte novo devia servir para as sugestões e pediu um teste às cegas contra as ≈ 1300 peças colocadas.

## Decisões
- Nenhum voto novo: a pergunta «o recorte faz acertar mais sugestões» mede-se com o leave-one-out do molde (`tools/diagnostico/vetor_cego/cego.py`), que ganhou a forma `aprendido` (máscara de `recorte_aprendido.mascara_de`; peça com aresta pintada usa a aresta, como em `face`/`vetor`). `comparar.py` aceita qualquer número de formas.
- Nada ligado. Ligar o corte aprendido no encaixe mexe em `src/fit.py` (erosão, `t_abs`, margens dos níveis) e alarga a exceção «ML fora de âmbito»: decisão do Tiago, com plano.

## Prompt verbatim
«Sinto que seria benefico ligar este novo recorte para a deteçao de peças. E se fizessemos uma ronda a comparar na pagina de diagnostico o corte "antigo" usado para detetar as sugestoes e o recorte atual que estamos a afinar» e «Discordo de que os novos recortes nao ajudariam a sugerir novas peças. Os novos recortes estão muito mais precisos. Acho que valeria a pena testares as sugestoes com um teste as cegas no programa e comparares com as 1300 peças já aprendidas».

## Resultado para o Tiago
**Consegui:** corri o teste às cegas com as peças colocadas. Com o corte aprendido o programa acerta bastante mais: com uma só vizinha passa de 57 para 77 em cada 100, e com o lugar inteiro os erros caem de 38 para 14 em 1051. Tinhas razão.
**Não consegui / ficou por fazer:** ainda não está ligado nas sugestões; é preciso refazer as afinações do encaixe para o recorte novo. Na relva continua fraco com uma só vizinha.
**Onde verificar:** `docs/prompts/2026-12-15-aprendido-teste-as-cegas.md`, `docs/diagnostico/vetor_cego/comparacao-2026-12-15-aprendido.json`, `docs/decisoes.md` (2026-12-15 manhã).
**Precisa de ti:** dizer se queres o corte aprendido ligado nas sugestões.

## Resultado técnico
- Votos da ronda 2 (40 peças, modelo `aprendido-2`): aprendido 25, outros 7, nenhum 8 (todas corrigidas à mão). Relva 18/27, vale 7/13. Das 9 que tinham perdido, 4 passaram para o aprendido; das 25 novas: 15 aprendido, 3 outros, 7 nenhum. `zonas_fracas` vazio.
- Teste às cegas (cópia dos dados do PC de 2026-12-15, 1351 colocadas, pool 1351, afinação 300 / validação 1051; modelo de 115 exemplos; 114 peças do pool com aresta pintada, 2 sem máscara do modelo → face). Erosão escolhida na afinação: índice 0,6, face 0,2, vetor 0,0, aprendido 0,0.
  - Ligação sozinha (m = 1, n 3827): índice 56,8 % [55,3–58,4], face 63,7 %, vetor 64,4 %, **aprendido 77,3 % [75,9–78,6]**; índice → aprendido ganha 921 / perde 138 (McNemar p < 1e-5); aprendido contra face 630 × 111. [V]
  - Lugar inteiro (n 1051): índice 96,4 % (1013), face 98,2 %, vetor 98,1 %, **aprendido 98,7 % (1037)**; índice → aprendido 31 × 7 (p 0,00012); aprendido contra face 7 × 2 (p 0,18, não significativo). [V]
  - Por zona, ligações: céu 62 → 86 %, montanha 63 → 81 %, relva 34 → 42 %, vale 80 → 89 % (n 46). Lugares: relva 200 → 214 de 225.
  - Rotação certa quando a peça é a 1.ª: ≥ 99,5 % em todas as formas.
- Limites: retrospetivo, só peças colocadas no pool; os níveis de confiança (alta, uma vizinha, a testar) não foram recalibrados, por isso isto mede o ranking, não os cartões. [NT] com peças soltas reais.

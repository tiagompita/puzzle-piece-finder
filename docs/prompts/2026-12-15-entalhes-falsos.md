# 2026-12-15 — Entalhes falsos no ombro de um lado («um lado = reto, um buraco ou um encaixe»)

## Porquê
O Tiago mostrou a peça da linha 1, coluna 61 em «Escolher recortes» (opção C): por baixo do buraco do lado direito o recorte tinha um entalhe em triângulo que comia cor. Regra física dele: cada lado é reto, ou tem um buraco, ou tem um encaixe; se um lado já tem a sua forma bem definida, outro entalhe nesse lado é falso.

## Decisões
- A regra entra no vetor (`src/vetor.py`, `vetor-10`), no ajuste da reta do ombro (`_sem_entalhes`, chamada em `_ombro`): um troço que sai da reta do ombro mais de `FORMA_MM` e VOLTA a ela antes do meio do lado, com fundo ≤ `ENTALHE_MAX_MM` (2,0 mm) e comprimento ≤ `ENTALHE_COMP_MM` (2,5 mm), não é a forma do lado: os pontos dele deixam de contar e a reta do ombro passa por cima.
- Causa do defeito: o ombro acabava no 1.º ponto a mais de 0,6 mm da reta; um entalhe da máscara aprendida acabava o ombro cedo e era engolido pela curva da forma (que ficava deformada em todo o lado, não só no triângulo). O desenho de antes do corte aprendido escondia isto com a «borda vista» (suporte); o corte aprendido não tem suporte.
- Limite do comprimento escolhido contra os falsos positivos: com 6,0 mm a regra endireitava 3 recortes manuais do Tiago (P0045, P0660, P1267: ombros reais tortos, fundo ≈ 0,62 mm ao longo de 3–5 mm); com 2,5 mm nenhum dos 123 muda. O entalhe da peça (1,61): fundo 0,89 mm, comprimento 1,55 mm.
- Não cobre: ondas na curva da cabeça do encaixe/buraco (o caso P0535), que continuam marcadas para a troca do modelo; entalhes que não voltam à reta antes do meio do lado; lados lisos (já eram retos).

## Prompt verbatim
Mensagem do Tiago (2026-12-15 15:04): «Analisa esta imagem e eu quero que percebas aquilo que eu falei há pouco tempo sobre pequenas ondas, onde não é real, é praticamente impossível isso acontecer no paddle em si. Repara no lado direito, onde há o recorte do buraco. Logo abaixo, existe um recorte tipo triângulo que come cor da peça. […] Se já existe um recorte, um encaixe ao buraco bem definido, é impossível haver outro buraco ou encaixe no mesmo lado da peça. Cada lado ou é reto, ou é um buraco, ou é um encaixe.»

## Resultado para o Tiago
**Consegui:** o desenho das peças deixa de mostrar entalhes pequenos ao lado de um buraco ou encaixe: o lado fica reto até à forma. Na peça que mostraste o triângulo desapareceu e o buraco ficou com a forma certa. Os teus recortes manuais ficam exatamente iguais.
**Não consegui / ficou por fazer:** as ondas na própria curva do encaixe (como a que viste noutra peça) são outro defeito e continuam por corrigir, junto com a troca do modelo. Vi a olho só 12 das 72 peças que mudam.
**Onde verificar:** `docs/prompts/2026-12-15-entalhes-falsos.md`, `docs/decisoes.md` (2026-12-15, entalhes), `src/vetor.py` (`_sem_entalhes`), `tests/test_vetor.py::test_entalhe_no_ombro_nao_e_segunda_forma`.

## Resultado técnico
- P0251 (1,61), folha S0010, sem recorte manual: entalhe retirado (fundo 0,89 mm, 1,55 mm de comprimento) [V, imagem].
- 123 arestas do Tiago, vetor com e sem a regra: 0 mudam (> 0,3 mm²) com 2,5 mm; 3 mudavam com 6,0 mm (8,24 mm² no total) [V].
- Desenho real (`render.piece_ready`) das 1237 colocadas sem recorte manual, numa cópia dos dados do PC: 72 peças com pelo menos um entalhe retirado, 97 troços (fundo 0,60–1,18 mm, comprimento 0,45–2,5 mm). Vistas a olho 12 (as 6 mais fundas e 6 das mais rasas/compridas): 8 claramente melhores (a curva da forma ficava deformada: P0251, P1473, P1196, P1125, P1192, P1365 à esquerda), as outras quase iguais; nenhuma pior a olho, mas P0048 e P1365 ficam com um canto vivo junto ao pescoço [V a olho, sem verdade de terreno].
- A versão do vetor entra na chave do desenho: peças prontas e encosto refazem-se no 1.º arranque (vários minutos, uma vez) [NT no PC].
- Testes: `tests/test_vetor.py` 7 (1 novo, falha sem a regra), área (vetor, vetor_gravar, recorte_aprendido, recortes_voto, sombra, contorno, contorno_repor, recorte_refaz, validacao_recortes, lint, GUI dos votos e do contorno) 68 passed. Suite completa não corrida.
- Imagem: `/mnt/project-files/sombra/2026-12-15_entalhes_antes_depois.jpg`.

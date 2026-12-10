# 2026-12-10 — A sombra do scanner sai do desenho das peças (sem pintar) e as peças encostam às vizinhas

## Porquê
O Tiago pediu (2026-12-06, outra vez 2026-12-10) que a sombra entre as peças seja **removida, não pintada com a cor da peça**, para as peças encaixarem melhor no tabuleiro. A versão «removida e peça movida» feita a 2026-12-06 ficou num ramo local nunca enviado e perdeu-se; no `main` só havia a face-2 (`src/face.py`, desligada), cuja sangria pinta a silhueta com a cor da face, e a pintura B só em ferramentas de diagnóstico.

## Decisões
- Regra do Tiago: tirar, nunca pintar. Sem sangria quando o interruptor está ligado (as frestas mostram o fundo do tabuleiro).
- Só peças claras (L* interior ≥ 45): na relva escura a faixa não se vê e cortá-la abria buracos cinzentos (visto nas imagens).
- A sombra só nos lados S (até 1,6 mm) e O (até 0,6 mm) da folha: o scanner não faz sombra a N/E (perfis medidos em céu, nuvem e relva).
- As peças encostam às vizinhas por translação (≤ 1 mm), como `render.relax`, guardado em `render/encosto.json` e refeito localmente.
- O encaixe das sugestões não muda: a medição de 2026-12-06 mostrou que tirar a sombra no molde dava rotações erradas a mais com 3–4 vizinhas.

## Prompt verbatim
Mensagem do Tiago de 2026-12-10 02:22 na thread «Remover a sombra para as peças encaixarem» (queixa: pediu para ajustar a sombra para o encaixe ficar melhor e o que foi feito foi preencher com cor por cima da sombra).

## Resultado para o Tiago
**Consegui:** a faixa preta da sombra sai do desenho das peças claras (céu, nuvens, montanha clara) e cada peça encosta às vizinhas; nada é pintado. Está ligado no teu projeto.
**Não consegui / ficou por fazer:** nas peças escuras da relva a sombra fica como estava (cortá-la abria buracos); as sugestões de encaixe não mudam.
**Onde verificar:** `src/sombra.py`, `docs/diagnostico/sombra_desenho/antes_depois.jpg`, `docs/decisoes.md` (2026-12-10).

## Resultado técnico
- `src/sombra.py`: `shadow_mask` (núcleo L* < min(28; 0,55 × L* interior), croma < 22, normal para fora em 35°–235°, profundidade ≤ 1,6 mm a S e ≤ 0,6 mm a O, abertura 3 × 3, ligado à orla; tudo o que o núcleo separa da face sai, mais a transição ≤ 0,30 mm mais escura que 0,65 × interior; segurança: fica ≥ 80 % da área; só L* interior ≥ 45), `seam_gap`, `relax_offsets` (Jacobi, meio passo, ≤ 1,0 mm, pose do Tiago fixa, lado F na moldura), `offsets` (memória + `render/encosto.json`, atualização local num raio de 2 células).
- `render.piece_ready(sem_sombra=)`: alfa da faixa a 0 (não na aresta pintada), sem sangria; `_job_geom` ignora a passagem de sangria sem `ext`; `_piece_jobs` aplica as deslocações; `draw_params` + `("sem_sombra", versão)` só quando ligado (desligado = chave e bytes de antes, `tests/test_sombra.py`).
- `server._region_parts`: a deslocação entra na pose de cada peça (cache das regiões e remendos certos). `grupos.png_rule` + etiqueta.
- `projects/alpes/puzzle.json`: `"desenho": {"sem_sombra": true}` (fora da chave do fit: `without_drawing` dá os bytes de antes [V]).
- Medido numa cópia reconstruída (`render.rebuild_assets`), zona das juntas de 4 × 5 células nas nuvens: preto (L* < 35) 7,4 % → 1,4 %; fundo à vista 0,14 % → 1,9 % com o encosto (3,9 % sem) [V]. 1233 peças colocadas: área tirada mediana 22,5 mm² no céu, 0 peças recusadas pela segurança [V]. Primeiro cálculo das deslocações do tabuleiro inteiro ≈ 63 s (uma vez; depois 6 ms em memória, 9 ms do disco) [V]. Testes da área: 211 passaram [V]; suite completa não corrida.

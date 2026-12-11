# 2026-12-11 — As peças que faltam e o céu sem sugestões: os grupos antigos entram no ranking dos lugares

## Porquê
O Tiago montou as sugestões de 2026-12-10/11 (2 falharam, o resto acertou) e diz que ainda há peças do céu que o programa não lhe recomenda. Pediu a contagem das peças que faltam.

## Decisões
- Contar primeiro (registo do PC do Tiago = o do repositório, mesmo sha256).
- A causa é do programa, não falta de digitalização: corrige-se na raiz (o ranking passa a ver as peças dos grupos soltos do legado), reutilizando os cartões de grupo do F4b.

## Prompt verbatim
Mensagem do Tiago de 2026-12-11 12:36 na thread «Atenuar a sombra do scanner em baixo» (2.ª das três frentes).

## Resultado para o Tiago
**Consegui:** contei o que falta. Peças soltas por saco: saco 5 tem 7, saco 9 tem 3, sacos 4 e 7 têm 1 cada (12 no total); nenhuma é de céu. O céu tem 23 lugares vazios e as peças deles estão nos grupos pequenos que digitalizaste já montados (as folhas antigas de blocos), que o programa nunca experimentava nos lugares. Agora experimenta: o «Montar» passa a mostrar cartões de grupo para eles (14 de início, mais aparecem à medida que os pões).
**Não consegui / ficou por fazer:** as 12 peças soltas são da montanha logo abaixo do céu; seis têm um lugar que encaixa bem, mas o programa só mostra cartões com uma peça ao lado no céu. Na montanha, vale e relva quase não há mais peças digitalizadas.
**Onde verificar:** `src/fit.py` (`pool_ids`), `src/grupos.py` (`member_anchor`, `loose_member`), `src/server.py` (`grupo_cards`), `docs/decisoes.md` (2026-12-11, «grupos antigos no ranking»).

## Resultado técnico
- Estado (log de 2026-12-11 04:03): 1492 peças; 1287 colocadas, 188 `em_seccao`, 12 soltas (saco 4: 1; 5: 7; 7: 1; 9: 3), 5 descartadas. Céu (mapa `zonas.json`): 947 casas, 23 vazias (filas 14–17); montanha 734, vale 806, relva 158 vazias. Respostas de 2026-12-11: 16 `hole_confirmed`, 2 `hole_rejected`, as duas em (16,40) (P0913 `uma_vizinha` custo 0,79 / margem 1,95; P1288 `fim_zona`).
- Com o pool de antes (12 soltas): 19 dos 23 lugares do céu `ausente_provavel`, 0 cartões [V].
- Causa: `fit.pool_ids` só juntava às soltas os membros dos grupos `fonte == 'tiago'`; os 27 grupos soltos do legado (55 peças, folhas `blocos`/`montado`) ficavam fora.
- Com eles no pool (67 peças), numa cópia reconstruída: 12 `alta` (m ≥ 2), 7 `uma_vizinha`, 4 `testar_1a`, 2 `fim_zona`, `ausente_provavel` 0; 14 cartões de grupo no Montar, 0 caídos [V]. Validação às cegas: 4 membros do G0080 (8 peças, 2 × 4) dão a mesma âncora (17, 25, 270) cada um por si; os 2 do G0089 também; o lugar (16,40) onde as 2 sugestões de 2026-12-11 falharam é de P0889 (custo 0,90, margem 1,91) [V]. [NT] na mesa.
- `grupos.member_anchor` sem `rot_local`: a volta do grupo cuja pose para a peça (`group_theta`) fica mais perto da pose da rotação do encaixe (`render.layout_theta`), até 30°; `grupos.loose_member`; `server.grupo_cards`, `_alta_still_valid` e a recusa de «Encaixa» peça a peça usam-no; texto do cartão sem P#### («Uma peça do grupo encaixa…»).
- Ponta a ponta numa cópia (TestClient): «Encaixa» do cartão do G0080 fixa as 8 peças, vizinhas `confirmam`, fila 14 → 15 cartões, «Desfazer» repõe, invariantes OK [V].
- Testes: `tests/test_server_grupos.py::test_pecas_de_um_grupo_antigo_…`, `tests/test_grupos_tiago.py::test_pool_keeps_…` (atualizado à regra nova). Suite sem browser: 1057 passed, 3 falhas conhecidas do ambiente Linux (`test_guarda` ligação, 2 × `test_server_ligacao_fechada`); `test_gui_novo_f4b.py` + `test_gui_novo_f4.py`: 68 passed, critério 14 (ambiente) e `test_m1_recarga…` intermitente (2 em 3 passa).
- Por decidir: cartões com uma peça ao lado na montanha para as 12 soltas (P1012 → (18,37) custo 1,09 margem 3,35; P1094 → (16,46); P1056 → (16,44); P1077 → (17,60); P1062 → (16,48); P1392 → (42,17)); margens infladas por o pool ser pequeno.

# 2026-12-15 — Verificar e corrigir a auditoria de desempenho

## Porquê
O Tiago trouxe uma auditoria de desempenho feita por outra IA (`scratch/Relatorio_Auditoria_1512.txt` no PC) e pediu para verificar cada afirmação, testar e corrigir só o que se confirmasse, sem mexer nos algoritmos de reconhecimento e encaixe.

## Decisões
- Corrigir só o confirmado no código e com medição; começar pelo maior ganho e menor risco.
- gzip no nível 6 (não 4 como o relatório propunha): mesma ordem de tempo do 4 e quase o tamanho do 9.
- O arredondamento das 8 peças com contorno manual fica para uma ronda própria (mexe no índice lido de contornos manuais: verify completo e comparação numa cópia antes).

## Prompt (verbatim, parte relevante)
> Este relatório que fiz usando a análise de outro AI. Verifique se as afirmações do relatório são corretas. Teste-as e, caso se valide, corrige.

## Resultado para o Tiago
(ver a mensagem final da thread «Acelerar o programa com a auditoria»)

## Resultado técnico
Afirmações verificadas:
- Cache do tabuleiro em disco rejeitada (tuplo vs lista): **verdadeiro** [V]. `draw_params` do Alpes tem `('extra', (0.4, -0.9))`; o `board_60.json` do PC guarda `[0.4, -0.9]`; `pl_mtime` igual. Logs do PC: «tabuleiro completo em 141.3 s … gatilho: arranque». Correção `_json_rule` em `server._base`; teste `test_cache_do_tabuleiro_em_disco_vale_com_regra_de_desenho_com_tuplos` (falha antes, passa depois).
- Leituras repetidas de `log.jsonl`/`overrides.jsonl`: **verdadeiro** [V]. Com os ficheiros do PC: 9 leituras do log 724 → 66 ms (depois 0,1 ms); 4 do overrides 1574 → 368 ms (depois 0,01 ms). `state.read_jsonl_cached` (inode+tamanho+mtime, lê só os bytes novos, reescrita/truncagem relê tudo, linha a meio nunca em cache); `Project.events()` e `overrides.read_overrides` usam-no; `read_log` (replay) não. Memória extra ≈ 110 MB (overrides) + 24 MB (log), medido com tracemalloc. Registos partilhados (só leitura). `tests/test_jsonl_cache.py`.
- Suspeitas avaliadas 2× para a mesma versão: **verdadeiro** [V] (teste dá 2 avaliações no código antigo). Voo único por versão (`_susp_flight_*`); uma escrita sob `wlock` nunca espera.
- Votos/validações esperam por `afterWrite`: **verdadeiro** [V]; os 4 POST não tocam no log. `dgAcao(..., {tabuleiro: false})`.
- `dgContar` lança 7 pedidos: **verdadeiro**, não mudado (respostas em cache por versão).
- gzip 9: **verdadeiro** (Starlette `compresslevel=9`); JSON numérico de 1,6 MB: 9 → 363 ms/295 KB, 6 → 52 ms/298 KB, 4 → 20 ms/340 KB. `GZIP_LEVEL = 6`.
- Imagem antiga no tabuleiro: **verdadeiro** [V], reproduzido em Playwright (`tests/test_gui_raster_ordem.py`). `S.rasterQuer` em `drawRaster`.
- 8 peças com píxeis da aresta fora do índice por arredondamento: **plausível e coerente com o código** (`index_contour_from` arredonda depois de subtrair a origem, o verificador em coordenadas globais; meio píxel com origem ímpar dá ±1) [NT nos dados: as peças só estão no PC]. Por corrigir.
- Não verificados/não feitos (maior risco): ranking incremental dos buracos, cancelamento cedo dos pedidos de zoom, partilha de cálculos dos 6 níveis de voto, rejeições O(R×E), NPZ agrupados.

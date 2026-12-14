# 2026-12-14 — Imagem na montanha e no vale: juntar ao main e medir de novo com o mapa de zonas

## Porquê
O teste de imagem por posto (ronda 2026-12-06) ficou no ramo `claude/project-thread-9qkgri`, nunca no main; sem ele a montanha e o vale não têm cartões além de «alta», e as 12 peças soltas do Tiago são de lá. Entretanto o main passou a ter o mapa de zonas por casa (2026-12-11), por isso as medições de 2026-12-06 (zonas por filas) tinham de ser refeitas.

## Decisões
- Juntar o ramo ao main tal como está (só o `__all__` de `src/profile.py` em conflito; docs juntos) e refazer a medição com os mesmos critérios (`ZONAS_CRITERIOS.md`), sem os mudar.
- Ligar só se os critérios passarem com as zonas novas: passaram (montanha N2 5,7 %, antes 9,6 %); o vale passa nos pontos mas fica [NT] por n = 13.
- A zona própria para as filas 15–17 deixa de ser precisa (o mapa por casa já tirou o céu de lá).
- Não mexer no recorte nem na sombra (outra ronda está nisso).
- Apagar o ramo antigo depois de o trabalho estar no main.

## Prompt verbatim
Mensagem do Tiago de 2026-12-14 14:32 (thread «Atenuar a sombra do scanner em baixo»), resposta à proposta do ramo antigo: «Concordo com uma ronda propria, podes começar com a ronda enquanto faço os testes.» A ronda foi lançada pelo coordenador com a nota: portar o teste de imagem da montanha/vale do ramo `claude/project-thread-9qkgri` (2284783) para cima do main atual, refazer `zonas_rank.py` e `zonas_efeito.py` com o `zonas.json` numa cópia com as peças reconstruídas, juntar ao main, pull no PC, e só no fim apagar o ramo.

## Resultado para o Tiago
**Consegui:** o teste que compara a imagem da peça com os outros sítios da mesma zona está agora no programa principal, ligado na montanha e no vale em modo «a testar». Medi outra vez com as zonas novas e ficou melhor do que em dezembro: na montanha quase não deixa passar peças erradas. Aparecem cartões «zona nova» na montanha (8 numa cópia de hoje, quatro com peças dos sacos 4 e 5); nada mudou nas outras sugestões.
**Não consegui / ficou por fazer:** no vale não há cartões porque não há peças soltas do vale digitalizadas; e a montanha só fica ligada a sério depois de 30 respostas na mesa.
**Onde verificar:** `docs/diagnostico/imagem/ZONAS_RESULTADOS.md` §7, `docs/diagnostico/imagem/zonas_rank.json`, `docs/diagnostico/imagem/zonas_efeito.json`, `docs/decisoes.md` (2026-12-14), `src/imagerank.py`, `src/fit.py` (`zone_gate`).

## Resultado técnico
- Merge `4fbecdf` (main 8d501f4 + 2284783): conflitos só em `src/profile.py` (`__all__`) e docs. Testes da área (fit, twin, zonas, imagerank, montar, nível testar, fim de zona, perfil, lint): 125 + 56 passed [V].
- Cópia `/tmp` com ativos refeitos (`rebuild_assets` 41 folhas, 297 s; depois `stale_assets` 0). `zonas_rank.py` 1025 s, `zonas_efeito.py` 93 + 6 s. Números em `ZONAS_RESULTADOS.md` §7.
- `python -m tools.verify` completo sobre o merge (com as peças refeitas copiadas para `projects/alpes`, pastas ignoradas pelo git): código 2 só por ambiente (Python fora do `.venv`, `core.hooksPath`); regressões 0, passos 1–3 sem regressões (E-sym 20/20, E-real-2 sem aceite em negativos, quadrados 40/40, molde LOO 254/266 e 0 «alta» erradas), regras absolutas 0 [V]. `log.jsonl` real intocado.

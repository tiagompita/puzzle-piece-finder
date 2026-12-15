# 2026-12-15 — Validar o relatório externo sobre o recorte

## Porquê
O Tiago colou o relatório de outra IA com 5 ideias para o recorte (fronteira sem a restrição à silhueta, curva
contínua, gémea, vizinhas, duas digitalizações) e pediu para o verificar, testar e validar. O coordenador pediu:
verificar cada afirmação no código e nos dados, testar pela ordem do relatório, uma de cada vez, medir P95, área comida
e sobra (não só a média), não mexer na ronda de votos aberta nem no modelo do PC, experiências em `tools/diagnostico`.

## Decisões
- Só medição; nada no produto (nenhuma abordagem passou os critérios do próprio relatório).
- A thread «Atenuar a sombra do scanner em baixo» continua dona de `src/recorte_aprendido.py`.

## Prompt verbatim
Mensagem do Tiago (2026-12-15 02:38): «Este foi o output do prompt que o outro AI retornou: adiciona-o a uma nova
thread para verificar, testar e validar este relatório:» + o relatório (na thread).

## Resultado para o Tiago
**Consegui:** verifiquei o relatório e testei as cinco ideias. Os números que ele cita estão certos, mas a conclusão
principal não: a regra que ele aponta como o grande travão vale pouco; o que mais come peça é o passo que desenha as
linhas retas. Nenhuma das cinco ideias melhorou o recorte no primeiro teste.

**Não consegui / ficou por fazer:** a ideia da curva contínua só teve um primeiro ensaio, que falhou pela forma de
medir ao longo da borda, não pela ideia; um segundo desenho fica por fazer se quiseres.

**Onde verificar:** `docs/diagnostico/relatorio_recorte/RESULTADOS.md`, `tools/diagnostico/relatorio_recorte/`.

## Resultado técnico
Ver `docs/diagnostico/relatorio_recorte/RESULTADOS.md` (tabelas, [V]/[F]). Resumo: `& sil` vale −3 % na média e −10 %
no comido (critério do relatório: ≥ 20 %) [V]; o vetor come +2,4 mm² e piora a média 9 % [V]; curva por normais 0,105
contra 0,086 (pior já com λ = 0) [F]; gémeas com recorte manual nas duas: 3 pares, 0,11–0,14 mm [F, n = 3];
vizinhas: 0,27 mm alinhadas pelos cantos, 0,14 por ICP [F]; mesma peça em duas folhas: registo 0,17 mm, combinar
piora 14/17 [F]. Modelo do PC é `aprendido-1` (o servidor ainda não foi reaberto com `0210fd8`).

## 2.ª parte (2026-12-15 manhã): curva contínua, 2.ª tentativa
Pedido do Tiago (10:53): «Arranca para essa segunda tentativa entao».

**Resultado para o Tiago.** Consegui: corrigi a forma do teste (agora, sem a regra da continuidade, dá exatamente o
corte aprendido, como devia). Com a continuidade o corte não muda: o erro que resta não são tremidos, são troços da
borda inteiros no sítio errado. Pôr linhas retas só nos lados lisos das peças de borda corrige quase metade dos
defeitos desses lados, sem piorar o resto. Não consegui: os pescoços dos encaixes, onde fica mais sombra, não
melhoram com nenhuma regra de forma. Onde verificar: `docs/diagnostico/relatorio_recorte/RESULTADOS.md` §3b.

**Resultado técnico.** Ver RESULTADOS §3b: verificação λ = 0 [V]; continuidade 0,0861 → 0,0860–0,0861 [F para o
objetivo]; retas nos lados lisos (borda) defeitos 18,3 → 10,7 % (−42 %) com média igual [V]; pescoços 16,4 % de sobra
iguais [F]. Nada no produto (`src/recorte_aprendido.py` é da outra thread).

## 3.ª parte (2026-12-15 tarde): resposta da outra IA (pescoços da relva)
Pedido do Tiago (12:26): «Analisa o relatorio da resposta da outra AI» + a resposta (na thread).

**Resultado para o Tiago.** Consegui: repeti os testes dela com cinco sorteios diferentes e com os 8 recortes que
fizeste esta noite (que ela não usou). Confirma-se que ensinar o modelo com mais exemplos dos pescoços tira sombra
dos pescoços na relva. Não se confirma que isso saia de graça: a peça come mais cor noutros sítios. Os sinais de
textura sozinhos ajudam um pouco e não comem. Não consegui: decidir por ti se vale trocar sombra nos pescoços por
cor comida; e a ideia de comparar a imagem das candidatas na relva ficou por testar. Onde verificar:
`docs/diagnostico/relatorio_recorte/RESULTADOS.md` §7, `tools/diagnostico/relatorio_recorte/pescocos.py`.

**Resultado técnico.** RESULTADOS §7: referência reproduzida [V]; pescoços relva 20,2 → 16,3 % em 5/5 sementes e
16,3 → 11,4 % nos 8 novos [V]; comido +7 % (CV relva) / +12 % (novos) [V]; textura sozinha −0,0034 mm, comido −0,17 [V].

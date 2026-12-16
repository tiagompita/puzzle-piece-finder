# 2026-12-16 — peças escuras: grupos que não encaixam, cor errada, recorte

## Porquê
O Tiago montou com sacos novos (relva/vale escuros) e viu: o recorte falha um pouco nas escuras; grupos soltos
sugeridos que não encaixam, um deles com um encaixe sobre outro encaixe; 2 sugestões de lugar com a forma certa e a
cor claramente errada; ao vivo, no quarto escuro, as peças parecem mais escuras do que no ecrã. Pediu vários agentes
e uma troca de propostas com outra IA até haver consenso.

## Decisões
- Prompt para a outra IA: `docs/prompts/2026-12-16-prompt-outra-ia-pecas-escuras.md` (sem as minhas hipóteses, para
  as respostas serem independentes). A resposta dela foi validada ponto a ponto (concordância nos grupos e na cor;
  discordância no recorte: 3 peças contra 125).
- Uma frente de cada vez: primeiro grupos + imagem (provados e corrigidos); o recorte fica para a experiência das
  peças rodadas 180°, por decidir com o Tiago.

## Prompt verbatim
(mensagem do Tiago de 2026-12-16 02:51 no Project; resumo acima)

## Resultado técnico
Reconstrução das 6 propostas respondidas (código e forma do produto, dados do PC):

| grupo | resposta | contactos | impossível |
|---|---|---|---|
| G0115 | tenho assim (6/6) | 5 ligados | — |
| G0116 | tenho assim (4/4) | 3 ligados | — |
| G0117 | diferente (3/4) | 3 ligados | — |
| G0118 | diferente (2/6) | 5 ligados + 1 não ligado | P1810|P1794 E: T–T |
| G0119 | diferente (3/4) | 3 ligados | — |
| G0120 | diferente (2/5) | 4 ligados | — |

- `src/soltas.py`: `contactos`, `contacto_de`, `agrupar(contacto=)`; `tests/test_soltas.py` +3 testes.
- `src/query.py`: `RANK_CONTRADICTS`; `tests/test_query_imagem_contradiz.py` +2 testes; `projects/alpes/puzzle.json`
  relva `rank_q` 0,02 `a_testar`.
- Cego dos grupos e números da imagem: `docs/decisoes.md` 2026-12-16 e `docs/diagnostico/soltas/CEGO.md`.
- Recorte (agente, só medição; guiões em /tmp, não guardados): escuras 0,096 / claras 0,067 mm; causa dominante =
  sombra nas curvas dos encaixes; correções por píxel ≤ 2 %. Imagem: `/mnt/project-files/recorte-escuro/`.
- Testes da área: 82 + 88 passados. Suite completa e verify não corridos no contentor (sem pieces/ no clone) [NT].

## Resultado para o Tiago
**Consegui:** os grupos sugeridos já não podem ter duas peças lado a lado que não encaixam (era o caso do encaixe
contra encaixe); a relva passa a ter teste de imagem e as gémeas cuja imagem fica claramente noutro sítio deixam de
ser sugeridas (as duas que recusaste pela cor saem). **Não consegui:** corrigir o recorte das escuras: afinar o
modelo já não dá mais de 2 %; falta informação no scan. **Precisa de ti:** decidir se digitalizas 30 peças escuras
duas vezes (a segunda rodadas 180°) para ensinar o programa a separar sombra de impressão.


## 2.ª volta (04:15): fundo de plástico, 2.ª ronda da outra IA, peças comidas

**Resultado para o Tiago (2.ª volta).** **Consegui:** as peças desenhadas no tabuleiro já não ficam comidas nas
cabeças dos encaixes e nos buracos (a P1642, P1634 e P1734 que mostraste); os grupos sugeridos têm de caber no
tabuleiro (um lado liso só na borda) e uma ligação que recusaste não volta escondida noutro grupo; a lista de
sugestões refaz-se toda quando as regras mudam. **Não consegui:** o resto do erro do recorte (cerca de metade do
que havia) continua: é o próprio modelo e o desenho em vetor. **Precisa de ti:** nada; o fundo de plástico não
recomendo (ver resposta).

**Resultado técnico.**
- Desenho (`render.piece_ready`): com a face aprendida o alfa base é o do recorte (silhueta) e não o da limpeza da
  orla verde (0,7/1,2 mm, feita para a silhueta lida), que voltava a comer a face aprendida (3–12 mm² por peça).
  Contra os 125 recortes manuais (face aprendida em validação cruzada por folha, `/tmp/scr/escuro/pred_base.pkl`):
  aprendido sozinho 0,089 mm / comido 5,1 mm²; ∩ limpeza 0,129 / 10,6; hoje (∩ limpeza + vetor) 0,148 / 13,9 /
  f>0,25 mm 19,6 %; novo (vetor sobre o aprendido) 0,097 / 7,6 / 7,3 %. Escuras 0,160 → 0,100, claras 0,138 → 0,087.
  `sombra.APRENDIDO_DESENHO` 2 na chave do desenho (peças prontas e encosto refazem-se). [V contra manuais; NT no
  browser do Tiago; a cópia na nuvem não tem as folhas S0042–S0049, a imagem usa os contornos aprendidos do PC.]
  O vetor ainda acrescenta ≈ 2,5 mm² de comido por peça (por medir se vale a pena tirá-lo).
- `soltas.cabe_no_tabuleiro` (lados lisos: na linha extrema do grupo, toda a linha extrema com liso, nunca N+S ou
  E+W) em `agrupar(lisos=)`; `contacto_de(recusadas=)`. Cego (5 rep., `--sem-lisos` = antes): céu n100 propostas
  certas 15,6/19,8 → 16,2/19,6; n200 4+ peças 15,4/19,6 → 15,4/19,2; montanha+vale e relva iguais.
- `query.regras_assinatura` em `fetch.json` (`regras`): consulta incremental sobre uma lista feita com outras regras
  corre inteira (P1848/P1890 ficavam listadas até à próxima consulta completa).
- Testes da área: 100 passed (sombra, recorte_aprendido, vetor, render, soltas, query*, lint). Suite completa e
  `tools.verify` NÃO corridos (sem `pieces/` na nuvem).

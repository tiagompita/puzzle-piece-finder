# Extração das peças em qualquer papel com contraste (ronda 2026-12-18)

> Continuação: [`COMPARACAO_GPT.md`](COMPARACAO_GPT.md) (comparação com o trabalho do GPT e o código junto: mais 5 peças
> recuperadas, tempo para metade, face sem sombra desligada).

Pedido: `privado/prompts/2026-12-18-extracao-pecas.md`. Folhas de teste: sacos 2 e 5 em papel verde
(`images/pieces/lotes/lote02_20261217_*`, `lote05_20261217_*`, 68 + 12 e 62 + 20 peças) e as mesmas peças em papel
laranja (PDFs do Tiago, 54 + 26 e 57 + 25). Verdade de terreno: 133 arestas pintadas (`overrides.jsonl`, todas em
folhas verdes), 162 pares verde/laranja da mesma peça, contagens do golden. Ferramentas: `tools/diagnostico/extracao/`
(`segmentar.py` → um pickle por folha; `medir.py` → critérios 1–5 e 7; `pagina.py` → página antes/depois).

## 1. Diagnóstico (código `bec2864`)

O limiar de cor a resolução inteira (`D = sqrt(0,5·dL² + da² + db²) > 28` contra o papel medido na folha) segura a
peça inteira em todos os exemplos estragados. O estrago vem de antes e de depois dele:

1. **1.º passo (`segment_pieces`, resolução de trabalho).** Corta a peça pela arte da cor do papel (relva clara em
   papel verde, árvores de outono em papel laranja) e deita fora o bocado mais pequeno. Verde saco 2 n.º 54 e 77
   (−112 e −119 mm²), laranja saco 5 n.º 105 (−69 mm²); o mesmo defeito existe em folhas já no índice: saco 12
   folha 1 (uma peça ficava com 198 mm², `objeto_duplo`), saco 13 (uma peça sem meio corpo, −148 mm²).
2. **Banda de 1,5 mm** à volta do contorno do 1.º passo: onde esse contorno está a mais de 1,5 mm do sítio certo, o
   contorno final fica com um corte reto («dentes» de ≈ 1 mm).
3. **Risca clara da borda do papel** dentro do limiar: a peça encostada apanha-a (verde saco 2 n.º 71, +20 mm²).
4. **Arte sem contraste com o papel na borda da peça** (relva clara em papel verde, saco 5 n.º 111): o próprio
   limiar não a segura; nenhuma regra de cor a recupera. É o limite físico do papel.
5. **Sombra no contorno.** A silhueta do índice inclui a sombra projetada (convenção, +≈ 0,5 mm a S e O). A mesma
   peça digitalizada noutra rotação tem a sombra noutros lados: é isto, e não o papel, que dá o RMS de ≈ 0,5 mm entre
   o verde e o laranja (§4).

Direção da sombra: medida no papel (anel de 0,6 mm à volta de cada peça, pesado pelo escurecimento do papel), igual
em todas as folhas: (−0,8; +0,6) = para a esquerda e para baixo, 96–100 % das peças a menos de 60° da mediana, no
verde e no laranja.

## 2. O que mudou em `src/leitura/segmentation.py`

- **Peça inteira** (`_adopt_whole_components`, interruptor `_SCAN_WHOLE`, último passo de `segment_scan`, depois dos
  contactos e das baías): cada peça é comparada com a sua componente inteira do limiar. Volta uma parte perdida
  grossa (raio inscrito ≥ 1,2 mm; uma mancha colada ao contorno, a ≤ 2,5 mm, com cor de papel em sombra não é parte
  da peça); fragmentos da mesma peça juntam-se; uma peça que o 1.º passo largou é acrescentada; duas peças encostadas
  por uma ponte são separadas na ponte (`_neck_split` + `_grow_by_width`: erosão até 1,6 mm e crescimento pelas
  passagens mais largas primeiro). Só é adotada uma forma sem mais violações (`_shape_violations`) do que a de antes.
  As peças mudadas levam `inteira_mm2` (também nas flags do índice, `ingest.SEG_FLAG_KEYS`).
- **Risca clara ao longo da moldura** (`_frame_line_mask`, `_SCAN_LINES`): estrutura fina (não sobrevive a uma
  abertura de Ø 3 mm), com ≥ 35 mm ao longo da borda, na margem de 5 % da folha e mais clara do que o papel (ΔL ≥ 10)
  sai do limiar. As barras escuras da moldura do scanner ficam como estavam (tirá-las muda 3 peças do golden).
- **Mordidas pequenas** (`_WHOLE_BITES`, **desligado**): uma mordida fina (≥ 0,3 mm de raio, ≥ 0,5 mm²) volta quando
  está no lado iluminado (ângulo com a direção da sombra, `_shadow_direction`) e não tem cor de papel em sombra.
  Ligado muda 19 peças nas 57 folhas (+0,5 a +6 mm²), 6 delas em folhas do golden (S0004, S0009 ×2, S0013, S0034,
  S0038): fica para decisão do Tiago (refazer o golden).
- Nada depende da cor do papel: o fundo é o medido na folha; os limiares são os de antes.

Uma peça em que estes passos não tocam fica igual **ponto a ponto**.

## 3. O que muda nas 57 folhas do projeto (código de antes → agora)

8 peças, todas em folhas de 2026-12-15 em diante; **0 peças mudam nas 31 folhas do golden** e nas E-sym.

| folha | peça (n.º na folha) | área | o quê |
|---|---|---|---|
| verde saco 2, folha 1 | 4 (n.º 54) | +112,3 mm² | parte perdida |
| verde saco 2, folha 1 | 27 (n.º 77) | +118,8 mm² | parte perdida |
| verde saco 2, folha 1 | 21 (n.º 71) | −20,2 mm² | risca da borda sai |
| saco 12, folha 1 | 2 | +175,6 mm² | era um «objeto duplo» de 198 mm², agora inteira e separada da vizinha |
| saco 13 | 38 | +148,2 mm² | parte perdida |
| saco 11, folha 2 | 7, 14 | −4,0 / +0,1 mm² | risca da borda sai |
| laranja saco 5, folha 1 | 30 (n.º 105) | +69,0 mm² | parte perdida |

Outros papéis (as digitalizações antigas das mesmas peças em 11 fundos, `images/pieces/digitalização_fundo_*.jpg`,
verso das peças): azul, laranja, verde e vermelho iguais; rosa (600 dpi) 2 peças recuperam um terço do corpo e um
canto; amarelo ganha a peça que faltava; preto: a risca branca do topo sai de 3 peças, e uma peça apanha números
impressos no papel (papel com texto não é um caso de uso). Papéis pálidos continuam a falhar (como antes).

## 4. Critérios (medidos em separado no verde e no laranja)

| # | critério | antes | agora | |
|---|---|---|---|---|
| 1 | deteção 80 / 82, 0 partidas, 0 fundidas | verde 80 / 82, laranja 80 / 82; sem 4 cantos: 2 (verde saco 2) | igual; sem 4 cantos: 0 | [V] |
| 2 | nenhuma mordida > 0,5 mm (133 arestas pintadas, só verde) | 13 peças (> 0,3 mm: 41; máx. 1,07 mm) | 13 (41; 1,07); com as mordidas ligadas 13 (41; 0,96) | [F] verde, [NT] laranja |
| 3 | borda: média ≤ 0,10 mm, p95 ≤ 0,30 mm | média 0,534, p95 1,383 mm | igual | [F]: impossível para a silhueta do índice |
| 4 | par verde/laranja: RMS mediana ≤ 0,30 mm, \|área\| ≤ 3 mm² | saco 2: 0,493 mm, −12,1 mm² (76 pares válidos); saco 5: 0,540, −14,6 (79) | saco 2: 0,502, −12,3 (79); saco 5: 0,540, −14,7 (80) | [F] |
| 5 | 0 entalhes; `shape.analyse` ok | entalhes verde 0 / 1, laranja 2 / 3 | igual; forma ok em todas | [F] entalhes, [V] forma |
| 6 | sem regressão no encaixe | | ver §5 | |
| 7 | tempo por folha ≤ +30 % | 42,7 s nas 8 folhas (uma de cada vez) | 44,7 s (+4,7 %; pior folha +13 %) | [V] |
| 8 | página antes/depois das peças das listas | | `/mnt/project-files/extracao-2026-12-18/antes-depois.html` | [V] |

**Critério 3.** A silhueta do índice inclui a sombra (convenção do encaixe): contra as arestas pintadas sobra em
média 57 mm² por peça e falta 1,7 mm². Não é um defeito a corrigir na extração sem mudar a convenção; a face sem
sombra é feita a jusante (`src/desenho/recorte_aprendido.py`, 0,097 mm em validação cruzada).

**Critério 4.** Duas causas, medidas em separado:
- *Tamanho*: o mesmo limiar (28) apanha menos penumbra no laranja. Com 22 no laranja a diferença de área passa a
  −0,5 / −2,6 mm² (cumpria) e os entalhes do laranja a 0 / 0. Não encontrei uma regra que tire o 22 do papel medido:
  escalar pela distância do papel ao preto dá 25,1 (área −6,8 / −9,1); escurecer o papel por um fator fixo dá 26,4.
  Um número por papel não é aceitável («um papel novo não pode precisar de código novo»). Fica por fazer: calibrar o
  limiar em cada folha (por exemplo pela largura da penumbra no lado da sombra, que já se mede).
- *Forma*: com o tamanho igualado (22), os pares em que a peça ficou na mesma rotação nas duas folhas (30 de 158) têm
  RMS mediana **0,28 mm** (o chão de uma redigitalização é 0,27); os que rodaram 90°, 180° ou 270° ficam em
  0,49–0,52 mm. O RMS de 0,5 mm é a sombra a cair noutros lados da peça, não o papel. Só baixa de 0,30 mm com uma
  silhueta sem sombra, o que muda a convenção do índice e obriga a recalibrar o encaixe (decisão do Tiago).

**Critério 5.** Os entalhes que ficam: verde saco 5 n.º 111 (relva da cor do papel na borda, o limiar não a segura),
laranja saco 5 n.º 104 e 117 e saco 2 n.º 112 (mordidas de ≈ 1 mm; desaparecem com o limiar 22).

**As listas do Tiago.** Das 39 peças das listas, o código de hoje muda 3 (verde saco 2 n.º 54 e 71, laranja saco 5
n.º 105). As outras do saco 2 verde estão mal **no projeto dele** porque a importação que lá está é a primeira, com
o fundo mal medido (contornos inchados: n.º 51 com 482 mm² contra 343); o código de 2026-12-17 já as lê bem e só
falta reimportar. A página mostra os três estados (no programa hoje / código de antes / agora).

## 5. Encaixe e verificação

`python -m tools.verify` completo (2026-12-18, na nuvem, ativos refeitos com o código de antes): as 250 peças das
31 folhas do golden com IoU 1,000 e distância máxima 0,000 mm contra o contorno guardado (iguais à baseline, peça a
peça); E-sym gémea mediana 0,383 mm, top-1 20/20 nas três direções; E-real-2 sem `aceite` em negativos; quadrados
2×2 40/40 ligações, 10/10; molde do buraco em leave-one-out 254/266 certas, `alta` errada 0, as mesmas 12 falhas da
baseline; regras do projeto todas com 0 violações; `regressoes` e `regressoes_passos_1_3` vazias [V]. O efeito nas
sugestões das 8 peças mudadas não foi medido (são soltas sem lugar conhecido) [NT].

## 6. Testes

`tests/test_extracao_inteira.py` (27, cenas sintéticas a 300 dpi em três papéis: verde, laranja e um rosa que
nenhuma folha teve; `tests/synth.py::paper_sheet`): peça cortada volta inteira; sombra colada ao contorno fica de
fora (o controlo sem cor morde); direção da sombra medida no papel; mordida pequena só no lado iluminado e só arte;
fragmentos juntam-se; peça largada é acrescentada; peças encostadas por uma ponte separadas na ponte; cluster só
substituído por uma parte com forma de peça; risca clara sai (também para lá de uma peça encostada), risca escura
fica, coluna de peças na borda não é risca; `segment_scan` de ponta a ponta dá as mesmas peças nos três papéis.

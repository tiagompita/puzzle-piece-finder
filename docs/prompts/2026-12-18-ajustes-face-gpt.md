# 2026-12-18 · Ajustes da face sem sombra (ronda para o GPT)

## Porquê

O Tiago viu a face sem sombra (`src/scan_face.py`) e gostou muito. Notou partes pequenas em que o recorte come a
peça e deforma a curva de um buraco ou de um encaixe. Exemplo dele: a n.º 54 do saco 2 em papel verde (buraco de
cima e canto superior direito). Quer que seja o GPT a fazer estes ajustes; o Claude preparou o prompt, mediu os
casos e deixou a régua.

## Decisões

- 2026-12-18 12:10, Tiago: a face liga-se ao desenho das peças e às sugestões (com reafinação das sugestões numa
  cópia antes). A ligação só começa depois de a face estar fechada por esta ronda (senão reafina-se duas vezes).
- 2026-12-18 12:12, Tiago: nas rondas em que o GPT e o Claude trabalham na mesma frente, cada um no seu ramo.
- O índice (contorno guardado, com a sombra) não muda nesta ronda: o trabalho é só na face.

## Prompt verbatim

> Copiar daqui até ao fim da secção para o GPT.

Trabalhas no repositório `puzzle_piece_finder` (PC do Tiago, `D:\DEKSTOP\puzzle_piece_finder`). Lê primeiro
`CLAUDE.md`, `docs/diagnostico/segmentacao/COMPARACAO_GPT.md` e este ficheiro. Responde em português de Portugal.

### 0. Onde estás

- O teu trabalho da ronda anterior (regiões perdidas, rapidez, `src/scan_face.py`, os teus guiões e o teu relatório
  `CONTRASTE.md`) **já está no `main`** (commit `70748e9`), junto com o do Claude. A face continua desligada: só
  existe com `segment_scan(face_models=…)`.
- A pasta do PC está agora no `main`. As tuas alterações que estavam por guardar no ramo
  `codex/extracao-contraste` foram postas de lado sem se perder nada: `git stash list` (entrada «GPT 2026-12-18
  extracao-contraste») e `scratch/copia_gpt/`. Não as reponhas por cima do `main`: o `main` já as tem.
- **Cria o ramo `codex/face-ajustes` a partir do `main` e trabalha só nele.** Faz commits lá (mensagens em
  português, autor `Tiago Pita`, sem linhas Co-Authored-By; ativa os hooks com
  `git config core.hooksPath tools/githooks`). Não faças merge para o `main` nem push para o `main`: o Claude
  verifica o ramo com medições independentes e junta-o.
- Não toques nos dados reais (`projects/alpes`, `images/`): eles têm alterações vivas do Tiago por guardar. Mede
  sempre numa cópia.

### 1. O que o Tiago viu (palavras dele, resumidas)

1. Na n.º 54 do saco 2 (papel verde), na zona do buraco, o recorte entra um pouco para dentro da peça e deforma a
   linha do buraco. Ele quer uma regra que não permita estes desvios: naquele lado já existe uma curva grande (o
   buraco ou o encaixe) e a curva tem de ficar consistente.
2. Na mesma peça, no canto superior direito, o recorte cria um buraquinho. Com os tamanhos reais de uma peça esse
   buraco é impossível, e aquele lado já tem o seu encaixe definido: a parte comida não pode existir.
3. Num lado reto não há nada a corrigir: assume-se que o lado é reto e não se come cor para dentro.

### 2. O que o Claude mediu (antes de escreveres uma linha)

Imagens em `docs/diagnostico/segmentacao/face_ajustes/` (branco = índice, vermelho = face; traço amarelo = 1 mm):

- `54_verde_inteira.jpg`, `54_verde_buraco.jpg`, `54_verde_canto.jpg`: a n.º 54 é a peça 4 da folha
  `lote02_20261217_194301_lote_2_p1` (classe BBBT).
  - Canto superior direito: cavidade com ≈ 1,3 mm de boca e ≈ 1,2–1,5 mm de fundo (0,96 mm² pela régua).
  - Buraco de cima, parede esquerda em baixo: gancho com ≈ 0,5 mm de fundo em ≈ 1,2 mm (a curva vira para fora e
    volta: +74° e −147° onde devia haver um só troço côncavo).
- **Causa, que não é ruído do classificador:** nos dois sítios a relva impressa é verde-claro, da cor do papel. O
  defeito já está no contorno do índice (o limiar de cor perde ali a peça) e a face herda-o: ali não há sinal de
  cor nenhum que diga onde a peça acaba. Só uma regra de forma fecha estes bocados.
- Prova: `54_laranja_inteira.jpg`. A mesma peça em papel laranja (peça 11 de `lote2_laranja_p2`) não tem nem o
  buraquinho nem o gancho.
- **Mas no laranja a mesma peça tem um defeito maior e de outro tipo** (`54_laranja_lobulo_preto.jpg`): o lóbulo
  preto fica comido ≈ 1,5–2 mm ao longo de ≈ 10 mm. É impressão quase preta do lado da sombra tomada por sombra.
  É a razão de este par verde/laranja ter RMS 1,3 mm (os outros: mediana 0,30 / 0,25). Nenhuma regra de «curvas
  consistentes» apanha isto: é um troço inteiro deslocado, liso.

Régua nova, já no `main`: `tools/diagnostico/extracao/face_formas.py` (lê as pastas do `face_verificar.py final`
e a cache das arestas pintadas). Duas medidas, com limiares escolhidos nos 133 recortes pintados à mão pelo Tiago:

| Onde | Peças | Estreitos (cavidades + espigões) | Curvas a mais |
|---|---|---|---|
| Recortes manuais do Tiago (verdade) | 133 | 0 | 1 em 1 peça (0,75 %) |
| Face de hoje, 12 folhas (sacos 1 extra, 2, 5, 12, 13 verde; 2 e 5 laranja) | 550 | 3 + 5 em 7 peças | 45 em 36 peças (6,5 %) |
| Índice de hoje, as mesmas folhas (referência) | 550 | 24 + 3 em 25 peças | 227 em 146 peças |

A n.º 54 verde sai nas duas: estreitos `cav 0,96 mm² / 1,18 mm` e `esp 0,92 / 0,51`; 2 curvas a mais. A face já
tem 5 vezes menos destes defeitos do que o índice; falta chegar ao nível dos recortes manuais. Vi a olho 8 das
peças assinaladas: há defeitos claros (rabo para a borda da folha na peça 21 da mesma folha do saco 2, gancho no
canto na 18 de `lote_12_p2`) e outros subtis. A régua mede sintomas; uma peça assinalada é uma candidata.

Números da face que não podem piorar (medidos pelo Claude, `face_verificar.py`, validação cruzada por FOLHA nas 133
arestas): média 0,0968 mm; p95 médio 0,269 mm; mordidas > 0,3 mm 57; > 0,5 mm 2 (P1859 0,56; P0844 0,54; o teu
relatório dizia 0 com outra partição); falta 3,15 mm²; sobra 7,63 mm². Pares verde/laranja: RMS mediana 0,297 /
0,249 mm, área −0,6 / +0,1 mm², 0 entalhes, 324/324 com 4 cantos. E-sym com a face: gémea 0,189 / 0,186 mm,
top-1 20/20 nos dois sentidos, margem mínima 0,410 / 0,435.

### 3. A regra não é tão simples como parece (lê antes de desenhar a solução)

- **«Lado reto = reto» só serve às peças de borda** (218 de 3008). As outras não têm lados retos: têm ombros,
  que não são exatamente retas. Já medido neste projeto: retas só nos lados lisos tiram 42 % dos defeitos desses
  lados e não mudam a média; nos ombros não se ganha nada.
- **Onde a peça tem a cor do papel, a regra de forma é um palpite.** Fechar uma cavidade impossível é seguro
  (o erro fica limitado ao tamanho dela). Alisar curvas em geral não é: já medimos que «mais suavidade em tudo
  come cor», e as gémeas distinguem-se das não gémeas por diferenças abaixo do milímetro (0,19 contra 0,85 mm).
  A regra tem de atuar só onde a forma é impossível e deixar o resto ponto a ponto como está.
- **«Impossível» mede-se, não se afina à mão.** O tamanho mínimo de uma forma real sai dos 133 recortes manuais
  (é assim que a régua foi feita). O `_protect_edge` já tem cerca de 20 constantes afinadas nas peças de teste e
  falhou na validação por folha (2 mordidas > 0,5 mm). Não acrescentes outra pilha de casos: uma regra geométrica
  com 2 ou 3 parâmetros tirados dos recortes manuais, validada por folha. Nenhum caso especial por peça.
- **Já existe meia regra destas:** `shoulder_notches` em `scan_face.py` e `_sem_entalhes` em `src/vetor.py`
  (regra do Tiago «um lado = reto, um buraco ou um encaixe», só nos ombros). O que falta é o resto do lado: dentro
  do lóbulo de um buraco ou de um encaixe, e junto aos cantos. Usa a análise de lados que já existe
  (`src/shape.py`, `src/vetor.py`) em vez de inventar outra. Não mudes o que `src/vetor.py` devolve hoje (o
  desenho do tabuleiro depende dele).
- **O defeito do laranja (troço preto comido) não se resolve com isto.** Mede quantas peças o têm (pares
  verde/laranja com RMS > 0,6 mm e perda de área numa só zona; arte quase preta do lado da sombra) e diz se tem
  correção sem piorar o verde. Se não tiver, fica escrito como limite: não o tapes.

### 4. Onde podes mexer

- `src/scan_face.py`, `tests/test_scan_contrast.py` (ou um teste novo), `tools/diagnostico/segmentacao/contraste/`
  e `tools/diagnostico/extracao/` (guiões novos). Sem dependências novas (`opencv-python==4.11.0.86`, `numpy<2.3`,
  `Pillow<12`). `src/` com tabs e `__all__`.
- **O índice não muda.** `segment_scan` sem `face_models` tem de devolver os mesmos contornos, ponto a ponto.
  Se quiseres corrigir a causa no índice (a cavidade nasce lá), propõe-no no relatório com números: é outra ronda,
  porque mexe no golden e nas calibrações do encaixe.
- Não alteres `tools/diagnostico/extracao/face_formas.py` nem `face_verificar.py` para passar. Se achares que uma
  medida está errada, mostra o caso e propõe a correção à parte.
- Contorno manual do Tiago = verdade de terreno: nenhum código o rejeita, alisa, erode ou troca.
- A sombra é removida, nunca pintada com a cor da peça.

### 5. Critérios (fixados antes; marca cada um [V], [NT] ou [F], com o número)

| # | Critério | Hoje | Meta |
|---|---|---|---|
| F1 | n.º 54 verde: estreitos e curvas a mais | 2 e 2 | 0 e 0, com ampliação antes/depois das duas zonas |
| F2 | Estreitos nas 12 folhas (550 peças) | 8 em 7 peças | 0 |
| F3 | Curvas a mais nas 12 folhas | 45 em 36 peças | ≤ 6 peças (≈ 1 %, o nível dos recortes manuais) |
| F4 | 133 arestas, validação por folha: média / p95 médio | 0,0968 / 0,269 mm | ≤ 0,100 / ≤ 0,275 mm |
| F5 | 133 arestas: mordidas > 0,5 mm / > 0,3 mm | 2 / 57 | ≤ 2 (ideal 0) / ≤ 57 |
| F6 | 133 arestas: sobra média (a regra enche; não pode encher sombra) | 7,63 mm² | ≤ 7,9 mm² |
| F7 | Pares verde/laranja: RMS mediana; viés de área; entalhes; 4 cantos | 0,297 / 0,249 mm; −0,6 / +0,1 mm²; 0; 324/324 | ≤ 0,305 / ≤ 0,255; \|viés\| ≤ 1 mm²; 0; 324/324 |
| F8 | E-sym com a face: gémea mediana; top-1; margem mínima | 0,189 / 0,186; 20/20 × 2; 0,410 / 0,435 | ≤ 0,195; 20/20 × 2; ≥ 0,40 |
| F9 | Índice igual: `python -m tools.verify` completo | código 0 | código 0, 0 contornos do índice mudados |
| F10 | Tempo da face por folha (mediana de 3, as 12 folhas) | o teu número de hoje | ≤ +10 % |
| F11 | Par da n.º 54 (verde peça 4 ↔ laranja `p2` peça 11), RMS | 1,3 mm | diz o número; ≤ 0,45 mm só se o defeito do laranja tiver correção |
| F12 | Página antes/depois | — | todas as peças que a régua assinalava antes, mais P1859, P0844, a 54 verde e a 54 laranja |

Um critério falhado diz-se, com o número e a causa: não se esconde nem se troca a medida. Se F2/F3 só passarem
piorando F4–F8, fica falhado e dizes qual é o compromisso.

### 6. Como repetir as medições (raiz do repo, `.venv/Scripts/python.exe`, `PYTHONPATH=.`)

```
python -m tools.diagnostico.extracao.segmentar <trabalho>/base <todas as folhas com aresta pintada e as 12 folhas>
set PPF_SCRATCH=<trabalho>
set PPF_PROJETO=<cópia de projects/alpes>
set PPF_FOLHAS=<trabalho>/base
set FOLHAS=lote01_20261216_222906_lote1_extra,lote02_20261217_194301_lote_2_p1,lote02_20261217_194301_lote_2_p2,lote05_20261217_194306_lote_5_p1,lote05_20261217_194306_lote_5_p2,lote12_20261215_191018_lote_12_p1,lote12_20261215_191018_lote_12_p2,lote13_20261215_191006_lote_13,lote2_laranja_p1,lote2_laranja_p2,lote5_laranja_p1,lote5_laranja_p2
python -m tools.diagnostico.extracao.face_verificar folhas cv final esym
python -m tools.diagnostico.extracao.face_formas <trabalho>/face_cache <trabalho>/face
python -m tools.diagnostico.extracao.medir <trabalho>/face --projeto <cópia de projects/alpes> --saida <trabalho>/m_face.json
```

Corre isto primeiro no `main` sem mudar nada e confirma que obténs os números da coluna «Hoje» (pequenas diferenças
na 3.ª casa são normais; se a diferença for maior, pára e diz). Só depois mexe.

### 7. Entrega

- Commits no ramo `codex/face-ajustes` (o pre-commit corre o `tools.verify`; nunca `--no-verify`, nunca congelar a
  baseline nem refazer o golden).
- Relatório `docs/diagnostico/segmentacao/FACE_AJUSTES.md`: a regra em palavras, de onde vêm os parâmetros, a
  tabela dos 12 critérios, o que ficou por resolver, a página antes/depois.
- Preenche o «Resultado técnico» deste ficheiro e, para o Tiago, três blocos em linguagem simples: Consegui / Não
  consegui / Onde verificar.
- Trabalha até ao fim sem parar para perguntar. Perguntas e decisões pendentes vão numa lista no fim.

## Resultado para o Tiago

### Consegui

Na 54 verde fechei a cavidade do canto e retirei o gancho do buraco. Nas 550 peças os dez estreitos desapareceram e as curvas a mais passaram de 42 peças para duas. O índice ficou igual. Não apareceram erros novos no verificador.

### Não consegui

A 54 laranja continua a perder parte da impressão preta. A P0844 e a P1859 continuam acima de meio milímetro de mordida. O viés do saco 2 ficou em −1,043 mm². As cinco falhas de partida continuam presentes. As propostas relativas a elas ficaram só em simulação.

### Onde verificar

[Antes e depois, resultados e propostas](../diagnostico/segmentacao/FACE_AJUSTES.md) · [Galeria das 45 peças](../../scratch/extracao/face-ajustes/assinaladas.html).

## Resultado técnico

Preparação (Claude, 2026-12-18): régua `tools/diagnostico/extracao/face_formas.py` e imagens em
`docs/diagnostico/segmentacao/face_ajustes/`; números da secção 2 medidos no contentor com o código do `main`
`70748e9` [V]. A verificação a olho das peças assinaladas pela medida das curvas foi feita em 8 de 36 [parcial].

Ronda no PC, 18-12-2026, ramo `codex/face-ajustes` sobre `a3e3eac`. [V] Índice 550/550 idêntico, 43 faces alteradas, 0 fora da lista, 53 testes aprovados. [V] F1–F6, F8 e página F12. [F] F7 no viés do saco 2. F9 código 4 antes e depois com as mesmas cinco falhas, sem regressões novas. F10 [V] 12/12 dentro dos +10%, máximo de +8,46%. F11 RMS de 1,213 para 1,014 mm. [NT] Validação independente e aprovação das simulações. O hook recusou o commit por alterações vivas no projeto. Código, medições e decisões pendentes no [relatório](../diagnostico/segmentacao/FACE_AJUSTES.md).

### Revisão após as 43 marcações do Tiago

[V] Quadrado 10 corrigido no verificador, 40/40 ligações. A verificação completa passou de cinco para quatro falhas, sem falhas novas. Nas 550 faces ficaram zero estreitos e zero curvas em excesso. As 12 folhas ficaram abaixo de +10 % na mediana de três rondas. Passaram 84 testes. [F] As duas mordidas de mais de meio milímetro persistem. [NT] Validação independente e aprovação visual. [Medições e limites](../diagnostico/segmentacao/FACE_REVISAO.md) · [43 comparações](../../scratch/extracao/face-revisao/galeria.html).

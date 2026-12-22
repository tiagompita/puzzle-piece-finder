# As sete mordidas e o tempo por folha

> Relatório do GPT (ramo local `codex/extracao-contraste`), guardado como ele o deixou. As ligações para
> `scratch/extracao/` só existem no PC do Tiago. Verificação independente e o que ficou no código:
> [`COMPARACAO_GPT.md`](COMPARACAO_GPT.md).

18 de dezembro de 2026 · `codex/extracao-contraste` · base `bec2864`

**As sete mordidas ficaram abaixo de 0,5 mm.** No conjunto das 133 arestas verdes, a pior mordida passou de 0,677 para 0,491 mm. A margem é de apenas 0,009 mm. Voltei a treinar e medir com folhas inteiras de fora e também obtive zero acima de 0,5 mm. As oito folhas ficaram entre 0,4% e 7,7% mais rápidas do que a base pela mediana de três rondas. A maior subida numa leitura individual foi de 2,2%. A folha laranja 5/1 passou de +33,9% na primeira medição para −0,4% nesta série.

[Abrir as sete peças antes e depois](../../../scratch/extracao/provas-v2/sete.html) · [Ver a comparação numa imagem](../../../scratch/extracao/provas-v2/sete.png) · [Consultar os 42 casos de diagnóstico](../../../scratch/extracao/provas-v2/galeria.html)

As ampliações mostram a mesma zona do scan. O azul-claro é a pintura, o vermelho a face anterior e o amarelo a atual. Cada valor é a profundidade máxima de toda a peça. A galeria permite ver também o ponto onde agora falta mais imagem. O máximo nem sempre fica no mesmo sítio.

| Peça | Antes (mm) | Agora (mm) | Área em falta antes → agora (mm²) | Área a mais antes → agora (mm²) |
|---|---:|---:|---:|---:|
| P0045 | 0,677 | **0,440** | 6,99 → 4,73 | 9,42 → 9,94 |
| P0071 | 0,593 | **0,423** | 3,91 → 2,64 | 9,33 → 10,03 |
| P0613 | 0,542 | **0,372** | 13,26 → 12,70 | 3,90 → 4,07 |
| P0633 | 0,508 | **0,305** | 6,95 → 7,10 | 2,39 → 2,90 |
| P0669 | 0,677 | **0,491** | 8,65 → 7,28 | 3,46 → 3,91 |
| P0844 | 0,542 | **0,491** | 11,73 → 11,19 | 14,32 → 14,60 |
| P1859 | 0,542 | **0,457** | 4,66 → 4,14 | 6,59 → 7,12 |

**O compromisso é visível.** Nas 133 peças, a área média em falta desceu de 3,34 para 3,04 mm² e a área média a mais subiu de 6,83 para 7,75 mm². Na P0633 a mordida ficou menos profunda, embora a área total em falta tenha subido. A P0844 ainda inclui uma zona cinzenta ao lado do encaixe direito. Aí o excesso máximo passou de 2,54 para 2,69 mm. O critério das mordidas mede só a falta de imagem.

**O que está ativo.** A correção das regiões perdidas aplica-se à extração automática do índice no ramo. O índice mantém a sombra. A face sem sombra continua opcional e separada da importação, do desenho e das sugestões. Não reimportei folhas, não alterei contornos manuais e não mudei calibrações. A redução de sete para zero refere-se à face experimental. O índice com sombra continua a ter 13 mordidas acima de 0,5 mm.

## O que passou

[V] medido e aprovado · [F] medido e falhou · [NT] sem teste suficiente. Os comandos abreviados remetem para os guiões e a sequência de reprodução abaixo.

| Critério | Verde | Laranja | Como conferir |
|---|---|---|---|
| 1. Deteção nos sacos 2 e 5 | [V] 68 + 12 e 62 + 20, total 162 | [V] 54 + 26 e 57 + 25, total 162 | `capture.py`, `bench.py`, `score.py geometry alignment` |
| 2. Zero mordidas acima de 0,5 mm | [V] Face 33 → 7 → 0. [F] Índice 13 → 13 | [NT] Sem bordas pintadas nestes scans | `edges.py`, `after.py`, `score.py edges` |
| 3. Média ≤ 0,10 mm e p95 ≤ 0,30 mm | [V] Face 0,097 e 0,254 mm. [F] Índice 0,532 e 1,355 mm | [NT] Sem bordas pintadas | `score.py pooled` |
| 4. Mesma forma nos dois papéis | [F] Índice, RMS 0,522 mm e viés −14,00 mm² | [V] Face nos 162 pares, RMS 0,255 mm e viés +0,97 mm² | `pairs.py`, `score.py geometry` |
| 5. Quatro cantos, lados F/T/B e zero entalhes | [V] Face 162/162 e 0 entalhes. [F] Índice, 2 → 0 inválidas e 1 entalhe | [V] Face 162/162 e 0 entalhes. [F] Índice, 0 inválidas e 3 entalhes | `score.py geometry` |
| 6. Encaixe sem piorar | [V] Mesmos resultados no índice e seis falhas anteriores idênticas | [NT] Sem tabuleiro importado em laranja | `tools.verify`, `score.py esym` |
| 7. Até +30% por folha | [V] Até −2,1% com a face | [V] Até −0,4% com a face | `bench.py`, `score.py geometry` |
| 8. Antes e depois | [V] 35 casos originais e 3 posições da nova leitura | [V] 104, 105, 112 e 117 | `gallery.py`. [NT] Aprovação visual do Tiago nos dois papéis |

### Contagens e limites da deteção

Nas oito folhas há 324 deteções nas três variantes, nenhum grupo assinalado, nenhum fragmento rejeitado e nenhuma troca do identificador do detetor. Não se observou divisão ou fusão nos pares. A identidade física não vem escrita nos scans. Uma atribuição um a um por saco combinou a forma inicial com correspondências SIFT no interior erodido. Fixei os mesmos 162 pares para todas as medições, incluindo 12 sem votos de textura. Numa verificação independente, alinhei a impressão interior por correlação ECC. Na primeira versão, 156 pares passaram de 0,85 e seis ficaram entre 0,735 e 0,849. Na repetição com os contornos atuais, 156 passaram de 0,85 e seis ficaram entre 0,733 e 0,845. Na [comparação visual dos seis](../../../scratch/extracao/provas-v2/pares.jpg), a estampa e a orientação dos encaixes são compatíveis em todos. Os números da imagem são índices locais a partir de zero. [NT] Confirmação independente de cada identidade física. Nenhum par foi excluído por ter resultado desfavorável.

Nas 31 folhas do golden, 1265 deteções, iguais às 1265 guardadas. Nas 227 peças automáticas de referência, IoU mínimo 1, distância máxima 0 mm e 227 classificações de borda certas. O verificador exclui 40 contornos manuais desta comparação. Em separado, nas 106 peças com contorno manual, o automático contra o manual teve a mesma IoU mediana de 0,99455 antes e depois. Nenhuma das 106 comparações mudou. A anotação tem prioridade absoluta.

**[F] Extensão a todos os papéis.** Em julho havia 61 peças, incluindo contactos e um par encaixado, segundo a [contagem visual do estudo de fundos](../fundo/RESULTADOS.md). O passo que conta objetos continua igual. O resultado abaixo mede esse passo antes de recuperar regiões, com os dois JPEG de 600 dpi reduzidos a 300 por média de área. A identidade das 61 peças nos outros fundos é uma hipótese do estudo. Um grupo conta como um objeto e pode conter várias peças.

| Papel | Objetos | Grupos |
|---|---:|---:|
| Verde / laranja | 61 cada | 0 / 0 |
| Azul / preto | 60 cada | 1 / 1 |
| Vermelho / rosa | 59 cada | 0 / 3 |
| Bege / azul-claro | 56 / 55 | 3 / 4 |
| Amarelo | 46 | 3 |
| Amarelo-claro / verde-claro | 43 cada | 6 / 4 |

O comando `score.py backgrounds` mostra que a recuperação local não cria um objeto que o detetor perdeu por inteiro. Também não separa um grupo sem um núcleo para cada peça. O teste sintético em papel violeta encontrou as quatro peças com IoU acima de 0,98. O resultado não demonstra universalidade.

### Arestas pintadas no verde

Medições simétricas de fronteira em coordenadas da folha, sem alinhar o resultado à pintura, a 25,4/300 mm por píxel. O p95 principal junta os píxeis das duas direções de todas as peças. A última coluna dá a média dos 133 p95 individuais.

| Saída | > 0,3 mm | > 0,5 mm | Pior mordida (mm) | Média (mm) | p95 global (mm) | Média dos p95 (mm) |
|---|---:|---:|---:|---:|---:|---:|
| Índice antes e depois | 41 | 13 | 1,067 | 0,532 | 1,355 | 1,359 |
| Deslocamento da sombra | 114 | 59 | 1,929 | 0,145¹ | — | 0,447 |
| Corte aprendido anterior, validação cruzada | 96 | 33 | 1,151 | 0,0914 | 0,254 | 0,257 |
| Face experimental anterior | 72 | 7 | 0,677 | 0,0918 | 0,254 | 0,255 |
| Face experimental atual | 57 | **0** | 0,491 | 0,0965 | 0,254 | 0,271 |

¹ Média das distâncias médias de cada peça. Na face atual é 0,0968 mm. O critério agregado passa. Por peça, 46 excedem 0,10 mm de média e 26 excedem 0,30 mm de p95, contra 35 e 19 na versão anterior.

**[V] Segunda divisão dos dados.** No ensaio principal a peça em teste fica de fora do treino. Para verificar a sensibilidade a essa divisão, agrupei as 41 folhas anotadas em cinco conjuntos de 27, 27, 27, 26 e 26 peças e retive todas as peças de cada folha em conjunto. Com este critério, as mordidas acima de 0,3 mm passaram de 71 para 54 e as acima de 0,5 mm de 6 para 0. O máximo caiu de 0,711 para 0,491 mm. A média por peça passou de 0,0922 para 0,0969 mm. Os parâmetros da correção foram escolhidos depois de observar os erros. Não é uma amostra nova nem uma garantia de que o próximo scan passe.

### Pares e tempos

A RMS de `shape.free_dist` minimiza a diferença por rotação e ponto inicial, sem alterar a escala. O viés é a mediana da área laranja menos a verde. Os limites são 0,30 mm de RMS mediana e 3 mm² de viés absoluto.

| Saída | Saco | Pares | RMS mediana / p90 (mm) | Viés (mm²) |
|---|---|---:|---:|---:|
| Índice anterior | 2 | 80 | 0,504 / 0,792 | −12,10 |
| Índice anterior | 5 | 82 | 0,552 / 0,835 | −14,93 |
| Índice anterior | Ambos | 162 | 0,533 / 0,829 | −14,00 |
| Índice corrigido | 2 | 80 | 0,492 / 0,785 | −12,10 |
| Índice corrigido | 5 | 82 | 0,541 / 0,830 | −14,93 |
| Índice corrigido | Ambos | 162 | 0,522 / 0,790 | −14,00 |
| Face anterior | 2 | 80 | 0,246 / 0,360 | +1,13 |
| Face anterior | 5 | 82 | 0,221 / 0,368 | +1,19 |
| Face anterior | Ambos | 162 | 0,234 / 0,367 | +1,16 |
| Face atual | 2 | 80 | 0,278 / 0,391 | +0,82 |
| Face atual | 5 | 82 | 0,239 / 0,395 | +1,34 |
| Face atual | Ambos | 162 | 0,255 / 0,393 | +0,97 |

O detetor de entalhes não encontrou desvios nas 324 faces entregues. Nenhuma tinha lados classificados como retos. Ficaram três pedidos de revisão no verde. Na primeira folha do saco 2, as posições 70 e 71 da nova leitura têm contacto incerto. Na primeira folha do saco 5, posição 105, o alisamento proposto gerou um entalhe. Conservou-se a observação bruta, que passou a medição ao ser reanalisada. Não se excluiu nenhuma peça como danificada.

### Tempo das oito folhas

Três rondas por folha, alternando a ordem entre o código de partida arquivado e a nova extração com face. O comparador é o mesmo do pedido original. A coluna “Face anterior” reproduz os segundos da versão que deixou sete mordidas. A variação principal é a razão entre as medianas da versão atual e da base. A última coluna mostra também a pior variação individual entre rondas emparelhadas. A coluna do índice sem face foi medida uma vez. Os contornos de cada versão repetiram-se nas três rondas.

| Papel | Saco / folha | Base (s) | Face anterior (s) | Índice atual (s) | Face atual (s) | Variação | Pior ronda |
|---|---|---:|---:|---:|---:|---:|---:|
| Verde | 2 / 1 | 4,524 | 6,071 | 2,851 | 4,238 | −6,3% | −6,3% |
| Verde | 2 / 2 | 1,451 | 1,770 | 1,122 | 1,340 | −7,7% | −6,1% |
| Verde | 5 / 1 | 4,758 | 6,123 | 3,161 | 4,441 | −6,7% | −4,6% |
| Verde | 5 / 2 | 1,823 | 2,412 | 1,367 | 1,785 | −2,1% | +2,2% |
| Laranja | 2 / 1 | 3,417 | 5,144 | 2,352 | 3,271 | −4,3% | −3,3% |
| Laranja | 2 / 2 | 2,306 | 3,159 | 1,638 | 2,255 | −2,2% | −0,1% |
| Laranja | 5 / 1 | 3,661 | 5,228 | 2,321 | 3,647 | −0,4% | +0,4% |
| Laranja | 5 / 2 | 2,338 | 3,063 | 1,649 | 2,243 | −4,1% | −3,6% |

A “Face anterior” e a base da primeira medição foram cronometradas na sessão anterior. O valor histórico de +33,9% usa a base dessa sessão. Para a comparação atual voltei a medir a base nas mesmas condições que a nova versão.

O relógio mede `segment_scan` com a imagem descodificada, rotação desligada, modelos já carregados, três threads de OpenCV e até quatro peças processadas em paralelo. Não inclui treino. Na primeira ronda, os primeiros quatro segundos da base coincidiram com o fim do teste dos fundos históricos. Guardei as três leituras de cada folha em [tempos2.json](../../../scratch/extracao/provas-v2/tempos2.json).

## Resultado técnico para revisão

A cópia local tinha 2165 peças e 54 folhas, abaixo das 2489 e 62 indicadas no pedido. Tinha as 133 arestas, os 106 contornos manuais e os dois PDF necessários. A importação guardada S0051 tem 66 peças. A nova leitura do código de partida já encontra 68. As posições das falhas descritas como 54 e 71 não coincidem com os mesmos números guardados. A galeria cruza as caixas originais com os centros encontrados e mostra as duas numerações.

### Onde se perde a imagem

* **Primeira deteção e banda.** A croma da impressão pode aproximar-se da do papel. Perde-se uma ponte de relva, o lóbulo escuro fica isolado e a máscara de trabalho não o retém. A banda de 1,5 mm impede que o limiar fino o recupere. A correção em verde 2 ganha 112,47 mm² na 54, 16,95 na 69 e 119,72 na 77. A margem branca intermitente fazia o caminho inverso na 71, que perde 21,65 mm². São variações de área do contorno, não medidas de verdade de terreno.
* **Cor e pontos de impressão.** Em verde 5, a 111 perde o topo direito mesmo com textura, porque a mancha não satisfaz o filtro de distância ao fundo. A face usa também a variação luminosa de alta frequência. O teste isolado voltou a ligar cerca de 10,2 mm². No laranja, o índice recupera 12,49 mm² na 82 do saco 2 e 69,13 mm² na 105 do saco 5. Preserva as 104, 112 e 117. A galeria mostra o que a face propõe nesses casos. Sem pintura, a causa exata de cada desvio fica por confirmar.
* **Sombra e contactos.** A sombra escura contígua parece tinta. Remover apenas pela translação produz 59 mordidas grandes. A face usa as translações do perfil e a evidência fotográfica local. Nos contactos, a máscara de previsão fica limitada ao lado atribuído. Os sinais de revisão acompanham o polígono. A recuperação do índice recusa regiões partilhadas e cortes por watershed.

### Escolhas de implementação

1. Mantive a estimação robusta do papel por folha. O gradiente isolado reage também ao desenho. Usei cor relativa, gradientes e textura em perfis normais à borda sem pedir a cor do papel ao utilizador.
2. Em `segmentation.py`, uma segunda leitura das regiões ligadas à resolução total usa a máscara anterior ao fecho. A abertura de 0,8 mm testa conectividade. Só uma peça pode reclamar a região, sem invadir a vizinha. Exigem-se cobertura, área plausível, quatro cantos e cordas plausíveis. Para alterar o índice exige-se uma zona ganha com raio inscrito de pelo menos 1 mm, salvo a remoção de uma faixa neutra longa na margem. Uma primeira versão sem esta exigência alterava 13 contornos do golden e foi descartada.
3. Em `scan_face.py`, dois regressores OpenCV RTrees usam os perfis de sete pontos. Um recebe também a intensidade de croma. Ambos usam a distância ao papel e a posição relativamente à silhueta e ao corte por deslocamento. Combinação 55/45, limiar 0,43. Treino só no verde, até 1200 amostras por peça. Cinco partições por identificador ordenado, sem píxeis da peça testada no treino. O conjunto de pares orientou a escolha da mistura. A medição no laranja é exploratória, sem um terceiro lote reservado.
4. A forma serve de filtro. Usa-se `shape.analyse` e a regra de ombro de `vetor` com regresso à reta antes de meio lado, profundidade até 2 mm e comprimento até 2,5 mm. Exige-se ombro observado antes do desvio para excluir o arredondamento inicial do canto. Um candidato incoerente devolve a observação sem o alisamento final, com revisão. Não se substitui uma zona incerta por um desenho da gémea. As gémeas e vizinhas servem de controlo independente. O teste não certifica ausência de danos físicos.
5. O cálculo da distância Lab acumula canais em float32 e só mede a distância da textura nos candidatos. Em `shape.py` pré-calculam-se as cordas admissíveis, conservando a ordem de desempate. Não há novas dependências de execução.

### Como corrigi os sete casos e reduzi o tempo

O modelo anterior subestimava alguns cantos e troços escuros sem uma transição clara para a sombra. A nova regra mede luminância e textura ao longo da perpendicular ao contorno e compara a curvatura em duas escalas. A direção da sombra vem do perfil. O ajuste é local e limitado a cerca de 0,34 mm. A compensação média da interpolação é 0,15 de um passo de 300 dpi. O código não recebe o identificador da peça nem a pintura durante a previsão. O teste por contacto recorta a máscara preenchida depois do alisamento. A remoção da tira só pode retirar píxeis na sua vizinhança.

Para reduzir o custo, a previsão avalia até 0,80 mm para dentro, conservando os 0,85 mm exteriores. Cortar demasiado a banda exterior fez aparecer uma mordida de 0,66 mm na P1114 num ensaio rejeitado. A implementação reutiliza o Lab da folha, processa os recortes independentes por ordem em quatro tarefas, calcula os diâmetros dos apêndices dentro das suas caixas e filtra em conjunto as combinações possíveis de quatro cantos. Nos testes de imagem o custo inclui estas verificações.

### Encaixe, testes e eventual mudança de convenção

O `verify` completo terminou com código 4 [antes](../../../scratch/extracao/provas/verify-antes.md) e [depois](../../../scratch/extracao/provas-v2/verify-final.md). Os blocos de falhas e as 227 medições automáticas são idênticos. E-sym deu 20/20 nas três direções e 0,383 mm em A2/B2. E-real-2 não aceitou negativos. Os quadrados mantiveram 38/40 ligações e 9/10 completos. O molde manteve 258/266 primeiras escolhas e 175 de confiança alta, sem erros nessas 175.

As falhas herdadas são a caixa da P1656 na S0045, 11 arestas manuais fora do índice, alterações de corda P0223 (0,395 mm) e P0613 (0,989 mm), as duas ligações do quadrado 10 e as perdas P0026, P0035, P0589 e P0659 no molde. As verificações do estado Git e dos dados vigiados ficaram iguais durante o ensaio. Não se refez o golden.

**Face experimental isolada.** Excluindo do treino todas as anotações das folhas E-sym, sobraram 131 peças. A1/B2 deu 0,190 mm, A2/B2 0,194 mm e as três pesquisas 20/20. [NT] Molde e quadrados com esta convenção. Para a adotar, reconstruir em cópia as formas das duas peças de cada par conhecido via `PuzzleProfile.twin` e das vizinhas, separar por folha treino e validação e voltar a medir os quantis dos pares certos e negativos. Reestimar o excesso de 0,48 mm, os limites de gémea 0,507/0,637 mm, as tolerâncias de corda 1/2 mm e a erosão e o limiar do molde (0,60 mm e 2,6656, com referência aprendida 0 e 1,8). Repetir E-sym, E-real-2, quadrados, molde deixando cada peça de fora e o teste de confiança alta. Estes são os valores antigos. Ainda não há substitutos aprovados.

**[F] Suite completa.** `python -m pytest tests/ -q --tb=short` deu 1166 aprovados, 377 saltados, 3 falhas e 16 erros na repetição iniciada durante o desenvolvimento. As duas falhas de navegador passaram ao repetir com Chromium em pasta temporária, incluindo a prova GUI. Com o código de partida e a mesma cópia reproduziram-se os 16 erros no arranque da P1656 e a falha de rotação pela ausência de `path` no objeto simulado. [V] 60 testes focados finais passaram, incluindo os 14 sintéticos da extração. A suite completa continua por passar. Não há commit.

### Dados das medições

* [Resultados anteriores](../../../scratch/extracao/provas-v2/anterior.json) e [atuais](../../../scratch/extracao/provas-v2/results.json) nas 133 arestas, com [validação por folha](../../../scratch/extracao/provas-v2/por_folha.json).
* [Geometria dos pares](../../../scratch/extracao/provas-v2/metrics.json), [comparação com as anotações manuais](../../../scratch/extracao/provas-v2/manual.json) e [medições de fronteira](../../../scratch/extracao/provas-v2/final2.log).
* [Resultados dos testes focados](../../../scratch/extracao/provas-v2/focused2.log) e [registo da suite completa](../../../scratch/extracao/provas-v2/pytest2.log).

## Como reproduzir

Usar a raiz do repositório, o ambiente do projeto e uma pasta de trabalho nova, fora de `projects` e `images`. Este ensaio usou Python 3.12.6, OpenCV 4.11, NumPy 2.2.6 e Pillow 11.3.0. O primeiro `verify` foi executado no código de partida antes de editar. Para repetir essa parte usar o checkout de partida com os mesmos ativos disponíveis.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$repo = (Get-Location).Path
$env:PYTHONPATH = $repo
$env:PYTHONUTF8 = '1'
$env:PPF_SCRATCH = Join-Path $env:TEMP ("ppf-contraste-" + [guid]::NewGuid())
$d = $env:PPF_SCRATCH
$t = 'tools/diagnostico/segmentacao/contraste'
& $py "$t/prep.py"
git archive -o "$d/antigo.zip" bec2864 src
Expand-Archive "$d/antigo.zip" "$d/antigo"
$env:PYTHONPATH = "$d/antigo;$repo"
& $py "$t/capture.py"
$env:PYTHONPATH = $repo
& $py "$t/pairs.py"
& $py "$t/edges.py"
& $py "$t/after.py"
& $py "$t/after.py" --por-folha
& $py "$t/bench.py" --rondas
& $py "$t/score.py" geometry edges pooled alignment esym backgrounds
& $py "$t/gallery.py"
& $py -m pytest -q tests/test_scan_contrast.py tests/test_segmentation.py tests/test_shape.py tests/test_segment_scan_esym.py tests/test_lint.py tests/test_net_log.py tests/test_prova_gui.py
& $py -m tools.verify --out "$d/verify"
```

Para reproduzir as sete comparações, extrair [a referência da primeira corrida](../../../scratch/extracao/provas-v2/referencia.zip) para `$d/v1` e executar `& $py "$t/sete.py"`. As provas locais ficam em `scratch/extracao/provas-v2` e as anteriores em `scratch/extracao/provas`. Numa nova corrida, a galeria e as medições são gravadas em `$d`. O exemplo de chamada está em `bench.py`. Os modelos locais `face0.yml` e `face1.yml` são carregados uma vez. O resultado mantém `contour` e acrescenta `face_contour` e `face_review`. Uma face sem evidência suficiente pode vir vazia. A galeria usa os scans dos dois sacos e os gráficos de validação usam apenas previsões fora do treino.

## Decisões em aberto para o Tiago

1. Nos recortes da galeria, o ganho nas peças 54, 71, 105 e 111 compensa a margem que ainda sobra em alguns lados escuros?
2. Para medir quanto se perde realmente no laranja, há interesse em marcar um conjunto separado de bordas, incluindo 104, 105, 112 e 117 e outras peças escolhidas sem olhar para o resultado?
3. Até voltar a medir os encaixes, manter a face apenas para comparação ou avançar para um ensaio de recalibração numa cópia? A recomendação é manter a comparação até medir os excessos e verificar o laranja com arestas independentes.


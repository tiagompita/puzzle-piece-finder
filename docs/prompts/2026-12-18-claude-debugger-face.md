# Claude Code · Continuação da afinação da face e debugger interativo

Tiago quer que assumas o desenvolvimento no projeto `puzzle_piece_finder`. Implementa e testa um debugger visual local onde ele possa mover um controlo e ver imediatamente no scan o que entra ou sai da peça. Começa por reproduzir os recortes atuais. Depois usa o debugger para melhorar os casos pendentes, dando prioridade a verde sobre verde. Entrega o programa a funcionar, o comando de arranque, provas visuais e resultados comparáveis. Comunica em português de Portugal.

## O que já existe

Lê `CLAUDE.md`, `docs/diagnostico/segmentacao/FACE_REVISAO.md` (última ronda), `FACE_AJUSTES.md`, `COMPARACAO_GPT.md` e `CONTRASTE.md` nessa pasta. As indicações de ramo e entrega do prompt anterior são históricas. Confirma o estado atual do Git, parte do main integrado e separa o teu trabalho das alterações locais do Tiago. Preserva os hooks. Não publiques nem faças push sem autorização.

- O índice automático inclui sombra e é usado na pesquisa. A face sem sombra é opcional em `src/segmentation.py`, via `segment_scan(..., face_models=..., shadow_shifts_mm=...)`. O resultado tem `contour`, `face_contour` e `face_review`. A importação, o desenho e as sugestões continuam como estavam. Não atives a face nesses fluxos nesta tarefa. A eventual ligação exige validação e reafinação das sugestões numa cópia.
- Em `src/scan_face.py`, segue `extract_sheet → _raw_face → _validate → _refine`. A semente pode ser `face_seed` nas peças livres. Os contactos usam a silhueta atribuída. A máscara de obstáculos das outras deteções limita o crescimento. Em `extract` isolado, sem mapa de vizinhas, o limite é mais conservador. Mantém a janela, a origem, o fundo Lab, a resolução e a ordem reais do scan. Testar só um PNG recortado pode dar outro resultado.
- A primeira ronda reparou cavidades, espigões e ganchos. A segunda recuperou impressão escura e textura contínua fora da face prevista, retirou papel junto às margens, separou pontas vizinhas e suavizou localmente deformações. Um erro de truncagem foi corrigido convertendo coordenadas inteiras para float antes das convoluções. Preserva esse teste.
- Em `tools/verify/regressao.py`, `_rotacao_lados` alinha os quatro cantos por distância mínima nas quatro rotações cíclicas. Na P1255, o deslocamento é 3, portanto 2 passa a 1 e 3 a 2. A verificação voltou a exigir e obter os 40 melhores encaixes mútuos em 10 quadrados. Não alteres parceiros nem o índice para mudar o resultado. A divergência da corda da P0223 é outro problema.

## Casos que o Tiago quer ver

Abre a aplicação na 54 verde, saco 2, folha 1, posição local 4. A 54 laranja é a posição 11 da folha 2. São a mesma peça física rodada. O número local 54 da folha verde não é este caso. Disponibiliza a troca de papel e o alinhamento rígido com indicação do erro. A cor do papel é contexto de diagnóstico, nunca uma chave para escolher limiares por peça ou por saco.

Usa [as 43 marcações em 27 peças](../diagnostico/segmentacao/face_ajustes/marcacoes-43.json). Cada entrada contém a chave da folha, o número local pela ordem da grelha, uma observação visual da ronda e `xywh_px` aproximado em píxeis do **scan completo**, com origem no canto superior esquerdo. Interseta o retângulo com a imagem antes de cortar, sobretudo o 31. Verifica a identidade da folha e a posição antes de aplicar o zoom. As caixas servem para navegação e inspeção, não são máscaras de treino. Mantém acesso a todas as 550 peças, mesmo às não assinaladas.

| Casos | O que procurar |
|---|---|
| 1–2 | Curva do buraco e canto superior da 54 verde. No laranja falta impressão preta na base do lóbulo. |
| 3–5, 8–9 | As reentrâncias de 3 e 4 desapareceram. No 5 verifica o encaixe superior, os dois cantos à esquerda e a base preta. |
| 6–7, 11, 13–16, 19–29 | Restam pontas cortadas, diagonais e bases demasiado planas. Prioriza 7, 11, 14, 21, 24, 26, 28 e 29. Procura a transição real entre impressão, espessura e sombra. |
| 10, 12, 17–18, 30–31 | Verifica as margens brancas e o limite superior do scanner. O 17 deve manter as duas peças separadas. O 30 ainda tem uma saliência e o 31 uma ponta. |
| 32–43 | Ondulações pequenas no laranja. Usa-as como controlo de generalização, preservando cantos reais. |
| P0844 e P1859 | Mordidas de 0,593 e 0,558 mm contra pintura manual. Reproduz a previsão fora do treino. A P0474 baixou de 0,305 para 0,271 mm. Vigia também a P1202. |

## Mapa dos valores atuais

Confirma no código antes de extrair as constantes. Estes são valores de partida, não intervalos garantidos. O passo físico de referência é `25.4/300 ≈ 0.08467 mm`. Em `_refine`, `scale = _STEP_MM / mm` e `disk(r)` usa raio arredondado de `r × scale` em píxeis. Distingue sempre mm, mm², amostras de contorno, níveis de imagem e píxeis a 300 dpi. No código e nos ficheiros JSON usa ponto decimal.

| Função | Valores e efeitos |
|---|---|
| `_features`, `samples`, `train` | Banda da face acima de −0,85 e abaixo de 0,80 mm na inferência, 1,35 no treino. Distância ao índice acima de −0,55 mm. Perfis em −9, −5, −2, 0, 2, 5, 9 passos. Até 1200 amostras por peça. Duas florestas OpenCV com 18 árvores cada, profundidade 15, mínimo 24 amostras e 7 variáveis ativas. Treino separado dos controlos rápidos. |
| `_raw_face` | Combinação 0,55 e 0,45, limiar estrito 0,43 após interpolação e filtro. Aumentá-lo tende a retirar área. Passo de inferência próximo de 2 px a 300 dpi. Se a área for inferior a 75% da silhueta há revisão. Reamostra em 720 pontos e suaviza com sigma 1,65 amostras. |
| `sombra` | Deslocamentos medidos nesta cópia de (1,0, −1,0) e (0,4, −0,9) mm em x e y. Lê os efetivos com `sombra.corte_mm` e `corte_extra`. Qualquer variação é temporária. |
| `_printed_patch` | Antes do modelo, só sem contacto. Energia de textura Lab acima de 2,65. Manchas entre 1,5 e 20 mm², apoio acima de 0,06 mm², alcance inferior a 2,8 mm. |
| `_protect_edge` | Ganhos máximos em passos de referência para canto 2,1, tinta 3,6, orla 1,485, ponta 4,1 e zona plana 1,7. Usa o máximo das respostas menos 0,15 e suaviza o deslocamento com sigma 1,55. Mostra qual termo ganhou e a direção normal. |
| `_repair`, `_turns` | Disco de raio 0,7 mm, área mínima 0,5 mm² e profundidade 0,4 mm. Até oito tentativas. Curvatura a cada 0,1 mm, escala de 0,3 mm, viragem de pelo menos 50°. Um troço côncavo por buraco e dois por encaixe. Mantém a régua independente em `face_formas.py` fixa. |
| `_refine` · impressão | Cinzento, resíduo absoluto em relação ao Gaussiano, média local de 5×5 a 300 dpi. Textura acima de 3,2, discos 2 e 3, alcance 21 passos, tinta escura abaixo de 54 com apoio vertical de 6 passos. Mancha entre 1 e 38 mm², profundidade inferior a 2,5 mm e pelo menos 4 × scale píxeis de ligação. |
| `_refine` · aceitação | Aceita `(wide and coherent) or bright`. A primeira condição usa raio interno ≥ 0,43 mm, profundidade > 0,80 mm e textura > 6 ou altura > largura. A coerência aceita profundidade > 1,08 mm, textura > 11, área < 2,5 mm² ou textura < 7 com altura > 0,6 × largura. A via clara pede textura > 10, profundidade > 0,45 mm, luminância > 120 e altura > 1,4 × largura. |
| `_refine` · cantos em contacto | Textura > 3,15, área entre 1 e 3 mm², altura > 1,15 mm, largura > 0,5 mm, média de cinzento de 35 a 94. Variação do ombro até 0,65 mm, desvio até 0,7 mm, apoio ≥ 70% e ligação > 0,6 mm. Preserva a verificação de espaço livre à esquerda. |
| `_refine` · papel | Mediana RGB exterior a cada 9 px, projeção cromática entre 0,52 e 1,65. Faixa de 44 passos. Margem direita clara > 200, textura < 4 e < 6 na extensão. Topo < 8, intervalo inferior < 6. Ilha entre 0,25 e 8 mm², disco 12. Remoção acima de 0,4 mm² ou ganho de área ativa o fecho com disco 7. Rejeita se restar menos de 90% do corpo. |
| `_refine` · suavização | Escala 0,41 mm se houve correção raster ou contacto, caso contrário 0,60 mm. Filtro compensado `2G(s) − G(1.414s)`. Limiares de movimento 0,13 e 0,095 mm. Em contacto impede suavização para dentro nessa etapa. Se mais de 1% dos passos livres forem inferiores a 60% da mediana, reamostra, atua localmente à escala de 1,35 mm e reduz o peso para dentro a 25%. |

## Debugger a implementar

1. Cria uma ferramenta local de diagnóstico em `tools/diagnostico/extracao/` com servidor em loopback e página própria. Reutiliza a infraestrutura do repositório se ajudar. Fornece um comando PowerShell verificável que abra a ferramenta. Não requer serviços externos. Usa uma cópia de leitura dos dados e grava sessões e imagens apenas na pasta de diagnóstico. Nunca carregues pickle de origem desconhecida nem exponhas caminhos arbitrários na API.
2. Extrai os parâmetros para configuração tipada e imutável, passada por chamada. Uma só fonte dos valores por omissão para a interface, o algoritmo e os testes. Não alteres globais durante pedidos concorrentes. Antes de afinar, demonstra equivalência com o código atual nas 550 peças, incluindo contornos, classe, motivos de revisão e ausência de alterações no índice. Distingue a versão inicial congelada, a experiência atual e um candidato guardado.
3. No ecrã, coloca à esquerda a pesquisa por saco, folha, papel e posição, os botões anterior e seguinte, as 43 marcações e os favoritos. Ao centro, oferece scan sem linha, antes e depois com zoom e deslocamento sincronizados, alternância A/B e sobreposição. Mostra o contorno como vetor fino de espessura constante no ecrã. Permite desligar qualquer camada e ver a peça inteira ou a zona marcada com contexto. Mostra escala em mm e a posição do cursor em píxeis do scan.
4. À direita, começa por poucos controlos agrupados por problema. Oferece slider, caixa numérica, passo fino, unidade, valor inicial, diferença, ajuda, reposição individual e reposição global. Mostra os controlos avançados por etapa. Sugestões de intervalos iniciais para exploração, a validar no código, com valores decimais aceites no formato português.

| Controlo | Inicial | Intervalo sugerido | Passo |
|---|---:|---:|---:|
| Probabilidade da face | 0,43 | 0,30–0,65 | 0,005 |
| Peso da primeira floresta, segunda = 1 − peso | 0,55 | 0–1 | 0,01 |
| Textura de recuperação | 3,2 | 1,5–6 | 0,05 |
| Escuro em cinzento | 54 | 20–100 | 1 |
| Alcance em passos de referência | 21 | 5–35 | 1 |
| Raio do reparo em mm | 0,7 | 0,3–1,2 | 0,05 |
| Área mínima de reparo em mm² | 0,5 | 0,1–1,5 | 0,05 |
| Profundidade mínima de reparo em mm | 0,4 | 0,1–0,8 | 0,025 |
| Limite inferior de projeção do papel | 0,52 | 0,2–0,9 | 0,01 |
| Suavização após ganho ou contacto em mm | 0,41 | 0,15–0,80 | 0,01 |
| Suavização livre em mm | 0,60 | 0,15–1,00 | 0,01 |

5. À medida que arrasto o slider, recalcula a peça verdadeira. Mantém em memória o modelo, scan, Lab, semente, vizinhas e saídas independentes do valor alterado. Invalida só a partir da primeira etapa afetada. Mudar um limiar de decisão pode reutilizar probabilidades. Mudar os perfis ou a resolução invalida dados anteriores. Se for preciso treinar, exige ação explícita e indica o modelo ativo. Mostra a pré-visualização com o resultado mais recente, descarta respostas antigas e confirma o valor final ao largar. Mede o tempo desde o evento até ao desenho. Tenta mediana ≤ 100 ms e p95 ≤ 250 ms para ajustes locais a quente. Indica os tempos reais, incluindo o arranque a frio. Não bloqueies a interface durante as medições de lote.
6. Implementa um inspetor por clique. Desenha a normal, o perfil da luminância, textura, distância ao papel, probabilidades das duas florestas, deslocamento estimado da sombra e limites de contacto. Permite ver semente, face deslocada, probabilidade, limiar, proteção de tinta, reparo geométrico, ganhos aceites ou rejeitados, remoção de papel, obstáculos e face final. Ao selecionar uma mancha mostra os valores medidos, os limiares e a condição que a aceitou ou rejeitou. Distingue ganho e perda relativamente ao original de erro comprovado contra a pintura manual. Sem referência, escreve «sem referência manual».
7. Disponibiliza desfazer/refazer, guardar uma experiência com nome e notas, exportar/importar JSON validado e exportar PNG com scan, antes, depois, escala e parâmetros alterados. Guarda chave da folha, hash do scan, peça, resolução, versão do código, configuração e identificação do modelo. Reabrir deve reproduzir o resultado. Rejeita NaN, infinitos, intervalos incoerentes, versões incompatíveis e campos desconhecidos. Guardar um ensaio não muda os valores por omissão. Nada de gravar recortes no projeto a partir desta ferramenta.
8. Acrescenta «Testar nas marcadas», «Testar nas 550» e «Validar nas 133 arestas» com progresso, cancelamento e lista ordenável dos maiores ganhos e perdas. Permite comparar a mesma configuração em várias peças fixadas lado a lado. Mostra as falhas que aparecem e desaparecem por identificador, além das médias. Clicar numa linha abre o recorte correspondente. Preserva as medições de referência e apresenta melhorias e regressões na mesma escala.

## Como reproduzir e validar

No PC do Tiago a raiz original é `D:\DEKSTOP\puzzle_piece_finder`. A galeria local está em `scratch/extracao/face-revisao/galeria.html`. Nessa pasta há `zonas.json`, `auditoria.json`, `arestas-antes.json`, `arestas-depois.json`, `pares-depois.json`, `diferencas-pares.json`, `tempos.json` e as provas PNG. Estes artefactos locais podem faltar noutro checkout. O conjunto de trabalho local é `D:\DEKSTOP\ppf-ajustes-1218`. Confirma a disponibilidade de `alpes`, `base`, `face_cache`, `fechada` (antes), `final7/face` (depois), `timing7.py` e `map4.json`. Não sobrescrevas as rondas. Se faltarem dados, reconstrói os disponíveis com os guiões do repositório e identifica as folhas em falta. Não substituas medições por imagens da galeria.

Exemplo PowerShell a partir da raiz, com os dados dessa máquina. Usa uma pasta de saída nova por experiência. Confirma os caminhos dentro dos ficheiros de folha, a escala e a identidade do conjunto. A variável FOLHAS é necessária para incluir as doze em vez das oito predefinidas.

```powershell
$py = (Resolve-Path .venv/Scripts/python.exe).Path
$base = 'D:\DEKSTOP\ppf-ajustes-1218'
$env:PYTHONPATH = (Get-Location).Path
$env:PPF_PROJETO = Join-Path $base 'alpes'
$env:PPF_FOLHAS = Join-Path $base 'base'
$env:PPF_SCRATCH = Join-Path $base ('ensaio-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $env:PPF_SCRATCH | Out-Null
$env:FOLHAS = (Get-Content 'docs/prompts/2026-12-18-ajustes-face-gpt.md' | Where-Object { $_ -like 'set FOLHAS=*' }) -replace '^set FOLHAS=', ''
& $py -m tools.diagnostico.extracao.face_verificar folhas cv final esym
& $py -m tools.diagnostico.extracao.medir "$env:PPF_SCRATCH/face" --projeto $env:PPF_PROJETO --saida "$env:PPF_SCRATCH/medicao.json"
& $py -m pytest -q tests/test_verify_regressao.py tests/test_scan_contrast.py tests/test_lint.py tests/test_segmentation.py tests/test_shape.py --tb=short
& $py -m tools.verify --out "$env:PPF_SCRATCH/verify"
```

A integração do código no commit `90cfbe3` passou o hook rápido no checkout limpo do main com código 0. O verificador geral usa a sua própria cópia do projeto do checkout. Regista qual snapshot avaliaste. Para a auditoria, usa `python -m tools.diagnostico.extracao.face_comparar BASE ANTES DEPOIS TEMPOS.json`. Tempos exige três medições positivas por versão por folha, alternando a ordem. Mede extração sem treino e latência do debugger separadamente. Gera o JSON com a mesma lista de folhas nas duas versões. Para comparar candidatos, usa como «antes» o resultado desta entrega e volta a cronometar ambos no mesmo PC. Mantém as cinco partições por folha e exclui as folhas das gémeas do respetivo treino. A pré-visualização treinada com todas as peças não vale como validação.

## Referência a preservar e critérios de entrega

- Última execução local com dados de trabalho do Tiago, 84 testes aprovados. 550 peças nas 12 folhas, incluindo 388 verdes. Zero peças partidas ou fundidas nas oito folhas verdes, zero formas inválidas, estreitos e curvas extra nas 550. Alteraram-se 208 faces. Índice intacto nas 550 e nas 227 comparações automáticas. Nenhuma regra por ID ou cor fixa. Os contornos manuais são a referência e ficam intocados.
- Nas 133 arestas de 41 folhas, média 0,0963 mm e média dos p95 de 0,263 mm. Falta 3,131 mm² e sobra 7,625 mm². Há 53 acima de 0,3 mm e duas acima de 0,5 mm. Objetivo de reduzir ambas sem novas entradas. Limites históricos de 0,100 mm, 0,275 mm e 7,9 mm² de sobra. Não uses a folga como licença para piorar sem mostrar o compromisso.
- 80 e 82 pares nos sacos 2 e 5. RMS mediana 0,293 e 0,238 mm, viés de área laranja menos verde −0,856 e −0,467 mm². 324 formas válidas, zero entalhes. Na 54 a RMS passou de 1,014 para 0,799 mm. Ainda faltam até 1,151 mm no laranja e 0,558 mm no verde após alinhamento relativo. Em 162 pares houve 12 melhorias e 18 piorias superiores a 0,01 mm. Diferença entre scans não indica, por si só, qual deles está certo.
- Gémeas em primeiro lugar 20/20 nos dois sentidos em ambas as séries, medianas 0,176 e 0,187 mm, margens mínimas 0,400 e 0,437. A primeira está no limite. Mede com precisão suficiente. Tempo máximo observado +8,73% nas medianas por folha, com tarefas concorrentes. Objetivo até +10% em todas.
- No projeto vivo da última ronda, `tools.verify` deu código 4 com quatro falhas anteriores. Há 11 arestas manuais fora do índice, diferenças de corda P0223 de 0,395 mm e P0613 de 0,989 mm e perdas do molde em P0026, P0035, P0589 e P0659. Distingue este estado do main versionado. Não alteres dados, calibrações, regras, limiares de avaliação ou golden para os fazer passar. Mostra provas separadas ao Tiago antes de aplicar qualquer correção dessas quatro falhas.
- Testa com o navegador real. Confirma o arrasto rápido, mudança de peça com pedidos pendentes, zoom, reposição exata, reabertura de sessão, isolamento de duas sessões e cancelamento. Verifica que a máscara da pré-visualização final coincide com a execução direta da mesma configuração. Mostra o antes e depois da 54, do 5, do 17, das duas mordidas e das zonas que piorarem. Inclui as 43 marcações e os 550 recortes na galeria. Reserva, se disponível, uma folha nova para validação independente.
- Entrega primeiro um debugger funcional e reproduzível. Em seguida usa-o para comparar candidatos. Explica em linguagem simples o que melhorou, o que continua mal, como arrancar, que três controlos experimentar primeiro e como voltar à referência. Mantém os candidatos reversíveis até o Tiago aprovar a alteração dos valores predefinidos.

## Pedido do Tiago (verbatim, 2026-12-18 13:51)

«Lê integralmente o ficheiro docs/prompts/2026-12-18-claude-debugger-face.md O trabalho anterior do GPT já está integrado no main local. Assume agora a continuidade destas afinações. Implementa primeiro o debugger interativo descrito no documento, para eu poder experimentar os parâmetros visualmente e em tempo real. Depois continuamos a melhorar os recortes, dando prioridade às peças verdes digitalizadas sobre papel verde. Preserva os meus dados e as correções manuais existentes.»

O texto acima deste ponto é o documento escrito pelo GPT (o «Prompt verbatim» desta ronda).

## Resultado para o Tiago

**O debugger da face está pronto e no teu PC.** Mexes num controlo e vês logo no scan o que entra e sai do recorte. Não muda nada no programa nem nos teus dados.

**Arrancar** (PowerShell, na pasta do projeto):
`.\.venv\Scripts\python.exe -m tools.diagnostico.extracao.face_debugger --dados D:\DEKSTOP\ppf-ajustes-1218`
A primeira vez prepara durante uns minutos; depois abre na 54 verde.

**Testa assim:**
1. Arrasta «Probabilidade da face»: o contorno vermelho mexe ao vivo; verde é o que ganhou, magenta o que perdeu.
2. Experimenta «Textura de recuperação» e, nos avançados (etapa 2), «Ponta».
3. Clica no contorno para veres o que o programa mediu ali.
4. Abre uma marcação ★ e carrega em «Nas marcadas».
5. «Repor tudo» volta à referência.

**Não consegui:** nenhum controlo sozinho resolve as pontas e os cantos que faltam; mexer num número troca um erro por outro, por isso o que falta é uma regra nova e não um valor melhor. Só achei um candidato pequeno e seguro (pontas 5,0), que não apliquei. Não corri no Windows: testei na nuvem com uma cópia dos teus dados.

**Precisa de ti:** publiquei no GitHub os 3 commits do GPT que estavam só no teu PC (o documento dele pedia para não publicar sem autorização; a regra do projeto é juntar ao main).

**Onde verificar:** `docs/diagnostico/segmentacao/FACE_DEBUGGER.md`.

## Resultado técnico

- **Código:** `src/scan_face.py` (`FaceParams`, `PARAMS`, `STAGES`, `params=` em todas as funções, `_probabilities` + `_face_from`, `trace=`); `tools/diagnostico/extracao/face_debugger/` (`motor.py`, `servidor.py`, `equivalencia.py`, `__main__.py`, `pagina/`); `tools/diagnostico/extracao/face_verificar.py` (dois `lambda` com argumentos livres); `tests/test_face_debugger.py` (19 testes). Relatório: `docs/diagnostico/segmentacao/FACE_DEBUGGER.md`. Candidato: `docs/diagnostico/segmentacao/face_ajustes/candidato-pontas-5.json`.
- **Estado do Git:** partiu do main local do PC `5c1c84f` (GitHub em `a3e3eac` + os 3 commits do GPT `90cfbe3`, `59259aa`, `5c1c84f`); ramo `claude/project-thread-vzricx`; dados vivos do PC (`projects/alpes`, imagens) não tocados; hooks preservados (`core.hooksPath tools/githooks`).
- **Equivalência [V]:** código original `5c1c84f` na nuvem contra `final7/face` do PC: máx. 1,6e-12 px, 0 diferenças em motivos, classe e índice. Código com `FaceParams`, pelo motor do debugger, contra essa referência: 550 peças, 0 diferenças (contorno ponto a ponto, motivos, classe, índice).
- **Referência reproduzida pelo debugger [V]:** «Nas 133 arestas» com os valores iniciais: média 0,0963 mm, p95 0,2626 mm, falta 3,131 mm², sobra 7,625 mm², 53 > 0,3 mm, 2 > 0,5 mm. «Nas 550»: 0 estreitos, 0 curvas a mais. P0844 fora do treino: 0,59 mm. Par da 54: falta 1,151 mm no laranja e 0,558 mm no verde.
- **Browser real (Chromium, Playwright) [V]:** arrasto rápido em 5 controlos (mediana 18–68 ms, p95 30–104 ms; com «Nas 550» a correr 94 / 241 ms); a face final igual à de um cálculo de raiz; anular/refazer; repor exato (face = referência); vírgula decimal e valor inválido; troca de peça a meio de pedidos (face certa na peça nova); zoom; camadas e inspetor; outro papel; guardar, exportar, abrir (reproduz), importar com NaN, infinito, campo desconhecido, versão e intervalo incoerente (todos recusados, valores intactos); PNG; recarregar reproduz peça, valores, face e vista; duas sessões com valores diferentes na mesma peça, cada uma certa; lote com cancelar (10 de 550) e linha que abre a peça; favoritas lado a lado.
- **Tempos (contentor da nuvem) [V]; PC [NT]:** arranque a frio 211 s até usar, 392 s até tudo pronto; a quente ≈ 10 s; lotes 6 s (27 marcadas), 23 s (133 arestas), 54 s (550).
- **Testes [V]:** `tests/test_face_debugger.py`, `tests/test_scan_contrast.py`, `tests/test_lint.py`: 46 passam. `python -m tools.verify --rapido`: código 0 (227 s). Suite completa não corrida (na nuvem não acaba em 40 min); graphify não instalado na nuvem.
- **Candidatos [V nas medições]:** 14 variantes de um só valor e 1 combinada (tabela no relatório). Dentro dos três limites e sem falhas novas só «ponta 5,0»: mordidas > 0,3 mm 53 → 51, média 0,0974, p95 0,2675, sobra 7,788; nas 550 mudam 498 peças, 0 formas impossíveis, 0 motivos, 0 classes. Não aplicado.
- **Não feito / por decidir:** correr no Windows do Tiago (o comando foi verificado na nuvem numa pasta com a mesma disposição; a pasta do PC tem os 57 `.jpg` e `alpes/`); Firefox/Safari; «treino só por ação explícita» ficou como «treina uma vez no primeiro arranque de uma pasta de trabalho vazia, nunca ao mexer num controlo»; regra nova para as pontas junto à sombra e para a impressão preta no laranja.

## Pedido do Tiago (verbatim, 2026-12-18 15:09), 2.ª ronda

«Deves entao estudar uma soluçao para esse aspeto. O debugger nao está pronto enquanto nao conseguir ajustar um recorte até ficar perto de perfeito»

## Resultado para o Tiago (2.ª ronda)

**Consegui:** agora consegues pôr um recorte perto de perfeito no debugger. Há um pincel «+ peça» e «− peça»: passas por cima de uma ponta ou de um canto que falta e o recorte cresce só ali; o resto da peça fica igual. Nas peças que já pintaste, o botão «Ajustar à pintura» faz isto sozinho: das 132 arestas pintadas, 78 ficam perto de perfeito (antes nenhuma).

**Não consegui:** o programa ainda não sabe sozinho, numa peça nova, onde aumentar ou cortar; estudei várias regras e nenhuma acerta (nem a cor, nem o lado da sombra, nem o grão da impressão). Em 11 peças continua a faltar um bocado mesmo com o pincel, porque o modelo não vê ali peça nenhuma. Nada disto está ligado ao programa.

**Onde verificar:** `docs/diagnostico/segmentacao/FACE_DEBUGGER.md` (secção «Ajuste local do limiar») e `docs/decisoes.md`.

**Precisa de ti:** experimentar o pincel numa peça tua e dizer se chega para corrigir à mão o que falta.

## Resultado técnico (2.ª ronda)

- **Estudo [V]:** das 103 mordidas > 0,3 mm nas 133 arestas, 80 perdem-se no limiar (probabilidade média 0,21 contra 0,43) e 23 fora da semente; nenhuma no proteger/reparo/refino. Oráculo por peça sobre 30 valores globais: média 0,096 → 0,088, 0 perto de perfeito. Limiar local por troço de 2 mm: 0,157 → 0,096 (chão ≈ 0,085). O limiar certo não se prevê com lado da sombra, L ou croma (corr ≤ 0,17). Regra automática do «grão de impressão» recusada (pó imita grão; ganho nulo 0,0963 → 0,0969) e retirada.
- **Código:** `src/scan_face.py` `local_threshold`, `_face_from/_raw_face/extract(local=)`, `_protect_edge(hold=)`; debugger: `motor.ajustar_a_pintura`, `locais=` em calcular/camadas/inspecionar, `POST /api/ajustar`, `locais` validados (422) e guardados nas experiências; página com pincel (+/−, raio, força, limpar, anular/refazer).
- **Medido [V]:** `ajustar_a_pintura` nas 132 arestas com face: média 0,0958 → 0,0571 mm, p95 0,2609 → 0,1503, falta > 0,3 mm 52 → 11, sobra > 0,3 mm 126 → 29, perto de perfeito (p95 ≤ 0,15 e máx. ≤ 0,25) 0 → 78; 36 s. Equivalência sem ajustes: 550 peças, 0 diferenças. Browser (Playwright): pincel, anular/refazer exatos, ajuste automático 378 ms, experiência com 106 ajustes reabre igual, ajustes inválidos 422.
- **Testes [V]:** `tests/test_face_debugger.py`, `tests/test_scan_contrast.py`, `tests/test_lint.py`: 50 passam.
- **Limites:** contorno em escada no limite do contacto (marcação 14); ajustes locais não entram nos lotes; Windows [NT].

## Pedido do Tiago (verbatim, 2026-12-18 17:08), 3.ª ronda

«Estive a mexer no debugger e surgiu uma ideia. Imagina tratar cada lado da peça como um lado independente. Em vez de o programa tentar fazer uma detecção da peça num todo, fazer a detecção de cada lado. E depois cruzar a interseção das arestas e arredondar consoante a aresta. Com isto, eu acredito que seria mais fácil de ajustar no debugger o recorte de cada peça. E imagina em que cada lado daria para ajustar a curva da lateral e também ajustar a curva do buraco ou do encaixe. Para isso, o programa tinha que detectar as arestas do início da aresta até ao fim, no caso de ser um buraco, ou até ao início da curva para o encaixe. Entendes esta minha ideia? É porque no debugger eu, ao alterar um certo valor, muda para a peça toda. E eu às vezes há peças que apenas precisam de um ajuste num lado. Então talvez seria útil eu se pudesses ajustar só um lado. Só que eu não sei se isso funcionaria bem para tipo uma config geral, estás a entender? Onde tem que dar para todas as peças, porque uma peça pode estar mais comida de um lado, a outra pode estar bem. É uma maneira, não sei, é testar.»

## Resultado para o Tiago (3.ª ronda)

**Consegui:** no debugger já podes mexer num lado de cada vez. Com «Um lado» (tecla 4), a peça aparece dividida: a lateral de cada lado, o encaixe ou buraco, e os cantos. Clicas num e a barra mexe só nesse bocado.

**Não consegui:** como regra geral não funciona. O valor certo de cada lado muda de peça para peça e nada do que o programa vê diz qual é. Mesmo escolhendo o melhor valor de cada lado com a tua pintura, o erro só desce um quarto, porque o que falta costuma ser uma ponta dentro do lado e não o lado todo; para isso continua a ser o pincel.

**Onde verificar:** `docs/diagnostico/segmentacao/FACE_DEBUGGER.md` (secção «Um lado de cada vez») e `docs/decisoes.md`.

## Resultado técnico (3.ª ronda)

- Medido nas 133 arestas (erro médio por ponto): hoje 0,104; melhor por peça 0,093; por lado 0,087; por lado e parte 0,080; regra geral por lado sem batota 0,101; pincel 0,057 [V]. Melhor valor por lado: 0 ou +0,06 em 423/532; correlação com a sombra 0,16, claridade 0,01, cor 0,03.
- Código: `Motor.trocos` (vetor da face atual → troços canto/lateral/curva com `partes` e `ancoras` a cada mm, `TROCO_RAIO_MM` 1,05), `POST /api/trocos`; página: ferramenta «Um lado», barra, «Repor este», linhas abertas (`caminho(..., aberto)`). `scan_face` não mudou nesta ronda.
- Testes [V]: `tests/test_face_debugger.py` + `tests/test_lint.py` 31 passam; Playwright: escolher troço, barra (15 ajustes iguais), anular/refazer, «Repor este», outra peça, 0 erros de consola.

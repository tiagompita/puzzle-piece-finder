# Validação do relatório externo sobre o recorte (2026-12-15)

Relatório de outra IA (colado pelo Tiago na thread «Validar ideias novas para o recorte»): 5 abordagens para o recorte
das peças, por ordem de ganho/esforço, mais 3 correções ao protocolo. Aqui: cada afirmação factual verificada no código
e nos dados do PC (cópia de `projects/alpes` de 2026-12-15 02:39, com `pieces/`), e as abordagens testadas pela ordem
do relatório. Guiões em `tools/diagnostico/relatorio_recorte/`, saídas completas nos `.txt` desta pasta. Nada mudou
no produto nem na ronda de votos aberta no PC.

Métricas (por peça, contra a aresta pintada do Tiago): distância média simétrica de fronteira; P95 das distâncias de
fronteira (as duas direções); área comida (verdade fora do desenho); área a mais (desenho fora da verdade); fração da
fronteira da verdade a > 0,25 mm. O «P95 por peça (mediana)» sai quantizado pela distância `DIST_L2` máscara 5 (valores
repetidos 0,237/0,254): usar a média dos P95.

## 1. Afirmações factuais

| Afirmação | Verificado | Nota |
|---|---|---|
| `& sil` em `src/desenho/recorte_aprendido.py` deita fora o que o modelo põe fora da silhueta | **certo** (l. 341) | mas a faixa só vai 0,4 mm para fora, ver §2 |
| 115 exemplos; base 107 segmentação / 7 manual / 1 gémea | **certo** | `auto_origem` |
| `auto_contour_px` nem sempre é a segmentação original; 114/115 recuperáveis | **certo** | as 7 «manual» têm uma linha anterior com base de segmentação; a da gémea (P0482) não |
| 106 com área manual fora da silhueta, 62 > 1 mm², média 1,66, máx 5,58 mm² | **quase**: 114 > 0, 61 > 1 mm² (só base segmentação), média 1,66 | **exagerado na leitura**: mediana 1,27 mm² ao longo de ≈ 75 mm de perímetro = uma fita de ≈ 0,02 mm; a profundidade (p99 por peça) tem mediana 0,19 mm; só 0,06 mm² por peça está a mais de 0,4 mm |
| 106 exemplos colocados, 78 com a célula gémea ocupada | **certo** | mas só **3** gémeas têm recorte manual nas duas |
| 1351 colocadas; 55/25/25 exemplos com 4/3/2 vizinhas; 38 pares adjacentes com recorte manual | **certo** | (+1 com 1 vizinha) |
| Tabelas de «onde falha» (pescoços 36 %, lados lisos 35 %, …) e das escuras (0,150/0,137/0,128 → 0,085/0,100/0,103) | **certo** | copiadas de `privado/prompts/2026-12-14-afinar-…` e `2026-12-15-aprendido-pecas-escuras.md` |
| «8 de 9 peças que perderam são de borda» | **certo, mas não é descoberta** | já estava na ronda de 2026-12-15 e foi a causa corrigida (entalhes da regra da orla) |
| O modelo no PC é `aprendido-1` com 100 exemplos, o código espera `aprendido-2` | **certo** | `render/recorte_aprendido.json`; o servidor re-treina ao abrir (o `pronto()` exige a versão), por isso só quer dizer que o servidor do PC ainda não foi reaberto com o código novo |
| Os scans A2/B1 rodados «já estão» para testar | **meio certo** | os ficheiros existem em `images/pieces/`, mas só A1 (S0001) e B2 (S0002) estão no projeto; há melhor: 17 peças com recorte manual que foram digitalizadas de novo noutra folha (`same_as`), ver §5 |
| «Abordagem 1: já há evidência; 0,097 → 0,090 → 0,083» | **números certos, leitura errada** | a maior parte da diferença é o vetor, não a restrição (§2) |

## 2. Abordagem 1: o corte aprendido sem a restrição à silhueta (`exp1.py`)

114 exemplos (bases originais), modelo do produto (`aprendido-2`, 19 sinais, 25 árvores), validação em 5 partes
agrupada por folha, gémeas na mesma parte. «C» (cor do scan fora da silhueta) mede o mesmo que «B»: a geometria é a
mesma, a diferença é só de onde vem a cor no desenho.

| variante | média | P95 | comido mm² | a mais mm² | > 0,25 |
|---|---:|---:|---:|---:|---:|
| hoje (corte traçado + vetor) | 0,138 | 0,411 | 8,83 | 6,31 | 17,6 % |
| aprendido, `& sil`, + vetor (= produto, A) | 0,0975 | 0,258 | 7,55 | 3,15 | 7,2 % |
| aprendido, `& sil`, sem vetor | 0,0887 | 0,236 | 5,10 | 4,69 | 6,0 % |
| aprendido sem `& sil` + vetor (D) | 0,0939 | 0,253 | 6,92 | 3,37 | 6,7 % |
| aprendido sem `& sil`, sem vetor (B = C) | **0,0861** | **0,230** | 4,59 | 4,91 | 5,5 % |
| faixa 0,8 mm, sem `& sil`, sem vetor | 0,0925 | 0,287 | 4,48 | 5,12 | 5,3 % |

Por peça (gémeas juntas) dá o mesmo quadro um pouco melhor (0,0846 / 0,0967): a fuga entre folhas é pequena.

- **Tirar só a restrição** (com o vetor ou sem ele): −3,7 % / −2,9 % na média, comido −8 % / −10 %, a mais +7 % / +5 %.
  Pelo critério do próprio relatório (≥ 20 % menos comido sem aumentar a sobra; abandonar abaixo de 5 % sem ganho
  localizado) **não passa** [V].
- **O que come é o vetor**: com ele o comido sobe 2,4–2,5 mm² e a sobra desce 1,5 mm²; a média piora 9 %. O relatório
  atribui o ganho à restrição; é sobretudo o vetor.
- Alargar a faixa para 0,8 mm piora (mais píxeis duvidosos para a floresta).
- Por zona (produto → sem restrição nem vetor): céu 0,084 → 0,060, montanha 0,083 → 0,077, relva 0,104 → 0,098,
  vale 0,106 → 0,104, borda 0,106 → 0,102. **Não resolve as escuras nem a relva/vale**, que é onde os votos perdem.

## 3. Abordagem 2: curva contínua (`exp2.py`, 1.º ensaio)

Programação dinâmica sobre a probabilidade aprendida ao longo das normais da silhueta (−1,2 a +0,5 mm, passo ½ px),
custo = amostras mal etiquetadas, penalização λ·|Δt|. Resultado: **pior** em todas as variantes (melhor 0,105 contra
0,0861, P95 0,345 contra 0,230), e já pior com λ = 0 (sem continuidade nenhuma): a perda vem de amostrar ao longo das
normais de um contorno alisado (e de rebentar em concavidades: P0395 com 8,5 mm), não da ideia de continuidade; mais
λ só piora [F neste desenho]. Não prova que a ideia não sirva, prova que este 1.º desenho não serve; um caminho 2D
na imagem (o que o relatório sugere para as concavidades) fica por fazer.

## 3b. Abordagem 2, 2.ª tentativa (`curva2.py`, `curva3.py`, pedida pelo Tiago)

Correções ao 1.º ensaio: os raios partem da borda da máscara aprendida (sem restrição) e são curtos (±0,5 mm, não se
cruzam nos pescoços); a fronteira é o cruzamento P = 0,5 a ¼ de píxel; o desenho é exato pelo centro do píxel (a
mesma regra da máscara por limiar). Verificação antes de medir: com λ = 0 a curva reproduz a máscara aprendida
(10 peças: 0,073/0,071, 0,059/0,061, … mm; P95 iguais) [V]. A perda do 1.º ensaio era só da forma de amostrar.

| variante (114 peças, agrupada por folha) | média | P95 | comido | a mais | > 0,25 |
|---|---:|---:|---:|---:|---:|
| aprendido sem restrição (referência) | 0,0861 | 0,230 | 4,59 | 4,91 | 5,5 % |
| curva, λ·\|Δt\| (0,05 a 1,0) ou λ·Δt² (0,5 a 8) | 0,0860–0,0861 | 0,230–0,231 | 4,50–4,59 | 4,91–5,00 | 5,5 % |
| + retas do vetor só nos lados lisos das peças de borda | 0,0860 | 0,229 | 4,67 | 4,82 | 5,5 % |
| + retas também nos ombros | 0,0919 | 0,246 | 5,77 | 4,23 | 6,1 % |
| tudo vetor (sem restrição) | 0,0975 | 0,259 | 7,69 | 2,99 | 7,1 % |

Defeitos > 0,25 mm por parte (sobra / come, fração da aresta do Tiago):

| | liso | ombro | pescoço | cabeça | canto |
|---|---:|---:|---:|---:|---:|
| aprendido sem restrição | 10,2 / 8,1 % | 5,0 / 3,1 % | 16,4 / 2,4 % | 10,8 / 1,6 % | 3,1 / 4,6 % |
| + retas nos lados lisos (borda) | **3,0 / 7,7 %** | 5,0 / 3,1 % | 16,4 / 2,4 % | 10,8 / 1,6 % | 3,1 / 4,9 % |
| produto (com restrição + vetor) | 4,1 / 8,4 % | 2,5 / 4,7 % | 9,7 / 4,4 % | 4,3 / 3,6 % | 1,6 / 7,8 % |

- **Continuidade sozinha não muda nada** (qualquer λ): a probabilidade já é lisa; o erro que resta não é ruído de
  píxel, é a borda inteira deslocada em troços (sobra nos pescoços e cabeças, comido nos lados virados à sombra). Uma
  regra de continuidade não desloca um troço inteiro [F para o objetivo].
- **Retas só nos lados lisos** (peças de borda): defeitos dos lados lisos 18,3 → 10,7 % (−42 %, critério do relatório
  ≥ 40 %) [V], sem piorar a média (0,0861 → 0,0860) nem o comido no resto. Nos ombros e cantos as retas comem mais.
- Critérios do relatório: média ≤ 0,080 **não** (0,086); lados lisos −40 % **sim**; pescoços −30 % **não** (iguais);
  topologia 0 alterações sim. Pela regra dele: não avançar como método geral. O que sobra para atacar são os
  pescoços (16 % da aresta com sobra > 0,25 mm): a máscara aprendida deixa sombra ali e nenhuma regra geométrica a
  tira sem saber onde está a peça; precisa de melhor sinal nessa zona, não de mais forma.

## 4. Abordagens 3 e 4: limite físico (`limites.py`)

Antes de transferir contornos, a divergência entre dois recortes manuais que deviam coincidir:

- **Gémeas**: só 3 pares com recorte manual nas duas (não 78). Registo otimista (cantos + ICP no contorno inteiro):
  média 0,108 / 0,132 / 0,142 mm, P95 0,26–0,32. Já acima do erro do aprendido sozinho (0,086) **[F]**: copiar a
  geometria da gémea acrescentaria erro. n = 3: indicativo.
- **Vizinhas** (38 pares adjacentes, lado de B virado para A): alinhadas pelos 2 cantos do lado, mediana da média
  0,270 mm (P95 0,524); por ICP no próprio lado (cota inferior), 0,140 (P95 0,342); só 15/38 abaixo de 0,12. O
  critério do relatório para abandonar a transferência direta é > 0,20 mm com bom alinhamento: com o alinhamento
  independente (cantos) dá 0,27 **[F]**. Pode servir para detetar recortes suspeitos, não para os corrigir.

## 5. Abordagem 5: duas digitalizações da mesma peça (`exp5.py`)

Em vez de A1/A2 (sem verdade de terreno), as 17 peças com recorte manual que também foram digitalizadas noutra folha
(`same_as`), 8 desses pares rodados ≈ 90°–180° (a sombra cai noutro lado da peça). Modelo treinado sem estas peças nem as
gémeas. A probabilidade da 2.ª folha registada na 1.ª (cantos + ICP) e somada, ou as máscaras intersetadas:

| | média | P95 | comido | a mais | melhor do que só A |
|---|---:|---:|---:|---:|---:|
| só A | 0,099 | 0,269 | 4,98 | 6,27 | — |
| B registada | 0,150 | 0,351 | 9,32 | 7,74 | 1/17 |
| média das probabilidades | 0,111 | 0,280 | 6,38 | 6,08 | 3/17 |
| interseção | 0,130 | 0,330 | 10,96 | 3,76 | 2/17 |

O registo entre as duas folhas da **mesma** peça fica com RMS 0,06–0,21 mm (mediana ≈ 0,17): o erro de alinhar já é
do tamanho do erro do recorte, e combinar piora 14/17 [F]. Para valer a pena precisava de um registo pela imagem
impressa a < 0,05 mm, que não existe hoje.

## 6. Conclusão

- As contagens do relatório estão certas; a interpretação central (a restrição à silhueta é o limite concreto) está
  **errada**: vale ≈ 3 %. O fator maior que o relatório não separa é o **vetor**, que come ≈ 2,4 mm² por peça.
- Nenhuma das 5 abordagens passou os critérios que o próprio relatório fixou (a 2 também não na 2.ª tentativa; só as retas nos lados lisos cumprem o critério local). As segundas observações
  (gémea, vizinha, 2.ª folha) estão limitadas pelo alinhamento (0,14–0,27 mm), acima do erro atual (≈ 0,09 mm).
- O que os números apontam como próximo passo útil é o vetor (quanto do que come é o Tiago a preferir lados retos) e
  as peças escuras/relva/vale. Nada ligado; nada acrescentado a «Escolher recortes».

## 7. Resposta da outra IA: pescoços da relva (`pescocos.py`, 2026-12-15 tarde)

A outra IA reconheceu os erros do 1.º relatório (todos os pontos que ela lista batem com este ficheiro) e testou, com
uma só semente e escolhendo as variantes nos mesmos dados, dois ajustes ao corte aprendido: 8 sinais de textura e
400 das 1200 amostras de treino junto dos pescoços (registo no PC: `scratch/ensaios_pescocos_relva_1512.txt`).
Aqui: a referência dela (semente 0) reproduz-se exatamente (0,08608 mm, sobra nos pescoços 16,39 %) [V]; depois 5
sementes (amostragem e floresta), um controlo com o mesmo reforço junto de TODA a aresta, diferenças emparelhadas
por peça com IC 95 % bootstrap, e um teste fora da escolha: treino nos 114 exemplos, teste nos 8 recortes manuais
que o Tiago fez depois das 02:39 (6 relva, 2 vale, todos de borda).

| relva (CV, 42 peças, média de 5 sementes) | média | P95 | comido mm² | a mais mm² | pescoço sobra | pescoço come |
|---|---:|---:|---:|---:|---:|---:|
| base | 0,0979 | 0,257 | 5,08 | 5,90 | 20,2 % | 3,2 % |
| textura | 0,0961 | 0,250 | 4,98 | 5,79 | 19,7 % | 2,9 % |
| pescoços | 0,0968 | 0,249 | 5,52 | 5,34 | 17,0 % | 3,3 % |
| textura + pescoços | 0,0949 | 0,242 | **5,43** | 5,22 | **16,3 %** | 3,1 % |
| controlo (toda a aresta) | 0,0976 | 0,255 | 5,17 | 5,79 | 19,7 % | 3,2 % |
| textura + controlo | 0,0952 | 0,246 | 5,05 | 5,64 | 18,6 % | 3,0 % |

| 8 recortes novos (fora da escolha) | média | comido | a mais | pescoço sobra |
|---|---:|---:|---:|---:|
| base | 0,0886 | 4,50 | 5,46 | 16,3 % |
| textura + pescoços | 0,0865 | **5,02** | 4,66 | **11,4 %** |
| textura + controlo | 0,0863 | 4,54 | 5,14 | 14,2 % |

- **Confirma-se:** o reforço nos pescoços tira sombra dos pescoços em todas as sementes (relva 20,2 → 16,3 %,
  −0,039 [−0,049, −0,030]) e nos 8 recortes novos (16,3 → 11,4 %) [V]; o controlo com o mesmo orçamento em toda a
  aresta quase não mexe nos pescoços (−0,5 pontos), por isso o efeito é dos pescoços e não de «mais fronteira» [V].
- **Não se confirma «praticamente o mesmo comido»:** a peça inteira come mais, relva +0,35 mm² [+0,24, +0,45]
  (+7 %), recortes novos +0,52 mm² [+0,18, +0,87] (+12 %) [V]. O critério dela (≤ 2 %) falha; o comido do pescoço
  fica igual, o resto come noutro sítio. A sobra desce mais do que o comido sobe (saldo de área −0,33 mm² na relva).
- A semente 0 dela é a mais favorável à base: na média de 5 sementes a base fica 0,0894 (não 0,0861), por causa de
  falhas grandes em algumas sementes (P95 0,262). Os ganhos relativos mantêm-se.
- **Textura sozinha** (8 sinais): ganho pequeno mas sem custo, média −0,0034 [−0,0078, −0,0010], comido −0,17
  [−0,23, −0,10], come menos nos pescoços [V]; **textura + controlo** baixa as duas áreas ao mesmo tempo (escolhida
  aqui, nos mesmos dados: precisa de confirmação). Nos 8 novos os intervalos da textura passam pelo zero (n pequeno).
- Afirmações sobre o encaixe: `fit.side_strips` usa 12 pontos por lado, faixa 1,0–2,5 mm, mediana Lab, e o custo
  `rms/RMS_SCALE + de/DE_SCALE + pen` (l. 545, não 528) [V]; a hipótese de reordenar as candidatas da relva pela
  continuidade da imagem está por testar.
- Nada mudou no produto (`src/desenho/recorte_aprendido.py` e `fit.py` são da thread que liga o corte aprendido nas
  sugestões; os números foram-lhe passados).

### 7b. Imagens (pedido do Tiago, 2026-12-15 13:00)

`tools/diagnostico/relatorio_recorte/pescocos_img.py` (semente 0, treino nos 114 exemplos anteriores a 02:39, as 8 peças novas como teste): por peça, a miniatura e 2 janelas de 4 mm à volta dos pescoços, ampliadas 6×, com o scan e as 3 versões (vermelho = cor cortada, azul = sombra/fundo que fica, cinzento = o que o desenho tira, amarelo = a aresta do Tiago). As janelas são as que mais mudam entre versões (escolha a favor de se ver diferença; o resto da peça muda menos). Em P0050 janela 1 as 3 versões cortam a mesma faixa escura que o Tiago pintou como peça: nenhuma variante resolve isso. Imagem: `/mnt/project-files/sombra/2026-12-15_pescocos_3versoes.jpg` (fora do git).

### 7c. Escolha do Tiago e ondas do alisamento (2026-12-15 13:27)

O Tiago viu as 3 versões alisadas e escolheu «+ textura» (mais consistente; o recorte dele continua melhor). A troca do modelo fica com a thread «Atenuar a sombra» (obriga a recalibrar as sugestões).

Ondas: o Tiago apontou uma onda pequena num encaixe da P0535, que diz não existir fisicamente. `ondas.py` conta troços curtos (< 1,2 mm) com curvatura de sinal contrário aos dois vizinhos e uma viragem > 8°, no desenho do corte «+ textura» (validação cruzada por folha + 8 novas). Saída: `ondas.txt`.
- Nas 122 arestas do Tiago passadas pelo mesmo vetor: **0 ondas**. A regra dele confirma-se nos dados.
- No corte «+ textura» alisado hoje: 5 ondas em 4 de 120 peças (3 %); a P0535 é apanhada.
- Mais suavidade na peça toda tira as ondas, mas come cor: em todas as peças, SUAVE 1 dá comido 6,76 → 8,35 mm² e média 0,089 → 0,103 mm; 9 pontos de controlo + SUAVE 0,5 dá 0 ondas e comido 8,56.
- Só nas 4 peças com onda (a 1.ª regra que a tira): média geral quase igual (0,0901 → 0,0907), mas nessas 4 o comido sobe 6,08 → 7,78 mm². Alisar a peça inteira é largo demais.
- Proposta (não feita; src/desenho/vetor.py é partilhado com a thread da sombra): alisar mais só o lado onde há onda, deixando os outros 3 lados como estão.

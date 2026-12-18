# HANDOFF — 2026-12-18 (debugger interativo da face sem sombra, `docs/prompts/2026-12-18-claude-debugger-face.md`, entregue; o Claude assume as afinações da face, à espera do Tiago experimentar); antes 2026-12-18 (ajustes da face sem sombra pelo GPT, `docs/prompts/2026-12-18-ajustes-face-gpt.md`, feitos pelo GPT e no main); antes 2026-12-18 (comparação Claude × GPT na extração, `docs/prompts/2026-12-18-comparacao-gpt.md`, decidida: face no desenho e nas sugestões); antes 2026-12-18 (extração: peça inteira em qualquer papel, `docs/prompts/2026-12-18-extracao-pecas.md`, fechado); antes 2026-12-18 (papel laranja nos sacos 2 e 5, `docs/prompts/2026-12-18-papel-laranja.md`); antes 2026-12-17 (saco 2: fundo errado numa folha cheia, `docs/prompts/2026-12-17-fundo-folha-cheia.md`); antes 2026-12-17 (crescer e juntar grupos soltos, `docs/prompts/2026-12-17-crescer-juntar-grupos.md`, fechado); antes 2026-12-17 (sugestões lado a lado verificadas como grupo, `docs/prompts/2026-12-17-sugestoes-vizinhas-grupo.md`, fechado); antes 2026-12-15 («Parar» e «Apagar» uma importação, `docs/prompts/2026-12-15-parar-apagar-importacao.md`, fechado); antes 2026-12-15 (Diagnóstico em três blocos; «Validar juntas» e «Validar recortes» saíram, `docs/prompts/2026-12-15-diagnostico-reorganizado.md`); antes 2026-12-15 (a interface não salta debaixo do rato; reports repetidos juntam-se, `docs/prompts/2026-12-15-interface-sem-saltos.md`, fechado); antes 2026-12-15 noite (peças soltas que encaixam entre si: propostas em «Grupos soltos», `docs/prompts/2026-12-15-grupos-entre-soltas-novas.md`, fechado); antes 2026-12-15 tarde (entalhes falsos ao lado de um buraco ou encaixe saem do desenho); antes 2026-12-15 tarde (corte aprendido ligado também no desenho do tabuleiro, com interruptor); antes 2026-12-15 tarde (corte aprendido ligado nas sugestões, com interruptor); antes 2026-12-15 (relatório externo sobre o recorte verificado e testado: só medição, nada ligado, `docs/prompts/2026-12-15-validar-relatorio-recorte.md`); antes 2026-12-15 (corte aprendido: votos comparados, entalhes corrigidos, ronda nova só de relva e vale); antes 2026-12-14 noite 2 (corte aprendido como opção em «Escolher recortes», à espera dos votos); antes 2026-12-14 noite (votos comparados, curvas do vetor redondas, corte aprendido medido e à espera de decisão); antes 2026-12-14 (imagem na montanha e no vale juntada ao main e medida de novo com o mapa de zonas: 8 cartões «zona nova» na montanha); antes 2026-12-14 («Escolher recortes»: o Tiago vota o recorte mais parecido; o corte pela cor ficou desligado); antes 2026-12-14 (corte pela cor nas curvas dos encaixes viradas para a sombra); antes 2026-12-11 (teste às cegas do encaixe sem sombra e em vetor: só medição, nada ligado); antes 2026-12-11 (grupos antigos no ranking: cartões de grupo para o céu que falta); antes 2026-12-11 (sombra para baixo: 2.º deslocamento no corte do desenho); antes 2026-12-11 (o céu reconhecido pela imagem, não pelas filas: cartões para as peças claras do horizonte); antes 2026-12-10 (a sombra sai do desenho das peças claras, sem pintar, e as peças encostam); antes 2026-12-08 (Diagnóstico, 4.ª volta: voltar, aproximar, deslizador); antes 2026-12-06 (F6 passo 2 preparado num ramo: a interface antiga sai do servidor, à espera do OK); antes 2026-12-06 (Diagnóstico: Peças suspeitas em palavras, «Respostas às sugestões», «Validar juntas» explicado); antes 2026-12-03 (juntas: o Tiago aceitou o desenho atual, assunto fechado; 3.ª ronda: hipótese do relevo refutada); antes 2026-12-03 (juntas 2.ª tentativa: posição pela face e sombra ponto a ponto, critérios falharam, não ligado); antes 2026-12-03 (juntas: desenhar sem a sombra, critérios falharam, não ligado); antes 2026-12-03 (regras A, C, D ligadas e «fim do céu» de volta sem a pior faixa; «Digitalizei esta peça de novo»); antes 2026-12-03 (o que o registo da noite de 2026-12-02 ensina: só análise); antes 2026-12-02 tarde («fim do céu» ligado no céu de cima, filas 1–14); antes 2026-12-02 (ronda de 4 frentes: céu parou, juntas pretas, sombra medida e não ligada, «Encaixa» rápido + localizar no telemóvel); antes 2026-12-01 (registo de previsões; Montar no telemóvel; rotação ambígua a 1,30 e o recorte de P0955; defeitos da tarde: rotação no lugar certo, (5,33), saco; ajustes da GUI nova; F4b: grupos montados pelo Tiago entre peças soltas; antes: céu regra (a), diagnóstico do céu, F6 passo 1)

Lê isto primeiro numa sessão nova; no fim, atualiza-o e fecha o ficheiro do prompt em `docs/prompts/`.

## Para o Tiago testar / decidir

000000000000000000000000000000000000000000000. **Debugger da face sem sombra** (2026-12-18, `docs/prompts/2026-12-18-claude-debugger-face.md`, como funciona: `docs/diagnostico/segmentacao/FACE_DEBUGGER.md`). É uma ferramenta à parte: não muda o programa nem os teus dados.
   1. PowerShell, na pasta do projeto: `.\.venv\Scripts\python.exe -m tools.diagnostico.extracao.face_debugger --dados D:\DEKSTOP\ppf-ajustes-1218`. A primeira vez prepara durante uns minutos; abre na n.º 54 verde.
   2. Arrasta «Probabilidade da face»: o contorno vermelho mexe ao vivo; verde é o que a peça ganhou, magenta o que perdeu face à referência.
   3. Experimenta «Textura de recuperação» e, em «Controlos avançados» › etapa 2, «Ponta». Clica no contorno para veres o que o programa mediu nesse ponto.
   4. Abre uma marcação com ★ (lista da esquerda) e carrega em «Nas marcadas» para veres o efeito em todas as peças marcadas.
   5. «Repor tudo» volta à referência. Se gostares de uma combinação, dá-lhe um nome e «Guardar» (não muda o programa).
   6. Novo (2.ª ronda): pincel «+ peça / − peça» na barra de cima. Abre a marcação 21 (★), escolhe «+ peça» e passa o rato devagar na ponta que falta junto à sombra: a borda vai até lá. «Anular» desfaz o traço.
   7. Abre uma aresta pintada (separador «Arestas») e carrega em «Ajustar à pintura»: mostra até onde a imagem deixa chegar a borda nessa peça (o erro aparece em baixo).
   8. Novo (3.ª ronda): «Um lado» (tecla 4). Os lados aparecem a cores (azul a lateral, laranja o encaixe/buraco, roxo os cantos); clica num e usa a barra «− peça / + peça»: só esse troço muda. «Repor este» tira-o; «Anular» também funciona.
   9. **Decidir** (depois de experimentares): o candidato «pontas 5,0» (importa `docs/diagnostico/segmentacao/face_ajustes/candidato-pontas-5.json` com «Importar JSON») é pequeno e seguro; passa a valor do programa ou não? E que zonas queres atacar primeiro nas peças verdes.

00000000000000000000000000000000000000000000. **Face sem sombra: ajustes pelo GPT** (2026-12-18, `docs/prompts/2026-12-18-ajustes-face-gpt.md`). O PC já está no main.
   1. Feito: o GPT fez os ajustes (`docs/diagnostico/segmentacao/FACE_AJUSTES.md`, `FACE_REVISAO.md`) e estão no main desde 2026-12-18.
   2. A continuação das afinações passou para o Claude (pedido do Tiago, 13:51), com o debugger do item de cima.
   3. Só depois se liga a face ao desenho e às sugestões (a tua escolha de 2026-12-18), com as sugestões reafinadas numa cópia primeiro.
   4. A saber: a mesma n.º 54 em papel laranja perde um bocado do lóbulo preto (imagem `docs/diagnostico/segmentacao/face_ajustes/54_laranja_lobulo_preto.jpg`); a regra das curvas não resolve isso.
   5. Opcional: pintar 10 a 15 bordas de peças em papel laranja, para confirmar a face no laranja.

0000000000000000000000000000000000000000000. **Extração: Claude + GPT juntos** (2026-12-18, `docs/prompts/2026-12-18-comparacao-gpt.md`). Decidido pelo Tiago 2026-12-18: ligar a face no desenho e nas sugestões (depois dos ajustes do item de cima); PC passado para o main.
   1. Abre `/mnt/project-files/extracao-2026-12-18/claude-gpt.html`: 14 peças, o antes, o Claude, o GPT, os dois juntos e a face sem sombra.

000000000000000000000000000000000000000000. **Extração: peças inteiras** (2026-12-18, `docs/prompts/2026-12-18-extracao-pecas.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Abre `/mnt/project-files/extracao-2026-12-18/antes-depois.html`: vê as tuas listas (no programa hoje / código de antes / agora).
   2. Saco 2 verde: «Apagar» as duas folhas e importar de novo o mesmo PDF. As n.º 54 e 77 devem sair inteiras e a 71 sem a risca branca.
   3. Ou importa os PDFs laranja: saco 5 n.º 105 deve sair inteira; as n.º 104 e 117 ainda têm dentes pequenos.
   4. Saco 5 verde n.º 111: continua com dentes (relva da cor do papel); é o limite do papel verde.
   5. **Decidir**: passo seguinte (afinar a sensibilidade ao papel em cada folha / ligar as mordidas pequenas / parar); voltar a ler as folhas dos sacos 12, 13 e 11 no teu projeto (3 peças); guardar as peças sem sombra (mudança grande).

00000000000000000000000000000000000000000. **Sacos 2 e 5 em papel laranja** (2026-12-18, `docs/prompts/2026-12-18-papel-laranja.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Importar › histórico: «Apagar» as importações verdes dos sacos 2 e 5 (as 4 folhas).
   2. Importa os dois PDFs laranja (saco 2 e saco 5); não deve aparecer o aviso do fundo.
   3. Saco 2: 54 + 26 peças, saco 5: 57 + 25. Os números mudam; as peças comidas no verde (54, 71 e as das tuas listas) devem aparecer inteiras e sem tira branca.
   4. Saco 5: peças com arte laranja/amarela (n.º 105, 117) ainda podem perder um bocado.

0000000000000000000000000000000000000000. **Saco 2: fundo da folha cheia** (2026-12-17, `docs/prompts/2026-12-17-fundo-folha-cheia.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Importar › histórico: «Apagar» a importação do saco 2 de hoje (as duas folhas).
   2. Volta a importar o mesmo PDF do saco 2.
   3. Folha 1: devem aparecer 68 peças (as 2 que faltavam incluídas) e os recortes justos à peça.
   4. Saco 5 (e 2–3 peças do saco 2 com relva verde clara): ainda podem perder um bocado; é outra causa, por resolver.

000000000000000000000000000000000000000. **Crescer e juntar grupos soltos** (2026-12-17, `docs/prompts/2026-12-17-crescer-juntar-grupos.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Hoje não deve aparecer nenhum cartão novo (as únicas peças que o programa achava que encaixavam nos teus grupos são as que tiraste do grupo com «Só algumas»).
   2. Importa um saco novo. No Montar, peça a peça, no fim das sugestões desse saco podem aparecer cartões «Junta a um grupo», «Junta dois grupos» ou «Liga dois grupos».
   3. Toca na imagem do cartão para ver como ficam (cada peça tocável); vai buscar a peça e experimenta no grupo da mesa.
   4. «Encaixa»: em Grupos soltos o grupo passa a ter a peça (ou os dois grupos ficam um só); «Desfazer» volta ao de antes.
   5. «Não encaixa»: o cartão sai e não volta.

00000000000000000000000000000000000000. **Sugestões lado a lado viram grupo** (2026-12-17, `docs/prompts/2026-12-17-sugestoes-vizinhas-grupo.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Grupos soltos › «Sugestões de grupos»: devem aparecer grupos novos com a linha «Sugeridas para o tabuleiro: linhas …, colunas …» (hoje 3: vale à volta de 33–36 × 48–54 e 39–40 × 25–26).
   2. Monta um deles na mesa: se encaixa, «Encaixam»; se não, «Só algumas» ou «Não encaixam».
   3. No Montar, desliga «Só onde já há peças ao lado»: os cartões dessas peças vêm primeiro e dizem «forma um grupo de N peças».
   4. Os cartões que dizem «Não encaixa nas peças sugeridas ao lado» ficam no fim (agora são poucos, ~4).

0000000000000000000000000000000000000. **«Guardar» do recorte, saco 18 e miniaturas** (2026-12-16, `docs/prompts/2026-12-16-guardar-preso-saco18.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Corrige o recorte de uma peça e carrega em «Guardar»: volta ao ecrã em poucos segundos.
   2. «Peças» › saco 18: só aparecem as peças da importação nova (as 51 apagadas já não).
   3. Abre uma peça do saco 18 › «Mudar de saco», escreve 18: diz «Fica no saco 18, com os nº 1 a 51» › «Renumerar».
   4. (2.ª volta) Arranca o servidor e deixa-o uns minutos parado (prepara as miniaturas de todas as peças); depois abre «Peças» e faz scroll: aparecem logo.

000000000000000000000000000000000000. **Grupos e sugestões nas peças escuras** (2026-12-16, `docs/prompts/2026-12-16-pecas-escuras.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Grupos soltos › «Sugestões de grupos»: nenhum grupo pode ter dois encaixes (ou dois buracos) virados um para o outro; se vires um, reporta.
   2. No Montar, as gémeas da relva, montanha e vale cuja imagem fica claramente noutro sítio já não aparecem (P1890 em linha 43, coluna 29 não volta).
   3. Procura a P1848 (saco e nº na lupa): se for sugerida para linha 34, coluna 35, experimenta lá.
   4. Relva: podem aparecer cartões novos «zona nova» (imagem a testar); responde «Encaixa» / «Não encaixa» como na montanha.
   5. Ecrã mais escuro: «⋯ › Definições › Cor das peças», baixa o brilho até as peças parecerem as da mesa.
   6. (2.ª volta) No tabuleiro, olha para a P1642, P1634 e P1734: as cabeças dos encaixes e os lados dos buracos já não estão comidos (o 1.º arranque volta a compor o tabuleiro, minutos).
   7. (2.ª volta) Grupos soltos: nenhum grupo sugerido com um lado liso virado para dentro do tabuleiro; um grupo que recusaste não volta com as mesmas duas peças lado a lado.

00000000000000000000000000000000000. **Parar e apagar uma importação** (2026-12-15, `docs/prompts/2026-12-15-parar-apagar-importacao.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Importa uma folha de teste num saco novo e, enquanto corre, carrega em «Parar»: a linha diz «a parar depois desta folha…» e acaba «parada».
   2. Nessa linha carrega em «Apagar»: pergunta quantas peças vai pôr de lado; «Sim, apagar».
   3. Carrega em «Desfazer» no aviso: as peças voltam (vê em Peças).
   4. Apaga outra vez e carrega em «Importar de novo»: a mesma folha volta a entrar.

0000000000000000000000000000000000. **Diagnóstico em três blocos** (2026-12-15, `docs/prompts/2026-12-15-diagnostico-reorganizado.md`). Fecha o servidor, arranca de novo, recarrega.
   1. Menu › Diagnóstico: à esquerda «Precisa de ti», «Consultar» e «Manutenção»; já não há «Validar juntas» nem «Validar recortes».
   2. «Escolher recortes» continua lá (para ver uma peça nas várias versões e para votar).
   3. Manutenção › «Não encaixa que deste»: abre a lista e «Anular» funciona como antes.
   4. No Montar, com um tipo de sugestão em pausa, «Ver no Diagnóstico» abre essa lista já aberta.

000000000000000000000000000000000. **O ecrã já não salta debaixo do rato** (2026-12-15, `docs/prompts/2026-12-15-interface-sem-saltos.md`). Atualizado no teu PC: recarrega a página (F5).
   1. Diagnóstico › Problemas reportados › «Ver no tabuleiro»: o painel aparece já com o espaço da folha; quando a folha chega, os botões não mexem.
   2. Abre a linha 18, coluna 33: só um report aberto (o repetido foi juntado). Fecha-o se o recorte estiver bem.
   3. Reporta uma peça e carrega duas vezes seguidas em «Enviar»: fica um só report.
   4. Se alguma vez vires «O ecrã mexeu-se: clica outra vez.», foi um clique que ia cair no sítio errado: clica outra vez.

0000000000000000000000000000000000. **Ver se os entalhes falsos saíram** (2026-12-15 tarde, `docs/prompts/2026-12-15-entalhes-falsos.md`). O programa já foi atualizado no teu PC: fecha o servidor e arranca-o de novo (o 1.º arranque volta a demorar uns minutos a compor o tabuleiro, uma vez).
   1. Vai à peça da linha 1, coluna 61: por baixo do buraco do lado direito já não deve haver o triângulo.
   2. Em Diagnóstico › «Escolher recortes», vê a mesma peça: a opção que tinha o triângulo deve estar lisa.
   3. Passa os olhos pelo céu: se vires outro entalhe pequeno ao lado de um buraco ou encaixe, assinala a peça.
   4. Vê se algum lado ficou reto de mais (um ombro que na peça real é torto e agora aparece direito): assinala também.

000000000000000000000000000000000. **Experimentar: peças soltas que encaixam entre si** (2026-12-15 noite, `docs/prompts/2026-12-15-grupos-entre-soltas-novas.md`). O programa já foi atualizado no teu PC: fecha o servidor e arranca-o de novo.
   1. Digitaliza o saco amarelo aos poucos (folhas de ≈ 30–50 peças), importando cada folha.
   2. No Montar, carrega em «Grupos soltos»: no topo aparece «Peças soltas que encaixam entre si» com a imagem das peças juntas.
   3. Experimenta na mesa e responde «Encaixam», «Só algumas» (marca as que encaixaram) ou «Não encaixam». Experimenta o Desfazer.
   4. Diz-me quantas acertaram e se a imagem das peças juntas ajuda a encontrá-las no saco.

00000000000000000000000000000000. **Ver o tabuleiro com o corte aprendido** (2026-12-15 tarde, `docs/prompts/2026-12-15-aprendido-no-desenho.md`). O programa já foi atualizado no teu PC: fecha o servidor e arranca-o de novo. O 1.º arranque demora vários minutos a compor o tabuleiro (só uma vez).
   1. Vai às peças que assinalaste (por exemplo linha 1 coluna 10, linha 1 coluna 26, linha 6 coluna 10): os buracos já não aparecem cheios nem os encaixes deformados.
   2. Vê a linha 2 coluna 42 e a linha 5 coluna 5: devem estar melhores, mas com um bico num canto. Diz-me se incomoda.
   3. Passeia pelo céu, pela montanha e pela relva: procura peças que tenham ficado PIORES do que estavam (cor comida, cantos cortados).
   4. Repara nas juntas entre peças: devem estar como antes ou melhores, não mais largas.
   5. Fecha os reports das peças que ficaram bem; deixa abertos os das que não ficaram. Se o tabuleiro ficou pior no geral, diz-me (desliga-se com um interruptor).

0000000000000000000000000000000. **Experimentar as sugestões com o corte aprendido** (2026-12-15 tarde, `docs/prompts/2026-12-15-aprendido-nas-sugestoes.md`). O programa já foi atualizado no teu PC: fecha o servidor e arranca-o de novo (o 1.º arranque demora mais uns minutos a mostrar sugestões).
   1. Abre o Montar e confirma que o tabuleiro e os cartões aparecem como antes (hoje não deve haver cartões novos: não há peças soltas que encaixem).
   2. Digitaliza um saco novo e importa-o.
   3. Vai seguindo os cartões na mesa e responde «Encaixa» / «Não encaixa» como sempre. Repara se há mais cartões do que costumava haver e se acertam.
   4. Se vires vários cartões errados seguidos, diz-me (dá para desligar com um interruptor e voltar ao de antes).

0000000000000000000000000000. **Ver e decidir: curvas redondas e corte aprendido** (2026-12-14 noite, `docs/prompts/2026-12-14-afinar-com-votos-e-recortes.md`). Fecha o servidor e arranca-o de novo.
   1. «Corrigir recorte» numa peça: onde o lado passa para o encaixe ou buraco a linha faz uma volta, não uma quina.
   2. Tabuleiro: vê se alguma peça ficou pior nessas passagens.
   3. «Escolher recortes»: as imagens estão nítidas.

000000000000000000000000000. **Testar na mesa: cartões «zona nova» na montanha** (2026-12-14, `docs/prompts/2026-12-14-imagem-por-zona-no-main.md`). `git pull` no main, fecha o servidor e arranca-o de novo.
   1. No Montar aparecem cartões «a testar» com a frase «zona nova: a forma encaixa e a imagem bate com este sítio…» na montanha (filas 15 a 18). Numa cópia de hoje são 8; quatro são peças dos sacos: saco 4 nº 54, saco 5 nº 61, nº 23 e nº 29.
   2. Vai buscar a peça, experimenta na mesa e responde «Encaixa» ou «Não encaixa», como nos outros.
   3. Cada resposta conta para a zona. Com 30 respostas: 29 ou mais certas liga a montanha a sério; 24 ou menos desliga-a.
   4. Para haver cartões na montanha a sério e no vale é preciso digitalizar sacos dessas zonas.

00000000000000000000000000. **Votar: «Escolher recortes»** (2026-12-14, `docs/prompts/2026-12-14-escolher-recortes.md`). O programa já foi atualizado no teu PC: fecha o servidor e arranca-o de novo.
   1. Menu › Diagnóstico › «Escolher recortes» (a última secção).
   2. Troca entre A, B, C… (ou teclas 1 a 5) e vê a imagem mudar no mesmo sítio; clica na imagem para a ver maior.
   3. Carrega em «X é o melhor» no recorte mais parecido com a peça real, ou em «Nenhum está bom».
   4. Experimenta o «Desfazer» depois de um voto.
   5. Vota em 20 a 30 peças; reporta as peças com cor comida (aparecem primeiro na ronda).

0000000000000000000000000. **Decidir: usar o contorno sem sombra no encaixe das sugestões?** (2026-12-11, `docs/prompts/2026-12-11-teste-as-cegas-vetor.md`). Nada para testar na mesa. O teste às cegas diz: com todas as vizinhas à volta fica igual (97 → 98 em 100); só com uma peça ao lado melhora (58 → 64 em 100); o vetor não acrescenta nada ao contorno sem sombra. Ligar pede uma ronda própria para recalibrar a confiança dos cartões. Diz se queres essa ronda ou se preferes digitalizar mais sacos primeiro.

000000000000000000000000. **Testar: cartões de grupo para o céu que falta** (2026-12-11, `docs/prompts/2026-12-11-grupos-antigos-no-ranking.md`). `git pull` no main, fecha o servidor e arranca-o de novo.
   1. «Montar»: aparecem cartões «Grupo que montaste» (cerca de 14) com a imagem do grupo, quase todos nas filas 14 a 17.
   2. Procura o grupo na mesa pela imagem, experimenta-o no lugar mostrado e responde «Encaixa» ou «Não encaixa».
   3. Depois de cada «Encaixa» aparecem cartões novos (o grupo posto dá vizinhas a outros lugares).
   4. O lugar linha 16 · coluna 40, onde duas sugestões falharam, tem agora um grupo de 2 peças proposto: vê se é esse.
   5. Diz se queres cartões «a testar» na montanha para as 12 peças soltas (sacos 4, 5, 7 e 9).

00000000000000000000000. **Ver: menos sombra por baixo das peças** (2026-12-11, `docs/prompts/2026-12-11-sombra-para-baixo.md`). `git pull` no main, fecha o servidor e arranca-o de novo (o tabuleiro redesenha-se na primeira vez).
   1. Aproxima o céu: nas bordas das peças viradas para baixo e para a direita a linha preta fina ficou mais fina ou saiu.
   2. Vê se alguma peça clara ficou comida nessas bordas.
   3. Dentro dos pescoços dos encaixes ainda há preto (não foi resolvido nesta ronda): diz se é isso que mais te incomoda agora.

0000000000000000000000. **Testar: «Ajustar a linha» no Corrigir recorte** (2026-12-11, ronda do vetor). `git pull` no main, fecha o servidor e arranca-o de novo.
   1. Numa peça, «Corrigir recorte» › «Ajustar a linha»: carrega dentro da linha laranja perto da borda e arrasta para fora; depois começa fora da linha e arrasta para dentro, num pescoço com sombra.
   2. Vê se só a parte onde passaste muda e se a linha continua lisa (sem bicos nem ondinhas).
   3. Abre o «Histórico»: os passos aparecem como «Linha para fora» / «Linha para dentro»; «Desfazer» volta atrás.
   4. Guarda e vê a peça no tabuleiro.
   5. No tabuleiro, nos pescoços dos encaixes, a linha já não apanha tanto do bloco de sombra.

000000000000000000000. **Testar: cartões para o céu do horizonte** (2026-12-11, `docs/prompts/2026-12-11-ceu-pela-imagem.md`). `git pull` no main, fecha o servidor e arranca-o de novo.
   1. «Montar»: aparecem cartões para peças claras (sacos 3, 4, 5, 8, 9 e 10) em lugares das filas 15 e 16, logo por baixo do céu já montado.
   2. Para cada cartão, vai buscar a peça e experimenta na mesa; responde «Encaixa» ou «Não encaixa» (esta regra nunca foi testada no céu amarelo: as tuas respostas são a medição).
   3. Diz se o lugar mostrado é mesmo céu na tua caixa (o programa marcou como céu o que a imagem mostra acima da linha das montanhas).
   4. Dois cartões vêm do «fim do céu» (saco 4 nº 3 e nº 11): só valem se já digitalizaste todas as peças de céu; se não, diz.

00000000000000000000. **Ver: a sombra saiu das juntas** (2026-12-10, `docs/prompts/2026-12-10-sombra-desenho.md`). `git pull` no main, fecha o servidor e arranca-o de novo (a primeira vez o tabuleiro demora cerca de um minuto a desenhar).
   1. Aproxima o céu e as nuvens: as linhas pretas grossas entre as peças desapareceram; ficam linhas finas onde as peças se tocam.
   2. Vê se alguma peça clara perdeu um bocado da imagem (comida) na borda de baixo ou da esquerda.
   3. A relva fica como estava (de propósito).
   4. Põe uma peça com «Encaixa» e vê se ela e as vizinhas ficam encostadas.

**Antes de tudo (2026-12-03):** fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página no PC e no telemóvel: as mudanças desta ronda só entram assim.

0000000000000000000. **Ver: Diagnóstico, 4.ª volta** (2026-12-08, `docs/prompts/2026-12-08-diagnostico-4.md`). Fecha o servidor, arranca-o de novo e recarrega a página.
   1. Diagnóstico › «Peças suspeitas»: numa peça «Está rodada…?», arrasta o deslizador por baixo da imagem da direita de «Agora» para «Sugerido» e vê se encaixa nas vizinhas.
   2. «Ver no tabuleiro»: o tabuleiro aproxima-se da peça. Toca em «Voltar às suspeitas» (amarelo, no topo do painel).
   3. «Ver no tabuleiro» outra vez e responde à suspeita no painel: volta sozinho ao Diagnóstico se houver mais.
   4. A peça linha 47 · coluna 33: já não mostra a «gémea»; pergunta só se o recorte segue bem a peça.
   5. «"Não encaixa" que deste» (era «Respostas às sugestões») e «Buracos»: percebes para que servem?
   6. (2026-12-09) Num lugar vazio, «Ver encaixe»: esconde/mostra a peça com «Peça», «Rodar», arrasta a peça; depois «Encaixa» ou «Não encaixa» ali mesmo.
   7. (2026-12-09) «Peças» › toca numa peça solta › «Pôr no tabuleiro» › toca no lugar › «Rodar» se for preciso › «Pôr aqui».

000000000000000000. **Ver: Diagnóstico mais claro** (2026-12-06, `docs/prompts/2026-12-06-diagnostico-compreensivel.md`). Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página.
   1. Menu › «Diagnóstico» › «Peças suspeitas». Cada peça diz em palavras o que o programa acha (por exemplo «Pode estar rodada» ou «O recorte pode estar mal lido»), mostra **A) como está no programa** ao lado de **B) como o programa sugere** e pergunta como está a peça na mesa. Responde com «Está como B: rodar» (a peça fica rodada no programa) ou «Está como A: está certa» (o programa deixa de avisar). Ambos têm «Desfazer».
   2. «Mostrar no tabuleiro» abre o painel do lugar com o mesmo quadro e mais «Nenhuma: ajustar à mão» (abre o ajuste da posição; o que gravares fica guardado).
   3. «Respostas às sugestões» (era «Rejeições e acertos»): uma frase por tipo de sugestão; os números ficam escondidos em «Números». Só precisas de lá ir para «Reativar» um tipo em pausa ou «Anular» um «Não encaixa» dado por engano.
   4. «Validar juntas»: agora explica para que serve e o que fazer; as perguntas e as respostas estão em frases (ver o ponto seguinte).
   O que observar: percebes o que cada suspeita quer dizer sem perguntar? As imagens A e B batem com o que vês na mesa?

00000000000000000. [Saiu a 2026-12-15, já não se faz] **Ver e responder: «Validar juntas»** (2026-12-03, `docs/prompts/2026-12-03-juntas-validacao.md`; textos revistos a 2026-12-06). Nada mudou no tabuleiro: é só um questionário com imagens, para decidirmos como tirar a linha preta entre as peças. Passo a passo:
   1. Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página (no PC é mais confortável; no telemóvel também dá).
   2. Menu (as três barras) › «Diagnóstico» › «Validar juntas» (a última da lista).
   3. Vês «Peça 1 de 33» e três imagens da mesma zona do tabuleiro: «Hoje» (o desenho de agora, com a linha preta), «A · tira a sombra cortando» (desenha só a parte colorida da peça) e «B · pinta a sombra» (a faixa preta é pintada com a cor da peça). Olha para a peça do meio e para as juntas com as vizinhas. Tocar numa imagem abre-a em ecrã inteiro.
   4. Responde a **«Em A, a peça do meio ficou bem?»**: «Sim, está bem», «Não: comeu um bocado da peça», «Não: ainda se vê a linha preta», «Não: abriu um buraco entre as peças» ou «Não sei». «Mostrar a linha por onde A cortou» desenha essa linha, se ajudar (se a linha segue bem a borda colorida da peça, é «Sim, está bem»).
   5. Responde a **«Em B, as juntas da peça do meio parecem a imagem do puzzle?»**: «Sim…», «Não: aparece uma linha ou mancha que não está no puzzle» ou «Não sei».
   6. Quando respondes às duas, passa sozinho para a peça seguinte. «Anterior» / «Seguinte» andam para trás e para a frente; «Desfazer» (ou o histórico) volta atrás numa resposta. Se quiseres, escreve uma nota e «Guardar nota».
   7. São 33 (algumas peças aparecem duas vezes de propósito: responde como se fossem novas). No fim aparece «Obrigado, respondeste a todas». Podes fazer em várias vezes: o programa guarda e abre na primeira sem resposta.
   8. Depois diz ao Claude que acabaste; ele corre a análise e diz-te que desenho ganhou em cada tipo de peça (claras, escuras, verdes). Ligar alguma coisa fica sempre para outra ronda, só com o teu OK.

0000000000000000. **Testar na mesa: as regras novas A, C e D, e o «fim do céu» de volta** (2026-12-03, `docs/prompts/2026-12-03-regras-redigitalizar.md`). Escolheste A, C e D; estão ligadas. Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página no PC e no telemóvel (a primeira vez demora um pouco mais a preparar as sugestões). Monta como de costume e repara em:
   - **A. «Um lado não mede o que devia».** Num lugar com 3 ou 4 peças à volta onde nada encaixava, pode aparecer um cartão «a testar» com essa frase: a peça proposta pode estar mal lida. Faz como nos outros cartões («Encaixa» / «Não encaixa»). Hoje não há nenhum (as duas peças que o teriam dado já estão postas); diz quando aparecer e se encaixou.
   - **C. Um lugar em pausa, não tudo.** Um lugar onde já recusaste 2 peças desde a última peça que ganhou ao lado deixa de dar cartão; volta quando lhe puseres uma peça ao lado ou quando importares peças novas. Toca no lugar no tabuleiro: o painel diz «Lugar em pausa: N recusas desde a última peça ao lado». Hoje há 1 lugar assim (linha 16 · coluna 61, 4 recusas). O «fim do céu» e o «3 peças à volta» já não param tudo por causa de recusas; os outros tipos de cartão continuam a poder parar como antes.
   - **D. Uma peça recusada que volta.** Quando um lugar onde recusaste uma peça ganha peças à volta e essa peça passa a ser a melhor, o cartão volta uma única vez com «Atenção: já recusaste esta peça aqui; agora tem mais peças à volta». Hoje nenhum. Diz se apareceu e se encaixou (é a única forma de sabermos se vale a pena: até agora só houve 1 caso).
   - **«Fim do céu» de volta, sem a pior faixa.** Os cartões «fim do céu» voltam (estavam em pausa desde a noite de 2 de dezembro), menos os de uma peça só ao lado com o encaixe mais duvidoso, que eram os que mais falhavam. Hoje há 1 (linha 14 · coluna 15). O que observar: quantos encaixam e quantos não.

000000000000000. **Testar: «Digitalizei esta peça de novo» com o saco 7 · nº 1** (2026-12-03). Já existe no programa; não foi aplicado à peça (fica para ti). Passo a passo:
   1. Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página.
   2. Procura a peça: lupa › «Peça» › saco 7, nº 1 (está na linha 11 · coluna 49). Toca nela no tabuleiro.
   3. No painel: «Mais opções» › «Digitalizei esta peça de novo» › escolhe o ficheiro `images/pieces/saco 7 n1 corrigida.jpg` (a folha que digitalizaste só com ela).
   4. Vês as duas imagens lado a lado («Agora» e «Nova») e um aviso de que a forma nova é bastante diferente da antiga: é esperado (a antiga tinha o encaixe da direita comido pelo verde). Confirma que a «Nova» tem os dois encaixes inteiros.
   5. «Usar a nova». A peça fica no mesmo lugar, com o mesmo saco e número; só muda o recorte. Olha para o tabuleiro: o encaixe deve aparecer inteiro e a peça na mesma posição.
   6. Para experimentar, «Desfazer» no topo volta à folha antiga; «Desfazer» outra vez no histórico, ou escolher o mesmo ficheiro de novo, volta à nova. Deixa-a com a nova.
   7. Se uma peça tiver um recorte que corrigiste à mão, o programa avisa que esse recorte era da folha antiga e deixa de ser usado; o «Desfazer» repõe-no.
   8. Depois diz ao Claude que o report da peça (R0039) pode fechar. Não importes a folha nova como saco: isso criaria uma peça repetida.

00000000000000b. **Feito: o «fim do céu» na mesa** (2026-12-02, noite). Fizeste 80: 51 encaixaram, 29 não, nenhum com a rotação errada. As contas prometiam mais (≈ 86 %); os lugares que sobravam eram mais difíceis e muitas das peças propostas eram de lugares que ainda não tinham peças ao lado. A pausa da noite já não conta (2026-12-03: este tipo de cartão deixou de parar tudo; ver o ponto das regras novas). No céu de cima faltam 11 lugares; em 7 nenhuma peça digitalizada encaixa (pode faltar digitalizar alguma, ou estar mal lida). Também feitos (tirados desta lista): as sugestões «a testar» (132 certas em 133 nas duas frases mais usadas) e as «com só uma peça ao lado» (51 certas em 54).

0000000000000a. **Céu entre os picos (linhas 15 a 17): avisar** (2026-12-02). Ainda não está todo digitalizado (há peças em grupos soltos e nos sacos), por isso não tem estes cartões. Quando estiver todo digitalizado, diz ao Claude, que liga o modo lá também.


000000000000. **Gémeas no lugar errado** (2026-12-02). Já não aparecem cartões de gémea de uma peça de céu para um lugar do vale (as 5 que recusaste esta noite eram assim). Nada para testar: diz se voltares a ver uma gémea com a cor claramente errada.

0000000000a. **Localizar no cartão do telemóvel** (2026-12-02). No telemóvel, com o cartão em faixa, o botão «localizar» está à esquerda da seta ▲; com o cartão aberto, está logo por baixo da seta ▼. Só há um. O que observar: fica fácil de tocar? No PC nada mudou.

0000000000. **«Encaixa» sem esperas e sem cliques perdidos** (2026-12-02, frente B, `docs/prompts/2026-12-02-montar-rapido.md`). Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página no PC e no telemóvel. Passo a passo:
   1. No «Montar», carrega em «Encaixa» (ou «Não encaixa»): o cartão muda no mesmo instante. Ou já é a peça seguinte, ou diz «Registado» com «A preparar a próxima peça…» até a seguinte chegar (deve ser pouco tempo).
   2. Com duas peças na mão: «Encaixa» na primeira e, logo que aparecer a seguinte, «Encaixa» nela. As duas ficam gravadas, pela ordem; Ctrl+Z (ou «Desfazer») desfaz uma de cada vez, da última para trás.
   3. Dois toques muito rápidos no mesmo sítio contam como um só (para um toque duplo sem querer não pôr a peça seguinte).
   4. No telemóvel: se a rede falhar, o programa tenta outra vez sozinho; se mesmo assim não conseguir, o cartão diz «Não ficou gravado… Sem ligação ao computador» com «Tentar de novo» e «Esquecer». O «load fail» não deve voltar a aparecer.
   O que observar: algum clique que não ficou gravado (a peça não aparece no tabuleiro); algum cartão que mudou sozinho depois de aparecer; quanto tempo fica o «A preparar a próxima peça…».

000000000. **Sombra do scanner no encaixe: medido, não se liga** (2026-12-02, `docs/prompts/2026-12-02-sombra-medicoes.md`). Nada para testar. Descontar a sombra com uma largura igual para todas as peças piorava as sugestões, por isso parou-se antes da validação final, como o plano mandava. Ficou uma pista para uma ronda própria (pesar menos a forma nos lugares com uma só peça ao lado: menos rotações erradas, mas algumas primeiras sugestões certas perdidas); o Claude só avança se disseres. Premissa por decidir, ver `docs/prompts/2026-12-03-correcao-registo-relevo.md`.

00000000. **Previsões guardadas** (2026-12-01, `docs/prompts/2026-12-01-registo-previsoes.md`). Nada para testar na mesa: monta como de costume. Fecha o servidor (Ctrl+C) e arranca-o de novo; a partir daí o programa guarda o que previa antes de cada peça ser posta. De vez em quando abre menu › Diagnóstico › Procurar peça ou lugar › «Previsões guardadas»: diz «ainda a juntar dados: N erros de 20» até haver erros suficientes. Quando aparecer «pronto para decidir» numa linha, diz ao Claude: é a altura de decidir se «pensar à frente» passa a ajudar as sugestões.

0000000. **Montar no telemóvel** (2026-12-01, `docs/prompts/2026-12-01-telemovel-montar.md`). Fecha o servidor (Ctrl+C), arranca-o de novo e abre a interface no telemóvel (recarrega a página). Passo a passo:
   1. **O ecrã.** Sem mexer em nada deves ver, ao mesmo tempo: em cima o menu (três barras), no meio o tabuleiro (muito maior do que antes) e em baixo uma faixa com a imagem da peça, o saco e o nº, e «Encaixa» / «Não encaixa». O que observar: nada fica por baixo da barra do browser, nem quando ela aparece ou desaparece ao mexer no tabuleiro.
   2. **O resto do cartão.** Toca na seta ▲ da faixa: aparece o cartão inteiro como antes (onde vai, «Porquê esta peça?», «Saltar por agora», «Ver lugar», as seguintes). A seta ▼ volta à faixa. A peça seguinte começa sempre na faixa.
   3. **Procurar.** Toca na lupa no topo: aparecem «Peça | Lugar» e o campo; escreve (por exemplo `9 89`) e procura. O que observar: o teclado não tapa o campo; depois de procurar, o campo fecha-se sozinho; tocar fora também fecha.
   4. **Grupos soltos.** O ícone de quatro quadrados no topo troca entre «peça a peça» e «grupos soltos» (fica roxo quando estás nos grupos; o número em cima são os grupos a confirmar).
   5. **Legenda.** Começa escondida; o olho por baixo dos botões de aproximar e afastar mostra-a e esconde-a, e o telemóvel lembra-se da escolha.
   6. **Separadores.** «Montar», «Testar», «Peças» e «Importar scan» estão agora no menu (três barras); o nome do separador onde estás aparece no topo, à esquerda.
   7. **Tipos de cartão.** Experimenta um cartão «Ainda sem peças ao lado» («Colocar aqui» / «Não pertence aqui», botões a toda a largura), um de grupo (depois de «Encaixa» a pergunta «Confirma na mesa…» aparece na faixa) e, se aparecer, um de duas maneiras (as duas imagens pequenas e «Encaixa 1.ª» / «Encaixa 2.ª» / «Não encaixa»).
   8. **No PC** nada deve ter mudado. Diz se alguma coisa ficou diferente.

0000. **Peça rodada no lugar certo, saco no «Encaixa», lugares com 3 peças à volta** (2026-12-01 tarde, `docs/prompts/2026-12-01-defeitos-tarde.md`). Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página. Passo a passo:
   1. **A peça do saco 3 · nº 47 (linha 9 · coluna 58)** já está rodada meia volta no programa (não precisas de a tirar). Toca nela no tabuleiro: o desenho deve bater com a mesa. O cartão da peça do saco 8 · nº 60 passa a ser para a **linha 9 · coluna 57** (à esquerda dela), como viste na mesa: confirma com «Encaixa».
   2. **«Está no lugar certo, mas rodada».** Se uma peça que puseste estiver no lugar certo mas rodada: toca nela, carrega nesse botão, escolhe a imagem igual à peça que tens na mesa (90° para a direita, meia volta ou 90° para a esquerda) e «Rodar assim». As sugestões à volta refazem-se. «Desfazer» repõe. O que observar: as três imagens batem com o que vês na mesa? Isto conta como «lugar certo, rotação errada» no contador do tipo de sugestão (Diagnóstico › Rejeições e acertos).
   3. **Cartões com «Confirma a orientação».** Com uma só peça ao lado, quando a peça encaixa quase igual de duas maneiras, o cartão mostra as duas e tem dois botões, «Encaixa da 1.ª maneira» e «Encaixa da 2.ª maneira»: escolhe a maneira em que a imagem continua a das vizinhas. Hoje não há nenhum. **Correção (2026-12-01, noite):** o «cerca de 1 em cada 4» estava errado; com a regra mais larga que escolheste são cerca de 1 em cada 25 cartões de uma peça ao lado. Quando a imagem bate claramente melhor numa das maneiras, essa vem em 1.º; mesmo assim confirma sempre na mesa.
   4. **Cadeias.** Com uma só peça ao lado, se essa peça também foi posta com uma só vizinha e ainda não tem outra, o programa já não sugere nada ali até ela ganhar outra vizinha (foi assim que a sugestão do saco 8 · nº 60 saiu do lado errado). Uma peça que rodaste com o botão do passo 2 conta como conferida.
   5. **Lugares com 3 ou 4 peças à volta** passam a ter sempre cartão «a testar» quando há uma peça que encaixa, com a frase «se não encaixar, a peça certa pode ainda não ter sido digitalizada». Numa cópia de hoje são 3, no céu. Faz-os e diz quantos encaixaram.
   6. **Saco.** Depois de «Encaixa», o cartão seguinte é do mesmo saco enquanto houver sugestões desse saco, também as «a testar». Diz se alguma vez saltou de saco com sugestões ainda por fazer no mesmo saco.

000. **Ajustes da interface nova** (2026-12-01, `docs/prompts/2026-12-01-gui-ajustes.md`). Fecha o servidor (Ctrl+C), arranca-o de novo e recarrega a página. Passo a passo:
   1. **Mover um grupo sem «Mover».** Em «Grupos soltos», escolhe um grupo que esteja no tabuleiro. Arrasta-o com o rato (sem Ctrl) ou com um dedo: deve andar de célula em célula e gravar ao largar (aparece «Desfazer»). A meio do arrasto, carrega em «Rodar à direita» (no telemóvel com outro dedo) ou na tecla E (Q para a esquerda): o grupo fica onde estava nesse momento e roda. Esc a meio do arrasto põe-no onde estava. O que observar: arrastar fora do grupo, ou sem grupo escolhido, continua a mover a vista; no telemóvel, dois dedos continuam a aproximar e afastar, e dois toques rápidos no grupo continuam a aproximar. Diz se alguma vez arrastaste o grupo sem querer, ou se a vista se mexeu quando querias o grupo.
   2. **O X do grupo.** Com um grupo escolhido, aproxima e afasta: o X vermelho fica ao lado do canto de cima à esquerda, do tamanho de uma peça pequena, e desaparece quando o tabuleiro está muito afastado. O que observar: nunca tapa a peça; dá para lhe tocar com o dedo.
   3. **Peças.** Desce na lista: a barra dos filtros fica sempre em cima, no PC e no telemóvel.
   4. **Reportadas.** Em «Peças», o filtro «Reportadas» mostra só as peças com um problema reportado ainda aberto (bandeira vermelha). Toca numa: no painel, por baixo de «Já reportaste…», «Fechar» (resolvido) ou «Eliminar» (engano); depois «Desfazer» repõe. O que observar: a peça sai da lista «Reportadas» quando o fechas.
   5. **Desfazer de vários passos.** Faz três ou quatro coisas (por exemplo mover e rodar um grupo, pôr uma peça à mão). Ctrl+Z várias vezes desfaz uma de cada vez, da última para trás. O botão novo ao lado de «Procurar» (relógio com seta) mostra a lista do que fizeste nesta sessão, com a hora; «Voltar até aqui» numa linha pergunta «Desfazer N ações…?» e desfaz todas as que vieram depois. O que observar: as frases da lista percebem-se? Algum passo ficou por desfazer? (A lista é só deste separador do browser; recarregar a página não a perde, fechar o separador sim.)

00a. **«Encaixa» mais rápido** (2026-12-01, `docs/prompts/2026-12-01-encaixe-rapido-lookahead.md`). Passo a passo:
   1. Fecha o servidor (Ctrl+C), arranca-o de novo, abre a interface nova e espera que o «A preparar as sugestões…» acabe.
   2. No «Montar», com um cartão de sugestão pelo encaixe aberto, vai buscar a peça como de costume e carrega em «Encaixa» (ou «Não encaixa»).
   3. O que observar: o cartão seguinte deve aparecer logo, enquanto em baixo ainda diz «A pôr … no lugar…»; depois disso o cartão não deve mudar sozinho. Se carregares muito depressa (2 ou 3 segundos depois de o cartão aparecer) pode ainda demorar como antes: isso é esperado.
   4. Diz ao Claude se alguma vez apareceu um cartão que depois mudou sozinho, ou se o «Desfazer» se portou de forma estranha.

0. **Confirmar os grupos que montaste com peças soltas** (F4b, 2026-12-01, `docs/prompts/2026-12-01-grupos-entre-soltas.md`). Passo a passo:
   1. Fecha o servidor (Ctrl+C) e arranca-o de novo; abre a interface nova.
   2. No «Montar», toca em «Grupos soltos». No topo aparece «Grupos que montaste: confirma (13)»: são os quadrados que testaste em novembro; os que partilham peças vêm juntos (um de 7 peças e um de 11 peças).
   3. Para cada grupo: olha para a imagem e para o saco · nº de cada peça e procura-o na mesa.
      - Se está igual: «Tenho assim».
      - Se já não tens o grupo (desmanchaste, ou as peças voltaram para os sacos): «Não tenho / desmanchei».
      - Se só parte dele está montada: «Está diferente», marca as peças que estão juntas e «Estas estão juntas». Se as peças marcadas não se tocarem, o programa diz-te.
      - Enganaste-te? «Desfazer» na faixa de cima (ou na mensagem que aparece em baixo).
   4. O que observar: se a imagem de cada grupo é igual ao que tens na mesa (peças e rotação); se o saco · nº de cada peça bate certo; se algum grupo grande (7 ou 11 peças) está afinal separado em bocados.
   5. Depois de confirmar: os grupos aparecem na lista com «montado por ti»; em «Peças», as peças deles aparecem em «Em grupos soltos».
   6. No «Montar», a peça do saco 8 · nº 26 deixa de aparecer sozinha: aparece um cartão «Grupo que montaste» com o grupo inteiro (numa cópia de hoje: linha 5, coluna 41). «Encaixa» pede a mesma confirmação do «Fixar aqui»: confirma na mesa que o grupo vai ali e nessa rotação. Diz ao Claude se o grupo ficou certo no tabuleiro.
   6b. Se confirmares todos, numa cópia de hoje aparecem 2 cartões de grupo: o do saco 8 · nº 26 e o grupo de 11 peças (pela peça do saco 8 · nº 37, linha 5, coluna 46). Os outros grupos ainda não têm lugar; ficam na lista até uma peça deles ganhar um lugar.
   7. Se esta noite puseste peças destes grupos à mão com «Pôr uma peça aqui»: confirma o grupo na mesma; o programa deixa essas peças onde estão e o cartão diz «o resto do grupo vai à volta dela».
   8. Dúvidas que só a mesa resolve: (a) o grupo de 7 são dois quadrados que partilham a peça do saco 6 · nº 20: estão juntos na mesa numa só peça grande, ou separados? (b) o grupo de 11 são quatro quadrados ligados pelas peças do saco 2 · nº 18, saco 7 · nº 10, saco 8 · nº 12 e saco 9 · nº 44: está inteiro na mesa? Se não, usa «Está diferente». (c) no grupo com o saco 7 · nº 27 e o saco 4 · nº 24, a junta entre estas duas é a menos justa no desenho: na mesa estão bem encaixadas?
   9. A ordem da lista: o botão ao lado de «Grupos soltos» ordena pelo número de peças (1.º toque do mais pequeno para o maior, o 2.º ao contrário); recarrega a página e vê que a escolha ficou.
   10. Os grupos antigos (das folhas de grupos) continuam na lista; no tabuleiro só aparecem os 6 que já tinhas mostrado ou mexido, porque nenhum tem lugar provável. Não é um defeito novo.

1. **Testar a interface nova inteira, por um guião só: [`docs/TESTE_GUI_NOVA.md`](TESTE_GUI_NOVA.md)** (F6 passo 1, 2026-11-30). **Novo (2026-12-06): a secção 7 lista o que deixa de existir quando a antiga sair; diz se precisas de alguma dessas coisas. A remoção já está pronta num ramo à parte e só entra com o teu OK.** A interface nova abre agora no endereço normal; a antiga ainda está em `/antiga/` até ao teu OK. O guião junta, por ordem, os testes que estavam aqui (Peças e Importar scan da F3, Corrigir recorte e Ajustar posição da F5 parte 1, Diagnóstico e Mudar de saco da F5 parte 2, grupos soltos) e o que veio agora da interface antiga («Ver encaixe», os pares rejeitados com «Anular», copiar/guardar a imagem de uma peça), com as perguntas (15 graus chegam? o duplo clique no recorte atrapalha? usas alguma coisa que só exista na antiga?). No fim: «Se tudo estiver OK, diz ao Claude: pode apagar a interface antiga» (é o passo 2 da F6).
   - F5 parte 2 (Diagnóstico, ordem da fila, Mudar de saco): agora em `TESTE_GUI_NOVA.md` (§2 e §4).
   - F5 parte 1 (Corrigir recorte, Ajustar posição, as duas perguntas): agora em `TESTE_GUI_NOVA.md` (§3).
   - F3 (Peças, Importar scan, a lupa com a P0980): agora em `TESTE_GUI_NOVA.md` (§2).
   - Grupos soltos (pré-visualizar, localizar, tirar, mover/rodar/fixar, recorte, G0072 e G0080 deitados): agora em `TESTE_GUI_NOVA.md` (§5).
3. **Ainda de antes:** confirmar na mesa se P0980 é a mesma peça que P1113. (O modo «Testar encaixes» fica para a fase do céu, com os conjuntos refeitos depois do lote 10.)

## Sessão de 2026-12-14: `docs/prompts/2026-12-14-imagem-por-zona-no-main.md` (fechado)
- **Feito [V]:** o teste de imagem por posto (ramo `claude/project-thread-9qkgri`, 2284783) juntado ao main (conflito só no `__all__` de `src/profile.py` e nos docs); medições refeitas com o `zonas.json` (`ZONAS_RESULTADOS.md` §7): montanha N2 9,6 → 5,7 %, critérios cumpridos; vale [NT] (n 13); 8 cartões novos, todos na montanha, 0 mudanças fora. Verify completo: sem regressões (só ambiente da nuvem).
- **Ramo antigo:** apagado depois de o trabalho estar no main.

## Sessão de 2026-12-06: `docs/prompts/2026-12-06-f6-passo2.md` (fechado; o ramo espera o OK)
- **Feito [V em testes, neste contentor]:** F6 passo 2 preparado no ramo `claude/project-thread-n6dmlh`: saem os 8 ficheiros da GUI antiga, `/antiga*` leva a `/`, `/api/sections` e `contorno/preview` saem, 8 linhas da legenda saem, testes da antiga saem (o da sugestão pela gémea passou para a nova). Corrigidos na nova: a legenda completa do Diagnóstico e «Vai buscar» nos Buracos. Pormenor em `docs/decisoes.md` 2026-12-06.
- **Antes de juntar:** OK do Tiago ao guião (com o §7 novo); `python -m tools.verify` e a suite na `.venv` do Tiago [NT aqui].

## Sessão de 2026-12-03 (2): `docs/prompts/2026-12-03-regras-redigitalizar.md` (fechado)
- **Feito [V]:** regras A (resgate de cordas), C (pausa por lugar; sem pausa de regra no `fim_zona`/`testar_3`), D (recusa que expira) e faixa `m1_lt115` do «fim do céu» desligada, por interruptores em `calibration.buraco`, ligados no perfil real (`8b539b3`); «Digitalizei esta peça de novo» (`src/rescan.py`, ação `piece_rescanned`, desfazível; checkouts antigos deixam de ler um log que a tenha).
- **Não aplicado ao projeto real:** a redigitalização da P1184 (saco 7 · nº 1) fica para o Tiago; R0039 aberto.
- **Para decidir (técnico):** lista no fim do ficheiro da ronda.

## Sessão de 2026-12-01 (7, noite): `docs/prompts/2026-12-01-registo-previsoes.md` (fechado)
- **Feito [V]:** `src/previsoes.py` + fio `previsoes` no servidor: em cada estado publicado do ranking dos buracos grava em fundo `projects/<id>/previsoes.jsonl` (fora do git) com top-3, regra/nível, margem e os sinais de lookahead; rotulador derivado do log (qualquer via, `piece_rotated`, desfazer); relatório e critério do ponto 4 em Diagnóstico › Procurar peça ou lugar › «Previsões guardadas». Nada se liga sozinho. Backfill retrospetivo numa cópia: `docs/diagnostico/previsoes/backfill.json`.
- **O ficheiro real nasce no próximo arranque do servidor** com o código novo (nada foi escrito em `projects/alpes`). `--sem-previsoes` desliga.
- **Para decidir (técnico):** lista no fim do ficheiro da ronda.

## Sessão de 2026-12-01 (6, noite): `docs/prompts/2026-12-01-rotacao-recorte.md` (fechado)
- **Feito [V]:** `MROT_AMBIGUA` 1,30 (decisão do Tiago); nos cartões de rotação ambígua a imagem põe à frente a orientação mais parecida com a arte (ΔE ≥ 1,0 mais baixo; as duas continuam no cartão). Hipótese do Tiago sobre P0955 confirmada em parte: o contorno das peças claras inclui a sombra do scanner nos lados S/O do scan (≈ 1,0–1,3 mm) e é justo nos N/E; com a erosão isotrópica do molde o lado errado de P0955 encaixava melhor. Protótipo de erosão anisotrópica piorou o LOO [F], não ligado. Correção: as ambíguas eram 14/32 em 828 (não 217/235). Pormenor em `docs/decisoes.md` 2026-12-01 (noite).
- **Para decidir (técnico):** lista no fim do ficheiro da ronda (sombra no contorno pede ronda própria com plano).
- Pergunta ao Tiago "tirar a sombra do recorte?" retirada da lista em 2026-12-03: medida em 2026-12-02 (`2026-12-02-sombra-medicoes.md`, não ligado); premissa por decidir (`2026-12-03-correcao-registo-relevo.md`).
- **Premissa «sombra no contorno de encaixe» (correção de registo, 2026-12-03, `docs/prompts/2026-12-03-correcao-registo-relevo.md`):** fica por decidir. O achado da ronda do relevo («a faixa escura S/O é quase toda a borda da própria peça») vale só para peças claras, na mediana, medido só em L*; não a enfraquece em geral nem diz nada sobre escuras/verdes (o Tiago vê sombra real em muitas peças). Uma ronda futura sobre sombra tem de começar por medir a sombra pela cor (croma/matiz na direção do papel), separando claras, escuras e verdes, e de usar como verdade de terreno peças que o Tiago aponte como tendo sombra visível. Nenhuma ronda planeada agora.

## Sessão de 2026-12-01 (5, tarde): `docs/prompts/2026-12-01-defeitos-tarde.md` (fechado)
- **Feito [V]:** ação nova `piece_rotated` (P0955 rodada 180° no real, R0038 fechado; P1318 passa para (9,57)), «Está no lugar certo, mas rodada» na GUI nova, contadores de lugar e de rotação com a pausa a somar as duas, rotação ambígua com 1 vizinha (duas orientações no cartão) e cadeia sem fecho, faixa `testar_3` (≥ 3 vizinhas), saco atual em todos os níveis. Pormenor em `docs/decisoes.md` 2026-12-01 (tarde).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda (`MROT_AMBIGUA` 1,15 → 1,30 está também em «Precisa de ti»).

## Sessão de 2026-12-01 (4): `docs/prompts/2026-12-01-gui-ajustes.md` (fechado)
- **Feito [V] em Playwright:** grupo escolhido arrasta-se sem «Mover» (gancho `S.onDragClaim` no `board.js`), rodar a meio do arrasto, X do grupo do tamanho da peça e fora dele, barra dos filtros de «Peças» fixa, filtro «Reportadas» com «Fechar»/«Eliminar» e desfazer, desfazer de vários passos com histórico. Pormenor em `docs/decisoes.md` 2026-12-01 (ajustes da GUI).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda.

## Sessão de 2026-12-01 (3): `docs/prompts/2026-12-01-encaixe-rapido-lookahead.md` (fechado)
- **Feito [V] numa cópia:** cartão seguinte calculado em fundo e mostrado no clique (`src/especular.py`, `POST /api/especular`, ranking especulativo reutilizado na escrita); 100/100 cliques ≤ 1 s contra 0/100 (10 pares). Lookahead avaliado e não ligado (não bate a margem). Pormenor em `docs/decisoes.md` 2026-12-01 («Encaixa» mais rápido).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda.

## Sessão de 2026-12-01 (2): `docs/prompts/2026-12-01-nivel-a-testar.md` (fechado)
- **Feito [V] numa cópia:** diagnóstico dos buracos do céu com ≥ 3 vizinhas sem cartão (replay de 65 momentos: só margem e afetação, nenhum defeito), leave-one-out m = 1–4, frase «provavelmente ainda não foi digitalizada» (`fit.absent_hint`), nível «a testar» em 5 faixas fixadas antes (ligadas `testar_2a` e `testar_1a`), afetação por camadas, contador/pausa por faixa, Montar e Diagnóstico. Pormenor em `docs/decisoes.md` 2026-12-01 (nível «a testar»).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda.

## Sessão de 2026-12-01: `docs/prompts/2026-12-01-grupos-entre-soltas.md` (fechado; por commitar, ver o ficheiro da ronda)
- **Feito [V] numa cópia:** propostas fundidas (13, `projects/alpes/grupos_propostos.json`), respostas «Tenho assim» / «Está diferente» / «Não tenho» com desfazer (ações novas no log: `section_dissolved`, `group_proposal_declined`, `group_proposal_restored`), pose por peça (`rot_local`), candidatos por cor, peças já colocadas à mão, cartão de grupo no Montar com o fallback (as peças dos grupos continuam no ranking dos buracos; a vitória de uma converte-se na âncora do grupo, validada), origem «grupo» à parte, ordenação da lista, contagem no diagnóstico do céu. 6c passou (57/57). Pormenor em `docs/decisoes.md` 2026-12-01.
- **Para decidir (técnico):** 6a completo; grupos do legado também no ranking dos buracos; «Está diferente» só uma vez por proposta; ver a lista no fim do ficheiro da ronda.

## Sessão de 2026-11-30 (5): `docs/prompts/2026-11-30-ceu-regra-a.md` (fechado)
- **Feito [V]:** regra (a) (sugestões de 1 vizinha com margem ≥ `margin_min` e custo ≤ `t_abs`, `fit.suggestion_rule`, contador e pausa próprios `fit.rule_counter`, campo `regra` nos eventos do molde), afetação por camadas (alta → 1 vizinha → resto), pose registada no molde (`fit.placed_theta`, P0099); Montar da GUI nova e Diagnóstico. Pormenor em `docs/decisoes.md` 2026-11-30 (céu, regra (a)) e no ficheiro da ronda (números antes/depois numa cópia).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda (rotação ambígua de P0099, GUI antiga, commit bloqueado pelas alterações do Tiago em `projects/alpes`).

## Sessão de 2026-11-30 (4): `docs/prompts/2026-11-30-diagnostico-ceu.md` (fechado; só medição)
- **Medido [V]** (`docs/diagnostico/ceu/DIAGNOSTICO.md`, guiões `tools/diagnostico/ceu/d1130_*.py`, mapas e números em `docs/diagnostico/ceu/d1130/`): premissa do Tiago verdadeira (547 soltas + 18 em grupos com aspeto de céu para 527 vazios; π 0,78); funil dos 527 vazios: 449 sem vizinha, 65 com 1 vizinha, 11 margem baixa, 2 perdidos pela afetação, 0 mostrados; simulação [NT]: regra de hoje +0, 1 vizinha com margem ≥ 1,5 +68, margem ≥ 1,3 +142, top-3 +335 (≈ 1 em 4 errada a 1 vizinha).
- **Defeitos, não corrigidos:** afetação conjunta tira a 1.ª aos «alta» para buracos de 1 vizinha «sem»; P0099 colocada sem pose não conta como vizinha. Testes `tests/test_ceu_afetacao.py` (xfail estrito).
- **Para decidir (técnico):** as correções 1, 3 e 5 do §8 do diagnóstico (afetação, tira de imagem das peças de lotes, pose no molde).

## Sessão de 2026-11-30 (3): `docs/prompts/2026-11-30-f6-passo1.md` (fechado)
- **Feito [V]:** F6 passo 1: a GUI nova abre em `/` (a antiga em `/antiga/`, `/novo/` redireciona; as duas páginas com `Cache-Control: no-cache`); «Ver encaixe» (painel do lugar vazio e Diagnóstico › Buracos, `src/web/novo/encaixe.js`), pares de peças soltas rejeitados no Diagnóstico › Rejeições com «Anular» e desfazer (`GET /api/rejeicoes` → `pares`, `redo_reject` com `{pair}`), copiar/guardar a imagem de uma peça (`src/web/png_core.js`, partilhado com a antiga). Guião único `docs/TESTE_GUI_NOVA.md`. Pormenor em `docs/decisoes.md` 2026-11-30 (F6 passo 1) e no ficheiro da ronda.
- **Fica para o passo 2 (depois do OK do Tiago):** apagar a GUI antiga (`src/web/app.js`, `holes.js`, `pose.js`, `editor.js`, `activity.js`, `queue.js`, `index.html`, `app.css`, a rota `/antiga/` e os testes dela).

## Sessão de 2026-11-30 (2): `docs/prompts/2026-11-30-tempos-rondas.md` (fechado; só investigação: tarefa das ~2 h e tempos das rondas, o Tiago escolheu P1, P2, P5–P8, já escritas como regras no `CLAUDE.md` e nos agentes)

## Sessão de 2026-11-30: `docs/prompts/2026-11-30-f5b-diagnostico.md` (fechado)
- **Feito [V]:** F5 parte 2 da GUI nova: ecrã «Diagnóstico» (`src/web/novo/diagnostico.js`, 7 secções; `GET /api/rejeicoes`, «Anular» com desfazer pela ação nova `redo_reject` do `/api/confirm`), ▲/▼ da fila (também no Diagnóstico › Atividade), «Mudar de saco» (`saco.js`; folha inteira; `GET /api/relot/previsao`, `acao: relot`, inversa por `numbers=`), folhas de montadas/blocos pelo servidor (`POST /api/ingest` `tipo`/`pagina`/`auto_anchor`; igual ao CLI numa cópia). Nenhuma ligação da GUI nova abre `/`. Inventário com a coluna «GUI nova (2026-11-30)» (`docs/gui/redesenho/F0_INVENTARIO.md`). Pormenor em `docs/decisoes.md` 2026-11-30 e no ficheiro da ronda.
- **Fica para a F6 (ou decisão):** pré-visualização do encaixe no tabuleiro, números e filtros dos grupos soltos no Diagnóstico, menu de botão direito «Copiar / Guardar PNG», pares rejeitados na lista (lista no ficheiro da ronda).

## Sessão de 2026-11-29 (5): `docs/prompts/2026-11-29-f5-recorte-pose.md` (fechado)
- **Feito [V]:** F5 parte 1 da GUI nova: «Corrigir recorte» (`src/web/novo/recorte.js`, entradas no painel do lugar, da peça solta e do grupo; a ponte para a GUI antiga saiu), miniaturas vivas (`piece_changed` → `S.pecaV`), «Ajustar posição» em «Mais opções» (`src/web/novo/posicao.js`, ±15°, folgas em números). Motor partilhado com a GUI antiga (`src/web/editor_core.js`, `src/web/pose_core.js`). Recorte com desfazer (`POST /api/pieces/{id}/contorno/repor`). Pormenor em `docs/decisoes.md` 2026-11-29e e no ficheiro da ronda.
- **Fica para a F5 parte 2:** Diagnóstico (selos, áreas, atalhos, a fila inteira, ▲/▼).
- **Para decidir (técnico):** ver a lista no fim do ficheiro da ronda.

## Sessão de 2026-11-29 (4): `docs/prompts/2026-11-29-f3-pecas-importar.md` (fechado)
- **Feito [V]:** F3 da GUI nova: separador «Peças» (`src/pecas.py`, `GET /api/pecas`, `src/web/novo/pecas.js`) e «Importar scan» (`src/web/novo/importar.js`, `proximo_saco` em `GET /api/import_queue`), os dois na largura toda; painel da peça solta (também pela lupa: resolve o bug da P0980, confirmado numa cópia); «Descartar» com «Desfazer» (ação nova no log `piece_undiscarded`, ida e volta = replay de antes). Pormenor em `docs/decisoes.md` 2026-11-29d e no ficheiro da ronda (inventário linha a linha).
- **Fica para a F5:** «Corrigir recorte» ainda abre a interface antiga; ▲/▼ da fila de importação, a fila inteira e a nota dos ficheiros (I7, I8) continuam na interface antiga.
- **Para decidir (técnico):** «Mudar de saco» e importar montado/blocos só no CLI. (A versão das miniaturas fixa por sessão ficou resolvida na F5 parte 1.)

## Sessão de 2026-11-29 (3): `docs/prompts/2026-11-29-grupos-rotacao-inicial.md` (fechado)
- **Feito [V]:** «Pré-visualizar» de um grupo sem lugar provável põe-no deitado: `grupos.lying_rotation` (cordas médias horizontais/verticais na pose de rotação 0) escolhe 0 ou 90; se rodado não cabe, rotação 0; `rodado` continua `false` (`docs/decisoes.md` 2026-11-29c).
- **Medido [V]:** 17 de 29 grupos sem lugar provável saem rodados, 26 de 29 deitados; paridade igual à do 1.º candidato em 18/29; nos grupos fixados (verdade de terreno) a regra acerta 40/47 com ≥ 2 peças (rotação 0: 21/47); nas juntas dos grupos rodados a faixa transparente p95 0,83 → 0,22 mm.
- **Para decidir (técnico):** usar o sentido (90/270) do candidato guardado quando tem a paridade certa (poupa meia volta em parte dos grupos; hoje 90 sempre).

## Sessão de 2026-11-29 (2): `docs/prompts/2026-11-29-grupos-imagem-cantos.md` (fechado)
- **Feito [V]:** a imagem de um grupo solto (`GET /api/grupos/{gid}.png`) desenha-se como o tabuleiro: poses da regra «cantos» numa célula hipotética (`render.register_at`, `grupos.group_placements`) e o ciclo de peças do tabuleiro (`render._draw_jobs` com `alpha=`: passagem de bleed por baixo e prioridade de profundidade). Tabuleiro igual byte a byte (826 sha1, `tools/diagnostico/gui/grupos_png_iguais.py`); commit `b7dd59b`. Regra na URL e na chave da LRU (`grupos.PNG_REGRA`).
- **Achado [V]:** as riscas vinham do desenho, não da pose: a imagem antiga tirava a orla de sombra de cada peça sem a passagem de bleed que a tapa no tabuleiro. A pose por cantos dá as mesmas folgas de cantos que a antiga (a 0,01 mm). Resta uma risca fina em grupos mostrados «de lado» (a célula não é quadrada).
- **Para decidir:** ~~rotação inicial dos grupos sem lugar provável~~ feito na sessão (3); contorno exterior escuro fino (o do tabuleiro).

## Sessão de 2026-11-29: `docs/prompts/2026-11-29-grupos-soltos-correcoes.md` (fechado)
- **Ordem nova das fases (Tiago):** correções dos grupos soltos → F3 → F5 → F6; F4b e F4c para a fase do céu (`docs/gui/redesenho/ESPEC.md` §7).
- **Feito:** itens a–g do feedback de 2026-11-28 (pormenor no ficheiro da ronda e em `docs/decisoes.md` 2026-11-29). Q10 a invertida; linha `oculto` no `mesa.jsonl`; `POST /api/grupos/{gid}/tirar`; `mover` com `repor`.
- **Para decidir (técnico):** ~~a imagem do grupo põe cada peça no centro da célula sem registo pelos cantos~~ feito na sessão (2) acima (a causa era o desenho, não a pose).

## Sessão de 2026-11-28 (2): `docs/prompts/2026-11-28-testar-encaixes.md` (fechado)
- **Feito [V]:** modo «Testar encaixes» na GUI nova (separador «Testar» + menu): conjuntos fixos em `projects/alpes/testes/conjuntos.json` (`medir_pi_1128` 15 lugares, `montanha_15_59` 7 lugares até 10 candidatas, `ceu_1vizinha` por regra, inativo), respostas no log como eventos do molde do buraco com origem `teste` (fora do contador «alta», do `fit.report` e do `track_record`), desfazer e «Mudar resposta», «Ir buscar» por saco, candidatas indisponíveis esbatidas com o motivo; `python -m src.testes --relatorio`.
- **Para decidir (técnico):** ativar `ceu_1vizinha` depois do resultado do céu; propostas de PI_ALTO.md §5.

## Sessão de 2026-11-28: `docs/prompts/2026-11-28-p0395-ceu-pi.md` (fechado)
- **Feito [V]:** `same_as` com desfazer (`same_as_cleared`, `--mesma`/`--mesma-desfazer`, `ff6d724`); P0395 marcada segundo scan de P0021 (`7ba6146`); R0036 fechado (`6910f0e`).
- **Medido [V], sem mudar regras** (`docs/diagnostico/ceu/PI_ALTO.md`): grupos sem lugar sobretudo por margem da imagem < 1,5 (16) e candidatos ocupados (8); montanha (15,59) sem sugestões por 1 vizinha e margens baixas, custos 2× os do céu; π do céu ≈ 0,7 [0,5; 0,9]: o limite é a margem das peças de lotes com 1 vizinha, não a falta de peças.
- **Para decidir (técnico):** propostas 1–8 de PI_ALTO.md §5.

## Sessão de 2026-11-25 (4): `docs/prompts/2026-11-25-reports-grupos-png.md`
- **Feito [V]:** flag vermelha nos reports abertos (peça, grupo, lista; `/api/grupos` com `reports_abertos`/`tem_report`) e seta de voltar no painel do grupo (`503103b`); imagem dos grupos mostrados/movidos: causa `pngsP` preso em `carregarPngs`, corrigida com 2 novas tentativas e erro para o registo (`c66faf6`); Montar aponta para «Grupos soltos» (`001ca99`, capturas `docs/gui/screenshots/2026-11-25/D_*.png`).
- **R0036 / P0395:** o índice do contorno manual lia a faixa do scanner (13,85 mm fora); agora limitado a 2 mm da aresta (`d2e49e9`, `c8272bc`; BBFT 22,0/20,2/21,4/18,2 → BFBT 18,31/18,53/18,23/18,38); `overrides.jsonl` igual byte a byte. P0395 = segundo scan de P0021 em (47,56); `same_as` não aplicado (sem desfazer).
- **Medido:** «abrir + 1.º salto» −0,139 s, IC t [−0,450, +0,172] [F], limite +0,10 s, máquina a abrandar a meio, não repetido; arrasto com 32 grupos: 0 frames > 25 ms [V].
- **Regras novas (CLAUDE.md):** contorno manual do Tiago = verdade de terreno (D5); borda completa 218/218 (D6); Claude pode fechar um report corrigido e verificado (D2).
- **Para decidir:** repetir o critério «abrir + 1.º salto» com a máquina parada. (R0036 e o desfazer do `same_as`: feitos em 2026-11-28.)

## Sessão de 2026-11-25 (3): `docs/prompts/2026-11-25-registo-rede-gui.md` (fechado)
- **Feito [V]** (`13a1d95`): `tests/conftest.py` regista por página `requestfailed`, HTTP >= 400, `pageerror` e `console.error` (Playwright, `Browser.new_page`/`BrowserContext.new_page`) e junta-os ao relatório só de testes que falham (setup, call, teardown); `pytest.ini` com `addopts = -p pytester`; `tests/test_net_log.py` (2 testes, `slow`). Suite 909 passed, 1 skipped.
- **10 corridas de `tests/test_gui*.py` [V]:** 10/10 verdes (316 passed). Nenhuma falha para o registo apanhar; antes eram 7/20. A hipótese do loopback fica [NT]. Na suite completa houve 1 erro de teardown (`test_gui_suspeitas.py::test_suspeitas_block_filter_and_locate`: `net::ERR_NO_BUFFER_SPACE` num recurso carregado, via a lista `errs` da própria fixture; o registo ainda não cobria teardown, corrigido depois) [V que o erro existe, causa [NT]].
- **Para decidir:** ver o ficheiro da ronda (repetir `goto`/reduzir servidores e páginas; não implementado).

## Sessão de 2026-11-25 (2): `docs/prompts/2026-11-25-miniaturas-intermitencias.md` (fechado)
- **Feito [V]** (`831ba65` + docs): miniaturas dos grupos só quando a linha entra na área visível (`IntersectionObserver`); cache do tabuleiro fica em JPEG (perda entre arranques aceite); `Claude outputs/` no `.gitignore`; `CLAUDE.md` com a cache e as miniaturas. Suite 907 passed, 1 skipped.
- **Intermitências [V]:** 20 corridas de `tests/test_gui*.py`: 7 com 1 falha, sempre num teste diferente (`initPointer/initVista is not defined`, `data-ready` a 60 s, `ERR_NO_BUFFER_SPACE`, 1 asserção de layout); `test_phone_layout_panels` não reproduziu [NT]. Causa [NT]; proposta no ficheiro da ronda e em `docs/decisoes.md`.
- **Para decidir:** registar `requestfailed` no `conftest` antes de mexer nos testes?

## Sessão de 2026-11-25 (cache do tabuleiro, P0395, grupos): `docs/prompts/2026-11-25-cache-tabuleiro-grupos.md` (fechado)
- **Cache do tabuleiro corrigida [V]:** o snapshot de `board_60` inclui agora a entrada de `placements.json` (`placement_digest`, `Gui._raster_snapshot`); a relva em falta (57 peças registadas depois de o tabuleiro se compor) volta a desenhar-se. 1.º arranque depois de atualizar recompõe o tabuleiro uma vez (≈ 20 s). `board_60.*` do projeto real apagado e refeito.
- **P0395:** peça inteira no scan [V com imagem], dados não mexidos (`docs/diagnostico/reports/P0395-2026-11-25.png`).
- **Grupos soltos na GUI nova:** «Corrigir recorte» e «Algo está errado» por peça no painel do grupo; miniatura de cada grupo na lista (PNG em fundo, todos os grupos).
- **Para decidir:** miniaturas de todos os grupos ou só dos da lista visível; cache em disco sem recodificar JPEG entre arranques; duas intermitências de GUI (`test_phone_layout_panels`, carregamento do `board.js`).

## Sessão de 2026-11-24 (F4b): `docs/prompts/2026-11-24-f4b-grupos.md` (fechado)
- **Estado da F4:** fechada do lado do código e do desempenho (`001ca99`..`bec3bb5`, mais a F4b `5bd56e5`). Montar aponta para os grupos soltos, abrir sem esperar pelos grupos, `/api/grupos` e os PNG sob `after_detail`.
- **F4b feita [V] (`5bd56e5`, `docs/decisoes.md` 2026-11-24 «F4b»):** (a) grupos com lugar provável (margem ≥ `margin_min`, zona calibrada, válidos) aparecem sozinhos no tabuleiro, derivados no servidor e nunca gravados; só «Mover»/«Rodar»/«Fixar» escrevem no `mesa.jsonl`; (b) a imagem aparece em todos os grupos mostrados, descarregada em fundo, um PNG de cada vez, depois do «pronto» e do 1.º detalhe. «Abrir + 1.º salto» 0,000 s, IC t [−0,077, +0,076] contra `bec3bb5` (limite +0,10) [V]; dados em `docs/diagnostico/gui/abertura-f4b/`.
- **Para saber:** no projeto real de hoje há 0 grupos derivados (4 com posição própria, 28 sem lugar provável servido): (a) só está exercida pelos testes sintéticos; o stress com 32 PNG saiu ruidoso e inconclusivo [NT]. Um grupo derivado cujo candidato fica ocupado desaparece (não fica «sobreposto»).
- **Falta:** o teste físico do Tiago aos grupos fixados (lista abaixo); texto do Montar «N grupos sem lugar: ver na interface completa» (`novo.js`) por corrigir. A suite da F4b correu uma vez sobre a árvore do código (900 passed, 1 skipped).
- **Achado antigo ainda aberto:** cada arranque do servidor re-codifica `render/gui/board_60.jpg` (anterior à F4, backlog).
- **Lista do teste do Tiago:**
  1. no PC, em `/novo/`: grupos com lugar provável já no tabuleiro; «Grupos soltos» → «Mostrar no tabuleiro» → Ctrl+arrastar e «Mover» … «Feito» → «Rodar» → recarregar (a posição fica);
  2. fixar fisicamente ≥ 3 grupos, um deles de 1 peça: «Fixar aqui» → confirmar na mesa; ver o progresso subir e as gémeas aparecerem; num grupo com aviso âmbar, ver se a rotação está mesmo errada;
  3. «Tirar o grupo inteiro do lugar» (fica onde estava) e o desfazer (faixa e Ctrl+Z) de mover, rodar, fixar e soltar;
  4. no iPhone: «Mover» com um dedo até «Feito», a lista e o painel do grupo a 390 px; [NT] Firefox/Safari, pinça com um dedo sobre o grupo.

## Sessão de 2026-11-23/24 (F4, abertura): `docs/prompts/2026-11-23-f4-abertura.md` (fechado)
- Resumo: `/api/grupos` e os PNG sob `after_detail`; «abrir + 1.º salto» −0,061 s [−0,171, +0,050] contra `cc68ad4` [V] (`docs/diagnostico/gui/abertura-f4/`); regra «todas as fases medem a abertura» em `docs/decisoes.md` (2026-11-24).

## Sessão de 2026-11-19 (F4, B5): medição e fecho (critérios 11–15) — `docs/prompts/2026-11-19-f4-b5-medicao.md` (fechado)
- **Critérios [V]** (cópia de `projects/alpes`, contra `cc68ad4`; números em `docs/decisoes.md` «F4 B5»):
  - 11: 10 «Mover» com 32 grupos mostrados, iguais byte a byte (log, `placements.json`, `render_version()`, `board.jpg`, regiões), e iguais ao `cc68ad4` sem grupos (`tools/diagnostico/gui/f4_iguais.py`);
  - 12: «perto» −0,011 s (IC t [−0,034, +0,012], bootstrap [−0,030, +0,008]); «1.º salto» −0,82 s (IC t [−1,11, −0,52]) (`pa_pares.py` + `f4_ic.py`);
  - 13: mover 23 ms, fixar 1,25 s (medianas; máx. 2,28 s); 14: máx. 16,8 ms, 0 frames > 25 ms; 15: PNG 0,477 s, +47,6 MB (alvos 0,5 s / 50 MB: pouca folga).

## Sessão de 2026-11-19 (F4, B4 etapas 2 e 3 de 3): mover, rodar, fixar e soltar na GUI nova
- **Feito:** Ctrl+arrastar e «Mover» … «Feito» (rato e toque), «Rodar» ±90, desfazer (faixa e Ctrl+Z), «Fixar aqui» com confirmação de um clique e o aviso âmbar («Esta peça diz outra rotação», «Desfazer» = `unanchor`), soltar = «Tirar o grupo inteiro do lugar» (Q10 a), correções M1–M4 e B1–B2 da revisão. `src/web/novo/grupos.js`, `tests/test_gui_novo_f4.py` (40). Commits `5a8c598`, `99d6c9c` e o da etapa 3. Decisões em `docs/decisoes.md` (2026-11-19). Capturas `docs/gui/screenshots/redesenho/F4_depois_*`. Ficheiro do prompt: `docs/prompts/2026-11-18-f4-b4-gui-grupos.md` (fechado).
- **Medido [V]:** critério 14 (60 passos, 32 grupos mostrados, cópia de `projects/alpes`, Chromium headless): máx. 16,8 ms, p95 16,7–16,8 ms, 0 frames > 25 ms.
- **B4 fechado** (2026-11-19): etapas 1–3 e as correções das revisões (M1–M5, A1, A1b, B1–B3, M3/M4 do implementer em `689c75a`); testes `tests/test_gui_novo_f4.py` (53). Decisão do Tiago M2 (âmbar com outro traço) em `docs/decisoes.md`.
- **Falta (B5):** critérios 11–13 e 15 com o guião de desempenho e o de igualdade byte a byte, o fecho dos documentos (ESPEC §7 se for preciso) e o OK do Tiago (PC e iPhone, fixar fisicamente ≥ 3 grupos, incluindo um de 1 peça). [NT] Firefox/Safari, pinça com um dedo sobre o grupo.
- **Para decidir/anotar:** o painel da peça (F2) mostra o `P####` (`#p-pid`), contra a ESPEC §6.

## Sessão de 2026-11-18 (F4, B4 etapa 1 de 3): desenho e lista dos grupos soltos na GUI nova
- **Feito:** `src/web/novo/grupos.js` (novo), camada `#lyr-grupos`, comutador «Peça a peça · N | Grupos soltos · N», lista com «Mostrar no tabuleiro», painel do grupo, lugar provável a tracejado, «N em grupos soltos», legenda, vazio, `sobreposto` visível, SSE `grupos_changed`; ponto 1 do Tiago no servidor (lugar provável só em zonas com `dE_p90`); `tests/test_gui_novo_f4.py` (13). Decisões 1–3 do Tiago, C1 e C2 e as minhas em `docs/decisoes.md` («F4 B4»). Ficheiro do prompt do B2b criado (reconstrução) em `docs/prompts/2026-11-18-f4-b2b-rotacao-lugar-provavel.md`.
- **Falta (etapas 2 e 3):** Ctrl+arrastar, «Mover» … «Feito», «Rodar», «Fixar» com o aviso âmbar, «Tirar o grupo inteiro do lugar», desfazer; a etapa 2 começa pela C1 (implementer, `src/mesa.py` e `src/server.py`).

## Sessão de 2026-11-18 (F4, B2½ + B2b): correções do diagnóstico da rotação
- **B2½ (diagnóstico, `docs/diagnostico/gui/F4_ROTACAO.md`, `tools/diagnostico/gui/f4_rotacao.py`):**
  - o «Fixar» e as Suspeitas usavam a mesma nota com entradas diferentes: re-scans (P0615), sem vizinhas do grupo, sem «explicada»;
  - o `lugar_provavel` era servido sem validade: 8 dos 10 candidatos 1 com vizinhas estão em células ocupadas; G0095 e G0096 estão sobre P1064.
- **B2b feito (decisões 1–3 do Tiago, `docs/decisoes.md` «F4 B2b»):**
  - `consistency.grade_at` é o único critério de orientação, chamado pelo `evaluate` e pelo «Fixar»;
  - o «Fixar» só avalia os membros que põe no tabuleiro, as vizinhas do grupo contam, uma posição inválida é recusada antes, e o aviso nomeia a peça;
  - `likely_place` só aceita candidatos válidos que a forma não contradiz, com a margem recalculada; nenhum lugar com um membro impossível em todas as rotações.
  - Testes `tests/test_grupos_criterio.py` (15, os 15 falhavam antes).
- **Medido numa cópia** [V]:
  - Suspeitas 18 = 18, item a item;
  - o `evaluate` antigo e o novo dão o mesmo em 5 tabuleiros perturbados;
  - lugares prováveis 6 → 4, e 5 com os candidatos recalculados (`tools/diagnostico/gui/f4_lugar.py`; todos `sem_vizinhas`).
- **Para o Tiago [NT]:**
  - as peças do legado não têm saco, por isso o aviso diz «Peça P####»;
  - recalcular de vez os candidatos dos grupos soltos no projeto real é uma escrita no log (`section_candidates_updated`), e não foi feito.
- **Backlog:** regra «é um re-scan» (n = 1); `anchor_section` põe um re-scan `same_as` numa célula livre (0 casos hoje).
- **Próximo passo:** o **B4 da F4** (GUI).

## Sessão de 2026-11-18 (F4, B2): `docs/prompts/2026-11-18-f4-b2-grupos.md` (fechado)
- **Feito (2 commits, `bf4aa8d` + o seguinte):** `src/grupos.py` (novo, puro), `log_sig` e `rodado` em `src/mesa.py`, `GET /api/grupos`, `POST /api/grupos/{gid}/mostrar|mover|fixar`, `GET /api/grupos/{gid}.png?rot=`, SSE `grupos_changed`, `fora_da_fila.grupos_soltos` em `/api/montar`. Soltar continua a ser o `unanchor` do `/api/confirm` (o grupo fica onde foi fixado, Q10 a). Nada em `src/web/`.
- **Regras (Tiago 1–3 + C1–C3 do orientador, `docs/decisoes.md` 2026-11-18 «F4 B2»):** `rot_fonte` decidido pelo servidor (linhas `rodado` do `mesa.jsonl` desde a última fixação/soltura); a verificação da rotação é peça a peça, só peças com vizinha montada fora do grupo, antes de gravar a âncora; vizinhas que discordam dão sempre `a_confirmar`; fixar recusa (409) um grupo não mostrado ou `sobreposto`; `log_sig` acaba com o passo manual de apagar o `mesa.jsonl` depois de reconstruir o log.
- **Medido numa cópia de `projects/alpes`** [V]: `mover` mediana 5,8 ms; `fixar` mediana 1,30 s (máx. 1,84 s); PNG do grupo de 8 peças a frio mediana 0,38 s, +43,5 MB de pico; verificação peça a peça 0,2 ms–0,26 s. Na própria âncora das 66 secções fixadas a verificação dá 59 confirmam / 5 inconclusivas / 2 discordam (P0343, falso alarme conhecido; P0615 no bloco G0051).
- **Para o Tiago ver [NT]:** nos candidatos 1 dos grupos soltos, 9 dos 10 com vizinhas montadas «discordam» da rotação (candidatos de 2026-11-02; podem estar desatualizados). Não há GUI ainda: o B4 desenha isto.
- **Próximo passo:** o **B4 da F4** (GUI nova, helper revisto pelo implementer nos gestos; `F4_PLANO.md` §5).

## Sessão de 2026-11-18 (F4, B1): posição livre dos grupos soltos em `mesa.jsonl`
- **Feito:** `src/mesa.py` (novo) e `tests/test_mesa.py` (16 testes; os 16 falhavam antes do código). Sem servidor, sem GUI, sem `src/state.py` nem `ACTIONS`. Decisões do implementer em `docs/decisoes.md` (2026-11-18, «F4 B1: `mesa.jsonl`»).
- **API:** `write_position(project, gid, l0, c0, rot, *, wlock, mirror=False, shown=None)` (valida e acrescenta; recusa com `{error, motivo, celula}`; o chamador tem o `wlock`), `read_positions(project) -> (posições, aviso por motivo)`, `effective_position` (linha → última fixação → None), `effective_positions`, `check_position`, `footprint`, `is_loose`, `last_anchor_index` (índice incremental em cache por caminho do log).
- **Medido numa cópia de `projects/alpes`** [V]: índice a frio 4,9 ms, quente 0,13 ms (contra 20 ms de `read_log`); `read_positions` 0,65 ms com os 32 grupos mostrados; `write_position` 1,4 ms; `check_invariants` limpo.
- **Próximo passo:** o B2 da F4 (feito, acima).

## Sessão de 2026-11-18 (F3½): `docs/prompts/2026-11-18-f3meio-pose-manual.md` (fechado)
- **Regra nova (decisão do Tiago):** uma pose manual nunca esconde as suspeitas de orientação; a peça é avaliada com o `k` da pose manual. `consistency.evaluate` perdeu `incluir_pose_manual`; só o falso alarme (assinatura com a pose manual) cala uma suspeita. Substitui a regra das 45° (Q11 a da F4, item 2 do backlog de 2026-11-16). `docs/decisoes.md` (2026-11-18, F3½).
- **Medido numa cópia** (`tools/diagnostico/reports/f3meio_pose_manual.py`) [V]: Suspeitas 18 = 18 (nenhuma nova); P0833 com a âncora antiga (rot 180) + pose +3° fica `melhor_rotacao` −90°; com a âncora certa, +5° nada e +90° sinalizada.
- **Backlog:** P0147 tem a rotação automática errada (Δθ 90,1°) tapada pela pose manual; se a pose for limpa, a rotação errada volta. Corrigir a origem numa ronda futura.
- **Próximo passo:** o B1 da F4 (feito, acima).

## Sessão de 2026-11-18 (F2f): `docs/prompts/2026-11-18-f2f-sugestoes-sempre.md` (fechado)
- **OK do Tiago da F1b à F2e** (ESPEC §7, `docs/decisoes.md`). Ronda **F2f**: as sugestões aparecem sempre no tabuleiro [V em Chromium headless; telemóvel real [NT]].
  - Alvos de todas as entradas da fila desenhados, também com outro lugar selecionado ou o painel aberto; atual forte com rótulo, outros ténues sem rótulo, escondidos com a célula < 16 px no ecrã (limiar escolhido por mim: 14,7 px no tabuleiro inteiro a 1366); tocar num ténue à vista escolhe o cartão (regra de hoje de `S.onBoardTap`, mantida).
  - Seleção de um lugar: branco tracejado com véu, distinto do âmbar. Testes `tests/test_gui_novo_f2f.py` (7; 5 falhavam antes); testes existentes alterados: nenhum; suite 723 passed, 1 skipped. Capturas `F2f_*`; desempenho com 60 cartões: 0 frames perdidos num arrasto.
- **O Tiago vê [NT]:** o aspeto com uma fila real de dezenas de cartões e o limiar de 16 px (se prefere 12, é a constante `FRACO_MIN_PX` em `src/web/novo/novo.js`).

## Sessão de 2026-11-18: `docs/prompts/2026-11-18-correcao-toque-multidedo.md` (fechado)
- **Toque multi-dedo no iPhone [V em Chromium com toque real CDP; iPhone [NT]]:** (a) vinha da F2e (2.º dedo não cancelava o toque pendente), (b) é anterior (`f8151d3`: dedo que fica no mapa de ponteiros). Corrigido em `src/web/board.js`; testes `tests/test_gui_novo_toque.py`; causas e decisões em `docs/decisoes.md` (2026-11-18).
- **O Tiago confirma no iPhone [NT]:** pinça sem aproximar, arrasto e toque depois da pinça, toque duplo. Os `erro_cliente` de 2026-11-18 eram só do Brave (`window.ethereum`).

## Última sessão (2026-11-17): `docs/prompts/2026-11-17-f2e-toque-duplo-transicoes.md` (fechado)
- **F2e [V em Chromium headless com toque emulado; iPhone real [NT]]:** transições de ≈ 180 ms (menu e painéis), «Fechar» com ícone X,
  toque duplo no tabuleiro (só touch: o simples espera 250 ms, o duplo aproxima 2×, limite ⅓ do ecrã), «Ver lugar» com a sugestão do
  cartão ao lado da arte e «Voltar ao cartão». Regras e «decisões minhas» em `docs/decisoes.md` (2026-11-17); capturas em
  `docs/gui/screenshots/redesenho/F2e_{antes,depois}_*` (`tools/gui/f2e_capturas.py`); testes `tests/test_gui_novo_f2e.py`.
- **O que o Tiago tem de ver [NT]:** o toque duplo no iPhone (se o WebKit ainda faz zoom da página), a sensação dos 180 ms e a
  espera de 250 ms no toque simples.
- **Renomeação:** a ronda de 2026-11-16 chama-se agora **F2d** (documentos); o código, `tests/test_gui_novo_f2c.py` e as capturas `F2c_*` da 2.ª ronda mantêm o nome antigo.

## Sessão anterior (2026-11-16): `docs/prompts/2026-11-16-teste-gui-p0833-f2d.md` (fechado)
- **P0833 (8,2) [V, físico]:** rodada 90° anti-horário pela âncora (`--unanchor G0068`, depois `--anchor G0068 8 2 --rot 90`), aplicado e confirmado pelo Tiago.
  - Origem: uma secção de uma só peça ancorada com confiança `alta` e a rotação decidida pela imagem do céu; a pose manual de 2026-11-07 escondia a suspeita.
  - Diagnóstico: `docs/diagnostico/reports/P0833-2026-11-16.md`.
  - R0035 fechado com nota. Os contornos manuais de hoje ficam: cortam a sombra.
  - O Tiago vai afinar à mão a pose de P0833.
- **P0343 (5,20):** confirmada certa pelo Tiago; falso alarme registado. Hoje: 0 suspeitas de orientação, 18 de recorte, 0 reports abertos.
- **F2d (`cbb189b`, antes «F2c, 2.ª ronda»):**
  - alvo do cartão atual: centra o lugar e faz piscar o «localizar»; «Ver lugar» abre o painel do lugar;
  - menu de três barras como separador;
  - grupo «Procurar» com Peça | Lugar;
  - rótulo do alvo escondido abaixo de 9 px de texto (a 390 px só aparece ao aproximar);
  - erros do browser vão para o registo de atividade (`erro_cliente`).
  Regras e «decisões minhas» em `docs/decisoes.md`; capturas em `F2c_{antes,depois}_*`.
- **O que o Tiago tem de ver [NT]:** a F2d no PC e no telemóvel. O rótulo a 390 px, «Ver lugar» e o menu a fechar por «Fechar»/Esc.
- **Backlog por decidir** (`docs/decisoes.md`, 2026-11-16):
  - a pose manual só para ajustes até ±15°; rotações maiores com «Rodar a peça 90°» pela âncora;
  - uma pose manual só esconde a suspeita abaixo de 45° face à âncora (substituído pela F3½ de 2026-11-18: nunca esconde);
  - uma secção de uma só peça só `alta` com a rotação confirmada pelas vizinhas;
  - o «Editar posicionamento» na F5: sem contornos por omissão, «Mostrar contornos» desligado (proposta minha, a confirmar na maquete), folgas como números.
- **Por gravar no git:** as alterações do Tiago em `projects/alpes` (log, overrides, secção G0068, reports).
- **Flake por provar:** `test_gui_novo_p0.py::…localizar_blinks…[fora]` falhou uma vez sob carga.
- **Próximo passo:** o Tiago testa a F2e; depois a **F4** (grupos soltos), com plano em `/plan`.

## Sessão anterior (2026-11-16): `docs/prompts/2026-11-16-pa-detalhe.md` (fechado)
- **Critério 3 fechado [V]** (`docs/diagnostico/gui/DETALHE.md` §13.10): 10 pares `8668365 | novo` (cada um na sua
  cópia completada): «perto» 2,24 → **0,28 s** (alvo 1,2; 10/10 remendados); próximo cartão +0,02 s (IC [−0,02, +0,09],
  alvo ≤ +0,25); POST «perto» −0,14 s; salto a frio no browser −0,05 s; `srv_frio_relva_s` 1,07 → 1,02 s; memória
  +52 MB. Nenhuma paragem.
- **Passo 0 [V]:** cada pedido em separado no «perto» (normal 0,73 s nesta sessão): só `/api/board` retido 0,66, só
  `/api/ghosts` 0,51, só `/api/montar` 0,43, os três 0,33; (a) browser (board + ghosts, ≤ 1 s) 0,37; (b) servidor (os
  três cedem, ≤ 1 s) 0,25. Próximo cartão hoje 1,77 s (quase todo o POST). **Escolha pela regra: (b)**, melhor 0,12 s
  > 0,1 s.
- **Bloco 1 (`a655066`) [V]:** só `src/server.py`: `Gui.priority` (registado num middleware ASGI, `DetailFirst`, à
  chegada do pedido de detalhe) e `Gui.after_detail` no início de `/api/board`, `/api/ghosts`, `/api/montar`, espera
  ≤ `DETALHE_ESPERA_S` = 1,0 s; 409/500 soltam logo; nenhum bloqueio de escrita; `/api/status.espera_detalhe`. Nada no
  browser (cobre as duas GUIs; a GUI antiga só tem o teste). 12 testes novos (11 falhavam antes, vários só por falta
  dos nomes novos), suite 660 passed, 1 skipped, `test_concorrencia` 20/20; testes existentes alterados: nenhum.
- **Fase de desempenho FECHADA (decisão do Tiago, 2026-11-16; DETALHE §11.13, `docs/decisoes.md`):** critérios 3, 4 e 5 [V];
  1 (1.º salto, ≈ 4–6 s conforme a máquina) e 2 (salto a frio 2,19 s contra 2 s) aceites como estão. Sem mais rondas.
- **Próximo passo:** o Tiago testa a GUI nova (`/novo/`; OK pendente da F1b à F2b). Depois, a **F4** (grupos soltos no
  tabuleiro), com plano em `/plan`.

## Sessão anterior (2026-11-15/16): `docs/prompts/2026-11-15-pb-correcao.md` (fechado)
- (O 1.º salto ficou aceite, fase fechada: ver topo.)
- **Regra de registo [V] (DETALHE §13.9, `docs/decisoes.md`):** «sem imagem» (`render.REGISTER_IMAGE = False`): nas 70
  juntas das 24 peças que a imagem movia, |gap| mediana 0,202 / p95 0,499 mm sem imagem contra 0,250 / 0,641 com. A
  regra entra na chave da entrada (`['regra', 'cantos']`) e é a mesma em todos os caminhos (as escritas da GUI usavam
  a imagem). Das 79 entradas antigas nenhuma tinha a imagem aceite.
- **Leitores [V]:** completar as 699 entradas não muda nenhuma proposta, suspeita, buraco nem «verificar»; só 3 textos
  `pose_reason` («registo (cantos, sem imagem)» → «registo»).
- **Bloco 1 (`6c66217`) [V]:** o servidor completa as entradas em falta no arranque, em fundo (depois dos fantasmas; o
  ranking dos buracos começa no fim dele), cede à GUI, commit sob o bloqueio de escrita com chave e `entry_token`
  verificados, grava o ficheiro **uma vez**; `rebuild_piece`/`rebuild_stale` voltam a registar as colocadas; aviso no
  arranque, `/api/status.placements`, `stale_assets.placements_em_falta`. Testes novos `tests/test_placements_completo.py`:
  8 falhavam, 1 passava (o contorno pela GUI já re-registava), 9/9 depois. Composição do tabuleiro igual byte a byte
  (tabuleiro inteiro e céu/relva a ppc 100). Preenchimento 5,2 s no arranque (3,3 s sozinho); **sem recomposição do
  tabuleiro** (a cache do disco recebe o `pl_mtime` novo); o 2.º arranque não preenche nem grava nada.
- **Na sessão do preenchimento** (uma vez): o 1.º salto foi 6,4–7,7 s e o 1.º «perto» recompõe a região inteira
  (`muitas_pecas`, 2,1–2,3 s), porque a região guardada antes do preenchimento tinha as peças «na hora».
- **10 pares `8668365 | novo` [V salvo o «perto»]:** «perto» 2,64 → **1,21 s [F, alvo 1,2]** (10/10 remendados);
  «longe» 0,38 s; POST «perto» −0,29 s; salto a frio −0,08 s (browser) e `srv_frio_relva_s` 1,48 → 1,41 s; memória
  +71 MB. Viés: na cópia completada o `8668365` aceita 0 entradas (chave com a regra) e regista as 699 na hora.
  **Paragem** (não se afinou): decomposição em §13.9, `_piece_jobs` 1,21 → 0,24 s; o resto é a disputa com os três
  pedidos paralelos (sem eles 0,38 s).
- **Para o Tiago:** ao arrancar o servidor em `projects/alpes` com este código, o 1.º arranque mostra o aviso «699
  peças colocadas sem registo… a completar em fundo» e completa-as em segundos; os seguintes não.

## Sessão anterior (2026-11-15): `docs/prompts/2026-11-15-perto-remendo.md` (fechado)
- **Próximo item: o 1.º salto** (critério 1, ≈ 5,6–6,1 s contra o alvo de 4 s). Fica inconclusivo por decisão do Tiago
  (§13.6: +0,36 s, IC [−0,14, +0,65]; nestes 10 pares +0,04 s, IC [−0,38, +0,35]) e passa a item próprio.
- **P-b diagnosticada (§13.8, `docs/prompts/2026-11-15-pb-placements.md`):** 620/699 peças sem entrada em `placements.json` (ficheiro ignorado desde `a249ad6` e nunca refeito + contornos gravados tiram a entrada); corrigir dá −0,3/−0,4 s, mas no 1.º salto `_piece_jobs` (4,2–4,6 s) é sobretudo a `ReadyCache` fria, não o registo (0,47 s): é aí que o item do 1.º salto deve começar. Correção A/B à espera do Tiago.
- **Passo 0 [V] (DETALHE §13.7):** os pedidos que o browser faz no `board_changed` (`/api/board`, `/api/ghosts`,
  `/api/montar`) custam ≈ 1,2 s ao «perto» (2,65 → 1,44 s, atrasando-os no lançador), sobretudo pela disputa do GIL no
  código Python da composição (registo na hora de 88 de 117 peças: 1,00 → 0,07 s). Fora da composição, os 0,2 s são o
  `_region_sig`. **Propostas, não implementadas, à espera do Tiago:** P-a (pedir esses três só depois do detalhe, ou
  fazê-los ceder ao detalhe; «perto» medido 0,44 s com o remendo), P-b (porque é que 88 peças não têm registo válido),
  P-c (memorizar a assinatura por peça).
- **Bloco 1 (`b7a88cf`), remendo [V em testes e na cópia real; critério 3 «perto» F]:** a região em cache redesenha só a zona das
  peças que mudaram (`render.compose_patch`, `PatchCache` 128 MB). Igual byte a byte em 8 casos sintéticos, no esforço e
  em 12 escritas na cópia real (0 diferenças). 10 pares: «perto» 2,51 → **1,60 s [F, alvo 1,2]**, 0/10 caíram na
  composição inteira; «longe» 0,27 s [V]; memória +99 MB [V]; **POST «perto» +0,12 s e salto a frio no browser +0,17 s
  com IC que não exclui +0,25 s [F]** (por HTTP +0,09 s, IC exclui). Paragem: não se afinou; decomposição nova em §13.7
  (o redesenho custa 0,07 s; o resto é `_piece_jobs` a disputar o GIL e a assinatura).
- **Bloco 2 (`1ba4b19`) [V em testes]:** `rank_all` só publica sem escrita pelo meio (senão recalcula; lista anterior marcada
  `desatualizada`); «verificar» repete e, sem resultado anterior, devolve «não verificado» e o browser pede outra vez
  (500 ms, até 3 vezes). 8 testes novos falhavam antes, 9/9 depois.
- **À espera do Tiago:** P-a / P-b / P-c; aceitar ou não o custo do remendo no salto a frio (+0,05–0,17 s) e no POST
  «perto».

## Sessão anterior (2026-11-15): `docs/prompts/2026-11-15-desempenho.md` (fechado)
- **Estado:** fase de desempenho do plano aprovado (`docs/diagnostico/gui/DETALHE.md` §11). Em `main`:
  - `64ac6e8` **P0 + P1**: a vista do Montar só segue o cartão por ação; «localizar» pisca quando o cartão muda sozinho;
    salto durante um arrasto espera pelo fim; portão no teste da fila; `gui.stop()` por fixture `autouse`; P1a, P1b.
  - `aae3a9d` **P0b** (A1–A4 + B): POST de um «Encaixa» 5,3–7,4 → 0,6–1,8 s; saídas iguais antes/depois; as suspeitas
    chegam depois da resposta.
  - `2d34c19` **parte 1**: formas por folha, lados em `render/fit/sides.npz`, chave das tiras pelo recorte, ranking ao
    arrancar; ranking a frio 33–46 → ≈ 5 s (41,8 s só no 1.º arranque depois de atualizar).
  - `3d616c3` **E**: peças prontas a desenhar (`ReadyCache`, 600 MB, pré-aquecimento); composição igual byte a byte;
    região quente 2,3–2,8 → 0,7–0,8 s.
  - `983ae98` **(b) alargada**: o trabalho de fundo (ranking, suspeitas, pré-aquecimento) cede enquanto há uma região de
    detalhe ou um «verificar» em curso; resultado igual (`tests/test_ceder.py`); 1.º «verificar» 0,21 s.
- **C PARADO, não fundido** (ramo `wip/desempenho-c`, `043435c`): as duas condições dos mosaicos confirmadas (colagens = 0
  px; motor independente, saídas iguais), mas a mudança contra a grelha de hoje na relva (24–38 % dos píxeis, até
  33–55 níveis; invisível à vista) excede o que o Tiago aceitou (≤ 5 níveis em ≤ 0,06 %), e com C os critérios 1 e 2
  pioram (7,2–7,7 s; 4,2 s). **Decisão do Tiago:** aceitar a mudança / outro limite, ou deixar C (§11.10).
- **Critérios em `main` (§11.11):** 1 (1.º salto) 3,76–4,41 s [F numa corrida], 2 (salto a frio no browser) 2,15–2,28 s
  [F], 3 (detalhe depois de um «Encaixa») 3,3–3,4 / 2,7 s [F; o encadeamento de recarga do browser fica ≈ 2,4 s mesmo
  com C], 4 0,21 s [V], 5 1,1 GB [V], POST [V].
- **No arranque as sugestões «pelo encaixe» chegam ≈ 3 s mais tarde** (6 s depois do «pronto»), porque o ranking cede
  ao 1.º salto; depois de uma escrita, iguais.
- **Medições:** `docs/diagnostico/gui/dados/r4_*.json`; guião `tools/diagnostico/gui/desempenho.py` (`--repo`, `--so
  a|b|p|q|r`, ouvinte SSE). As medições depois da parte 1 usam uma base com `sides.npz` (o estado depois do 1.º arranque).
- **Capturas:** `docs/diagnostico/gui/capturas/desempenho_{ceu,relva}_{antes,depois_E_b,depois_C}.jpg` (antes = depois de
  E + (b), byte a byte).
- **Ramos (2026-11-15, Tiago):** C fica fora (etiqueta `archive/desempenho-c`); `teste-a`/`teste-b`/`teste-b3` →
  etiquetas `archive/…`; `wip/desempenho-parte1` apagado. Só resta `main` (`docs/decisoes.md`).
- **Critério 3 e seqlock (2026-11-15, DETALHE §13):**
  - O seqlock das suspeitas está feito (sem bloqueio de escrita à 3.ª falha).
  - A chave das regiões passou a ser o conteúdo e o detalhe pede-se logo depois do SSE.
  - Em 5 pares alternados: «longe» 3,94 → 0,28 s [V]; «perto» 4,83 → 2,74 s [F]; os critérios 1 e 2 e o POST ficam
    iguais dentro do ruído.
  - O passo 0 mostrou que os 1,85 s eram a máquina, não o código; daqui em diante só se mede em pares alternados.
- **À espera do Tiago:** (1) corrigir o «verificar» e o `rank_all`, que no cenário «mover» devolvem estados que nunca
  existiram (§13.5); (2) o remendo das células alteradas para o «perto» (§13.4).

## Sessão anterior (2026-11-14): `docs/prompts/2026-11-14-f2c-correcoes-uso-real.md` (fechado)
- **Saco 9 · nº 89 em 1 · 29 encaixa fisicamente [V, Tiago]:** primeiro caso real de «pôr à mão»; a borda está completa (218/218).
- **Arranque [V em testes]:** `status.preparacao` + SSE `prepare_progress`; as duas GUIs mostram «A refazer imagens: folha n de N»
  (a nova também na barra do topo); `Gui.state` é `a_preparar` desde o 1.º instante. «A preparar sugestões…» na 1.ª vez.
- **Aviso vermelho [V + NT]:** a faixa «Ligação perdida» nunca aparece com o servidor vivo mas ocupado (teste). Reproduzido o
  texto que o Tiago leu: `core.js` velho em cache + `app.js` novo = «watchConnection is not defined». Correção:
  `Cache-Control: no-cache` nos ficheiros da página e `watchConnection` opcional. [NT] não sei qual dos dois ele viu; quem
  tiver o `core.js` velho precisa de um Ctrl+F5 uma vez.
- **Borda [V]:** `missing_border_cells()` = [] (não era defeito); o menu diz «Não falta nenhuma peça de borda.» O botão só existe na nova.
- **Lupa [V em testes; NT com o Tiago]:** dois botões «Peça» / «Posição», uma caixa que desliza (160 ms, desligada com
  `prefers-reduced-motion`), formatos «1,29 1 29 1.29 1-29» e «9 89 9/89 9,89 P1422», mensagens na própria caixa, último
  modo guardado (`novo-lupa-modo`; «/» abre-o). Destaque animado do resultado no tabuleiro até ao próximo toque.
- **Ctrl+C [V]:** uma linha, «Servidor parado.», código 0 (o uvicorn re-levantava o sinal → traceback).
- **Testes:** novo `tests/test_gui_f2c.py` (8), 2 em `tests/test_server_shutdown.py`, lupa reescrita em `tests/test_gui_novo_f2b.py`,
  helpers `_buscar_*` em `tests/test_gui_novo.py`. **Capturas:** `docs/gui/screenshots/F2c_*` (`tools/gui/f2c_capturas.py`).
- **Por ver pelo Tiago:** lupa e destaque no PC e no telemóvel; Ctrl+C no terminal dele; o arranque com ativos por refazer.

## Sessão anterior (2026-11-14): `docs/prompts/2026-11-14-f2b-correcoes-teste-tiago.md` (fechado)
- Lupa de separadores (substituída na F2c), `Gui.begin_shutdown` + `timeout_graceful_shutdown` 3 s, `Last-Event-ID` limitado a
  `gui.seq`, faixa «Ligação perdida» (`watchConnection`), lista `alta` mantida durante o recálculo (`_holes_prev`),
  indicador «A gravar…» / «A atualizar sugestões…». A reconsulta incremental registada em `estado-e-plano.md` não se reproduziu [NT].

## Sessão anterior (2026-11-14): `docs/prompts/2026-11-14-f2-passo0-painel-por-tirar.md` (fechado)
- **Passo 0a [V] (`6345154`, DETALHE.md §8.1):** com o servidor parado o intervalo de 0,5 ms não piora a composição
  sozinha (3 + 3 corridas: médias +6,6 a +9,3 %, medianas +1,0 a +5,8 %; 4 de controlo iguais). A diferença
  ronda 1 / ronda 2 é a forma de medir (o protocolo da ronda 2 sobrepunha o ranking dos buracos: 4,6–7,8 s).
- **Passo 0b [V] (DETALHE.md §8.2):** auditoria do que a composição e o «verificar» leem fora dos bloqueios; teste de
  esforço `tests/test_concorrencia.py` (HEAD de então: 21 em 22 corridas falhavam; agora 20/20). Corrigido: escritas
  atómicas (`state.write_atomic`), apagar e ler com repetição no Windows (`remove_file`, `read_retry`), célula lida uma
  vez na composição, geração da forma em cache, caches com (log, mtime de `placements.json`). Um 404 de `render/clean`
  visto 2× na HEAD antiga ficou sem origem encontrada (não voltou em 30 corridas instrumentadas).
- **F2 [V em testes; NT com o Tiago]** (decisões c e g em `docs/decisoes.md` e ESPEC §7):
  - tocar no tabuleiro: painel da peça (folha com a peça marcada, saco, nº, linha · coluna, P#### pequeno, «Tirar do
    lugar», «Corrigir recorte» → `/?peca=P####&contorno=1` na GUI antiga, «Algo está errado»), do lugar vazio (arte,
    sugestão, «Pôr uma peça aqui», «Já tem peça…») e do lugar marcado por ti; o 2.º toque no alvo do cartão atual abre o
    painel do lugar;
  - «Pôr uma peça à mão»: saco e nº (ou a grelha das soltas do saco), «Rodar», 3 verificações em palavras que não
    bloqueiam (`POST /api/cell/{l}/{c}/verificar`, sem bloqueio de escrita); grava `place` com uma vizinha colocada, senão
    «por confirmar» (decisão g);
  - par: desfazer «Encaixa» e «Tirar do lugar» desfazem só o que essa colocação fez (decisão c; ação nova
    `pair_unconfirmed`);
  - desfazer global de um nível (faixa + Ctrl+Z) para todas as ações dos painéis; «Ainda sem peças ao lado»;
  - «⋯ › Definições (cor das peças)»: brilho e saturação só no browser, inicial 0,92; também no tabuleiro (medido: 0
    frames perdidos, DETALHE.md §9.2).
- **Guião da borda, passos 1–7 numa cópia [V no programa]:** Saco 9 · nº 89 em 1 · 29 dá lado liso, forma e imagem com 3
  traços numa rotação (−171°) e falhas nas outras 3; pôr, tirar, desfazer e recarregar como no plano. «verificar» 0,6 s a
  frio, 3,2–4,5 s durante o ranking a frio, ≤ 0,05 s a quente (DETALHE.md §9.1).
- **Testes:** novos `test_concorrencia`, `test_f2` (11), `test_gui_novo_f2` (8); alterado `test_gui_novo` (4 textos).
- **Suite [V]:** `.venv/Scripts/python.exe -m pytest tests/`: 537 passed, 1 skipped (PyMuPDF real), 0 failed, 405 s com os slow/Playwright (passo 0: 517 passed, 1 skipped). Commits `6345154` (passo 0), `32c5f5c` (F2).
- **`CLAUDE.md` por atualizar** (linhas de `state.py`, `server.py`, `montar.py`/GUI nova): um subagente não lhe mexe.

## O que o Tiago tem de ver (F2)
1. `/novo/` no PC: tocar numa peça, num lugar vazio e em 1 · 29; o guião da borda (plano da F2 §5, passos 1–8): se o
   nº 89 encaixa fisicamente e se as verificações acertaram (1.º caso real de «pôr à mão»).
2. Telemóvel real (`--lan`), Firefox/Safari, e o filtro de cor numa GPU real [NT].
3. OK da F2 para seguir para a F4 (ordem F4, F4b, F4c, F3, F5, F6); a fase de desempenho (lados em disco, formas por
   folha, segundo plano, E, C) vem depois da F2, como pedido.

## Sessão anterior (2026-11-14): `docs/prompts/2026-11-14-detalhe-tabuleiro-ronda2.md` (fechado)
- Saltos sem espera, GIL 0,5 ms adotado, `_clean_or_crop` corrigido, causa do 1.º `/api/montar` (DETALHE.md §6–§7).
  Suite 516 passed, 1 skipped.

## Antes (2026-11-14): `docs/prompts/2026-11-14-detalhe-tabuleiro.md` (fechado)
- A + B do detalhe (`e252dc1`): regiões compostas fora do `rlock`, um só detalhe em voo (AbortController + `X-Detail-Seq`). Medições em `docs/diagnostico/gui/DETALHE.md` §1–§5; o problema é anterior à F1; o fio do browser nunca bloqueou. Suite 513 passed, 1 skipped.

## Antes (2026-11-14): `docs/prompts/2026-11-14-f1d-correcoes-gui-nova.md` (fechado)
- **F1d [V em testes; NT com o Tiago]** (regras em `docs/decisoes.md` 2026-11-14 F1d, ESPEC §2 e §7):
  - desfazer: causa = só havia um aviso de 9 s que aparecia ≈ 3 s depois do clique (o `POST` demora 3,4 s no real); agora faixa «última ação» com «Desfazer» no topo do painel até à ação seguinte;
  - cartões sem vizinha montada: «Colocar aqui» / «Não pertence aqui» (por dentro `position_known` / `reject`, sem «Porquê?»); a peça fica no tabuleiro «por confirmar» (imagem ténue + contorno tracejado da própria peça); verificado no código que a célula continua vazia para o motor (não é molde, nem vizinha, nem conta no progresso);
  - «localizar» (só ícone) no cartão; ícones Lucide locais em `src/web/novo/icons/` (ISC + MIT); menu «⋯» a toda a largura a 390 px;
  - ecrã vazio: «N peças guardadas à parte, no tabuleiro «por confirmar»…» (a linha «para guardar» saiu).
- **`test_twin_real` corre:** memória em `tests/data/ereal2_memoria.npz` (53 KB), refaz-se com `tools/diagnostico/gemeos/ereal2_fixture.py`.
- **Máscaras do Photoshop:** recortes do editor (caixa + 3 mm) de P1203, P0045, P1245, P0198 em `docs/diagnostico/editor/gt_photoshop/` com `LEIAME.md` e `recortes.json` (origem na folha); falta o Tiago fazer as máscaras.
- **Capturas:** `docs/gui/screenshots/redesenho/F1d_*` (cópia do estado atual: P0980 por confirmar em 38 · 3, 2 cartões sem vizinha).
- **Suite [V]:** 508 passed, 1 skipped, 0 failed (430 s, com os slow; +9 testes desde a F1c); o único skip é o PyMuPDF real no `test_sheets` (o `test_twin_real` já corre).
- **Scratchpad:** `alpes_base` e `proj` apagadas (nenhum teste/ferramenta as referia; caminhos verificados); cópias desta sessão também apagadas.
- Sessão anterior (2026-11-12): `test_sheets` nos dois caminhos, quadrados em JSON, negativos difíceis por zona (`docs/prompts/2026-11-12-test-sheets-montar-quadrados-json.md`).

## Estado (F1b, sessão anterior)
- **Prompt da sessão:** `docs/prompts/2026-11-11-f1b-casca-nova-montar.md` (fechado).
- **Commits** (em `main`, sem `projects/alpes`):
  - `c241ca0`: interface do `board.js` + prova estrutural da F1a;
  - `7524053`: F1b (código e testes);
  - `3578ad4`: docs e capturas;
  - `graphify update .` corrido no fim (`graphify-out/` está fora do git).
- **Suite [V]:** corre-se com `.venv/Scripts/python.exe -m pytest tests/`, não com o `python` do PATH.
  - O Python do sistema (3.12.6) tem PyMuPDF 1.28; desde `d24cb57` o `test_sheets` passa nos dois.
  - Em `8fedf87`: 460 passed, 1 skipped, 0 failed.
  - Depois da F1b: 477 passed, 1 skipped, 0 failed (293 s, com os `slow`; +17 testes novos).
- **Prova estrutural da F1a [V]** (`tools/gui/f1_estrutura.py`): SVG das camadas e caixas de 184–261 elementos do tabuleiro iguais antes/depois, nos 4 estados × 1366/390. A GUI antiga depois da F1b também é igual a `8fedf87`, na página inteira.
- **Interface do `board.js` [V]:** `S.board`, estados `S.showGrid` / `S.showGhost` / `S.pose`, função `S.onPoseWheel` (era o `poseWheel` global de `pose.js`), gancho `S.onBoardTap`. Está documentada no cabeçalho e testada por `tests/test_board_interface.py`.
- **F1b [V em testes; NT com o Tiago]:** GUI nova em `/novo/` (também `/?ui=novo` e `python -m src.server --ui novo`); a antiga continua em `/`.
  - Topo: «N de 3008 peças» (colocadas + marcadas por ti), abas Montar · Peças · Importar scan, lupa, «⋯».
  - Montar: cartão «Próxima peça» (saco e nº em grande, linha · coluna, confiança em palavras com 3 traços), **Encaixa** / **Não encaixa**, «Saltar por agora», «Porquê esta peça?», «A seguir» (3).
  - Tabuleiro: alvo âmbar «vai aqui», 3 seguintes ténues, legenda curta (2 entradas: «Onde vai a peça», «Por montar»).
  - Fila por saco (§8.2). «quase certo» só por origem × zona com n ≥ 10 e Wilson ≥ 0,80 (§8.3).
  - Desfazer «Encaixa» e «Não encaixa» (toast, «Enganei-me, desfazer», Ctrl+Z); motivo opcional «Porquê?».
  - Teclas: Enter, N, S, Ctrl+Z.
  - Servidor: `src/montar.py`, `GET /api/montar`; eventos `rejection_undone`, `pair_unrejected`, `rejection_noted`, `unplaced desfaz`. As decisões desfeitas não contam (`state.undone_decisions`, também em `fit.alta_counter` / `--relatorio`).
  - Regras que o ESPEC não fixava: `docs/decisoes.md` (2026-11-11, F1b).
- **Capturas [V]:** `docs/gui/screenshots/redesenho/F1b_{antes,montar,porque,nao,vazio}_{1366,390}.png` e `F1b_contagens.json`. No ecrã principal, palavras 951 → 72 e botões visíveis 13 → 15 a 1366 px.
- **No projeto real hoje a fila está vazia [V]:** as 3 gémeas não têm vizinha montada e as 2 `alta` estão em conflito. As capturas com cartões são do estado de `8fedf87`.
- **Reports:** não foram consultados nem tocados nesta sessão.

## Grupos soltos (sessão de 2026-11-12, só docs e ferramentas, sem `src/` nem `projects/`)
- **Prompt:** `docs/prompts/2026-11-12-quadrados-17-e-juncoes-de-grupos.md` (fechado).
- **Quadrados 17/17 [V, Tiago, 2026-11-11]:** o Tiago testou os 11–17 e encaixam todos; 10/10 + 7/7 = 17/17, todos no céu, Wilson inferior 0,82. A margem não discriminou (encaixou até 1,008); o método dos quadrados está esgotado nas soltas atuais. Registado em `docs/decisoes.md`, `docs/estado-e-plano.md` §3.9, `QUADRADOS.md` e ESPEC §8.6.
- **ESPEC:** «já no grupo N» nas figuras, listas e cartões de grupo; F4c (verificar as junções ao largar um grupo: encaixa com «Fixar», não encaixa com X, não sei sem marca; «Onde encaixa este grupo?»), pendente de medição (§4.9 e §7).
- **Medição das junções [V na amostra, ver limites]** (`docs/diagnostico/fit/GRUPOS_JUNCOES.md`, `tools/diagnostico/fit/grupos_juncoes*.py`): 115 blocos colocados (63 céu, 52 relva; montanha e vale sem dados) como grupos soltos, 86 840 posições erradas. Com 1 junção não se afirma nada (deslocados: falso «encaixa» 14 %, falso «não encaixa» 10 %, relva 20 %); com ≥ 4 junções o «encaixa» (critério B) teve 0 falsos em 4 733 posições e 0 em 115 blocos; na relva as junções custam o dobro do céu e `t_abs` falha mais; a posição gémea encaixa por forma (custo 0,54 contra 0,53) e só a imagem a separa (15 % de falhas na montanha e no vale).
- **O que falta para propor peças que façam crescer um grupo solto:** lista de 9 pontos no §4 do mesmo relatório (layout e rotação por peça guardados, regra F sem posição, pool sem peças de grupos, células virtuais, calibração por zona, eventos, pose no referencial do grupo, zona do grupo). Não implementado.
- **Decisão do Tiago por tomar:** aceitar (ou mudar) o mínimo de junções do relatório §3 (≥ 4 para afirmar «encaixa»; 1 não afirma; fora do céu só ≥ 5 para «não encaixa»). Os cortes de 5 % e 10 % foram escolhas minhas.

## O que o Tiago tem de ver (pendente [NT])
1. Arrancar `python -m src.server --ui novo` e abrir `/novo/`. Num telemóvel, abrir `http://<ip>:8765/novo/` com `--lan`.
2. Montar: o cartão, «Encaixa» num clique, o toast «Desfazer», «Não encaixa» → «Porquê?» → «Próxima peça» / «Enganei-me, desfazer», Ctrl+Z.
3. As palavras: «quase certo» só aparece no céu (gémea 46/46 e buraco 57/57 no log de hoje). Fora do céu diz sempre «a confirmar por ti».
4. F1c: o cartão «Guardar à parte» das 3 gémeas (alvo tracejado, «Guardei à parte» / «Não é esta» e o desfazer), o ecrã vazio com as contagens, a lupa («saco 4 nº 22», «38,3»).
   - Atenção [NT]: a peça do saco 4 nº 22 é clara (céu?) e o lugar 38 · 3 é verde (vale): a imagem pode estar a dizer «Não é esta».
5. F1d: depois de «Colocar aqui», a faixa «Desfazer» no topo do painel; a peça «por confirmar» no tabuleiro; o «localizar»; os ícones; a 390 px o menu «⋯».

## Espera pelo Tiago
1. **Gémeas sem vizinha montada na GUI nova:** feito na F1c (ver acima); falta o OK.
2. **Máscaras do Photoshop para a fase 2 do editor** (ronda 10): os recortes estão em `docs/diagnostico/editor/gt_photoshop/` (ver `LEIAME.md`); o Tiago grava por cima `P####.png` com transparência, mesmo tamanho; `recortes.json` dá a origem na folha.
3. Registar os 17 grupos montados no projeto (dados em `quadrados_17.json`; porta de escrita na F4b; `QUADRADOS.md`, «Como registar»). Não fazer sem ordem.
4. Anteriores: PDF vetorial (PyMuPDF no `.venv`?), lock entre processos, pares T0001/T0002/T0005, T0003/T0004, p90 por zona, P0343/P0833, corte c32|c33.

## Pendentes técnicos (por ordem)
0. **Backlog (depois dos ecrãs; pedidos do Tiago de 2026-11-29, `docs/decisoes.md` 2026-11-29d):**
   - grupos soltos: o «Mover» deixa de ser botão; um grupo escolhido já se arrasta; enquanto se move, «Rodar à esquerda» / «Rodar à direita»;
   - ~~bug: a lupa na P0980 diz «ainda não foi colocada» sem a imagem da peça~~ resolvido na F3 (a lupa abre o painel da peça solta).
1. **Fase de desempenho: C parado** (decisão do Tiago sobre a mudança de píxeis na relva, `DETALHE.md` §11.10); critérios 1–2 [F] em `main` (§11.11), critério 3 fechado em 2026-11-16 (§13.10). Ordem atual das fases (2026-11-29): F3 feita → F5 → F6; F4b e F4c na fase do céu.
2. **Limites da F1b [NT]:**
   - ~~«Peças» é só uma ligação para a interface completa (F3)~~ feito na F3 (2026-11-29);
   - «⋯ › Atividade» abre a interface antiga noutro separador (F5);
   - «Ver números» mostra as razões técnicas no painel (F5: Diagnóstico).
3. **Traços [NT]:** os fatores de folga (½ do limite, 2× a margem mínima) não estão calibrados.
4. **Ações novas no log** (`rejection_undone`, `pair_unrejected`, `rejection_noted`; F1c: `position_cleared`; F3: `piece_undiscarded`): checkouts anteriores deixam de ler um log que as tenha.
5. **Limites da F1d [NT]:** a faixa «Desfazer» só existe nesta sessão do browser (recarregar perde-a; Ctrl+Z também); não testado em Firefox/Safari nem no telemóvel real; a imagem «por confirmar» só aparece com rotação conhecida (sem ela, só o tracejado da célula).
6. Da ronda 10: fase 2 do editor (condicional, por zona), possível sobre-corte no lado S, P0045/P0071/P1064 índice manual por 1 píxel, limiares `GANHO_MIN_MM2` / `GEMEA_RUIDO_MM`, cache das miniaturas `?v=`.
7. **Detalhe do tabuleiro** (DETALHE.md §7 e §5; depois da F2): lados erodidos em disco + formas por folha + ranking em segundo plano ao arrancar (o 1.º `/api/montar`) → E (cache por peça; único que ataca o frio de 2,9–3,5 s) → C (mosaicos). H e os saltos sem espera estão feitos.
8. Anteriores: verificar ativos no arranque das CLI; `append_override` escreve CRLF; passo «pares» N²; arranque a frio; GT fora do céu; pose manual 4–9 s; detetor de peça comida; (26,1)/(25,1).

## Convenções que mordem
- **Testes com o `.venv`** (`.venv/Scripts/python.exe -m pytest tests/`); a suite completa demora ≈ 300 s: correr em segundo plano.
- Nunca `taskkill //IM python.exe`: só por PID, listado e justificado. No Git Bash, preferir scripts `.py` no scratchpad a `python -` com heredoc.
- Nunca correr servidor/render/ingest sobre `projects/alpes` para medir: usar cópias (`tools/rebuild_scans.py --stale --also-missing` antes das linhas de base). Escritas reais só com o servidor parado, cópia de segurança e commit a seguir.
- `projects/alpes` tem alterações locais do Tiago no working tree (board, log, scans, fetch, overrides, pairs, `log.jsonl.bak-20261109`): não as tocar nem incluir em commits; `git add` só com caminhos explícitos.
- **Duas silhuetas:** quem lê o índice lê `contour_px` / npz, nunca `aresta_px`.
- `tools/diagnostico/**` precisam de `PPF_SCRATCH`. Commits em português, sem co-author.
- GUI nova: os textos do Montar não podem ter (l, c), P#### (só no `.pid` pequeno), mm, margem, ΔE, aceite/alta/ambígua (`tests/test_gui_novo.py::FORBIDDEN`).

## Links
- Redesenho:
  - `docs/gui/redesenho/ESPEC.md` (§7 fases, §8 decisões);
  - `F0_INVENTARIO.md`;
  - capturas e prova estrutural: `docs/gui/screenshots/redesenho/README.md`;
  - ferramentas: `tools/gui/f1a_capturas.py`, `tools/gui/f1_estrutura.py`, `tools/gui/f1b_capturas.py`.
- Ronda 10: `docs/diagnostico/editor/CONVENCAO.md` §6; decisões em `docs/decisoes.md`.
- Comandos de início de sessão: `python -m src.reports --project projects/alpes --list`; `python -m src.consistency --project projects/alpes`.

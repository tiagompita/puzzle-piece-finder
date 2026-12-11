# Funcionalidades (o que o programa faz, em palavras de quem o usa)

Atualizado no fim de cada ronda (regra de 2026-11-28 no `CLAUDE.md`, «Sessões»). Uma linha por funcionalidade.

## Pronto

- O céu é reconhecido pela imagem do puzzle (2026-12-11), não pelo número da fila: o céu amarelo entre e acima das montanhas também recebe sugestões com uma só peça ao lado, «a testar» e «fim do céu»; a encosta iluminada do canto de cima à esquerda deixa de contar como céu.
- Grupos antigos com cartão no «Montar» (2026-12-11): os grupos pequenos digitalizados já montados são experimentados nos lugares vazios; quando uma peça do grupo encaixa, o cartão propõe o grupo inteiro.
- Sombra a direito para baixo (2026-12-11): o tabuleiro tira também a faixa fina de sombra que ficava nas bordas viradas para baixo e para a direita.
- Tabuleiro sem a sombra do scanner (2026-12-10): nas peças claras a faixa preta entre as peças sai (não é pintada) e cada peça encosta às vizinhas.
- Digitalizar um saco de peças (folhas ou PDF) e o programa separa cada peça, dá-lhe um número dentro do saco e guarda-a.
- Fila de importação: várias folhas de uma vez, com progresso, cancelar, repetir e mudar a ordem (setas para cima e para baixo, também na interface nova).
- Mesa de montagem (interface nova, também no telemóvel): o tabuleiro com as peças já postas e a lista «Vai buscar» com a peça seguinte, o saco e o número.
- Montar no telemóvel: o menu, o tabuleiro grande, a imagem da peça e «Encaixa» / «Não encaixa» à vista ao mesmo tempo, sem deslizar; o resto do cartão atrás da seta ▲; procurar só ao tocar na lupa; «Grupos soltos» num ícone; a legenda atrás do olho (o telemóvel lembra-se); os separadores no menu. No computador nada mudou.
- Sugestões pela gémea: para uma peça já posta, o programa encontra a peça com o mesmo recorte do outro lado do puzzle.
- Sugestões pelo encaixe (quando há duas ou mais peças à volta e o programa tem a certeza).
- Sugestões pelo encaixe com só uma peça ao lado (interface nova, «Montar», por agora só no céu), quando uma peça se destaca muito das outras: vêm com a nota «com só uma peça ao lado», são sempre para confirmares na mesa e têm contador e pausa próprios (no Diagnóstico › Rejeições e acertos). Uma sugestão «com a certeza» já não desaparece por causa de um lugar que nada mostra, e uma peça posta sem rotação conhecida volta a contar como vizinha.
- Sugestões «a testar» (interface nova, «Montar», só no céu): lugares onde uma peça encaixa mas outra fica perto; vêm no fim da fila, com a explicação em palavras simples, sempre para confirmares na mesa, e cada tipo tem o seu contador e pausa no Diagnóstico.
- Quando nenhuma peça digitalizada encaixa num lugar do céu, o painel do lugar diz «A peça deste lugar provavelmente ainda não foi digitalizada».
- «Está no lugar certo, mas rodada» (interface nova, painel da peça no lugar): escolher a rotação certa pelas imagens (90° para a direita, meia volta, 90° para a esquerda), com desfazer; as sugestões à volta refazem-se e o contador do tipo de sugestão conta «lugar certo, rotação errada» à parte (e entra na pausa).
- Cartões com só uma peça ao lado em que a peça encaixa quase igual de duas maneiras: mostram as duas orientações e «Encaixa da 1.ª maneira» / «Encaixa da 2.ª maneira». Desde 2026-12-01 (noite) aparecem um pouco mais vezes (a regra mais larga que escolheste), e quando a imagem da peça bate claramente melhor com a arte numa das maneiras, essa vem em 1.º.
- Com só uma peça ao lado, o programa não sugere em cadeia sobre uma peça que também foi posta com uma só vizinha e ainda não tem outra.
- Lugares do céu com 3 ou 4 peças à volta e uma peça que encaixa têm sempre cartão «a testar» (com o aviso de que a peça certa pode ainda não ter sido digitalizada).
- No «Montar», depois de «Encaixa», o cartão seguinte é do mesmo saco enquanto houver sugestões desse saco, de qualquer nível.
- Borda completa no programa.
- Pôr uma peça à mão num lugar, rodá-la e tirá-la.
- Desfazer de vários passos (interface nova): Ctrl+Z (ou «Desfazer») repetido vai para trás, uma ação de cada vez; o botão do histórico, ao lado da procura, mostra o que fizeste nesta sessão com a hora e deixa «Voltar até aqui» (pergunta antes quantas ações vai desfazer). Uma ação que não se pode desfazer aparece na lista e diz porquê; se algo correr mal a meio, o programa para e diz em que passo.
- Procurar uma peça pelo saco e número, ou um lugar pela linha e coluna.
- Grupos soltos (peças já encaixadas entre si fora do tabuleiro): pré-visualizar no tabuleiro, localizar, mover (o grupo escolhido arrasta-se logo, com o rato ou um dedo; a meio do arrasto os botões de rodar, ou Q e E, rodam-no), rodar, fixar, tirar do tabuleiro e tirar do lugar (volta à lista); cada passo com «Desfazer»; um grupo só pré-visualizado vê-se tracejado com a etiqueta «solto»; o X para o tirar fica ao lado do grupo, do tamanho da peça, e esconde-se quando o tabuleiro está muito afastado; a imagem do grupo mostra as peças encostadas, desenhadas como no tabuleiro; um grupo sem lugar provável aparece já deitado (peças mais largas do que altas, como no puzzle), e no máximo é preciso dar-lhe meia volta.
- Corrigir o recorte de uma peça com o editor por traços, também na interface nova (a partir da peça no tabuleiro, da peça solta e do grupo): «Tirar» e «Acrescentar», tamanho do pincel, «Como fica», usar o recorte da peça gémea, voltar ao recorte automático; depois de guardar, «Desfazer» volta ao recorte de antes; a imagem da peça e do grupo atualiza-se sozinha.
- Recorte em vetor (2026-12-11): no tabuleiro e no «Corrigir recorte» a peça é desenhada com retas, cantos arredondados e curvas lisas; a sombra adivinhada nos pescoços dos encaixes deixa de puxar a linha. «Ajustar a linha» (pincel próprio, tecla V): carregas dentro da linha laranja e arrastas para a empurrar para fora, ou fora dela para a empurrar para dentro; só muda a reta, o canto ou a curva em que tocas, e a linha continua lisa.
- Ajustar à mão a posição de uma peça no tabuleiro, também na interface nova («Mais opções» › «Ajustar posição»): arrastar e rodar até 15 graus, folgas com as vizinhas em números, gravar, repor a automática e desfazer.
- Avisos de peças que parecem mal postas ou mal recortadas, com «falso alarme».
- Reportar um problema a partir do ecrã (com captura), e ver a lista de reports.
- Diagnóstico na interface nova (menu › Diagnóstico): os números de cada sugestão, o registo do programa e a fila inteira, os problemas reportados (fechar, reabrir, eliminar, com desfazer), as peças suspeitas (falso alarme e restaurar), as rejeições com «Anular» e o contador das sugestões pelo encaixe com «Reativar», os buracos com as três candidatas, e o estado do programa. A interface nova já não manda para a antiga.
- Peças suspeitas em palavras (2026-12-06, Diagnóstico e painel do lugar): o programa diz o que acha da peça (rodada, sem encaixe possível, recorte mal lido), mostra «como está» ao lado de «como sugere» e pergunta como está na mesa; «Está como B: rodar», «Está como A: está certa», «Corrigir o recorte», «Ajustar à mão», todos com desfazer. «Respostas às sugestões» (era «Rejeições e acertos») diz em frases quantas sugestões acertaram e esconde os números.
- Diagnóstico, 4.ª volta (2026-12-08): nas peças suspeitas, à direita, a peça com as vizinhas e um deslizador de «Agora» para «Sugerido»; «Ver no tabuleiro» aproxima-se da peça e tem «Voltar às suspeitas»; depois de responder no tabuleiro volta sozinho se houver mais; nas peças onde o corte não se repete do lado oposto já não mostra uma «gémea» que não é; «"Não encaixa" que deste» (era «Respostas às sugestões») serve só para anular um «Não encaixa» dado por engano; «Buracos» mostra o desenho do lugar ao lado da melhor peça, em listas curtas.
- «Ver encaixe» com controlos (2026-12-09): mostrar/esconder a peça, «Rodar», arrastar a peça e responder «Encaixa» / «Não encaixa» ali mesmo. «Peças» › peça solta › «Pôr no tabuleiro»: tocas no lugar e confirmas.
- Mudar uma peça de saco na interface nova (no painel da peça › «Mais opções»): mudam todas as peças da mesma folha; o programa diz antes quantas e o número novo, e «Desfazer» repõe os números de antes.
- Importar folhas de peças já montadas e de blocos soltos na interface nova («Importar › Mais opções», com a página e «Fixar no tabuleiro automaticamente»), como na linha de comandos.
- Marcar uma peça como segundo scan de outra (e desfazer).
- Peças (interface nova): todas as peças digitalizadas por saco (as antigas por folha), com filtros «Para ir buscar», «Em grupos soltos», «Já no tabuleiro», «À espera» e «Reportadas» (a barra dos filtros fica sempre à vista ao descer); no painel de uma peça reportada, «Fechar» ou «Eliminar» o problema, com «Desfazer»; tocar numa peça mostra-a com a folha onde está marcada; uma peça que não é peça ou está repetida pode pôr-se de lado (e desfazer).
- Importar scan (interface nova): escolher ou largar as folhas, o número do saco já vem proposto, importar, ver a fila (cancelar e repetir) e no fim quantas peças entraram e quantas se podem ir já buscar.
- Testar encaixes: listas fixas de lugares com 3 (até 10) peças para experimentar na mesa; «Encaixa» põe a peça no lugar, «Não encaixa» e «Nenhuma encaixa» ficam registados; desfazer e mudar a resposta; peças a buscar agrupadas por saco.
- A interface nova abre no endereço normal (no PC e no telemóvel); a antiga ainda está em «/antiga/» até ao teu OK.
- Ver encaixe (interface nova): num lugar vazio, ou no Diagnóstico › Buracos, ver no tabuleiro como fica uma peça candidata no lugar, rodada, com as vizinhas; «Voltar» (ou Esc) volta ao que estavas a ver.
- Pares de peças soltas rejeitados (interface nova, Diagnóstico › Rejeições): a lista dos pares que disseste que não eram um par, com «Anular» e desfazer.
- Copiar ou guardar a imagem de uma peça (interface nova): botão direito na imagem, ou «Mais opções» no painel da peça (no telemóvel); copiar só no próprio computador.
- Grupos que montaste com peças soltas (interface nova, «Grupos soltos»): o programa mostra os grupos que já montaste na mesa (os quadrados que testaste em novembro, juntos quando partilham peças), cada um com a imagem e o saco · nº de cada peça, e pergunta «Tenho assim», «Está diferente» (escolhes as peças que estão juntas) ou «Não tenho / desmanchei»; cada resposta tem «Desfazer». Um grupo confirmado passa a grupo solto como os outros (pré-visualizar, mover, rodar, fixar, e aparece em Peças › Em grupos soltos), e uma peça dele nunca aparece sozinha no Montar: quando o programa tem lugar para ela, o cartão propõe o grupo inteiro, já rodado, e «Encaixa» fixa-o todo. Uma peça que já puseste à mão continua no lugar e o resto do grupo vai à volta dela.
- Ordenar a lista «Grupos soltos» pelo número de peças (botão ao lado do título: o 1.º toque põe do mais pequeno para o maior, o seguinte ao contrário); a escolha fica guardada neste aparelho.
- O cartão seguinte do «Montar» aparece logo depois de «Encaixa» ou «Não encaixa» nas sugestões pelo encaixe: o programa prepara-o enquanto vais buscar a peça.
- Nenhum clique se perde no «Montar»: «Encaixa», «Não encaixa» e «Colocar aqui» ficam registados no momento (o cartão diz «Registado» se a peça seguinte ainda não estiver pronta) e gravam-se pela ordem, também dois seguidos; cada um desfaz-se à parte. Se a rede falhar, o programa tenta de novo sozinho e, se não conseguir, diz «Não ficou gravado» com «Tentar de novo».
- O programa guarda, sem atrasar nada, o que previa para cada lugar antes de a peça lá ser posta (por qualquer via: cartão, à mão, gémea, grupo) e compara depois com a mesa; em Diagnóstico › Números das sugestões › «Previsões guardadas» vês quantas acertou por tipo de sugestão e se a ideia de «pensar à frente» já tem dados para decidir («ainda a juntar dados: N erros de 20»). Nada disto muda as sugestões sozinho.
- Gémeas com a cor claramente errada para o lugar (por exemplo uma peça de céu proposta para o vale) já não aparecem no «Montar».
- No telemóvel, o botão «localizar» do cartão fica junto da seta: ao lado dela na faixa e por baixo dela com o cartão aberto.
- «Fim do céu» (interface nova, «Montar», só no céu; desde 2026-12-11 também o céu do horizonte): como todas as peças dessa zona estão digitalizadas, os lugares onde a melhor peça fica quase empatada com outras voltam a ter cartões «a testar» (hoje 49), primeiro os mais prováveis; «Não encaixa» passa à peça seguinte. Falta o teu teste na mesa de pelo menos 20.

## Em curso

- Validar o desenho das juntas (2026-12-03, textos explicados a 2026-12-06; Diagnóstico › «Validar juntas»): 33 imagens com o desenho de hoje e duas maneiras novas (A tira a faixa escura recortando a peça; B pinta-a com a cor da peça); respondes a cada uma e o programa diz depois, por tipo de peça, se alguma ganha. Nada muda no tabuleiro; à espera das tuas respostas.
- Regras novas no «Montar» (2026-12-03, escolhidas por ti, por testar na mesa): (A) num lugar com 3 ou 4 peças à volta onde nada encaixava, a melhor peça aparece «a testar» com «um lado não mede o que devia»; (C) um lugar com 2 recusas desde a última peça ao lado fica em pausa sozinho (o painel do lugar diz porquê) e o «fim do céu» e o «3 peças à volta» já não param tudo; (D) uma peça recusada volta uma vez, com aviso, quando o lugar ganha peças à volta e ela passa a ser a melhor.
- «Fim do céu» de volta, sem os cartões de uma peça só ao lado com o encaixe mais duvidoso (2026-12-03).
- «Digitalizei esta peça de novo» (painel da peça › «Mais opções»): escolhes a folha nova, vês a peça antes e depois, e a peça passa a usar a nova no mesmo lugar, com o mesmo saco e número; se tinha um recorte corrigido à mão, o programa avisa que deixa de ser usado; «Desfazer» volta atrás. Falta o teu teste com o saco 7 · nº 1.

- Interface nova como a única: todos os ecrãs feitos e a nova já abre no endereço normal; apagar a antiga já está preparado à parte (o endereço antigo passa a abrir a nova); falta o teu teste pelo guião `docs/TESTE_GUI_NOVA.md` (com a secção 7: o que deixa de existir) e o teu OK.

- Mais sugestões no céu: testadas na mesa até 2026-12-02 («1 vizinha» 51 certas em 54, «a testar» 132 em 133, «fim do céu» 51 em 80); no céu de cima faltam 11 lugares.
- Céu entre os picos (linhas 15 a 17): ainda sem estes cartões, à espera de dizeres que está todo digitalizado.
- Juntas pretas entre peças no tabuleiro: causa encontrada (a sombra do scanner desenhada na peça). Experimentado em 2026-12-03 desenhar as peças sem a sombra: a linha preta desaparece, mas entre algumas peças passa a ver-se o fundo e a peça desenhada fica um pouco mais pequena em peças com recorte corrigido à mão; não ligado. 2.ª tentativa no mesmo dia (sombra medida ponto a ponto, peças postas pela parte visível): a linha preta sai em todo o lado, mas o fundo continua a aparecer em algumas juntas e o recorte corrigido à mão continua um pouco maior do que o desenhado; não ligado. 3.ª ronda (mesmo dia): a ideia da borda em relevo foi testada e não se confirma (a faixa escura é a borda da própria peça no scanner); nada mudado. Decisão do Tiago (2026-12-03): fica o desenho atual; assunto fechado.
- «Pensar à frente» (ver se as peças à volta também encaixam): a juntar dados com o registo de previsões; quando houver 20 sugestões erradas registadas, o Diagnóstico diz se ajuda e a decisão de o ligar é tua.
- Lugar provável dos grupos soltos: hoje nenhum grupo tem lugar; há propostas para usar também a forma.

## Planeado

- Grupos antigos das folhas de blocos sugeridos peça a peça (proposta B de 2026-12-03): não escolhida; fica aqui se a quiseres mais tarde.
- «Digitalizei esta peça de novo»: substituir a folha de uma peça (mesmo lugar, saco e número; recorte novo; com desfazer). Proposta para uma ronda própria (saco 7 · nº 1).
- O que este puzzle ensinou e como ver depressa se outro puzzle usa o mesmo molde de corte: `docs/APRENDIDO.md`.


- Fase do céu (a seguir aos ecrãs): a regra nova para os lugares com uma peça ao lado, e perceber porque é que a imagem das peças dos sacos encaixa pior do que a das folhas antigas; grupos novos propostos pelo programa (além dos que já montaste) e verificar as junções de um grupo ficam para essa fase.

- Recorte mais justo para o encaixe: o contorno das peças apanha a sombra do scanner em dois lados de cada peça; a primeira tentativa de o corrigir no cálculo do encaixe piorou as sugestões. Medido em 2026-12-02: descontar a mesma largura de sombra em todas as peças piora as sugestões, por isso não se liga; uma nova tentativa só com a largura medida peça a peça.
- Montanha e vale: sugestões depois de calibrar com as respostas do Tiago.
- Fotografia do tabuleiro e dos sacos com o telemóvel, e o programa diz onde vai cada peça (objetivo final).

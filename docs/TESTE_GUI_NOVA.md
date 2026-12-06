# Teste da interface nova (antes de apagar a antiga)

Um guião só, para fazer com calma, no PC e no telemóvel. Marca cada caixa quando estiver bem; se alguma coisa estiver
mal, escreve ao lado o que viste (ou usa «Algo está errado» no próprio programa).

Como abrir: corre `tools\abrir_mesa.ps1` (ou o atalho que já usas). A interface nova abre agora no endereço normal;
no telemóvel usa o endereço que aparece na janela. A interface antiga ainda existe, até ao teu OK, em `/antiga/`
(por exemplo `http://127.0.0.1:8765/antiga/`), mas a nova não tem ligações para ela.

Se o telemóvel ainda mostrar a interface antiga no endereço normal, recarrega a página uma vez.

## 1. Abrir

- [ ] No PC, o endereço normal abre a interface nova (separadores «Montar», «Testar», «Peças», «Importar scan»).
- [ ] No telemóvel, o endereço que aparece na janela também abre a interface nova.
- [ ] Um marcador antigo que acabe em `/novo/` também abre a interface nova.

## 2. Peças e Importar scan

- [ ] Abre «Peças»: vês um bloco por saco (o mais recente em cima) e, no fim, as peças antigas por folha.
- [ ] Toca nos filtros («Para ir buscar», «Em grupos soltos», «Já no tabuleiro», «À espera»): a grelha mostra só essas, e a cor da moldura é a do ponto no filtro.
- [ ] Toca numa peça que já está no tabuleiro: abre o painel do lugar; «Voltar às peças» volta ao mesmo sítio da lista.
- [ ] Toca numa peça solta: vês a peça, a folha com ela marcada, o saco e o nº; a seta volta à lista no mesmo sítio.
- [ ] Numa peça repetida ou que não é peça: «Mais opções» › «Não é uma peça / está repetida» › «Sim, pôr de lado». Ela fica riscada e só aparece em «Todas». «Desfazer» no topo põe-na outra vez como estava.
- [ ] Abre «Importar scan» com as duas folhas de um saco novo: larga-as (ou escolhe-as), confirma o número do saco proposto, toca «Importar». Vê a linha da fila avançar; no fim lê «Encontrei N peças no saco…» e toca «Ver o saco» (e depois «Ir montar»).
- [ ] Com dois sacos na fila de importação ao mesmo tempo, usa as setas para cima e para baixo para mudar qual vai primeiro.
- [ ] Em «Importar scan» › «Mais opções»: vê os três tipos de folha («Peças soltas», «Peças já montadas», «Blocos soltos») e a explicação de cada um, **sem importar** (as folhas de montadas e de blocos já estão todas importadas).
- [ ] Na lupa, procura uma peça solta (por exemplo saco 4 nº 22): aparece o painel com a imagem da peça.

## 3. Corrigir recorte e Ajustar posição

- [ ] Corrige o recorte de uma peça solta (em «Peças», toca na peça › «Corrigir recorte»).
- [ ] Corrige o recorte de uma peça já no tabuleiro (toca nela › «Corrigir recorte»).
- [ ] Corrige o recorte de uma peça de um grupo solto (painel do grupo › «Corrigir recorte»).
- [ ] Nos três: pinta com «Tirar» por cima da sombra e com «Acrescentar» onde a peça ficou cortada; olha para «Como fica»; «Guardar». Voltas ao sítio de onde vieste e a imagem da peça (e a do grupo) já mostra o recorte novo, sem recarregar a página.
- [ ] Logo a seguir, «Desfazer» no topo: o recorte volta a ser o de antes.
- [ ] Numa peça que já corrigiste: «Mais opções» › «Voltar ao recorte automático» › confirma. Depois «Desfazer» devolve o teu recorte.
- [ ] Pinta qualquer coisa e toca em «Cancelar» (ou na seta): o programa pergunta se queres descartar; «Continuar a editar» deixa-te continuar.
- [ ] Ajusta a posição de uma peça no tabuleiro: toca na peça › «Mais opções» › «Ajustar posição». Arrasta a peça para a mover e a bola âmbar para a rodar; vê as folgas com as vizinhas em números; «Mostrar contornos» mostra os contornos.
- [ ] Ao rodar muito, a peça pára nos 15 graus e aparece o aviso.
- [ ] «Gravar», depois «Desfazer»; ou «Repor automática», depois «Desfazer».

Perguntas:

- O duplo clique na imagem do recorte (para ver a peça inteira) atrapalha-te a pintar? ____________
- Rodar até 15 graus chega, ou às vezes precisas de mais? ____________

## 4. Diagnóstico e Mudar de saco

- [ ] Abre o menu (três barras) › «Diagnóstico». Vês à esquerda (no telemóvel, em cima) as secções com os contadores. Toca em cada uma.
- [ ] Em «Peças suspeitas», escolhe uma e toca «Mostrar no tabuleiro»: abre o lugar dessa peça.
- [ ] Volta ao Diagnóstico e experimenta «Falso alarme» numa suspeita; depois «Desfazer» no topo devolve-a à lista.
- [ ] Em «Rejeições e acertos», escolhe uma rejeição (uma peça que disseste que não encaixava num lugar) e toca «Anular»: sai da lista. «Desfazer» no topo põe-na outra vez como estava.
- [ ] Numa peça solta (em «Peças», toca numa peça) › «Mais opções» › «Mudar de saco»: escolhe outro saco e lê a frase (quantas peças da folha mudam e o número novo desta peça). Toca «Mudar», confirma que o saco e o número mudaram, e depois «Desfazer» no topo: volta ao saco e aos números de antes.

## 5. Grupos soltos

- [ ] Toca em «Grupos soltos». Escolhe um grupo «ainda fora do tabuleiro» e toca «Pré-visualizar»: o grupo aparece no tabuleiro e no topo aparece «Desfazer».
- [ ] Volta à lista: o botão desse grupo passa a «Localizar». Toca: o tabuleiro vai até ao grupo e o contorno pisca.
- [ ] Com o grupo escolhido, toca no X vermelho no canto do grupo (ou «Tirar do tabuleiro» no painel): o grupo sai e volta à lista. «Desfazer» põe-no outra vez onde estava.
- [ ] Sem nenhum grupo escolhido, olha para o tabuleiro: um grupo só pré-visualizado tem contorno tracejado e a etiqueta «solto» (com zoom); um grupo fixado parece peças normais. Distingue-se bem? ____________
- [ ] Move, roda e fixa um grupo: depois de cada passo o topo diz o que fizeste, com «Desfazer».
- [ ] Num grupo fixado, toca numa peça › «Tirar o grupo inteiro do lugar»: o grupo sai do tabuleiro e volta à lista dos grupos soltos.
- [ ] Num grupo, toca numa peça › «Corrigir recorte», grava o recorte e volta: a imagem do grupo atualiza-se.
- [ ] Ver um grupo solto: as peças encostam sem riscas transparentes.
- [ ] Pré-visualizar um grupo: aparece deitado (peças mais largas do que altas, como no puzzle). Experimenta os grupos G0072 e G0080. Se a imagem estiver de pernas para o ar, basta meia volta («Rodar» duas vezes). Algum grupo aparece de lado? ____________
- [ ] (2026-12-01) No topo da lista, «Grupos que montaste: confirma»: responde a cada grupo («Tenho assim», «Está diferente», «Não tenho / desmanchei»), com «Desfazer» depois de cada um. O passo a passo está no `docs/HANDOFF.md`, ponto 0. As imagens batem com o que tens na mesa? ____________
- [ ] (2026-12-01) O botão ao lado do título «Grupos soltos» ordena pelo número de peças (1.º toque do mais pequeno para o maior, o 2.º ao contrário); recarrega e a ordem fica.

## 6. O que veio agora da interface antiga

- [ ] **Ver encaixe, a partir de um lugar vazio.** Toca num lugar vazio ao lado de peças já montadas. Em «Peças que podem encaixar aqui» (e na sugestão, quando há) toca «Ver encaixe»: a peça aparece no tabuleiro, no lugar e rodada como deve ficar, com as vizinhas a azul, e em cima uma faixa diz qual é a peça.
- [ ] Toca «Voltar» na faixa: o tabuleiro volta à vista de antes e o painel do lugar continua aberto. No PC, a tecla Esc faz o mesmo.
- [ ] **Ver encaixe, a partir do Diagnóstico.** Menu › «Diagnóstico» › «Buracos»: abre um buraco e toca «Ver encaixe» numa das peças. Vais ao tabuleiro; «Voltar» regressa ao Diagnóstico, no mesmo buraco.
- [ ] **Pares rejeitados.** Menu › «Diagnóstico» › «Rejeições e acertos», em baixo, «Pares de peças soltas»: vês os pares que disseste que não eram um par (as duas peças e a data). «Anular» tira o par da lista (o programa pode voltar a sugeri-lo); «Desfazer» no topo põe-no outra vez como estava. (Se não houver nenhum, a lista diz «Nenhum par rejeitado».)
- [ ] **Copiar ou guardar a imagem de uma peça, no PC.** Botão direito numa imagem de uma peça (no painel, em «Peças», no Montar): aparece «Copiar imagem» e «Guardar imagem». «Copiar imagem» e depois colar noutro programa (por exemplo numa mensagem) cola a peça; «Guardar imagem» descarrega um ficheiro com a peça.
- [ ] **Copiar ou guardar a imagem, no telemóvel.** Toca numa peça › «Mais opções»: lá estão «Guardar imagem» (e «Copiar imagem» quando o telemóvel o permite; pela rede de casa normalmente só aparece «Guardar imagem»).
- [ ] Os números dos lugares candidatos dos grupos soltos não passaram para a interface nova, como decidiste.

Pergunta:

- Usas alguma coisa que só exista na interface antiga? Se sim, o quê: ____________

## 7. O que deixa de existir quando a antiga sair (2026-12-06)

A remoção já está preparada num ramo (não está no programa que usas). Quando a antiga sair, estas coisas **não**
existem na nova. Para cada uma, diz se precisas dela (se sim, passa para a nova antes de apagar a antiga):

- [ ] Procurar na lupa um problema reportado, uma folha digitalizada ou «buracos». Na nova chega-se lá pelo menu › «Diagnóstico». Preciso? ____________
- [ ] O aviso «conflito: a gémea diz outro lugar» nas sugestões pelo encaixe. Na nova os dois lugares aparecem em Diagnóstico › «Números das sugestões». Preciso? ____________
- [ ] «Ver encaixe» direto no cartão do Montar. Na nova: «Ver lugar» › «Ver encaixe». Chega? ____________
- [ ] Grupos soltos: procurar na lista por saco, nº ou lugar; separar «seguros» de «a confirmar»; as notas da importação de cada grupo. Preciso? ____________
- [ ] Problemas reportados: as duas imagens pequenas («no tabuleiro» e «no scan»). Na nova fica a captura. Chega? ____________
- [ ] Os números dos lugares candidatos dos grupos soltos (já decidiste que não passam).

Faz também, na antiga e na nova lado a lado, uma vez:

- [ ] «Corrigir recorte» numa peça cuja gémea já está no tabuleiro e tem o recorte corrigido por ti: aparece «Usar o recorte da peça gémea»; usa-o, olha para «Como fica», grava. A peça fica bem recortada? ____________
- [ ] Um marcador antigo para `/antiga/`: depois da remoção abre a interface nova (não dá erro).

---

**Se tudo estiver OK, diz ao Claude: pode apagar a interface antiga.**

# Funcionalidades (o que o programa faz, em palavras de quem o usa)

Atualizado no fim de cada ronda (regra de 2026-11-28 no `CLAUDE.md`, «Sessões»). Uma linha por funcionalidade.

## Pronto

- Digitalizar um saco de peças (folhas ou PDF) e o programa separa cada peça, dá-lhe um número dentro do saco e guarda-a.
- Fila de importação: várias folhas de uma vez, com progresso, cancelar e repetir.
- Mesa de montagem (interface nova, também no telemóvel): o tabuleiro com as peças já postas e a lista «Vai buscar» com a peça seguinte, o saco e o número.
- Sugestões pela gémea: para uma peça já posta, o programa encontra a peça com o mesmo recorte do outro lado do puzzle.
- Sugestões pelo encaixe (quando há duas ou mais peças à volta e o programa tem a certeza).
- Borda completa no programa.
- Pôr uma peça à mão num lugar, rodá-la, tirá-la e desfazer o último passo.
- Procurar uma peça pelo saco e número, ou um lugar pela linha e coluna.
- Grupos soltos (peças já encaixadas entre si fora do tabuleiro): pré-visualizar no tabuleiro, localizar, mover, rodar, fixar, tirar do tabuleiro e tirar do lugar (volta à lista); cada passo com «Desfazer»; um grupo só pré-visualizado vê-se tracejado com a etiqueta «solto»; a imagem do grupo mostra as peças encostadas, desenhadas como no tabuleiro; um grupo sem lugar provável aparece já deitado (peças mais largas do que altas, como no puzzle), e no máximo é preciso dar-lhe meia volta.
- Corrigir o recorte de uma peça com o editor por traços.
- Ajustar à mão a posição de uma peça no tabuleiro.
- Avisos de peças que parecem mal postas ou mal recortadas, com «falso alarme».
- Reportar um problema a partir do ecrã (com captura), e ver a lista de reports.
- Marcar uma peça como segundo scan de outra (e desfazer).
- Testar encaixes: listas fixas de lugares com 3 (até 10) peças para experimentar na mesa; «Encaixa» põe a peça no lugar, «Não encaixa» e «Nenhuma encaixa» ficam registados; desfazer e mudar a resposta; peças a buscar agrupadas por saco.

## Em curso

- Acabar os ecrãs da interface nova, por esta ordem: Peças e Importar, depois Corrigir recorte / Ajustar posição / Diagnóstico, depois a interface nova passa a ser a única.

- Mais sugestões no céu: as contas mostram que a maioria das peças em falta já está digitalizada; o Tiago mede-o com «Testar encaixes» antes de decidir como mostrar os lugares com só uma peça ao lado.
- Lugar provável dos grupos soltos: hoje nenhum grupo tem lugar; há propostas para usar também a forma.

## Planeado

- Fase do céu (a seguir aos ecrãs): perceber porque é que, com quase todo o céu digitalizado, mais de metade ainda não está no tabuleiro; grupos propostos pelo programa e verificar as junções de um grupo ficam para essa fase.

- Montanha e vale: sugestões depois de calibrar com as respostas do Tiago.
- Fotografia do tabuleiro e dos sacos com o telemóvel, e o programa diz onde vai cada peça (objetivo final).

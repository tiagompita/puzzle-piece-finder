# Redesenho da GUI — especificação (opção A, «Próximo passo»)

_2026-11-11. Decidido pelo Tiago a partir de maquetes feitas no Project. Este ficheiro descreve o destino; o plano por fases está no fim. As maquetes em `maquetes/*.dc.html` são a referência de aspeto (cores, tamanhos, textos): são HTML com estilos inline, legíveis mas não executáveis fora do editor onde foram feitas._

## 1. Objetivo e utilizador

- Utilizador: o Tiago, ou uma pessoa que perceba o programa com uma explicação rápida.
- O ecrã principal responde a uma pergunta: «que peça vou buscar agora e onde a ponho?».
- Tudo o que só serve a quem desenvolve sai do ecrã principal e vai para «Diagnóstico».
- Regra de confiança honesta: as palavras de confiança só dizem «quase certo» onde há precisão medida que o sustente. No resto, «a confirmar por ti». Critério numérico decidido em 2026-11-11: §8.3.

## 2. Vocabulário visível

| Hoje | Passa a |
|---|---|
| (4, 57) | Linha 4 · coluna 57 |
| aceite / alta | quase certo |
| ambígua / média | a confirmar por ti |
| Coloquei | Encaixa |
| Guardei à parte (sem vizinha montada) | Colocar aqui (fica «por confirmar») |
| Não é esta | Não pertence aqui |
| Não encaixa | Não encaixa (mantém) |
| Vai buscar | Montar (aba) / Próxima peça (cartão) |
| Lotes + Guardadas | Peças |
| Mesa / grupos por ancorar | Grupos soltos |
| É aqui | Fixar aqui |
| P1203, classe BBBT, fonte log, mm, margem, ΔE, fit_version | só em Diagnóstico (o identificador P#### aparece em pequeno no painel da peça) |

## 3. Navegação

Barra de topo: nome do puzzle e progresso («672 de 3008 peças», mais «N em grupos soltos» quando houver); três abas **Montar · Peças · Importar scan**; lupa (procurar peça ou célula); botão «⋯» (Diagnóstico e definições).

## 4. Ecrãs

### 4.1 Montar (`maquetes/Main.dc.html`)
- Tabuleiro à esquerda; alvo da peça atual a âmbar com etiqueta «vai aqui»; o tabuleiro desloca-se para mostrar o alvo.
- Painel à direita com **um cartão**: peça rodada como fica, «Saco N» e «peça nº X» em grande, «Linha · coluna», confiança em palavras com 3 traços, botões **Encaixa** e **Não encaixa**, ligações «Saltar por agora» e «Porquê esta peça?».
- Fila ordenada por saco: esgota um saco antes de passar ao seguinte; dentro do saco, por confiança. Contador «1 de 3 neste saco · 10 no total».
- Lista «A seguir» com as 3 seguintes.
- Legenda curta por baixo do tabuleiro (3 entradas).
- Atalhos de teclado (não anunciados no ecrã, listados em Diagnóstico): Enter = Encaixa, N = Não encaixa, S = Saltar, Ctrl+Z = desfazer a última ação.
- Estados a desenhar: fila vazia («Nada para ir buscar. Digitaliza mais um saco.» com botão para Importar), a preparar/reconstruir (progresso), erro.

### 4.2 Depois de «Não encaixa» (`NaoEncaixa.dc.html`)
- Pergunta opcional «Porquê?» com três respostas: «A forma não entra», «Entra, mas a imagem não bate», «Não sei». Não bloqueia: «Próxima peça» avança sem responder.
- «Enganei-me, desfazer».

### 4.3 «Porquê esta peça?» (`Porque.dc.html`)
- Três frases com 3 traços cada: forma, imagem, distância para a segunda candidata. Botão «Ver números» abre o Diagnóstico nessa sugestão.

### 4.4 Tocar numa peça do tabuleiro (`Celula.dc.html`)
- Saco e nº em grande, linha e coluna, estado («No lugar · posta por ti a …»), **a folha original com a peça marcada** (toca para ampliar), identificador P#### em pequeno.
- Ações: **Tirar do lugar** (sem confirmação, desfaz-se), «Corrigir recorte», «Algo está errado» (abre o report).

### 4.5 Tocar num lugar vazio (`CelulaVazia.dc.html`)
- «Pôr uma peça aqui»; a sugestão do programa, se houver; «Já tem peça, mas não a digitalizei» (o `cell_full` de hoje).

### 4.6 Pôr uma peça à mão (`PorPeca.dc.html`)
- Entra-se pelo lugar. Passo 1: saco e nº, ou «Escolher na folha». Passo 2: pré-visualização da peça no lugar com as vizinhas, botão «Rodar», e três verificações em palavras (lado direito se for borda, forma com as vizinhas, imagem com as vizinhas).
- Se uma verificação falhar: aviso claro e «Pôr na mesma» (não bloqueia).
- Usa a ação `place` existente (origem manual).

### 4.7 Peças (`Pecas.dc.html`)
- Um bloco por saco, grelha de peças com nº; filtros por estado: Todas, Para ir buscar, Em grupos soltos, Já no tabuleiro, À espera. Estado pela moldura da peça, com legenda nos próprios filtros.

### 4.8 Importar scan (`Importar.dc.html`)
- Três passos numerados (ficheiro, nº do saco proposto, Importar) e as três regras de captura em imagens (fundo verde, peças afastadas, 300 dpi).

### 4.9 Grupos soltos
- **No tabuleiro** (`GrupoTabuleiro.dc.html`): o grupo aparece em cima do tabuleiro sem estar no lugar certo, com contorno violeta e sombra. Move-se com **Ctrl + arrastar** ou pelo botão «Mover»; no telemóvel, manter o dedo. *(2026-12-01, ajustes da GUI: sem o botão «Mover»; o grupo escolhido arrasta-se logo, com o rato ou um dedo, e roda a meio do arrasto pelos botões ou Q/E; ver `privado/prompts/2026-12-01-gui-ajustes.md`.)* Move-se de célula em célula; não sai do tabuleiro nem se sobrepõe a peças colocadas ou a outros grupos. As peças continuam clicáveis. Barra do grupo: Mover, Rodar, Fixar aqui. «+» nos lados livres para acrescentar peça. «Lugar provável» a tracejado quando o programa tem uma zona.
- A posição livre não significa nada para o motor: as células por baixo continuam vazias e o alvo de uma sugestão desenha-se por cima do grupo. Um grupo solto não conta no progresso.
- A posição livre tem de ficar guardada (sobrevive a recarregar e a outro dispositivo). **Decidido 2026-11-18 (orientador, aceite pelo Tiago):** fica em `projects/<id>/mesa.jsonl` (só acrescentar, linhas `{gid, l0, c0, rot, t, log_n, log_sig}`, mais `rodado: true` numa escrita do «Rodar»), **não no log**: um grupo solto não tem efeito no motor. Detalhes no plano [`F4_PLANO.md`](F4_PLANO.md) e em `privado/decisoes.md` (2026-11-18, F4).
- **F4, decisões de 2026-11-18** (`privado/decisoes.md`):
  - Só o grupo escolhido se desenha com imagem; os outros grupos mostrados ficam com contorno violeta ténue.
  - Um grupo nunca mostrado não aparece no tabuleiro: aparece com «Mostrar no tabuleiro» na lista.
  - O «lugar provável» a tracejado só aparece com margem ≥ `margin_min`.
  - «Rodar» não desliza («Não cabe aqui rodado: move primeiro»).
  - No telemóvel só se move pelo botão «Mover» … «Feito». *(Substituído em 2026-12-01: um dedo no grupo escolhido arrasta-o; dois dedos fazem a pinça.)*
  - Bloqueiam a posição: as colocadas, os lugares marcados cheios pelo Tiago e os outros grupos mostrados; «cheia na foto» não bloqueia.
  - Os grupos de 1 peça são grupos.
  - «Fixar aqui» pede «Confirma na mesa que está nesta rotação».
  - Depois de fixar, as vizinhas montadas verificam a rotação; se discordarem, o grupo fica fixado com um aviso e «Desfazer».
  - «Tirar o grupo inteiro do lugar» deixa o grupo solto no mesmo sítio.
- Painel do grupo: Acrescentar uma peça, Levar para o lugar provável, Fixar aqui (o `anchor` de hoje), Tirar uma peça do grupo, Desfazer o grupo.
- **Lista** (`Grupos.dc.html`), **peça que se junta a um grupo** (`JuntarGrupo.dc.html`) e **o grupo já tem lugar** (`GrupoLigou.dc.html`).
- **Âmbito:** primeiro os grupos que já existem (secções e blocos sem lugar, a aba Mesa de hoje). Os grupos propostos pelo programa entre peças soltas ficam **fora** até o Tiago fazer o teste físico dos 10 quadrados (medição de 2026-11-10: 7 quadrados com margem ≥ 1,05 em 525 soltas, todos céu, precisão real por medir).
- **Atualização 2026-11-11:** o teste físico deu 10/10 (§8.6), por isso os grupos propostos entram na F4b (§7), sempre com confirmação física antes de passarem a grupo.
- **Peças que já estão num grupo (2026-11-12).** Em qualquer figura, lista ou cartão de grupo (quadrados propostos, ligações, «Vai buscar», Peças), as peças que **já estão num grupo** aparecem marcadas «já no grupo N»; só as peças **novas** levam o saco e o nº em destaque. Evita que o Tiago vá buscar ao saco uma peça que já tem na mão (caso dos quadrados 12, 16 e 17, que partilham peças com os grupos 1, 7 e 8).
- **Verificar as junções ao largar um grupo (F4c, ideia do Tiago, 2026-11-12; pendente de medição, medida em `docs/diagnostico/fit/GRUPOS_JUNCOES.md`).** Ao largar um grupo solto encostado a peças colocadas, o programa verifica as junções (lados do grupo que ficam a tocar peças colocadas). Três resultados:
  - **encaixa:** o grupo dá um pequeno salto para o lugar e aparece o botão **«Fixar»**; o programa **não fixa sozinho**;
  - **não encaixa:** um **X** em cada junção que falha;
  - **não sei:** sem marca.
  A verificação só corre **ao largar** (não enquanto se arrasta). Complemento: botão **«Onde encaixa este grupo?»**, que procura posições e rotações ao longo da fronteira do montado.
  - **Limites medidos (2026-11-12, n pequeno, só céu e relva):** com 1 junção não se afirma nada; com ≥ 4 junções «encaixa» foi fiável (0 falsos em 115 blocos); na relva as junções custam o dobro das do céu e o «não encaixa» falha mais; a posição gémea (180°) encaixa por forma e só a imagem a separa, por isso o estado «não sei» deve cobrir «encaixa por forma, a imagem não separa». O botão «Onde encaixa este grupo?» devolve vários falsos «encaixa» com poucas junções (28 em 115 blocos têm algum com 1 junção): só deve propor posições com ≥ 4 junções.
  - **Decidido pelo Tiago (2026-11-12):** a F4c só afirma no **céu** e com **4 ou mais junções**. Fora do céu responde sempre **«não sei»**, até haver calibração por zona. Isto vale para «encaixa» e para «não encaixa», e também para o «Onde encaixa este grupo?». Com menos de 4 junções responde «não sei» em qualquer zona. Base: na medição, o céu com ≥ 4 junções deu 0 falsos «encaixa» (critério B) e 1,6 % de falsos «não encaixa». Na relva as junções custam o dobro, e montanha e vale não têm dados. Com 2 e 3 junções, os negativos difíceis por zona estão no relatório (§2.1).
  - Não está implementado.

### 4.10 Corrigir recorte (`Editor.dc.html`)
- Dois pincéis: «Tirar» (sombra, fundo) e «Acrescentar» (peça que ficou cortada); tamanho; Desfazer; Recomeçar; «Como fica»; Guardar / Cancelar. «Usar o recorte da peça gémea» e «Mais opções» (vértices, vistas, incerto) recolhidos. O motor (A2, ronda 10) não muda.

### 4.11 Diagnóstico (`Diagnostico.dc.html`)
- Números das sugestões, Atividade, Problemas reportados, Peças suspeitas, Rejeições e acertos, Manutenção. É para onde vai tudo o que sai dos outros ecrãs.

## 5. O que o servidor ainda não faz (confirmado no código em 2026-11-11, ver `F0_INVENTARIO.md` §3)

1. **Desfazer uma rejeição** (`twin_rejected` / `hole_rejected`): hoje não há evento que a anule.
2. **Motivo da rejeição** (forma / imagem / não sei), campo opcional no evento.
3. **Posição livre de um grupo solto** guardada. **Corrigido 2026-11-18:** fica em `projects/<id>/mesa.jsonl`, fora do log (sem ação nova em `ACTIONS`, sem mudança em `render_version()`, os checkouts antigos continuam a ler o log); ver §4.9 e [`F4_PLANO.md`](F4_PLANO.md).
4. **Verificações de uma peça escolhida à mão** para um lugar (forma e imagem com as vizinhas) antes de `place`.
5. **Ordenação da fila por saco.**

## 6. Critérios de aceitação

- No ecrã Montar não aparece nenhum termo da coluna «Hoje» da tabela do §2.
- Contagem de palavras e de botões visíveis no ecrã principal, antes e depois (como se fez para a Mesa em `docs/gui-design.md` §15).
- Confirmar uma peça: no máximo 1 clique a partir do ecrã Montar. Desfazer a última ação: 1 clique.
- Funciona a 1366×768 e a 390 px de largura, sem scroll horizontal, alvos de toque ≥ 44 px.
- Nenhuma capacidade de hoje se perde: cada elemento da GUI atual tem destino (ação, Diagnóstico ou removido com justificação) na tabela de inventário da fase 0.

## 7. Fases

_(Revisto 2026-11-11 depois do inventário da F0: F1 partida em F1a/F1b; desfazer a rejeição e o motivo passam para a F1; F4b nova. O plano detalhado está no inventário, [`F0_INVENTARIO.md`](F0_INVENTARIO.md).)_

- **F0 — Inventário, sem código.** Tabela com cada elemento e texto da GUI atual → destino. Lista dos testes `tests/test_gui_*` e `test_server` que dependem de textos ou estrutura que vão mudar. Confirmação dos 5 pontos do §5. **Feito 2026-11-11:** [`F0_INVENTARIO.md`](F0_INVENTARIO.md).
- **F1a — Extrair o tabuleiro (2026-11-11).** O código do tabuleiro sai de `app.js`/`app.css` para `src/interface/web/core.js`, `src/interface/web/board.js` e `src/interface/web/board.css`, sem mudar comportamento; o toque no tabuleiro passa por um gancho `S.onBoardTap` que a GUI atual define com o código de hoje. Suite antiga verde com as mesmas asserções, capturas antes e depois iguais, commit próprio. OK do Tiago antes da F1b.
- **F1b — Casca nova e Montar**, atrás de um interruptor (`/novo/`, com `/?ui=novo` e `python -m src.interface.server --ui novo` como atalhos), com a GUI atual intacta por omissão. Inclui §4.1 a §4.3, a ordenação por saco (§8.2), **desfazer a rejeição e o motivo** (§5.1, §5.2; antes estavam na F2) e o desfazer de «Encaixa». **Feito 2026-11-11** (à espera do OK do Tiago): `src/interface/montar.py`, `GET /api/montar`, `src/interface/web/novo/`; regras que faltavam no ESPEC em `privado/decisoes.md` (2026-11-11, F1b); capturas em `docs/gui/screenshots/redesenho/F1b_*`.
- **F1c — Gémeas sem vizinha montada no Montar (Tiago, 2026-11-14), antes da F2.** (a) Cartões «Guardar à parte» para as propostas com peça sem vizinha montada (`guarda_posicao`), só depois de esgotadas as «coloca agora»: sempre «a confirmar por ti», sem «Encaixa», alvo tracejado («lugar provável»), botões «Guardei à parte» (`position_known`) e «Não é esta» (`reject`), ambos desfazíveis com o aviso e Ctrl+Z. (b) O ecrã vazio diz a verdade: peças para guardar / guardadas à parte e grupos sem lugar, com ligação à interface completa até à F4; «Nada para ir buscar» só sem propostas nenhumas. (c) A lupa mostra as propostas da peça e do lugar. **Feito 2026-11-14** (à espera do OK do Tiago); regras em `privado/decisoes.md` (2026-11-14, F1c); capturas `docs/gui/screenshots/redesenho/F1c_*`.
- **F1d — Correções depois do teste do Tiago no PC (2026-11-14), antes da F2.** O desfazer da última ação fica à vista numa faixa no topo do painel até à ação seguinte (o aviso de 9 s não chegava). Os cartões sem vizinha montada passam a «Colocar aqui» / «Não pertence aqui» (por dentro `position_known` / `reject`); a peça posta aparece no lugar, ténue e com o contorno tracejado («por confirmar»), e não serve de molde nem conta no progresso até uma vizinha encaixar (verificado no código: a célula fica vazia para o motor). «Não pertence aqui» não pergunta «Porquê?». Botão «localizar» (só ícone) no cartão. Ícones Lucide locais com texto (licença em `src/interface/web/novo/icons/`). O ecrã vazio conta as peças já guardadas à parte. **Feito 2026-11-14** (à espera do OK do Tiago); regras em `privado/decisoes.md` (2026-11-14, F1d); capturas `docs/gui/screenshots/redesenho/F1d_*`.

**Ordem das fases (decidida pelo Tiago em 2026-11-12, revista em 2026-11-14 e em 2026-11-29):** ~~F2, F4, F4b, F4c, F3, F5, F6~~ → **(2026-11-29) primeiro terminar os ecrãs da GUI nova:** correções dos grupos soltos (feedback de 2026-11-28; feitas em 2026-11-29, `privado/prompts/2026-11-29-grupos-soltos-correcoes.md`) → **F3** Peças e Importar → **F5** Corrigir recorte / Ajustar posição / Diagnóstico → **F6** GUI nova por omissão e remover a antiga. A **F4b** (grupos propostos) e a **F4c** (verificar junções) passam para a **fase seguinte, a de resolver o problema do céu** (`privado/HANDOFF.md`, `privado/decisoes.md` 2026-11-29).

- **F2 — Célula, lugar vazio, pôr e tirar à mão, desfazer global.** A verificação de uma peça posta à mão **não bloqueia** (2026-11-11): enquanto calcula, mostra «a verificar…» e deixa «Pôr na mesma».
  - **Desfazer «Encaixa» numa peça de um par (Tiago, 2026-11-12):** desfaz também a confirmação do par e a posição da outra peça. Na F1b só se tirava a própria peça do lugar; o `pair_confirmed` e a posição conhecida da outra ficavam.
  - **«Tirar do lugar» numa peça de par (Tiago, 2026-11-14, decisão c):** limpa a posição «por confirmar» da outra peça que veio dessa colocação, e o par volta a «proposto» se a confirmação veio dessa colocação; se o par já estava confirmado antes, fica confirmado. Neutro (P7b).
  - **«Pôr uma peça à mão» (Tiago, 2026-11-14, decisão g):** grava `place` só quando o lugar tem pelo menos uma vizinha colocada (com forma no índice); sem vizinha grava posição conhecida: a peça fica «por confirmar» e não serve de molde nem conta no progresso até uma vizinha encaixar. Com vizinha, «Pôr na mesma» depois de um aviso grava `place`. O texto do botão e o estado no painel dizem qual dos dois casos é («Pôr aqui» / «Colocar aqui, por confirmar»).
  - **`verificar` sem bloqueio de escrita** (regras da auditoria do passo 0, `docs/diagnostico/gui/DETALHE.md` §8).
  - **«⋯ › Definições › Cor das peças» (Tiago, 2026-11-14, ponto 9):** dois controlos (mais escuro/mais claro; cor mais/menos viva), só visualização, nas imagens de peça e no tabuleiro, guardados por aparelho, com «Repor»; valor inicial a partir do desvio scan/arte medido (brilho 0,92).
  - **Feito 2026-11-14** (à espera do OK do Tiago): painel da peça (§4.4: folha com a peça marcada, saco, nº, linha · coluna, P#### pequeno, «Tirar do lugar», «Corrigir recorte» pela interface completa, «Algo está errado»), lugar vazio (§4.5, com a arte e a sugestão), lugar marcado por ti, «Pôr uma peça à mão» (§4.6: saco e nº ou a grelha das soltas do saco, «Rodar», 3 verificações que não bloqueiam), desfazer global de um nível, «Ainda sem peças ao lado». Regras em `privado/decisoes.md` (2026-11-14, F2); capturas `docs/gui/screenshots/redesenho/F2_*`.
- **F2d (2026-11-16, depois do teste do Tiago à GUI nova; antes chamada «F2c, 2.ª ronda»):** tocar no alvo do cartão atual centra o lugar e faz piscar o «localizar», sem abrir o painel; «Ver lugar» no cartão abre o painel do lugar. Menu de três barras como mais um separador (abre no lugar do painel e, ao fechar, volta ao separador anterior intacto; a 390 px ocupa o ecrã com «Fechar»). Grupo «Procurar» com as opções Peça | Lugar. O rótulo do alvo esconde-se abaixo de 9 px de texto no ecrã. Os erros do browser vão para o registo de atividade (`erro_cliente`). **Feito** (`cbb189b`; regras em `privado/decisoes.md`, 2026-11-16 F2d); capturas `docs/gui/screenshots/redesenho/F2c_{antes,depois}_*`.
- **F2e (2026-11-17, teste do Tiago no iPhone):** o menu e os painéis (lugar, «à mão») entram e saem em ≈ 180 ms ease-out (sem animação com `prefers-reduced-motion`); «Fechar» passa a um ícone X com `aria-label`; toque duplo no tabuleiro só com toque (o simples espera 250 ms; o duplo aproxima 2× no ponto, até uma célula ser ⅓ da menor dimensão do ecrã; nunca abre painel nem escolhe cartão; `touch-action: none`); «Ver lugar» do cartão mostra a sugestão do cartão ao lado da arte (com «Encaixa») e «Voltar ao cartão». **Feito** (regras em `privado/decisoes.md`, 2026-11-17 F2e; capturas `docs/gui/screenshots/redesenho/F2e_{antes,depois}_*`).
- **OK do Tiago à F1b–F2e (2026-11-18):** a GUI nova da F1b à F2e fica aprovada (`privado/decisoes.md`, 2026-11-18).
- **F2f (2026-11-18, Tiago: «as sugestões aparecem sempre no tabuleiro»):** os alvos de todas as entradas da fila do Montar (também «Colocar aqui») ficam desenhados com outro lugar selecionado ou o painel aberto; o do cartão atual forte e com rótulo, os outros ténues sem rótulo e escondidos enquanto o zoom ≤ 1,3 × o de «caber tudo» (`FRACO_ZOOM_REL`; ao início era 16 px absolutos, que só serviam a 1366 px); tocar num ténue à vista escolhe o cartão; a seleção de um lugar é branca tracejada com véu, distinta dos alvos âmbar; os alvos acompanham a fila sem recarregar. **Feito** (testes `tests/test_gui_novo_f2f.py`; regras e «decisões minhas» em `privado/decisoes.md`; capturas `F2f_{antes,depois}_*`).
- **Fase de desempenho («antes da F4») — FECHADA (Tiago, 2026-11-16):** critérios 3, 4 e 5 [V]; 1 e 2 aceites como estão (`docs/diagnostico/gui/DETALHE.md` §11.13, `privado/decisoes.md`).
- **F4 — Grupos soltos no tabuleiro**, só para os grupos que já existem. Plano aprovado em 2026-11-18: [`F4_PLANO.md`](F4_PLANO.md) (B0 documentos; antes do B1 a mini-fase **F3½**: uma pose manual nunca esconde a suspeita de orientação, para todas as peças; feita em 2026-11-18). **Feita do lado do código (2026-11-19):** B1 `mesa.jsonl`, B2/B2b servidor e critério único de rotação, B4 GUI nova (mostrar, mover, rodar, fixar, soltar, desfazer), B5 medição: critérios 11–15 [V] (`privado/decisoes.md`, 2026-11-19 «F4 B5»); a abertura de `/novo/` ficou +1,4 s mais lenta (espera pelo `/api/grupos`, fora dos critérios, para o Tiago decidir). Capturas `F4_{antes,depois}_*`. Falta o OK do Tiago (PC e iPhone, fixar fisicamente ≥ 3 grupos, um deles de 1 peça).
- **Correções dos grupos soltos (2026-11-29, feedback do Tiago de 2026-11-28):** «Tirar do tabuleiro» (X vermelho no canto do grupo escolhido e no painel, desfazível); «Tirar o grupo inteiro do lugar» devolve o grupo à lista (Q10 a invertida); grupo só mostrado tracejado com a etiqueta «solto», fixado sem contorno; «Pré-visualizar» / «Localizar»; chip «lugar provável»; faixa «Desfazer» depois de cada ação de grupo (também «Pré-visualizar», que deixa de estar fora do desfazer). Capturas `docs/gui/screenshots/2026-11-29/`.
- **F4b — Grupos propostos pelo programa entre peças soltas (nova, 2026-11-11; desde 2026-11-29 na fase do céu).** O teste físico dos 10 quadrados de 2026-11-10 deu 10/10 (§8.6). Cada grupo proposto só passa a grupo depois de o Tiago o confirmar fisicamente; a confiança segue a regra do §8.3; há contador de acertos e falhas.
- **F4c — Verificar as junções de um grupo largado junto ao montado (nova, 2026-11-12; desde 2026-11-29 na fase do céu).** Ver §4.9 («Verificar as junções ao largar um grupo»). Vem depois da F4b. Só afirma no céu e com ≥ 4 junções; fora do céu responde «não sei» até haver calibração por zona (Tiago, 2026-11-12).
- **F3 — Peças e Importar.** **Feita do lado do código (2026-11-29d)**, à espera do OK do Tiago: «Peças» (um bloco por saco, peças antigas por folha, filtros com a legenda das molduras, descartadas só em «Todas», miniaturas só na área visível, painel da peça solta com «Mais opções › Não é uma peça / está repetida» e «Desfazer»), «Importar scan» (três passos, saco proposto pelo servidor, fila com Cancelar/Repetir, mensagem do fim com «Ir montar» / «Ver o saco»), os dois na largura toda; a lupa numa peça solta abre o painel da peça solta. Regras em `privado/decisoes.md` (2026-11-29d); capturas `docs/gui/screenshots/2026-11-29d/`. Ficam para a F5: «Corrigir recorte» pela GUI antiga, ▲/▼ da fila de importação (I7), a fila inteira e a nota dos ficheiros (I8) no Diagnóstico.
- **F5 — Corrigir recorte e Diagnóstico.** **Parte 1 feita do lado do código (2026-11-29e)**, à espera do OK do Tiago: «Corrigir recorte» na GUI nova (entradas no painel do lugar, da peça solta e do grupo; «Tirar»/«Acrescentar», «Como fica», gémea, «Voltar ao recorte automático», desfazer), miniaturas vivas, «Ajustar posição» em «Mais opções» (±15°, folgas em números); motor partilhado com a GUI antiga (`privado/decisoes.md` 2026-11-29e; capturas `docs/gui/screenshots/2026-11-29e/`). **Parte 2 feita do lado do código (2026-11-30)**, à espera do OK do Tiago: o ecrã «Diagnóstico» (menu; Números das sugestões, Atividade com a fila inteira, Problemas reportados, Peças suspeitas, Rejeições e acertos com «Anular» e o contador «alta», Buracos, Manutenção; P####, classe e mm só aqui), ▲/▼ da fila de importação, «Mudar de saco» (a folha inteira, com desfazer) e as folhas de montadas e de blocos em «Importar › Mais opções»; nenhuma ligação da GUI nova abre a antiga; destino de cada elemento na coluna «GUI nova (2026-11-30)» de [`F0_INVENTARIO.md`](F0_INVENTARIO.md) (`privado/decisoes.md` 2026-11-30; capturas `docs/gui/screenshots/2026-11-30/`). **A F5 fica feita do lado do código; a F6 espera pelo OK do Tiago.**
  - **«Ajustar posição» (editor de pose, P8; Tiago, 2026-11-16):** por omissão só a peça e a linha e a pega de rotação, sem contornos por cima; os contornos ficam atrás de «Mostrar contornos», desligado por omissão (proposta do Claude, a confirmar na maquete); as folgas medidas aparecem como números no painel, não como linhas no tabuleiro. A pose manual é para ajustes finos (até ±15°, proposta); as rotações maiores fazem-se pela âncora, com «Rodar a peça 90°» (backlog em `privado/decisoes.md`, 2026-11-16).
- **F6 — A GUI nova passa a ser a de omissão;** remove-se a antiga e o interruptor; atualiza-se `docs/gui-design.md`. **Passo 1 feito do lado do código (2026-11-30)**, à espera do teste do Tiago: a nova abre em `/` (a antiga em `/antiga/`, sem ligações da nova para ela; `/novo/` leva a `/`; as duas páginas com `Cache-Control: no-cache`; `--ui` e `tools/abrir_mesa.ps1` abrem a nova) e passaram da antiga as três coisas que o Tiago escolheu: «Ver encaixe» (painel do lugar vazio e D › Buracos), os pares de peças soltas rejeitados em D › Rejeições (com «Anular» e desfazer) e copiar/guardar a imagem de uma peça (botão direito e «Mais opções»); os números dos lugares candidatos dos grupos não passam (decisão do Tiago). Guião de teste único: [`privado/TESTE_GUI_NOVA.md`](../../TESTE_GUI_NOVA.md) (`privado/decisoes.md` 2026-11-30, F6 passo 1; capturas `docs/gui/screenshots/2026-11-30-f6/`). **Passo 2 (remover a antiga, a rota `/antiga/` e os testes dela) só depois do OK do Tiago.**

Cada fase fecha com a suite verde, capturas a 1366 e a 390 px, e o OK do Tiago antes da seguinte. Os testes existentes que tenham de mudar estão listados no inventário; o commit que os muda diz quais e porquê.

## 8. Decisões do Tiago sobre o plano (2026-11-11)

Respostas às perguntas P1–P14 do plano da F0, tal como o Tiago as deu.

### 8.1 Desfazer e motivo (P1)
- Desfazer a rejeição e o motivo entram na F1 (F1b). O motivo é um **evento à parte**, ligado à rejeição, porque a pergunta «Porquê?» não bloqueia e a rejeição já está gravada quando a resposta chega.
- **Uma ação desfeita não conta**, nem como acerto nem como falha (contador `alta`, `python -m src.encaixe.fit --relatorio`, contadores futuros).

### 8.2 Fila por saco (P2)
- A fila começa pelo **saco do último scan importado**. Sem importação recente, começa pelo saco com mais «quase certo».
- O saco fica fixo até esgotar.
- «Saltar» manda a peça para o fim do saco; saltada uma segunda vez, para o fim de tudo. Só nesta sessão (não sobrevive a fechar o browser).

### 8.3 Regra do «quase certo» (P3)
- «quase certo» só por **origem × zona** com **n ≥ 10** decisões físicas e **limite inferior de Wilson (95 %) ≥ 0,80**. Tudo o resto diz «a confirmar por ti».
- Vale para gémeas, buracos e (F4b) grupos propostos.

### 8.4 Traços do «Porquê» (P4)
- 3 traços = passa com folga; 2 = passa; 1 = falha.
- **«Não testado» tem aspeto próprio**: traços vazios e as palavras «não verificado». Não se confunde com «falha».

### 8.5 Grupos (P5, P6)
- F4 fica com desenhar, mover, rodar, fixar e soltar os grupos que já existem. «Acrescentar / tirar uma peça», «Desfazer o grupo», os «+», «Junta-se a um grupo» e «O grupo já tem lugar» ficam para depois.
- «Tirar do lugar» numa peça de um grupo fixado **solta o grupo inteiro**, e o texto do botão diz isso. Tirar só uma peça fica para depois.
- «Fixar aqui» num grupo «a confirmar por ti» mantém uma confirmação de um clique.

### 8.6 Grupos propostos entre soltas: teste físico (alteração 4)
- **[V, Tiago, 2026-11-11]** Os 10 quadrados 2×2 propostos em 2026-11-10 (ligações melhor-mútuas entre soltas, todas do céu) **encaixam os 10**, incluindo os 3 com margem abaixo de 1,05 (1,044, 1,030 e 1,021). **São 10 casos**: chegam para abrir a F4b, não para calibrar uma precisão. Os quadrados 11–17 ficam para o Tiago testar onde o método começa a falhar (`docs/diagnostico/grupos_soltos/QUADRADOS.md`).
- **[V, Tiago, 2026-11-11]** Os quadrados 11–17 também encaixam, os 7: **17/17**, todos no céu, limite inferior de Wilson 95 % **0,82**. A margem não discriminou (encaixou até 1,008) e o método dos quadrados está esgotado nas soltas atuais.

### 8.7 Cartão, painéis e peças (P7–P13)
- **P7:** o cartão do Montar não tem ligação «ver na folha». Tocar na imagem da peça amplia-a e mostra a folha.
- **P7b:** «Tirar do lugar» é **neutro**. Passa a contar como falha da sugestão se outra peça acabar nesse lugar.
- **P8:** «Afinal está vazio» fica no painel, visível quando o lugar foi marcado pelo Tiago. A pose manual («Ajustar posição») fica em «Mais opções» do painel.
- **P9:** os saquinhos continuam (painel da peça em Peças, filtro «À espera»). «Descartar» fica em «Mais opções».
- **P10:** o Lugar vazio mostra a arte da caixa.
- **P10b:** em «Pôr uma peça à mão», o «Rodar» do Tiago manda, e as verificações recalculam para essa rotação.
- **P11:** as regras de captura em Importar são desenhos simples.
- **P12:** o progresso conta as colocadas mais os lugares marcados cheios pelo Tiago. «Cheia na foto, por confirmar» não conta. A barra fica.
- **P13:** «À espera» = soltas sem sugestão + guardadas à parte + pares; as descartadas só aparecem em «Todas», com marca própria.
- **P14:** o interruptor é `/novo/` (com `/?ui=novo` e `--ui novo`).

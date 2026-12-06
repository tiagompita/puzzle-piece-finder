# 2026-12-06 — Diagnóstico compreensível (Peças suspeitas, Respostas às sugestões, Validar juntas)

## Porquê

O Tiago abriu o Diagnóstico e não percebeu (1) de que é que uma peça é suspeita nem o que fazer com isso, (2) o que dizem os números de «Rejeições e acertos», (3) o que «Validar juntas» quer dele (imagens A/B, «linha falsa», «mancha»). O 1.º parágrafo do pedido (tirar a sombra das juntas) foi para a thread «Medir a sombra do scanner peça a peça».

## Decisões

- **Peças suspeitas:** cada suspeita diz em palavras o que o programa acha (título por grau: «Pode estar rodada», «Não pode estar assim: deve estar rodada», «Não encaixa com as vizinhas de nenhuma maneira», «O recorte pode estar mal lido»), cada lado em falta em frase (os lados N/E/S/W de `consistency._fail_text` traduzidos no browser), «A) Como está no programa» ao lado de «B) Como o programa sugere» (a peça com `theta + rot_alt_deg`, o mesmo sentido do «Rodar» de R0038) e a pergunta «Como está a peça na mesa?». Respostas: «Está como B: rodar» = `acao: rodar` com os graus sugeridos (inversa `rodar_desfazer`; conta como «lugar certo, rotação errada» no contador da regra que pôs a peça, que é verdade); «Está como A: está certa» = falso alarme, agora com um só clique (a nota opcional saiu; desfazer = restaurar). Recorte: a peça ao lado da gémea (gémea rodada 180° para comparar), «Não: corrigir o recorte» / «Sim: o recorte está bem». P#### e o texto técnico em «Detalhes técnicos» (fechado).
- **Painel do lugar:** o mesmo bloco aparece quando a peça do lugar é suspeita, com «Nenhuma: ajustar à mão» (abre o «Ajustar posição», que já grava a pose manual). A suspeita é pedida a `/api/suspeitas` depois de o painel carregar (não o atrasa).
- **Servidor:** `_susp_extra` acrescenta a cada item `theta_deg` (pose no tabuleiro), `lote`, `n_no_lote`, `rodavel` e, no recorte, `gemea_theta_deg`/`gemea_lote`/`gemea_n_no_lote`. O `consistency` não mudou (nem a assinatura dos falsos alarmes).
- **Rejeições e acertos → «Respostas às sugestões»:** uma frase por tipo («Respondeste a N: X estavam certas, Y erradas»), a tabela em «Números» (fechada), uma introdução que diz quando é preciso lá ir (pausa → «Reativar», «Não encaixa» por engano → «Anular»). Rejeições e pares com saco · nº e o lugar em palavras; a meta (rank, custo, margem…) em «Detalhes técnicos».
- **Validar juntas:** quadro «Para que serve / O que fazer», cada desenho com nome e o que faz («Hoje», «A · tira a sombra cortando», «B · pinta a sombra»), perguntas em frase e respostas em frases de quem olha. As chaves gravadas (`recorte_certo`, `corta`, `sombra`, `fundo`, `nao_sei`, `bom`, `linha_falsa`) não mudaram, por isso a análise e os critérios da ronda de 2026-12-03 valem igual. A aba fica: é o único caminho honesto para decidir o desenho das juntas (as três rondas anteriores falharam contra medidas do próprio programa).
- Cabeçalho do Diagnóstico: diz que só «Peças suspeitas», «Problemas reportados» e «Validar juntas» pedem resposta.

## Prompt verbatim

> Na página diagnósticos, as peças suspeitas, eu sinto que não está super intuitivo. Ou seja, ele aqui indica que uma peça é suspeita, mas não está intuitivo no que é que a peça é suspeita. O que é que o programa quer me dizer sobre isso. Por exemplo, se ela é suspeita de ela estar nesta posição, mas o programa suspeita que a verdadeira posição é outra, devia aparecer a posição original e ao lado a posição suspeita. E eu aqui coloco se é verdade ou mentira. E eu, quando coloco mostrar no tabuleiro, deve-me aparecer aqui, eu devo ter aqui as opções para dizer se a peça está realmente certa ou se tem que ajustar. E se ajustar, ele guarda. Está a entender? Depois, por exemplo, rejeições e acertos. É imensa informação que para mim isto não me diz nada e não consigo dizer nada com isto. Não sei se suposto. Isto está aqui à mostra para mim, só que não me diz nada. Tem aqui boas informações que só o programa é que entende.
>
> No diagnóstico, a aba "Validar juntas" não me parece estar intuitivo também. Eu estou a ver a imagem hoje, a imagem A, e não percebo o que é suposto demonstrar, e a imagem B também não consigo perceber. Uma coisa que eu notei aqui é que as peças não estão perfeitamente encaixadas, também porque a sombra influencia isso. No geral, pelo que me pareceu, pelo menos ao clicar, mostrar a linha do recorte, o programa parece detectar bem o recorte. É a tal coisa. Eu não consigo perceber o que é suposto esta janela fazer. Não consigo dar uma opinião concreta sobre isto. Não percebo o que é a linha falsa, a mancha. Não sei o que é suposto ir fazer.

## 2.ª volta (2026-12-06, tarde)

O Tiago viu as capturas: «Há muita informação, a interface tem de ser intuitiva, poucas palavras e direta ao assunto». Cortado: suspeita = título-pergunta («Está rodada 90° para a esquerda?», «Recorte mal lido?», «Não encaixa aqui?»), duas imagens «Agora» / «Sugerido», botões «Rodar» / «Está certa» / «Ajustar» / «Ver no tabuleiro»; a explicação e os lados em falta atrás de «Porquê?». «Respostas às sugestões»: uma linha por tipo («12 certas, 1 errada»), «Números» só com respostas. «Validar juntas»: uma frase («Qual tira melhor a linha preta entre as peças? Olha para a peça do meio.»), perguntas «A ficou bem?» / «B ficou bem?», respostas curtas, nota fechada. As chaves gravadas não mudaram.

## Resultado para o Tiago

**Consegui**
- Peças suspeitas: cada peça diz em palavras o que o programa acha, mostra «como está» ao lado de «como o programa sugere» e pergunta como está na mesa. Respondes com um botão («rodar» ou «está certa»), sempre com «Desfazer».
- «Mostrar no tabuleiro» abre o lugar com as mesmas perguntas e mais «Ajustar à mão», que grava.
- «Rejeições e acertos» passou a «Respostas às sugestões»: uma frase por tipo; os números estão escondidos.
- «Validar juntas» explica para que serve e o que fazer, e as perguntas e respostas são frases.

**Não consegui / ficou por fazer**
- Não vi o ecrã com as tuas peças reais: só com um projeto de teste.

**Onde verificar**
- `docs/prompts/2026-12-06-diagnostico-compreensivel.md`, `src/web/novo/diagnostico.js`, `src/web/novo/validacao.js`, `src/web/novo/novo.js`, `src/server.py` (`_susp_extra`), `tests/test_gui_novo_suspeitas.py`.

## Resultado técnico

Testes da área (`tests/test_gui_novo*.py tests/test_server*.py tests/test_lint.py`) num venv Linux (Python 3.13, Chromium 158 de `/opt/pw-browsers`): 497 passam; 8 falham também no `main` sem estas mudanças (5 × `test_gui_novo_telemovel::test_pc_igual_*`: largura do texto do cabeçalho difere das fontes do Windows da referência; 2 × `test_server_ligacao_fechada`; `test_gui_novo_f4::test_criterio_14…`: frames de 33–50 ms num Chromium sem GPU) [V]. Testes novos: `tests/test_gui_novo_suspeitas.py` (3). `tools.verify` e a prova da GUI não corridos aqui (os ativos de `projects/alpes` não estão no git): correr na máquina do Tiago [NT].

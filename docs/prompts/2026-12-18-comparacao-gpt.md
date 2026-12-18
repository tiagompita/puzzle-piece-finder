# 2026-12-18 — Comparar a extração do Claude com a do GPT e juntar o melhor

## Porquê

O Tiago deu o mesmo prompt (`2026-12-18-extracao-pecas.md`) ao GPT e a esta thread. O GPT acabou primeiro, com uma
«face sem sombra» à parte do índice que cumpria os critérios de forma. O Tiago pediu que, depois de o Claude
acabar, este verificasse o trabalho do GPT, comparasse e juntasse o que o GPT fez melhor.

## Decisões

- Nenhum número do relatório do GPT foi aceite sem ser medido de novo com as ferramentas da ronda do Claude.
- Entrou no código tudo o que o GPT fez e se confirmou: as regiões perdidas, a rapidez, a face (desligada).
- O passo do GPT corre a seguir às baías e o «peça inteira» do Claude no fim: fica a união das duas recuperações.
- A face NÃO foi ligada ao desenho nem ao encaixe: muda o que o Tiago vê e as calibrações; é decisão dele.
- O PC do Tiago não foi mexido (ramo `codex/extracao-contraste` com trabalho por guardar); só uma cópia em
  `scratch/copia_gpt/` (patch + ficheiros novos), fora do git.

## Prompt verbatim

(mensagem do Tiago no chat do projeto, 2026-12-18 03:33, depois de colar os dois relatórios do GPT)

> Eis o seguinte, o Claude ainda está a correr e o GPT já acabou há algum tempo. Isto foi o que ele disse. A meio
> disso eu mandei-lhe outra mensagem para ele continuar e pronto, é isso. O que eu quero é que depois do Claude
> acabar, ele verifica o trabalho feito pelo GPT, faz comparações e junta aquilo que o GPT fez melhor do que ele.
> Deixa o Claude acabar e só depois é que fazemos a comparação.

## Resultado para o Tiago

**Consegui**
- Verifiquei o trabalho do GPT de raiz, com as minhas medições (não copiei os números dele). Confirma-se quase tudo.
- O GPT recuperava 5 peças com mordidas médias que eu não apanhava; eu apanhava 2 casos que ele não (peças encostadas, metade perdida). O programa passa a fazer as duas coisas: em 57 folhas melhoram 13 peças e nenhuma das folhas antigas muda.
- Ler uma folha demora metade do tempo (trabalho do GPT), com os mesmos recortes.
- A «face sem sombra» do GPT fica no programa, desligada. É ela que tira os dentes (saco 5 verde n.º 111; laranja n.º 104, 117 e 112), dá à mesma peça a mesma forma no verde e no laranja e deixa as peças gémeas mais parecidas entre si.

**Não consegui / ficou por fazer**
- A face ainda não está ligada a nada: no programa continuas a ver os dentes. Ligar é uma decisão tua.
- O GPT disse «zero mordidas grandes»; com outra divisão dos dados dá 2 em 133. Uma parte da correção dele foi afinada à mão para essas mesmas peças: funciona, mas é frágil.
- A face só aprendeu com os teus recortes em papel verde. No laranja parece bem, mas não há recortes teus para confirmar.
- A face da n.º 54 do saco 2 verde tem um defeito pequeno no cimo.
- O teu PC continua no ramo do GPT, com o trabalho dele por guardar: não fiz o pull.
- Os testes de browser não correram na nuvem. Há 5 testes a falhar que já falhavam antes destas rondas.

**Onde verificar**
- `docs/diagnostico/segmentacao/COMPARACAO_GPT.md` (a comparação, com os números)
- `docs/diagnostico/segmentacao/CONTRASTE.md` (o relatório do GPT)
- `docs/prompts/2026-12-18-comparacao-gpt.md`, `docs/decisoes.md` (2026-12-18, comparação)
- `/mnt/project-files/extracao-2026-12-18/claude-gpt.html` (14 peças, 5 versões lado a lado)

**Precisa de ti**
- Onde ligar a face sem sombra: no desenho das peças (recomendado), também nas sugestões, ou em lado nenhum por agora.
- Dizer se posso passar o teu PC para o main (guardo primeiro o trabalho do GPT; já tenho uma cópia).
- Pintar 10 a 15 bordas em peças no papel laranja, se quiseres confirmar a face no laranja.

## Resultado técnico

- Pormenor e tabelas: `docs/diagnostico/segmentacao/COMPARACAO_GPT.md`.
- Índice, 57 folhas contra `bec2864`: Claude 8 peças, GPT 10, junto 13; 0 no golden nas três. Só do GPT: saco 1
  extra n7 (+10,2 mm²) e n8 (−4,2), saco 2 verde f1 n20 (+16,9), saco 12 f2 n26 (+14,2), saco 2 laranja f1 n32
  (+12,5); só do Claude: saco 12 f1 n2 (+175,6), saco 13 n38 (+148,2). Vistas uma a uma na imagem.
- Face, validação cruzada por folha (133 arestas): mordidas > 0,5 mm 2 (GPT: 0), pior 0,558 mm (0,491), média
  0,097 mm, p95 médio 0,269 mm; sem `_protect_edge` 7 mordidas, média 0,093. Critério 2 [F] por 2 peças, 3 [V].
- Face, pares verde/laranja (emparelhamento do `medir.py`): RMS mediana 0,297 / 0,249 mm, área −0,6 / +0,1 mm²,
  0 entalhes, 324 formas com 4 cantos. Critérios 4 e 5 [V]. Sem `_protect_edge`: 0,273 / 0,240 mm.
- Face, E-sym (131 arestas no treino): gémea 0,189 / 0,186 mm contra 0,304 / 0,383 no índice; margem mínima à
  não gémea 0,410 / 0,435 contra 0,302 / 0,285; top-1 20/20 nos dois sentidos.
- Tempo, 10 folhas dos sacos 2 e 5, uma de cada vez: base 54,3 s, Claude 55,9 s, GPT 27,6 s.
- Testes: `tests/test_scan_contrast.py` (GPT) + `tests/test_extracao_inteira.py` + área: 123 passam. Suite sem os
  testes de browser: 1198 passam, 1 saltado, 5 falham, todas iguais em `bec2864` (`test_guarda` ligação, 2 ×
  `test_server_ligacao_fechada`, `test_rotacao::test_orient_by_image_orders_the_two_orientations`,
  `test_board_interface::test_board_js_runs_with_only_the_declared_interface`). Testes de browser [NT].
- Verify completo: corrido pelo pre-commit do commit (código 0, senão o commit não existia).
- `graphify update .` não correu (não instalado na nuvem).
- Pendentes técnicos: a face não tem caminho de treino no produto; dois cortes aprendidos (`recorte_aprendido` e
  `scan_face`) é dívida, a face deve substituir o outro quando for ligada; `_protect_edge` tem constantes afinadas
  nas peças de teste; `_broken_strip` usa um branco absoluto (o `_frame_line_mask` mede contra o papel);
  `test_rotacao` e `test_board_interface` por corrigir no main.

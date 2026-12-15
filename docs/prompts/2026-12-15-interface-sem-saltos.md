# 2026-12-15 — A interface não salta debaixo do rato

## Porquê
O Tiago perdeu cliques porque a interface salta enquanto carrega: na página dos reports, «Ver no tabuleiro» abre o painel da peça e a folha digitalizada chega quase um segundo depois, empurrando os botões (incluindo o «Fechar» do report) para baixo do rato. Foi assim que tirou sem querer um grupo do céu. Depois apareceram dois reports abertos iguais para a peça da linha 18, coluna 33 (dois «Enviar» enquanto o programa estava ocupado).

## Decisões
- Corrigir na raiz: espaço fixo para tudo o que chega depois (imagens e o bloco da suspeita), não só nesse ecrã.
- Rede para o que ainda mexer: ignorar o clique de rato num botão que veio ter com o rato parado nos 400 ms depois de a página mudar (todos os botões, não só os destrutivos). O toque fica de fora (travava toques legítimos).
- Reports: um report igual a um aberto (mesmo tipo, mesma peça) junta-se ao aberto sem perder texto; «Enviar» desliga-se enquanto envia. Os dois do PC (R0040/R0041, sem texto) ficaram num só: R0041 eliminado (reversível) com nota, R0040 aberto para o Tiago.

## Prompt (verbatim, parte relevante)
> Uma coisa chata que está a acontecer é, eu estou na página dos reportes, eu clico em mostrar um tabuleiro para verificar se a peça está com o recorte correto. [...] a pré-visualização da página onde ela é encontrada, ou seja, da digitalização, por vezes demora [...] Eu já tenho o meu rato por cima do botão fechar, só que essa pré-visualização da folha aparece e o que puxa o UI para baixo e acaba por eu falhar no clique [...] O ideal era que houvesse talvez o espaço reservado e o UI não se mexesse quando as coisas ainda não estivessem carregadas, entendes?

> A peça da linha 18, coluna 33, aparece dois botões de fechar e eliminar o reporte. [...] Existem dois reportes abertos para essa peça. Isso não devia acontecer. E provavelmente aconteceu porque eu cliquei 2 vezes no reporte, em criar reporte, enquanto o programa estava a carregar.

## Resultado para o Tiago
(ver a mensagem final da thread «Impedir a interface de saltar ao carregar»)

## Resultado técnico
Ver `docs/decisoes.md` 2026-12-15 «A interface não salta debaixo do rato; reports repetidos juntam-se».
- Medido [V, Chromium headless 1366 × 768, folha A4 ao alto (495 × 700) segura até o teste a soltar]: antes, «Tirar do lugar» descia 103,6 px quando a folha chegava (y 420 → 524), CLS 0,0148 nesse único salto; depois, «Tirar do lugar», «Corrigir recorte» e «Algo está errado» exatamente no mesmo sítio, CLS 0,0000 (`test_folha_atrasada_nao_empurra_os_botoes_do_painel`).
- Guarda: `test_guarda_trava_o_botao_que_veio_ter_com_o_rato_parado`, `test_guarda_distingue_dois_fechar_de_reports_diferentes`, `test_guarda_deixa_passar_rato_que_se_mexeu_o_mesmo_botao_e_o_teclado` [V].
- Reports: `test_enviar_report_duas_vezes_da_um_so_report` (duplo clique = 1 report), `test_servidor_junta_report_repetido_sem_perder_texto` («torta · e comida»; outro tipo = outro report; depois de fechado volta a abrir-se um novo), `test_merge_text` [V].
- PC: confirmado R0040 (15:08:08) e R0041 (15:08:26), P0856 (18,33), `mal_lida`, sem texto, mesma captura; R0041 eliminado por `python -m src.reports --delete` com nota «duplicado de R0040».
- Testes da área (GUI nova, servidor, reports, lint): 428 passam; 7 falham, todos também sem esta ronda: critério 14 do arrasto e 5× `test_pc_igual_*` (ambiente Linux, já conhecidos) e `test_m1_recarga_a_meio_do_arrasto_direto_nao_da_erro` (intermitente: 4/12 no main, 2/10 nesta ronda sem a guarda, 1/10 com ela).
- Ajustes a testes: `test_gui_novo_f6.py` usa o rato no centro da miniatura para o botão direito (`_direito`); a guarda desliga-se sob `navigator.webdriver`.
- [NT] no browser real do Tiago (Windows); Firefox não tem a API de CLS, a guarda não depende dela.

# 2026-12-17 — crescer e juntar grupos soltos

## Porquê

O programa sugeria grupos feitos só de peças soltas e lugares no tabuleiro, mas nunca «esta peça solta encaixa num grupo
que já tens na mesa», nem dois grupos soltos que encaixam um no outro.

## Decisões

* Cartões no Montar «peça a peça» (onde o Tiago os pediu), no fim do saco da peça solta; as sugestões para o tabuleiro
  não mudam e uma peça com cartão do tabuleiro não tem cartão destes.
* Uma sugestão = uma solta com as suas ligações (a um grupo, ou a dois: conectora) ou dois grupos ligados diretamente;
  confirma-se de uma vez na mesa. «Encaixa» / «Não encaixa», sem «Só algumas».
* Regra às cegas: custo <= 1,2 e margem >= 1,5 por ligação (a margem é o que separa); ver `docs/diagnostico/juntar/CEGO.md`.
* Ação nova `section_reshaped` (o grupo mantém o id e a posição na mesa; desfazer repõe os grupos absorvidos).

## Prompt verbatim

> Uma pergunta. O programa tem implementado uma função para que, caso encontre novas peças soltas que encaixem a um grupo
> solto, para sugerir esse encaixe? Ou seja, poderia haver uma opção na parte da janela peça a peça, sugestões para peças
> soltas se encaixarem a grupos soltos, e se validar, peça fica encaixada ao grupo solto. O que não deve mudar, sugestões
> de aparecer para encaixar no puzzle, já está montado, e também para os grupos soltos não devem deixar de aparecer como
> sugestão quando existir para o puzzle que já está montado. Entendes a minha ideia?
>
> Ah e tambem para juntar à ideia, o programa tambem deve verificar se eventualmente grupos soltos se encaixam com outros
> grupos soltos que se podem ir formando. Exemplo: é adiciona uma peça unica a um grupo solto e essa peça era sugerida
> para 2 grupos soltos, logo era conectora desses dois grupos, se tudo se validar fisicamente, ficar tudo num grupo só
>
> Avança para a implementação destas duas ideias

## Resultado para o Tiago

**Consegui:** no Montar, peça a peça, aparecem cartões «Junta a um grupo», «Junta dois grupos» e «Liga dois grupos».
«Encaixa» junta tudo num só grupo e «Não encaixa» não volta a sugerir; os dois têm «Desfazer». As sugestões para o
tabuleiro continuam iguais. Testado às cegas com peças já montadas: cerca de 9 em 10 certas (no céu quase todas, na
montanha e no vale 3 em 4).

**Não consegui / ficou por fazer:** hoje não há nenhuma sugestão nos teus dados (as únicas que o programa via são peças
que tiraste dos grupos); aparecem com sacos novos. Poucas sugestões na relva.

**Onde verificar:** `src/juntar.py`, `docs/diagnostico/juntar/CEGO.md`, `docs/decisoes.md` (2026-12-17 crescer e juntar).

## Resultado técnico

* `src/juntar.py` (novo): `layout_grupo` (rot_local, ou pela pose nos grupos do legado), `montar`, `propostas`
  (dentro de `soltas.propostas`, chave `juntar`, mesmos custos), `proposta_de_id` (ids `X-`), `estado`,
  `recusadas_dos_grupos`. `soltas.ligacoes_recusadas` lê também os `X-`; `propostas.procurar` também (imagem).
* `src/state.py`: `Section.juntas`, ação `section_reshaped`, `reshape_section` / `unreshape_section`.
* `src/confirm.py`: `grupo.acao` `juntar` / `desjuntar` (inversas uma da outra); `nao_tenho` / `repor` como antes.
* `src/montar.py`: `fila(juntar=)`, cartões `tipo: juntar`; `src/server.py`: `Gui.juntar_por_responder`, SSE
  `fetch_changed` quando a lista muda; GUI `juntarCartao` em `src/web/novo/grupos.js`.
* Às cegas [V]: escolha (semente 17) 27/29 com 1,2 / 1,5; validação (semente 29) 42/47. Nos dados do Tiago 0 sugestões.
* Testes: `tests/test_juntar.py` (8), `tests/test_server_juntar.py` (2), `tests/test_gui_novo_juntar.py` (1, Playwright).

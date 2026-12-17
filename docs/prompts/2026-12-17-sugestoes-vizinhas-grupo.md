# 2026-12-17 — sugestões de lugar vizinhas verificadas como grupo

## Porquê

Com «Só onde já há peças ao lado» desligado, o Montar mostrava 4 ou mais sugestões lado a lado, mas «Grupos soltos ›
Sugestões de grupos» estava vazio. O Tiago: ou os lugares estão errados, ou o programa tem de verificar se essas peças
encaixam entre si e mostrá-las como grupo (e baixar a confiança quando não encaixam).

## Decisões

* Causa: o limite da junta (custo ≤ 2,0, medido no céu) recusava 37 % das juntas verdadeiras na relva; os lugares, na
  maioria, têm forma aceite e imagem a 0 %. Não é um defeito dos grupos soltos.
* Regra nova `soltas.veredito` (encaixam / não encaixam / dúvida), por zona; números em
  `docs/diagnostico/soltas/VIZINHAS.md`; registo em `docs/decisoes.md` 2026-12-17.

## Prompt verbatim

> Uma coisa que continua a acontecer e eu ainda não percebo porque é que não é sugerido grupos. Por exemplo, se eu
> desligar a opção de só onde já há peças ao lado, eu vejo sugestões onde existe 4 ou mais sugestões uma ao lado das
> outras. Ou seja, formariam um grupo solto. Formariam um grupo de 4 ou mais peças. E essas sugestões aparecem aqui. Só
> que nos grupos soltos não aparece nenhuma sugestão. Por isso, ou os lugares prováveis estão errados e não devia estar a
> dizer que o lugar provável é aí, porque se não é possível formar um grupo de 4 ou mais peças nessas posições, é que
> provavelmente essa peça não é daí. Por isso, se nas sugestões das peças uma a uma está a aparecer um grupo de 4 ou mais
> peças, o programa tem que validar se essas peças de facto se encaixam e não mostrar também só sugestões de peça a peça.
> Já que está a mostrar várias sugestões, peças uma ao lado das outras, para aumentar a confiança dessa sugestão, deve
> verificar se as outras sugestões ao lado das outras peças também se encaixam-se com essa, de forma a criar um grupo
> solto, entendes?

## Resultado para o Tiago

**Consegui:** as sugestões lado a lado passam a ser verificadas entre si. Quando encaixam, aparecem como grupo em
«Sugestões de grupos», com as linhas e colunas onde foram sugeridas, e o cartão do Montar diz que forma um grupo e vem
primeiro. Quando duas não encaixam, as duas descem para o fim. Com os teus dados de hoje: 3 grupos (de 6, 5 e 4 peças),
antes nenhum.

**Não consegui / ficou por fazer:** quando a sugestão de um lugar está errada, o programa ainda não experimenta as
outras candidatas desse lugar para ver qual encaixa nas vizinhas.

**Onde verificar:** `docs/diagnostico/soltas/VIZINHAS.md`, `docs/decisoes.md` (2026-12-17), `src/soltas.py`.

## Resultado técnico

* `src/soltas.py`: `veredito`, `_medidas_par`, `_cor_decide`; `pares_previstos` devolve rms/dE/pen/cor_decide/veredito;
  `ligacoes_previstas` sem `custo_max`; `validacao_vizinhas(pares, grupo_de)`; `propostas` junta as contradições às
  recusadas no teste dos contactos e dá `lugares` às propostas pelo lugar. `src/server.py`: `lugares` na lista.
  `src/web/novo/novo.js` (`vizGrupo`, texto «forma um grupo», ordem), `grupos.js` (`lugaresTxt`).
* Medido na cópia do projeto do PC [V]: juntas 22 encaixam / 8 dúvida / 5 não (antes 5 ligações pelo lugar); 3 propostas
  (6, 5, 4 peças); cartões só com «não» 25 → 4. 185 s a frio (custos do monte inteiro, como o servidor já fazia).
* Juntas certas vs falsas por zona (`tools/diagnostico/soltas/juntas_regra.py`) [V]: relva 63 → 94 % / 3 → 7 %;
  montanha 83 → 94 % / 3 → 5 %; céu igual.
* Testes: `tests/test_soltas.py`, `tests/test_server_soltas.py`, `tests/test_gui_novo_soltas.py` (+1),
  `tests/test_gui_novo.py` (+1), `tests/test_lint.py`, f4b: passam no contentor. Suite completa e `tools.verify` não
  corridos no contentor (sem `pieces/` do projeto no git) [NT].
* Físico [NT]: nenhum dos 3 grupos montado na mesa.

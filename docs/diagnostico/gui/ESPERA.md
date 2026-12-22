# A espera até à próxima peça (2026-12-22)

O que se mede: do clique em «Encaixa» até o cartão seguinte estar à vista, com os botões ligados e a imagem carregada.

## 1. O problema

No PC (Windows, processador rápido, duas janelas do programa abertas) a peça seguinte demorava 15 a 24 s. As medições
anteriores, com uma janela e o servidor parado entre cliques, davam 1 a 3 s: mediam um caso que não é o de quem monta.

O registo do servidor mostrava a mesma conta a demorar 0,6 s sozinha e 11,8 s com outras a correr ao mesmo tempo. Repartir
um processador por 5 tarefas explica 5 vezes mais, não 20.

## 2. A causa [V na origem do CPython e em simulação; NT num Windows a sério]

O servidor corria com `sys.setswitchinterval(0.0005)` (0,5 ms, `DETALHE.md` §6). No Windows o CPython espera pelo GIL em
milissegundos inteiros (`Python/condvar.h`, `PyCOND_TIMEDWAIT`: `(DWORD)(us/1000)`), por isso 0,5 ms é uma espera de 0 ms:
cada fio à espera volta a pedir o GIL sem parar, e o que está a trabalhar perde-o a cada passo. Um fio sozinho não perde
nada, por isso o servidor parado parecia rápido.

`tools/diagnostico/gui/gil_windows.py`, o mesmo trabalho repartido por vários fios (s; o ideal é não mudar). A espera do
Windows imitada no Linux com `gil_como_windows.c`:

| espera | intervalo | 1 fio | 2 fios | 4 fios | 8 fios |
|---|---|---|---|---|---|
| Linux | 0,5 ms | 0,12 | 0,15 | 0,17 | 0,17 |
| como no Windows | **0,5 ms** | 0,12 | **3,25** | **7,94** | **3,70** |
| como no Windows | 1 ms | 0,13 | 0,20 | 0,21 | 0,18 |
| como no Windows | 5 ms | 0,14 | 0,18 | 0,19 | 0,17 |

O servidor real com os dados reais e duas janelas (`espera_real.py`, espera do Windows imitada): 0,5 ms → 52 s até ao cartão e
57 s até à imagem, com a gravação em 35 s; 1 ms → 0,02 s, com a gravação em 1,5 s (mediana de 4 cliques, máximo 3,2 s). Sem
imitar o Windows, 0,5 ms → 3,7 s e 4,8 s com a imagem (8 cliques).

## 3. A correção

`GIL_SWITCH_S` passa a 1 ms; no Windows nunca menos do que isso (`apply_gil_interval`), e o relógio do processo passa a 1 ms
(`timeBeginPeriod(1)`: o do Windows é de cerca de 15 ms, e uma espera de 1 ms demoraria isso).

# Prompts por ronda

Um ficheiro por ronda de trabalho, `AAAA-MM-DD-tema.md`, para uma sessão nova perceber o que foi pedido e porquê sem o chat.

Formato:

1. **Porquê** — o problema ou feedback que deu origem à ronda (2–5 linhas).
2. **Decisões** — o que ficou decidido (inclui o que foi recusado ou adiado, com números).
3. **Prompt verbatim** — o pedido tal como foi feito, sem reescrever (quando só há reconstrução, diz-se).
4. **Resultado para o Tiago** — os mesmos três blocos da resposta final (Consegui / Não consegui / Onde verificar, e «Precisa de ti» se houver), em linguagem simples, sem pormenor técnico (regra de 2026-11-28 no `CLAUDE.md`, «Sessões»).
5. **Resultado técnico** — commits, ficheiros, números, testes, medições com [V]/[NT]/[F], decisões pendentes técnicas. É isto que o Claude do Project lê para verificar.

No fim de cada ronda: preencher os dois «Resultado», atualizar `docs/FUNCIONALIDADES.md` e dizer em `docs/HANDOFF.md` que o ficheiro está fechado.

No fim de cada prompt, o relatório final vai palavra por palavra para o «Resultado para o Tiago» do ficheiro da ronda antes de responder.

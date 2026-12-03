# 2026-12-03 — Correção de registo: o âmbito do achado do relevo

## Porquê

A ronda `2026-12-03-juntas-relevo.md` concluiu que a faixa escura S/O é quase toda a borda da própria peça escurecida no scanner, e o `APRENDIDO.md` e o `decisoes.md` passaram isso como achado geral. O Tiago discorda: muitas peças têm sombra real sobre o papel, mais difícil de ver nas escuras e nas verdes. A revisão do Claude do Project confirmou que a conclusão estava sobregeneralizada: amostra só de peças claras, perfis só em L*, resultado em mediana, interpretação física já marcada [NT].

## Decisões

- Só documentação: nota datada (correção de registo) em `docs/APRENDIDO.md`, `docs/decisoes.md` (entrada do relevo e entrada «o Tiago aceita o desenho atual») e no «Resultado técnico» da ronda do relevo; o histórico não se apaga.
- Âmbito real do achado: válido só para peças claras (L* ≥ 75), na mediana, medido só em L*; não exclui sombra projetada no papel numa fração das peças nem diz nada sobre escuras/verdes.
- Lição corrigida: antes de tirar uma coisa de uma imagem, medir se está dentro ou fora do objeto, em todas as classes de peça e com o sinal que as separa (cor, não só brilho).
- `docs/HANDOFF.md`: a premissa «sombra no contorno de encaixe» fica por decidir; uma ronda futura começa por medir a sombra pela cor, separando claras, escuras e verdes, com peças que o Tiago aponte como tendo sombra visível como verdade de terreno. Nenhuma ronda planeada agora.
- `docs/FUNCIONALIDADES.md` não muda (nada mudou para o utilizador).

## Prompt verbatim

Agente: helper. Skills: nenhuma.

Correção de registo, só documentação (sem código, sem medições, sem tocar em projects/ nem images/).

Contexto: a ronda docs/prompts/2026-12-03-juntas-relevo.md concluiu que «a faixa escura S/O é quase toda a borda da própria peça escurecida no scanner, não sombra no papel», e o HANDOFF/APRENDIDO passaram isso como achado geral que enfraquece a premissa da ronda «sombra no contorno de encaixe». O Tiago discorda: muitas peças têm sombra real sobre o papel, mais difícil de ver nas escuras e nas verdes. Revisão do Claude do Project: a conclusão está sobregeneralizada.
- Amostra só de peças claras (L* ≥ 75); escuras e verdes fora: nada se conclui sobre elas.
- Perfis só em L*, que a própria ronda diz serem pouco informativos nas claras sobre papel verde; a separação sombra/borda faz-se pela cor (croma/matiz na direção do papel), que não foi medida.
- O resultado é uma mediana; a cauda (silhueta − passo por lado, p90 +0,56 mm) é compatível com sombra real numa fração das peças; a explicação «vem dos cantos» não foi verificada.
- A interpretação física já estava marcada [NT].

Faz:
1. docs/APRENDIDO.md (3.ª ronda das juntas) e docs/decisoes.md (entrada 2026-12-03 «hipótese do relevo testada e refutada»): acrescenta uma nota datada de hoje, sem apagar o histórico, com o âmbito real: «válido só para peças claras, na mediana, medido só em L*; não exclui sombra projetada no papel numa fração das peças nem diz nada sobre escuras/verdes (o Tiago vê sombra real em muitas peças)». Corrige a lição para: «antes de tirar uma coisa de uma imagem, medir se está dentro ou fora do objeto, em todas as classes de peça e com o sinal que as separa (cor, não só brilho)».
2. docs/HANDOFF.md: onde diz que o achado enfraquece a premissa da ronda «sombra no contorno de encaixe», troca por: a premissa fica por decidir; uma ronda futura sobre sombra tem de começar por medir a sombra pela cor, separando claras, escuras e verdes, e de usar como verdade de terreno peças que o Tiago aponte como tendo sombra visível. Nenhuma ronda planeada agora.
3. Não mudes docs/FUNCIONALIDADES.md (nada mudou para o utilizador).

Fecha a ronda num ficheiro novo em docs/prompts/ (formato do README) e responde em Consegui / Não consegui / Onde verificar.

## Resultado para o Tiago

**Consegui**
- Corrigi o registo: o que se escreveu sobre a faixa escura valia só para peças claras e só como tendência geral. Agora está dito que não exclui sombra real sobre o papel em parte das peças e que nada se sabe sobre as escuras e as verdes, onde tu vês sombra.
- Deixei por decidir a questão da sombra no encaixe. Se um dia houver uma ronda sobre isso, começa por medir a sombra pela cor, separando peças claras, escuras e verdes, e usa as peças em que tu apontares sombra visível.
- Corrigi também a lição retirada: antes de tirar algo de uma imagem, confirmar se está dentro ou fora da peça, em todos os tipos de peça.

**Não consegui / ficou por fazer**
- Não medi nada de novo: esta ronda foi só de documentação. Não há ronda sobre sombra planeada.
- O programa não mudou: o tabuleiro e as sugestões estão iguais.

**Onde verificar**
- `docs/APRENDIDO.md` (secção 5b, última nota)
- `docs/decisoes.md` (entradas de 2026-12-03 sobre o relevo e sobre o desenho atual)
- `docs/HANDOFF.md` (linha «Premissa sombra no contorno de encaixe»)
- `docs/prompts/2026-12-03-juntas-relevo.md` (nota no fim da leitura do «Resultado técnico»)

## Resultado técnico

- Ficheiros tocados: `docs/APRENDIDO.md` (+7 linhas após o parágrafo da 3.ª ronda, secção 5b), `docs/decisoes.md` (+1 nota após a «Recomendação» da entrada do relevo; +1 ressalva no fim da entrada «o Tiago aceita o desenho atual»), `docs/HANDOFF.md` (+1 linha a seguir a «Para decidir (técnico)»), `docs/prompts/2026-12-03-juntas-relevo.md` (+1 nota após «Regra fixada antes»), este ficheiro novo.
- O HANDOFF não continha a frase «enfraquece a premissa»; só o cabeçalho citava o relevo e a linha «sombra no contorno pede ronda própria com plano». Acrescentou-se a linha da premissa em vez de trocar texto.
- A cauda p90 +0,56 mm (silhueta − passo por lado, mediana +0,09) confirmada no «Resultado técnico» da ronda do relevo; `hipotese.json` não foi aberto [NT].
- Finais de linha preservados por ficheiro: `decisoes.md` e `HANDOFF.md` CRLF, os restantes LF.
- Sem código, medições, nem alterações a `projects/` ou `images/`; verify não corrido (só docs). `docs/FUNCIONALIDADES.md` intocado.

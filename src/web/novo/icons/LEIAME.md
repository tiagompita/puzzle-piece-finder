# Ícones da GUI nova (/novo/)

SVG do [Lucide](https://github.com/lucide-icons/lucide), copiados sem alterações do ramo `main` do repositório em
2026-11-14 (pasta `icons/`). Licença: ISC (Lucide Icons and Contributors), com MIT (Cole Bemis) para os ícones
derivados do Feather; o texto completo está em `LICENSE-lucide.txt`, copiado do `LICENSE` do mesmo repositório.

São servidos por este servidor (nada se carrega da internet) e desenhados por máscara CSS em `novo.css`
(`.ico.i-<nome>`), com a cor do texto. Para acrescentar um: copiar o SVG para aqui, verificar que só tem
`svg`/`path`/`circle`/`line`/`rect`/`polyline` (sem `<script>`, `on*=`, `href` nem URLs externas) e acrescentar a classe em
`novo.css`; `tests/test_montar.py::test_novo_icons_local_and_licensed` verifica os dois lados.

F2 (2026-11-14): `rotate-cw`, `settings`, `flag`, `scissors`, `plus`, `sun`, `droplet` e `arrow-up-from-line`, copiados
sem alterações do mesmo ramo `main` nessa data.

F2b (2026-11-14): `search`, copiado sem alterações do mesmo ramo `main` nessa data (lupa de dois separadores).

F2c (2026-11-16): `menu` (três barras do botão «Menu»), copiado sem alterações do mesmo ramo `main` nessa data; o `ellipsis`
ficou na pasta sem uso (o menu deixou de ser «⋯»).

F5 parte 2 (2026-11-30): `package` («Mudar de saco»), `chevron-up` e `chevron-down` (▲/▼ da fila de importação), copiados
sem alterações do mesmo ramo `main` nessa data.

F6 passo 1 (2026-11-30): `eye` («Ver encaixe»), `copy` e `download` («Copiar imagem» / «Guardar imagem»), copiados sem
alterações do mesmo ramo `main` nessa data.

F4b (2026-12-01): `arrow-up-narrow-wide` e `arrow-down-wide-narrow` (ordenar a lista «Grupos soltos» pelo nº de peças:
crescente / decrescente), copiados sem alterações do mesmo ramo `main` nessa data.

2026-12-01 (ajustes da GUI): `history` (botão do histórico do desfazer, ao lado da procura): os caminhos do pacote
`lucide-static` v1.85.0 (`icons/history.svg`, ISC), no formato dos outros desta pasta (sem o comentário de licença nem a
`class` do pacote); o caminho antigo no ramo `main` do repositório já não existe.

2026-12-15: `trash` («Apagar esta importação») e `square` («Parar» uma importação a correr), copiados sem alterações do mesmo
ramo `main` nessa data.

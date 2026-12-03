# 2026-12-03 — Reorganização do repositório e README novo

## Porquê

O repositório é público e mistura código com material privado: prompts, coordenação (HANDOFF, decisões, revisão), relatórios de medição com notas pessoais, o log e os reports do projeto `alpes`, scans e a arte da caixa (Clementoni, provavelmente não redistribuível). O README está desatualizado e a raiz tem ficheiros de 2025 que já não servem (QUICKSTART, CHANGELOG, CONTRIBUTING, setup.py, notebooks/TODO, eval_matching.py solto).

## Decisões do Tiago (2026-12-03, no planeamento)

1. **Histórico:** só daqui para a frente. Não se reescreve o histórico nem se faz force push. O Tiago sabe que o que já foi publicado (incluindo ≈ 1,3 GB de imagens e os prompts) fica no histórico público.
2. **Onde fica o privado:** submódulo git privado montado em `private/`.
3. **Passa a privado:** prompts e coordenação (incl. `CLAUDE.md` e `.claude/`), dados do projeto (`projects/`), diagnósticos (`docs/diagnostico/`, e por arrasto `tools/diagnostico/` e `docs/gui/`), scans e arte (`images/`).
4. **Arranque:** só com a árvore limpa (havia trabalho por commitar em `src/face.py`, `src/render.py`, `tests/test_face.py`).

## Decisões do Claude do Project (podem ser revistas pelo Tiago)

- O repo privado é criado como **clone completo do atual** e depois podado para o conteúdo privado: assim os ficheiros privados guardam o seu histórico.
- O público fica com: `src/`, `tests/`, `tools/` (sem `diagnostico/`), `docs/` (só documentação pública nova), `private/` (submódulo), e na raiz só `README.md`, `LICENSE`, `CLAUDE.md` (curto, público), `requirements*.txt`, `pytest.ini`, `.gitignore`, `.gitattributes`, `.gitmodules`, `.graphifyignore`.
- `ARCHITECTURE.md` atual (notas datadas, nomes, evidências) vai para o privado; o público recebe um `docs/architecture.md` novo e curto.
- `docs/research/` (público) recebe sínteses curadas e despersonalizadas, escritas de novo: método + números, sem imagens da arte, sem «o Tiago».
- README em **inglês** (público), documentação interna continua em português.
- Nada é enviado para o GitHub (push) sem o OK do Tiago.

## Prompt (verbatim, para o Claude Code)

```
/plan
Agente: implementer (coordena), helper (trabalho mecânico). Skills: systematic-debugging se algo partir; cv-visual-verification NÃO se aplica (não há mudança de CV: os números do verify têm de ficar IGUAIS).

Lê primeiro docs/prompts/2026-12-03-reorganizacao.md (este ficheiro: Porquê e Decisões). Objetivo: reorganizar o repositório para ser público, com todo o material privado num submódulo git privado em `private/`, e escrever um README novo. Faz até ao fim sem perguntar, EXCETO os pontos marcados «PÁRA».

Fase 0 — pré-condições (gestor)
- `git status` tem de estar limpo (exceto este ficheiro de prompt, que se commita primeiro). Se não estiver: PÁRA e diz o que está por commitar.
- `python -m tools.verify --rapido` (timeout 900, em segundo plano) e guarda a saída: é a referência. Conta `projects/alpes/pieces` e `overlays` (vigilância).
- Cria o ramo `reorg/estrutura`. Tudo o que se segue é nesse ramo.

Fase 1 — inventário (helper, sem mover nada)
- Produz `private-mapa.tsv` (fora do git, em scratch/): cada ficheiro rastreado → destino (`publico`, `privado:<novo caminho>`, `apagar`) e motivo.
- Regras: privado = docs/prompts, docs/HANDOFF.md, docs/decisoes.md, docs/revisao.md, docs/FUNCIONALIDADES.md, docs/TESTE_GUI_NOVA.md, docs/estado-e-plano.md, docs/plano-m10-m12.md, docs/ROADMAP.md, docs/RELATORIO.md, docs/APRENDIDO.md, docs/README_proposta.md, docs/gui-design.md, docs/gui/, docs/diagnostico/, tools/diagnostico/, tools/gui/*_capturas.py e mockups, images/, projects/, CLAUDE.md (conteúdo atual), .claude/, ARCHITECTURE.md. Qualquer ficheiro que seja relatório do tipo «o Tiago testou isto» é privado. Na dúvida: privado, e lista-o no relatório.
- Apagar (ou fundir no README) = QUICKSTART.md, CHANGELOG.md, CONTRIBUTING.md, notebooks/, examples/ (se não correr), setup.py (se `pip install -e .` não funcionar). eval_matching.py → tools/.
- O gestor revê o mapa; não pergunta ao Tiago.

Fase 2 — repo privado (implementer)
- PÁRA antes de criar o repo no GitHub: o Tiago cria o repo privado vazio `puzzle-piece-finder-privado` (ou autoriza explicitamente `gh repo create --private`).
- Cria o privado como clone completo do atual (guarda o histórico), poda tudo o que não é privado, e arruma por esta estrutura: `coordenacao/` (HANDOFF, decisoes, revisao, FUNCIONALIDADES, estado-e-plano, ARCHITECTURE, …), `prompts/`, `diagnostico/` (docs/diagnostico), `gui/` (docs/gui), `claude/` (CLAUDE.md completo + .claude), e os dados com os caminhos que o código espera (`images/`, `projects/`, `tools/diagnostico/`). Escolhe a estrutura que dê menos reescrita de caminhos e justifica-a no relatório.
- Ficheiros > 100 MB (os .DNG têm ≈ 80 MB; confirma o maior) e o tamanho total (≈ 2 GB): mede e decide (normal vs Git LFS), justifica. Não envies nada sem o OK do Tiago.
- No público: `git rm` do privado (sem apagar ficheiros do disco antes de estarem no privado e verificados por contagem + sha256), `git submodule add` em `private/`.

Fase 3 — caminhos (helper; implementer revê)
- Um só sítio resolve onde estão os dados privados (ex. `src/paths.py`: `PRIVATE_ROOT` = variável `PPF_PRIVATE` ou `<repo>/private`). Valores por omissão de `--project`, imagens, golden e guiões passam por aí.
- Atualiza todas as referências (src, tests, tools, githooks, src/web): imports de `tools.diagnostico`, caminhos em literais, e comentários que apontem para docs agora privados (passam a `private/...`).
- NUNCA mudar valores de dados: `"tiago"` em `fonte`/`rot_fonte`, nomes de eventos, chaves do log. Só caminhos e comentários.
- Testes que precisam do privado: marcador `requires_private` + skip automático em `tests/conftest.py` quando `private/` não existe. O pre-commit e o `tools.verify` saem com 0 e uma mensagem clara quando `private/` não existe (clone público), e comportam-se como hoje quando existe.
- Claude Code: `CLAUDE.md` da raiz fica curto e público e importa `@private/claude/CLAUDE.md`; `.claude/` na raiz fica no .gitignore do público e vem do privado (junção de diretório no Windows via `tools/setup_privado.ps1`, sem admin). Verifica na documentação oficial que o Claude Code segue `@imports` e junções (cita o link); se não seguir, propõe a alternativa e regista em decisoes.
- graphify: `graphify-out/` continua ignorado; corre `graphify update .`.
- Pastas locais soltas na raiz (`scratch/`, `Claude outputs/`, `__pycache__/`): movem-se para `private/local/` (ignorado no privado) ou ficam ignoradas; a raiz não as deve mostrar.

Fase 4 — documentação pública (helper escreve; implementer confere cada afirmação técnica contra o código/medições)
- `README.md` em inglês: o que é (montagem assistida de um puzzle físico a partir de scans), estado honesto (testado num único puzzle de 3000 peças, perfil por puzzle em `puzzle.json`), o que funciona e o que não (localização na imagem da caixa é fraca), protocolo de captura (scanner 300 dpi, fundo verde saturado, peças espaçadas), instalação (`requirements.txt`, Python 3.13), arrancar o servidor e a GUI, CLIs principais, testes (públicos saltam os que precisam de dados privados), arquitetura (link), licença. Sem imagens da arte da caixa nem do tabuleiro. Sem «Tiago», sem datas de rondas.
- `docs/architecture.md`: mapa curto dos módulos e contratos, sem histórico datado.
- `docs/research/`: 3 a 5 sínteses curtas (simetria 180° e gémeas; segmentação de scans; molde do buraco; ocupação por foto), com método e números das medições privadas, sem nomes nem imagens da arte. Cada número com a medição de onde veio (caminho no privado).
- Grep final no público (`git ls-files` fora de `private/`): nenhuma ocorrência de «Tiago»/«tiago» em .md, nenhum caminho para docs privados em .md; em código só as exceções de dados acima (lista branca com motivo, como as de `tests/test_lint.py`).

Fase 5 — verificação (gestor)
- `python -m tools.verify --rapido`: números iguais aos da Fase 0. Suite completa uma vez no fim (`.venv/Scripts/python.exe -m pytest tests/`, timeout 2400). Vigilância igual à da Fase 0.
- Clone público de teste numa pasta temporária SEM o submódulo: `pytest tests/` passa ou salta (nunca falha), `python -m src.server --help` corre, `ls` da raiz mostra só o previsto.
- Commits em português, sem co-autor (os hooks recusam). NÃO faças push de nenhum dos dois repos: fica para o Tiago dar OK.
- Atualiza (no privado) coordenacao/HANDOFF.md com «Para o Tiago testar / decidir»: rever o README, dar OK ao push, correr `tools/setup_privado.ps1` uma vez. Fecha este ficheiro de prompt com o Resultado (no seu novo sítio, private/prompts/).
```

## Resultado para o Tiago

(por preencher)

## Resultado técnico

(por preencher)

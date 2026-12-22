# Puzzle Piece Finder

Ajuda a montar um puzzle físico (Clementoni 3000, grelha 64 × 47) a partir de scans a 300 dpi de peças soltas. Mapa de pastas no `README.md`, módulos e contratos em `ARCHITECTURE.md`.

**Notas de trabalho fora do Git** (nunca publicar): `privado/` no PC, `/mnt/project-files/privado/` nas sessões na nuvem. Ler no início: `HANDOFF.md` (estado e pendentes) e, para o contexto completo por módulo, `CLAUDE_completo.md` (até 2026-12-22, com os caminhos antigos: `src/x.py` está agora numa subpasta). O registo de cada ronda vai para `privado/prompts/` e as decisões para `privado/decisoes.md`.

## Regras

- **Repositório público:** nada pessoal no Git: conversas, prompts, reports, fotos com localização, emails, `.claude/`. O hook `tools/githooks/pre-push` recusa-o. Ativar por clone: `git config core.hooksPath tools/githooks`.
- **Evidência:** progresso mede-se contra a verdade de terreno. Mudanças de visão computacional trazem números antes/depois e imagens vistas. Afirmações com etiqueta: verificado, não testado, falhou.
- **Contorno manual = verdade de terreno:** nenhum código o rejeita, corrige ou substitui.
- **`projects/alpes` são dados reais em uso:** medir e experimentar só numa cópia (`tools/diagnostico/gui/guarda.py`). `log.jsonl` só se acrescenta.
- **Nada do puzzle no código:** grelha, célula, simetria, fundo e dpi vivem em `projects/<id>/puzzle.json`; a regra da gémea só em `PuzzleProfile.twin`.
- **Não mover ficheiros de `images/pieces/` usados em `projects/alpes/scans/*.json` ou `tests/golden/`:** os caminhos estão gravados nos dados.
- `src/` usa tabs, `__all__` e docstrings; imports absolutos (`from src.encaixe import fit`).
- Commits em português, sem co-autor.

## Verificar

- `python -m pytest tests/` (no PC, `.venv/Scripts/python.exe`); durante o trabalho só os testes da área tocada, a suite completa uma vez no fim.
- `python -m tools.verify --rapido` (o hook `pre-commit` corre-o; completo quando toca segmentação, forma, encaixe ou gémeas). Exit ≠ 0: parar e dizer; não usar `--no-verify` nem recongelar a baseline para passar. Precisa de `projects/alpes/pieces/`, que só existe no PC.
- `python -m tools.gui.prova` depois de mudar a interface.
- Reports e suspeitas do utilizador: `python -m src.projeto.reports --project projects/alpes --list`, `python -m src.encaixe.consistency --project projects/alpes`.

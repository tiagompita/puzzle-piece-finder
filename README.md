# Puzzle Piece Finder

Programa de visão por computador que ajuda a montar um puzzle físico grande a partir de **digitalizações das peças soltas**. Digitalizas um saco de peças, o programa recorta-as, mede-as e diz «vai buscar a peça 12 do saco 7 e põe-na aqui». Usado num Clementoni de 3000 peças (64 × 47).

![Tabuleiro com as peças colocadas e as sugestões](docs/gui/tabuleiro.png)

## Como funciona

1. **Ler**: cada folha (scanner, 300 dpi, papel de cor viva) é separada em peças, com a silhueta em milímetros.
2. **Comparar**: a forma dos lados diz o que encaixa; a imagem da peça, comparada com a arte do puzzle, diz de onde ela é. Neste puzzle o corte é simétrico: rodado 180°, cada peça tem uma gémea com a mesma forma, e só a imagem as distingue.
3. **Sugerir e confirmar**: a interface no browser (PC ou telemóvel) mostra uma peça de cada vez e o lugar; cada resposta melhora as sugestões seguintes.

O que já faz, função a função: [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md).

## Começar

Python 3.12 ou 3.13.

```bash
git clone https://github.com/tiagompita/puzzle-piece-finder.git
cd puzzle-piece-finder
python -m venv .venv
.venv\Scripts\activate            # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python -m src.interface.server --project projects/alpes
```

No Windows, `tools/abrir_mesa.ps1` arranca o servidor e abre o browser.

## Onde está cada coisa

| Pasta | O que tem |
|---|---|
| `src/leitura/` | da folha digitalizada às peças: recorte, forma, importação |
| `src/imagem/` | comparar a peça com a arte do puzzle: cores, zonas, lugar provável |
| `src/encaixe/` | o que encaixa onde: gémeas, buracos, borda, grupos, sugestões |
| `src/desenho/` | desenhar o tabuleiro e corrigir recortes |
| `src/projeto/` | o estado do puzzle: peças, lugares, registo, confirmações |
| `src/interface/` | o servidor e a interface no browser (`web/`) |
| `src/antigo/` | a primeira versão (janela Tkinter e procura por imagem) |
| `projects/alpes/` | os dados deste puzzle |
| `images/` | a arte (`puzzles/`), as digitalizações (`pieces/`) e fotos do tabuleiro (`board/`) |
| `docs/` | funcionalidades, desenho da interface e relatórios das experiências |
| `tools/` | verificação automática (`verify/`), capturas da interface (`gui/`) e experiências (`diagnostico/`) |
| `tests/` | testes |

Detalhe técnico: [ARCHITECTURE.md](ARCHITECTURE.md). Os comentários do código que apontam para `privado/` referem notas de trabalho que não são publicadas.

## Testes

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest tests/                 # -m "not slow" para a versão curta
```

## Licença

MIT ([LICENSE](LICENSE)), para o código. A imagem do puzzle pertence aos seus autores.

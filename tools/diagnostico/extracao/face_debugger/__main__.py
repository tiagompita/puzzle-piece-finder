"""Arranque do debugger da face sem sombra (servidor local, só nesta máquina).

uso (raiz do repo):
  python -m tools.diagnostico.extracao.face_debugger --dados PASTA [--trabalho PASTA] [--porta 8791] [--sem-browser]

`--dados` é uma pasta só de leitura com `<chave da folha>.jpg` e `alpes/` (cópia do projeto: `puzzle.json`,
`overrides.jsonl`, `scans/`). `--trabalho` é onde ficam caches, modelos, experiências e imagens (por omissão
`scratch/face_debugger` na raiz do repo, fora do git). Nada é escrito no projeto nem na pasta de dados.
"""
import argparse
import os
import sys
import threading
import webbrowser

__all__ = ["main"]

_RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))


def main(argv=None):
	ap = argparse.ArgumentParser(prog="python -m tools.diagnostico.extracao.face_debugger", description="Debugger interativo da face sem sombra.")
	ap.add_argument("--dados", required=True, help="pasta só de leitura com as folhas .jpg e a cópia do projeto em alpes/")
	ap.add_argument("--trabalho", default=os.path.join(_RAIZ, "scratch", "face_debugger"), help="pasta de caches, experiências e imagens")
	ap.add_argument("--porta", type=int, default=8791)
	ap.add_argument("--sem-browser", action="store_true", help="não abrir o browser sozinho")
	a = ap.parse_args(argv)
	dados, trabalho = os.path.abspath(a.dados), os.path.abspath(a.trabalho)
	if not os.path.isfile(os.path.join(dados, "alpes", "puzzle.json")):
		print(f"Não encontro {os.path.join(dados, 'alpes', 'puzzle.json')}: --dados tem de ter a cópia do projeto em alpes/.", file=sys.stderr)
		return 2
	def dentro(caminho, pasta):
		try:   # no Windows, pastas em discos diferentes não têm caminho comum
			return os.path.commonpath([os.path.normcase(caminho), os.path.normcase(pasta)]) == os.path.normcase(pasta)
		except ValueError:
			return False

	if dentro(trabalho, os.path.join(_RAIZ, "projects")) or dentro(trabalho, dados):
		print("A pasta de trabalho não pode ficar dentro do projeto nem da pasta de dados.", file=sys.stderr)
		return 2
	import uvicorn

	from .motor import Conjunto, Motor
	from .servidor import criar_app
	conj = Conjunto(dados, trabalho)
	if not conj.folhas:
		print("Nenhuma das folhas esperadas está na pasta de dados.", file=sys.stderr)
		return 2
	if conj.em_falta:
		print("Folhas em falta (ficam fora): " + ", ".join(conj.em_falta))
	sys.setswitchinterval(0.001)   # nunca abaixo de 1 ms (docs/diagnostico/gui/ESPERA.md): os pedidos da interface não esperam 5 ms pela vez enquanto um lote corre
	app = criar_app(Motor(conj))
	url = f"http://127.0.0.1:{a.porta}/"
	print(f"Debugger da face: {url}  (Ctrl+C para fechar)")
	print(f"dados (só leitura): {dados}\ntrabalho: {trabalho}")
	if not a.sem_browser:
		threading.Timer(1.5, lambda: webbrowser.open(url)).start()
	uvicorn.run(app, host="127.0.0.1", port=a.porta, log_level="warning")   # só loopback: nunca fica visível na rede
	return 0


if __name__ == "__main__":
	sys.exit(main())

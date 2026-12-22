"""Prepara uma cópia de trabalho dos dois sacos. Correr a partir da raiz do repositório."""
import json
import os
import shutil
from pathlib import Path

from tools.verify import ambiente
from src.desenho import overrides
from src.leitura import sheets
from src.projeto.state import Project

D = Path(os.environ["PPF_SCRATCH"]).resolve()
MM = 25.4 / 300
IMAGES = (Path(ambiente.REPO) / "images").resolve()
if ambiente.guarda.protegido(D) or D == IMAGES or IMAGES in D.parents:
	raise ValueError("PPF_SCRATCH deve ficar fora de projects e images.")


def main():
	"""Copiar os scans originais, sem regravar o JPEG nem atualizar o projeto."""
	if D.exists() and any(D.iterdir()):
		raise ValueError("Escolha uma pasta vazia para não misturar medições.")
	D.mkdir(exist_ok=True, parents=True)
	p = D / "alpes"
	ambiente.guarda.copytree("projects/alpes", p, ignore=ambiente._ignorar)
	pr = Project.open(str(p))
	print(len(pr.pieces), "peças", len(overrides.latest_arestas(pr)), "arestas",
		  len(overrides.latest_overrides(pr)), "manuais")
	for sid, n, page in [(51, 2, 1), (52, 2, 2), (53, 5, 1), (54, 5, 2)]:
		j = json.loads((p / "scans" / f"S{sid:04}.json").read_text(encoding="utf-8"))
		assert j["lote"] == n and j["dpi"] == 300
		shutil.copyfile(j["file"], D / f"v{n}_p{page}.jpg")
	for n, filename in [(2, "lote2_folha_laranja.pdf"), (5, "lote 5 - folha laranja.pdf")]:
		pdf = Path.home() / "Downloads" / filename
		for sh in sheets.expand_sources([pdf], out_dir=str(D), prefix=f"l{n}"):
			if sh.erro:
				raise ValueError(sh.erro)
			print(sh.caminho)
	assert len(list(D.glob("??_p?.jpg"))) == 8


if __name__ == "__main__":
	main()

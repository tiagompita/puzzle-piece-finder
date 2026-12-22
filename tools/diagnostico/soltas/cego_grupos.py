"""Às cegas (2026-12-22): as peças postas fora do céu voltam a soltas numa cópia; que grupos sugere o programa, e quantos estão certos?

	python tools/diagnostico/soltas/cego_grupos.py --base projects/alpes [--copia PASTA]

Tira do lugar todas as peças postas fora do céu e fora da borda (na cópia), corre a consulta inteira e :func:`src.encaixe.soltas.propostas` como o
servidor faz, e compara: a forma do grupo (posições relativas, a menos da rotação) e o lugar de cada peça com o sítio de onde saiu. As peças
que nunca estiveram postas não têm verdade: contam só no número de grupos. Só escreve na cópia (``guarda``)."""
import argparse
import collections
import json
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(AQUI))))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "gui"))
import guarda  # noqa: E402
from src.encaixe import fit, query  # noqa: E402
from src.encaixe import soltas as SO  # noqa: E402
from src.projeto.state import Project  # noqa: E402

RODA = (lambda a, b: (a, b), lambda a, b: (b, -a), lambda a, b: (-a, -b), lambda a, b: (-b, a))


def esconder(pr, fora=()) -> dict:
	"""Tira do lugar as peças a esconder; ``{peça: lugar de onde saiu}``."""
	prof = pr.profile
	v = {pid: tuple(int(x) for x in p.celula) for pid, p in pr.pieces.items()
		 if p.estado == "colocada" and p.celula and pid not in fora and prof.zone_of(*p.celula) != "ceu" and prof.n_flat_sides(*p.celula) == 0}
	for pid in v:
		pr.unplace(pid)
	pr.save()
	return v


def avaliar(props: list, verdade: dict, profile) -> dict:
	"""``{zona: contagens}`` dos grupos com peças escondidas, mais ``sem verdade``."""
	st = collections.defaultdict(collections.Counter)
	for p in props:
		pos = {k: tuple(x[:2]) for k, x in SO.layout(SO.parse_id(p["id"])).items()}
		lug = {k: tuple(x) for k, x in (p.get("lugares") or {}).items()}
		kn = [k for k in pos if k in verdade]
		if not kn:
			st["sem verdade"]["grupos"] += 1
			continue
		s = st[profile.zone_of(*verdade[kn[0]])]
		juntas = max(max(collections.Counter((verdade[k][0] - f(*pos[k])[0], verdade[k][1] - f(*pos[k])[1]) for k in kn).values()) for f in RODA)
		s["grupos"] += 1
		s["pecas_escondidas"] += len(kn)
		s["forma_certa"] += juntas == len(kn)
		s["pecas_com_lugar"] += sum(k in lug for k in kn)
		s["lugar_certo"] += sum(lug.get(k) == verdade[k] for k in kn)
	return {z: dict(c) for z, c in st.items()}


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
	ap.add_argument("--base", default="projects/alpes")
	ap.add_argument("--copia", default=os.path.join(os.environ.get("PPF_SCRATCH") or tempfile.gettempdir(), "ppf_cego_grupos"))
	ap.add_argument("--fora", nargs="*", default=(), help="peças a não esconder (ex.: postas no sítio errado)")
	a = ap.parse_args(argv)
	t0 = time.time()
	guarda.rmtree(a.copia, ignore_errors=True)
	guarda.copytree(a.base, a.copia)
	pr = Project.open(a.copia)
	verdade = esconder(pr, a.fora)
	print(f"{len(verdade)} peças escondidas; monte de {len(fit.pool_ids(pr))}", flush=True)
	entradas = query.run_query(pr, log=False)
	cache = fit._Cache(pr, fit.calibration(pr))
	props = SO.propostas(pr, cache=cache, previstas=entradas)["propostas"]
	print(json.dumps({"grupos": len(props), "zonas": avaliar(props, verdade, pr.profile), "segundos": round(time.time() - t0)}, ensure_ascii=False, indent=1))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())

"""Ronda 2026-12-03 «juntas-desenho»: calibração de ``src.desenho.face.FACE_W_PRUD`` (antes de medir os critérios).

``w_prud(φ)`` = p10, por sector de 22,5°, das medianas por peça das peças claras (L* interior ≥ 75, sem contorno
manual) de todas as folhas da cópia, menos ``FACE_MARGEM_MM``. Também o tempo do cálculo por folha (C6, informativo
aqui; o C6 mede-se com a CLI ``python -m src.desenho.face``).

uso (raiz do repo): python tools/diagnostico/juntas/face_calibrar.py <cópia> <saída.json>
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from src.desenho import face as F  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	meds = []
	tempos = {}
	n_claras = n_total = 0
	for sid in sorted(pr.model.scans):
		t0 = time.time()
		faces = F.compute_sheet(pr, sid, w_prud=np.zeros(F.FACE_N_SECT))
		tempos[sid] = round(time.time() - t0, 2)
		for pid, e in faces.items():
			n_total += 1
			if e["light"] and not e["manual"]:
				n_claras += 1
				meds.append(np.asarray(e["medians"], float))
		print(sid, len(faces), tempos[sid], flush=True)
	M = np.array(meds)
	p10 = np.array([np.nanpercentile(M[:, s], 10) if np.isfinite(M[:, s]).sum() else np.nan for s in range(F.FACE_N_SECT)])
	n_s = [int(np.isfinite(M[:, s]).sum()) for s in range(F.FACE_N_SECT)]
	w = np.clip(p10 - F.FACE_MARGEM_MM, 0.0, None)
	out = {"n_pecas": n_total, "n_claras": n_claras, "n_por_sector": n_s, "p10": np.round(p10, 3).tolist(),
		   "mediana": np.round(np.nanmedian(M, 0), 3).tolist(), "w_prud": np.round(w, 2).tolist(), "tempos": tempos,
		   "tempo_max": max(tempos.values()), "tempo_total": round(sum(tempos.values()), 1)}
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k != "tempos"}, indent=1))


if __name__ == "__main__":
	sys.exit(main())

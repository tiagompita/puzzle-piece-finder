"""Ronda 2026-12-03 «juntas-posicao»: calibração de ``src.desenho.face.FACE_W_PRUD`` e ``FACE_W_PRUD_ENC`` (face-2), antes de medir
os critérios (regra fixada em ``privado/prompts/2026-12-03-juntas-posicao.md``, decisão 5 do implementer).

Por sector de 22,5°: p10 das medianas por peça (≥ ``FACE_MIN_PTS`` pontos medidos no sector) das peças claras SEM contorno
manual de todas as folhas da cópia, só com os pontos fora dos encaixes (``FACE_W_PRUD``) ou dentro deles
(``FACE_W_PRUD_ENC``), menos ``FACE_MARGEM_MM``, cortado a 0. Um sector de encaixes com menos de ``FACE_ENC_MIN_PIECES``
peças usa ``FACE_W_PRUD``; ``FACE_W_PRUD_ENC`` nunca acima de ``FACE_W_PRUD``. As peças com aresta pintada não entram.

uso (raiz do repo): python tools/diagnostico/juntas/face_calibrar2.py <cópia> <saída.json>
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
	med = {"reto": [], "enc": []}
	tempos = {}
	n_claras = n_total = 0
	for sid in sorted(pr.model.scans):
		t0 = time.time()
		faces = F.compute_sheet(pr, sid, w_prud=np.zeros(F.FACE_N_SECT), w_prud_enc=np.zeros(F.FACE_N_SECT),
								with_measure=True)
		tempos[sid] = round(time.time() - t0, 2)
		for pid, e in faces.items():
			n_total += 1
			if not e["light"] or e["manual"]:
				continue
			n_claras += 1
			m = e["measure"]
			sec = F.sector_of(m["phi"])
			for name, sel in (("reto", ~m["enc"]), ("enc", m["enc"])):
				row = np.full(F.FACE_N_SECT, np.nan)
				for s in range(F.FACE_N_SECT):
					k = m["valid"] & sel & (sec == s)
					if int(k.sum()) >= F.FACE_MIN_PTS:
						row[s] = float(np.median(m["off"][k]))
				med[name].append(row)
		print(sid, len(faces), tempos[sid], flush=True)
	out = {"n_pecas": n_total, "n_claras_sem_manual": n_claras}
	p10 = {}
	for name in ("reto", "enc"):
		M = np.array(med[name])
		n_s = [int(np.isfinite(M[:, s]).sum()) for s in range(F.FACE_N_SECT)]
		p = np.array([np.nanpercentile(M[:, s], 10) if n_s[s] else np.nan for s in range(F.FACE_N_SECT)])
		p10[name] = p
		out[name] = {"n_por_sector": n_s, "p10": np.round(p, 3).tolist(),
					 "mediana": np.round(np.nanmedian(M, 0), 3).tolist()}
	w = np.clip(np.nan_to_num(p10["reto"], nan=0.0) - F.FACE_MARGEM_MM, 0.0, None)
	we = np.clip(np.nan_to_num(p10["enc"], nan=0.0) - F.FACE_MARGEM_MM, 0.0, None)
	poucos = np.array(out["enc"]["n_por_sector"]) < F.FACE_ENC_MIN_PIECES
	we = np.where(poucos, w, np.minimum(we, w))
	out["w_prud"] = (np.floor(w * 100 + 1e-6) / 100).tolist()          # never above p10 − margin
	out["w_prud_enc"] = (np.floor(we * 100 + 1e-6) / 100).tolist()
	out["enc_sectores_com_poucas"] = [int(i) for i in np.nonzero(poucos)[0]]
	out["tempos"] = tempos
	out["tempo_max"] = max(tempos.values())
	out["tempo_total"] = round(sum(tempos.values()), 1)
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k != "tempos"}, indent=1))


if __name__ == "__main__":
	sys.exit(main())

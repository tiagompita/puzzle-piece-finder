"""Ronda 2026-12-03 «juntas-relevo»: teste da hipótese H (fixado em ``privado/prompts/2026-12-03-juntas-relevo.md``).

Peças colocadas, claras (L* interior ≥ 75), sem contorno manual, com 4 cantos; medição de face-2 (``src.desenho.face``, normal da
corda nos troços retos; só pontos medidos fora dos encaixes):

* H-a: por peça e por eixo do tabuleiro, largura da face por cor = distância entre os pontos médios das cordas de dois
  lados opostos (projetada na normal média) − r_A − r_B (r = mediana da medida silhueta − face do lado, sem margem);
  ρ = (passo da célula nesse eixo − largura) / 2. Porta: mediana de ρ em [0,15; 0,45] mm. Também a silhueta − passo
  (verificação: a silhueta passa ≈ 0,48 mm de cada lado da linha de corte, E-real).
* H-b: por peça, mediana da medida nos pontos de troços retos virados a N ou E do scan (sem sombra projetada). Porta:
  mediana das peças ≥ 0,15 mm.
* Perfis: L* ao longo da normal (−2,0 a +1,5 mm) a meio de um lado N/E e de um lado S/O em 8 peças claras, desenhados
  (``perfis.png``): a face por cor (traço ciano) e a silhueta (magenta).

uso (raiz do repo): python tools/diagnostico/juntas/relevo_hipotese.py <cópia> <saída.json> <perfis.png>
"""
import json
import sys

import cv2
import numpy as np

sys.path.insert(0, ".")
from src.desenho import face as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402


def sides_of(c, quad):
	"""Índices dos 4 cantos no contorno (por ordem) e o lado de cada ponto (0..3)."""
	idx = sorted(int(np.argmin(np.linalg.norm(c - q, axis=1))) for q in quad)
	side = np.zeros(len(c), int)
	for j in range(4):
		a, b = idx[j], idx[(j + 1) % 4]
		ii = np.arange(a, b) if b > a else np.r_[np.arange(a, len(c)), np.arange(0, b)]
		side[ii] = j
	return idx, side


def main(argv=None):
	argv = argv or sys.argv[1:]
	pr = Project.open(argv[0])
	prof = pr.profile
	cw, ch = float(prof.cell_mm["w"]), float(prof.cell_mm["h"])
	pl = R.load_placements(pr)["placements"] or {}
	ar = OV.latest_arestas(pr)
	placed = {pid for pid, p in pr.pieces.items() if p.estado == "colocada" and p.celula and pid in pl and pid not in ar}
	by_sheet = {}
	for pid in placed:
		by_sheet.setdefault(pr.piece(pid).scan_id, []).append(pid)
	rho, sil_exc, lit, perfis, eixo = [], [], [], [], []
	for sid in sorted(by_sheet):
		faces = F.compute_sheet(pr, sid, with_measure=True)
		sheet = None
		for pid in by_sheet[sid]:
			e = faces.get(pid)
			sh = pr.shape(pid)
			if e is None or not e["light"] or sh is None or not sh.ok or len(sh.corners) != 4:
				continue
			m = e["measure"]
			p = pr.piece(pid)
			mmpp = R._scan_mmpp(pr, p.scan_id)
			c = np.asarray(m["c_px"], float) * mmpp
			quad = np.asarray(sh.c, float)[list(sh.corners)]
			idx, side = sides_of(c, quad)
			ok = m["valid"] & ~m["enc"]
			r = np.full(4, np.nan)
			mid = np.zeros((4, 2))
			nrm = np.zeros((4, 2))
			for j in range(4):
				a, b = c[idx[j]], c[idx[(j + 1) % 4]]
				mid[j] = (a + b) / 2
				v = (b - a) / max(np.linalg.norm(b - a), 1e-9)
				n = np.array([v[1], -v[0]])
				if np.dot(mid[j] - quad.mean(0), n) < 0:
					n = -n
				nrm[j] = n
				k = ok & (side == j)
				if k.sum() >= F.FACE_MIN_PTS:
					r[j] = float(np.median(m["off"][k]))
			# board direction of each side: side i faces DIRS[(i + k) % 4] (the placement's corner assignment)
			kk = (pl[pid].get("corner") or {}).get("k")
			if kk is None:
				continue
			for j0 in (0, 1):
				j1 = j0 + 2
				if not (np.isfinite(r[j0]) and np.isfinite(r[j1])):
					continue
				nm = nrm[j0] - nrm[j1]
				nm /= np.linalg.norm(nm)
				d_sil = abs(float(np.dot(mid[j0] - mid[j1], nm)))
				dr = R.DIRS[(j0 + int(kk)) % 4]
				pitch = ch if dr in ("N", "S") else cw
				rho.append((pitch - (d_sil - r[j0] - r[j1])) / 2.0)
				sil_exc.append((d_sil - pitch) / 2.0)
				eixo.append(dr in ("N", "S"))
			phi = np.asarray(m["phi"], float)
			sec = F.sector_of(phi)
			kl = ok & ((sec == 0) | (sec == 12))
			if kl.sum() >= F.FACE_MIN_PTS:
				lit.append(float(np.median(m["off"][kl])))
			if len(perfis) < 8 and len(rho) % 25 == 1:
				if sheet is None:
					with open(pr.p("scans", f"{sid}.json"), encoding="utf-8") as f:
						sheet = F.read_sheet(json.load(f))
				prs = []
				for want in ((0, 12), (4, 8)):
					cand = [j for j in range(4) if F.sector_of(np.degrees(np.arctan2(nrm[j][1], nrm[j][0])) % 360) in want]
					if not cand:
						continue
					j = cand[0]
					ts = np.arange(-2.0, 1.5001, 0.02)
					P = (mid[j][None] + nrm[j][None] * ts[:, None]) / mmpp
					L = cv2.remap(sheet["lab"][..., 0], P[:, 0].astype(np.float32)[None], P[:, 1].astype(np.float32)[None],
								  cv2.INTER_LINEAR)[0]
					prs.append({"lado": "N/E" if want == (0, 12) else "S/O", "L": L.tolist(), "r": float(r[j])})
				perfis.append({"pid": pid, "perfis": prs})
	rho, sil_exc, lit = np.array(rho), np.array(sil_exc), np.array(lit)
	q = lambda v: {"n": int(len(v)), "p10": round(float(np.percentile(v, 10)), 3), "mediana": round(float(np.median(v)), 3),
				   "p90": round(float(np.percentile(v, 90)), 3)}
	out = {"H_a_rho_mm": q(rho), "H_a_ok": bool(0.15 <= np.median(rho) <= 0.45),
		   "silhueta_menos_passo_por_lado_mm": q(sil_exc),
		   "H_b_lados_iluminados_mm": q(lit), "H_b_ok": bool(np.median(lit) >= 0.15)}
	out["H_ok"] = out["H_a_ok"] and out["H_b_ok"]
	ev = np.array(eixo, bool)
	out["por_eixo"] = {"N_S_passo_h": {"rho": q(rho[ev]), "silhueta_menos_passo": q(sil_exc[ev])},
					   "E_O_passo_w": {"rho": q(rho[~ev]), "silhueta_menos_passo": q(sil_exc[~ev])}}
	out["perfis"] = perfis
	# figure: one panel per piece, the two profiles; x = mm along the outward normal (0 = silhouette)
	Wp, Hp = 420, 180
	panels = []
	for pe in perfis:
		img = np.full((Hp, Wp, 3), 255, np.uint8)
		x = lambda t: int(round((t + 2.0) / 3.5 * (Wp - 20) + 10))
		y = lambda Lv: int(round(Hp - 15 - (Lv / 100.0) * (Hp - 30)))
		cv2.line(img, (x(0), 0), (x(0), Hp), (255, 0, 255), 1)
		for pr_, col in zip(pe["perfis"], ((200, 120, 0), (0, 0, 200))):
			ts = np.arange(-2.0, 1.5001, 0.02)
			pts = np.array([[x(t), y(v)] for t, v in zip(ts, pr_["L"])], np.int32)
			cv2.polylines(img, [pts], False, col, 1, cv2.LINE_AA)
			if np.isfinite(pr_["r"]):
				cv2.line(img, (x(-pr_["r"]), 0), (x(-pr_["r"]), Hp), col, 1)
		cv2.putText(img, f"{pe['pid']}  azul: N/E  vermelho: S/O  (0 = silhueta)", (6, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.38,
					(0, 0, 0), 1, cv2.LINE_AA)
		for t in (-2, -1, 0, 1):
			cv2.putText(img, f"{t}", (x(t) - 4, Hp - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (90, 90, 90), 1)
		panels.append(img)
	if panels:
		rows = [np.hstack(panels[i:i + 2]) if len(panels[i:i + 2]) == 2 else np.hstack([panels[i], np.full_like(panels[i], 255)])
				for i in range(0, len(panels), 2)]
		cv2.imwrite(argv[2], np.vstack(rows))
	with open(argv[1], "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: v for k, v in out.items() if k != "perfis"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
	sys.exit(main())

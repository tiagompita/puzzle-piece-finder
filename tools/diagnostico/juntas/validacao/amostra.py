"""Ronda 2026-12-03 «juntas-validacao», passo 3: a amostra de peças colocadas que o Tiago vai ver (hoje × A × B).

Só peças colocadas. Exclusões: as peças do C3a (``overrides.latest_arestas``), todas as que têm contorno manual
(``latest_overrides`` com reposições, ``manual_override``), as de pose manual e as das filas sem arte
(``art.registration.rows_with_art``). Classe pela mediana Lab da face erodida 2 mm (``variantes.classe``).

Estratos disjuntos, por esta ordem (6 peças cada, semente ``SEMENTE``):
  dúvida (ao acaso no top 10 % de irregularidade = IQR + máximo do recuo silhueta -> face por ponto, ``recess_on_ray``),
  céu com nuvens (zona ``ceu`` e 15–85 % dos píxeis da face com L* ≥ 88 e croma ≤ 20; o plano dizia 10, que deu 0), claras, escuras, verdes.
Mais 3 repetições escondidas: sorteadas entre os itens da 1.ª metade da ordem baralhada, postas na 2.ª metade.

Saída: ``<pasta>/amostra.json``.

uso (raiz do repo, depois de ``python -m src.desenho.face --project <cópia>``):
  python tools/diagnostico/juntas/validacao/amostra.py <cópia> <pasta>
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import variantes as V  # noqa: E402
from src.desenho import face as F  # noqa: E402
from src.desenho import overrides as OV  # noqa: E402
from src.desenho import render as R  # noqa: E402
from src.projeto.state import Project  # noqa: E402

SEMENTE = 20261203
N_ESTRATO = 6
N_REP = 3
TOP_DUVIDA = 0.10
# o plano dizia croma <= 10: 0 candidatas no céu (os brancos do scan têm b* ~ 10); relaxado só o croma, em passos de 5,
# até haver >= 2 x N_ESTRATO candidatas (15: 9; 20: 25), antes de gerar qualquer imagem (privado/decisoes.md 2026-12-03)
NUVEM_L, NUVEM_C = 88.0, 20.0
NUVEM_C_PLANO = 10.0
NUVEM_FRAC = (0.15, 0.85)
ERODE_MM = 2.0
ESTRATOS = ("duvida", "nuvens", "claras", "escuras", "verdes")


def codigo() -> dict:
	h = hashlib.sha1()
	for n in ("variantes.py", "amostra.py"):
		with open(os.path.join(HERE, n), "rb") as f:
			h.update(f.read().replace(b"\r\n", b"\n"))
	try:
		head = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
	except (OSError, subprocess.CalledProcessError):
		head = None
	return {"git": head, "guioes_sha1": h.hexdigest()[:12]}


def medir(pr, pid) -> dict:
	"""Lab da face erodida, fração de nuvem e irregularidade de ``pid`` (None se a peça não tem face)."""
	e = F.piece_face(pr, pid)
	if e is None or e.get("poly") is None or len(e["poly"]) < 3:
		return None
	rgba = pr.crop_rgba(pid)
	if rgba is None:
		return None
	p = pr.piece(pid)
	mmpp = R._scan_mmpp(pr, p.scan_id)
	m = F.face_mask(e, rgba.shape[:2]) & (rgba[..., 3] > 0)
	r = int(round(ERODE_MM / mmpp))
	inner = cv2.erode(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
	if inner.sum() < 50:
		return None
	lab = cv2.cvtColor(rgba[..., :3].astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
	L, a, b = (float(np.median(lab[..., i][inner])) for i in range(3))
	fl = lab[m]
	nuvem = float(np.mean((fl[:, 0] >= NUVEM_L) & (np.hypot(fl[:, 1], fl[:, 2]) <= NUVEM_C)))
	origin = np.asarray(p.bbox[:2], float)
	c = (np.asarray(pr.contour_px(pid), float).reshape(-1, 2) - origin) * mmpp
	poly = np.asarray(e["poly"], float).reshape(-1, 2) * mmpp
	rec = F.recess_on_ray(poly, c, F.normals(c))
	fin = rec[np.isfinite(rec)]
	if len(fin) < 10:
		return None
	q1, q3 = np.percentile(fin, [25, 75])
	return {"L": round(L, 2), "a": round(a, 2), "b": round(b, 2), "classe": V.classe(L, a), "nuvem_frac": round(nuvem, 4),
			"irr_iqr": round(float(q3 - q1), 4), "irr_max": round(float(fin.max()), 4),
			"irr": round(float(q3 - q1 + fin.max()), 4), "n_nan": int((~np.isfinite(rec)).sum())}


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("copia")
	ap.add_argument("pasta")
	a = ap.parse_args(argv)
	pr = Project.open(a.copia)
	prof = pr.profile
	rows_art = ((prof.art or {}).get("registration") or {}).get("rows_with_art") or [1, prof.rows]
	ar = OV.latest_arestas(pr)
	man = set(OV.latest_overrides(pr, incluir_reposicao=True)) | set(ar)
	excl = {"c3a": 0, "contorno_manual": 0, "pose_manual": 0, "sem_arte": 0, "sem_face": 0}
	pool = {}
	for pid in sorted(R.placed_ids(pr)):
		p = pr.piece(pid)
		if p.estado != "colocada" or not p.celula:
			continue
		cel = tuple(p.celula)
		if pid in ar:
			excl["c3a"] += 1
			continue
		if pid in man or (p.flags or {}).get("manual_override"):
			excl["contorno_manual"] += 1
			continue
		if p.pose_manual:
			excl["pose_manual"] += 1
			continue
		if not (rows_art[0] <= cel[0] <= rows_art[1]):
			excl["sem_arte"] += 1
			continue
		m = medir(pr, pid)
		if m is None:
			excl["sem_face"] += 1
			continue
		m["celula"] = list(cel)
		m["zona"] = prof.zone_of(*cel)
		pool[pid] = m
		print(f"{pid} {cel} {m['classe']} L {m['L']} a {m['a']} irr {m['irr']}", flush=True)
	rng = np.random.default_rng(SEMENTE)
	livres = set(pool)
	escolha = {}
	limiar = float(np.quantile([pool[p]["irr"] for p in pool], 1.0 - TOP_DUVIDA))
	cand = {
		"duvida": lambda p: pool[p]["irr"] >= limiar,
		"nuvens": lambda p: pool[p]["zona"] == "ceu" and NUVEM_FRAC[0] <= pool[p]["nuvem_frac"] <= NUVEM_FRAC[1],
		"claras": lambda p: pool[p]["classe"] == "clara",
		"escuras": lambda p: pool[p]["classe"] == "escura",
		"verdes": lambda p: pool[p]["classe"] == "verde",
	}
	n_cand = {}
	for est in ESTRATOS:
		cs = sorted(p for p in livres if cand[est](p))
		n_cand[est] = len(cs)
		pick = [cs[i] for i in sorted(rng.choice(len(cs), size=min(N_ESTRATO, len(cs)), replace=False))] if cs else []
		for p in pick:
			escolha[p] = est
			livres.discard(p)
	ids = sorted(escolha)
	ordem = [ids[i] for i in rng.permutation(len(ids))]
	n = len(ordem) + N_REP
	half = n // 2
	rep_pos = sorted(int(x) for x in rng.choice(np.arange(half + 1, n), size=N_REP, replace=False))
	final = [None] * n
	it = iter(ordem)
	for i in range(n):
		if i not in rep_pos:
			final[i] = {"pid": next(it), "rep_de": None}
	primeira = [i for i in range(half) if final[i] is not None]
	orig = sorted(int(x) for x in rng.choice(primeira, size=N_REP, replace=False))
	for pos, o in zip(rep_pos, [orig[i] for i in rng.permutation(N_REP)]):
		final[pos] = {"pid": final[o]["pid"], "rep_de": o}
	itens = []
	for i, x in enumerate(final):
		itens.append({"item": f"i{i + 1:02d}", "ordem": i + 1, "pid": x["pid"],
					  "rep_de": None if x["rep_de"] is None else f"i{x['rep_de'] + 1:02d}"})
	with open(os.path.join(a.copia, "log.jsonl"), "rb") as f:
		sha_log = hashlib.sha1(f.read()).hexdigest()
	pecas = {}
	for p in ids:
		d = dict(pool[p])
		d["estrato"] = escolha[p]
		pecas[p] = d
	out = {"formato": 1, "ronda": "2026-12-03-juntas-validacao", "semente": SEMENTE, "criado": time.strftime("%Y-%m-%dT%H:%M:%S"),
		   "sha1_log": sha_log, "codigo": codigo(), "versoes": ["hoje", "A", "B"],
		   "regras": {"classe": {"ordem": ["clara", "verde", "escura"], "clara": "L* >= 75", "verde": "a* <= -6", "escura": "resto", "erosao_mm": ERODE_MM},
					  "duvida": {"top": TOP_DUVIDA, "limiar_irr": round(limiar, 4), "irr": "IQR + max do recuo silhueta->face"},
					  "nuvens": {"zona": "ceu", "L_min": NUVEM_L, "croma_max": NUVEM_C, "croma_max_plano": NUVEM_C_PLANO, "frac": list(NUVEM_FRAC)}},
		   "pool": len(pool), "candidatos": n_cand, "exclusoes": excl,
		   "classes_pool": {k: sum(1 for p in pool.values() if p["classe"] == k) for k in ("clara", "escura", "verde")},
		   "zona_classe_pool": {z: {k: sum(1 for p in pool.values() if p["zona"] == z and p["classe"] == k)
									for k in ("clara", "escura", "verde")} for z in sorted({p["zona"] for p in pool.values()})},
		   "itens": itens, "pecas": pecas}
	os.makedirs(a.pasta, exist_ok=True)
	fp = os.path.join(a.pasta, "amostra.json")
	with open(fp, "w", encoding="utf-8", newline="\n") as f:
		json.dump(out, f, ensure_ascii=False, indent=1)
	print(json.dumps({k: out[k] for k in ("pool", "candidatos", "exclusoes", "classes_pool", "zona_classe_pool")}, ensure_ascii=False))
	print(fp, len(itens), "itens", len(pecas), "peças")


if __name__ == "__main__":
	sys.exit(main())

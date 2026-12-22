"""Os critérios da ronda de extração (2026-12-18), medidos sobre as pastas escritas por `segmentar.py`.

Para uma variante do código (uma pasta de folhas segmentadas) mede, separadamente no papel verde e no laranja:

1. deteção: n.º de peças por saco nos dois papéis, peças partidas (área < 0,6 × mediana da folha) e fundidas
   (área > 1,5 × mediana), e as contagens das folhas do golden;
2. mordidas e 3. borda: contra as arestas pintadas pelo Tiago (`overrides.jsonl`, última linha da peça com
   `aresta_px`): profundidade máxima da área em falta, distância média e p95 de fronteira (`src.desenho.maskcmp`);
4. independência do papel: a mesma peça física nos dois papéis, emparelhada pela forma (afetação de custo mínimo sobre
   `shape.free_dist`); RMS da forma, diferença de área, e a maior discordância local depois de alinhar
   (`shape.register_rigid`), que apanha uma peça comida num dos papéis;
5. regra da forma: entalhes (a regra do `src.desenho.vetor._sem_entalhes`, lida no contorno da extração) e peças sem 4 cantos;
7. tempo por folha (o que o ficheiro da folha guardou; medir com uma folha de cada vez).

Só lê: nada é escrito no projeto. As arestas pintadas são todas em papel verde; no laranja os critérios 2 e 3 só se
medem pela discordância verde ↔ laranja do ponto 4.

uso (raiz do repo, PYTHONPATH=.):
  python -m tools.diagnostico.extracao.medir <pasta da variante> --projeto <cópia de projects/alpes>
      [--verde2 a,b] [--verde5 a,b] [--laranja2 a,b] [--laranja5 a,b] [--saida medidas.json]
"""
import argparse
import glob
import json
import os
import pickle
import sys

import cv2
import numpy as np

from src.desenho import maskcmp
from src.leitura import shape as SH
from src.desenho import vetor

__all__ = ["carregar", "arestas", "detecao", "borda", "pares", "entalhes", "lado_entalhes", "afetacao", "medir", "main"]

MMPP = 25.4 / 300
VERDE = {2: ["lote02_20261217_194301_lote_2_p1", "lote02_20261217_194301_lote_2_p2"],
		 5: ["lote05_20261217_194306_lote_5_p1", "lote05_20261217_194306_lote_5_p2"]}
LARANJA = {2: ["lote2_laranja_p1", "lote2_laranja_p2"], 5: ["lote5_laranja_p1", "lote5_laranja_p2"]}
ESPERADO = {2: 80, 5: 82}
PARTIDA, FUNDIDA = 0.6, 1.5
PAR_MAX_MM = 1.2          # um par com RMS acima disto não é a mesma peça (fica fora das medianas e é contado)


def carregar(pasta: str, chave: str):
	fp = os.path.join(pasta, chave + ".pkl")
	if not os.path.exists(fp):
		return None
	with open(fp, "rb") as f:
		return pickle.load(f)


def _chave(ficheiro: str) -> str:
	return os.path.splitext(os.path.basename(ficheiro))[0]


def _scans(projeto: str) -> dict:
	out = {}
	for f in sorted(glob.glob(os.path.join(projeto, "scans", "S*.json"))):
		with open(f, encoding="utf-8") as fh:
			s = json.load(fh)
		out[s["id"]] = s
	return out


def arestas(projeto: str) -> list:
	"""`[(peça, folha, chave da folha, aresta (n, 2) em px da folha)]`: a última linha de cada peça, se tem aresta."""
	ult = {}
	with open(os.path.join(projeto, "overrides.jsonl"), encoding="utf-8") as f:
		for l in f:
			l = l.strip()
			if not l:
				continue
			r = json.loads(l)
			if r.get("piece"):
				ult[r["piece"]] = r
	sc = _scans(projeto)
	out = []
	for pid, r in sorted(ult.items()):
		if r.get("aresta_px") and r.get("scan_id") in sc:
			out.append((pid, r["scan_id"], _chave(sc[r["scan_id"]]["file"]), np.asarray(r["aresta_px"], float).reshape(-1, 2)))
	return out


def peca_em(d: dict, poli: np.ndarray):
	"""A peça da folha `d` que mais cobre o polígono `poli` (px da folha), ou None."""
	x, y, w, h = cv2.boundingRect(poli.astype(np.int32))
	melhor, bi = 0, None
	for p in d["pieces"]:
		bx, by, bw, bh = cv2.boundingRect(p["contour"].astype(np.int32))
		ix = min(x + w, bx + bw) - max(x, bx)
		iy = min(y + h, by + bh) - max(y, by)
		if ix > 0 and iy > 0 and ix * iy > melhor:
			melhor, bi = ix * iy, p
	return bi


def _mascaras(a: np.ndarray, b: np.ndarray, pad: int = 12):
	todos = np.vstack([a, b])
	x0, y0 = np.floor(todos.min(0)).astype(int) - pad
	x1, y1 = np.ceil(todos.max(0)).astype(int) + pad
	ma = np.zeros((y1 - y0, x1 - x0), np.uint8)
	mb = np.zeros_like(ma)
	cv2.fillPoly(ma, [np.round(a - [x0, y0]).astype(np.int32)], 1)
	cv2.fillPoly(mb, [np.round(b - [x0, y0]).astype(np.int32)], 1)
	return ma.astype(bool), mb.astype(bool)


# ---------------------------------------------------------------- 1. deteção
def detecao(pasta: str, chaves: list) -> dict:
	"""Contagem, peças partidas / fundidas (pela área contra a mediana da folha) e peças sem 4 cantos."""
	n, partidas, fundidas, sem_cantos, rejeitadas = 0, [], [], [], 0
	for k in chaves:
		d = carregar(pasta, k)
		if d is None:
			continue
		ar = np.array([p["area_mm2"] for p in d["pieces"]], float)
		med = float(np.median(ar)) if len(ar) else 0.0
		n += len(ar)
		rejeitadas += len(d.get("rejected") or [])
		for p in d["pieces"]:
			if p["area_mm2"] < PARTIDA * med:
				partidas.append((k, p["n"], round(p["area_mm2"], 1)))
			elif p["area_mm2"] > FUNDIDA * med:
				fundidas.append((k, p["n"], round(p["area_mm2"], 1)))
			if not p["ok"]:
				sem_cantos.append((k, p["n"]))
	return {"n": n, "partidas": partidas, "fundidas": fundidas, "sem_cantos": sem_cantos, "rejeitadas": rejeitadas}


# ---------------------------------------------------------------- 2 e 3. arestas pintadas
def borda(pasta: str, ar: list) -> dict:
	"""Cada aresta pintada contra o contorno da variante na mesma folha (`maskcmp.mask_metrics`, verdade = aresta)."""
	linhas, sem = [], []
	cache = {}
	for pid, sid, k, a in ar:
		d = cache.get(k)
		if d is None:
			d = cache[k] = carregar(pasta, k) or {}
		p = peca_em(d, a) if d else None
		if p is None:
			sem.append(pid)
			continue
		gt, cand = _mascaras(a, p["contour"].astype(float))
		m = maskcmp.mask_metrics(gt, cand, d.get("mm_per_px") or MMPP)
		linhas.append({"peca": pid, "folha": k, "n": p["n"], "mordida_mm": m["missing_depth_mm"], "falta_mm2": m["missing_mm2"],
					   "sobra_mm2": m["excess_mm2"], "sobra_fundo_mm": m["excess_depth_mm"], "d_media": m["d_mean"],
					   "d_p95": m["d_p95"], "d_max": m["d_max"], "iou": m["iou"]})
	if not linhas:
		return {"n": 0, "sem_peca": sem}
	v = lambda c: np.array([l[c] for l in linhas], float)
	return {"n": len(linhas), "sem_peca": sem,
			"mordida_gt_05": [l["peca"] for l in linhas if l["mordida_mm"] > 0.5],
			"mordida_gt_03": [l["peca"] for l in linhas if l["mordida_mm"] > 0.3],
			"mordida_max": float(v("mordida_mm").max()), "falta_mm2_media": float(v("falta_mm2").mean()),
			"sobra_mm2_media": float(v("sobra_mm2").mean()), "d_media": float(v("d_media").mean()),
			"d_media_mediana": float(np.median(v("d_media"))), "d_p95_media": float(v("d_p95").mean()),
			"d_p95_mediana": float(np.median(v("d_p95"))), "n_d_media_ok": int((v("d_media") <= 0.10).sum()),
			"n_d_p95_ok": int((v("d_p95") <= 0.30).sum()), "linhas": linhas}


# ---------------------------------------------------------------- 4. a mesma peça nos dois papéis
def afetacao(custo: np.ndarray) -> list:
	"""Afetação de custo mínimo (húngaro, linhas ≤ colunas): a coluna de cada linha."""
	custo = np.asarray(custo, float)
	n, m = custo.shape
	INF = 1e18
	u = np.zeros(n + 1)
	v = np.zeros(m + 1)
	p = np.zeros(m + 1, int)
	way = np.zeros(m + 1, int)
	for i in range(1, n + 1):
		p[0] = i
		j0 = 0
		minv = np.full(m + 1, INF)
		used = np.zeros(m + 1, bool)
		while True:
			used[j0] = True
			i0 = p[j0]
			cur = custo[i0 - 1] - u[i0] - v[1:]
			livre = ~used[1:]
			mel = livre & (cur < minv[1:])
			minv[1:][mel] = cur[mel]
			way[1:][mel] = j0
			cand = np.where(livre, minv[1:], INF)
			j1 = int(np.argmin(cand)) + 1
			delta = cand[j1 - 1]
			u[p[used]] += delta
			v[used] -= delta
			minv[~used] -= delta
			j0 = j1
			if p[j0] == 0:
				break
		while True:
			j1 = way[j0]
			p[j0] = p[j1]
			j0 = j1
			if j0 == 0:
				break
	out = [-1] * n
	for j in range(1, m + 1):
		if p[j]:
			out[p[j] - 1] = j - 1
	return out


def _pecas(pasta: str, chaves: list) -> list:
	out = []
	for k in chaves:
		d = carregar(pasta, k)
		for p in (d or {}).get("pieces", []):
			out.append({"folha": k, "n": p["n"], "contour": p["contour"].astype(float), "area": p["area_mm2"],
						"sh": SH.analyse(p["contour"], MMPP)})
	return out


def pares(pasta: str, verde: list, laranja: list, registar: bool = True) -> dict:
	"""A mesma peça física no verde e no laranja: afetação pela forma; RMS, área e a maior discordância local."""
	A, B = _pecas(pasta, verde), _pecas(pasta, laranja)
	if not A or not B:
		return {"n": 0}
	troca = len(A) > len(B)
	if troca:
		A, B = B, A
	C = np.array([[SH.free_dist(a["sh"], b["sh"])[0] for b in B] for a in A])
	col = afetacao(C)
	linhas = []
	for i, j in enumerate(col):
		a, b = (B[j], A[i]) if troca else (A[i], B[j])       # a = verde, b = laranja
		rms = float(C[i, j])
		l = {"verde": (a["folha"], a["n"]), "laranja": (b["folha"], b["n"]), "rms": rms, "d_area": b["area"] - a["area"],
			 "cls_igual": a["sh"].cls == b["sh"].cls}
		if registar and rms <= PAR_MAX_MM:
			_, _, phi = SH.free_dist(a["sh"], b["sh"])
			r = SH.register_rigid(b["contour"] * MMPP, a["contour"] * MMPP, rotation_deg=phi)
			gt, cand = _mascaras(a["contour"], r["points_mm"] / MMPP)
			m = maskcmp.mask_metrics(gt, cand, MMPP)
			l.update(falta_laranja_mm=m["missing_depth_mm"], falta_verde_mm=m["excess_depth_mm"], d_media=m["d_mean"],
					 d_p95=m["d_p95"], rms_reg=r["rms_mm"])
		linhas.append(l)
	bons = [l for l in linhas if l["rms"] <= PAR_MAX_MM]
	v = lambda c: np.array([l[c] for l in bons if c in l], float)
	out = {"n": len(linhas), "n_pares": len(bons), "fora": [(l["verde"], l["laranja"], round(l["rms"], 2)) for l in linhas if l["rms"] > PAR_MAX_MM],
		   "rms_mediana": float(np.median(v("rms"))), "rms_p90": float(np.percentile(v("rms"), 90)),
		   "d_area_mediana": float(np.median(v("d_area"))), "cls_diferente": int(sum(not l["cls_igual"] for l in bons)), "linhas": linhas}
	if registar and len(v("d_media")):
		disc = np.maximum(v("falta_laranja_mm"), v("falta_verde_mm"))
		out.update(d_media_mediana=float(np.median(v("d_media"))), d_p95_mediana=float(np.median(v("d_p95"))),
				   disc_gt_05=int((disc > 0.5).sum()), disc_gt_10=int((disc > 1.0).sum()),
				   falta_laranja_gt_05=int((v("falta_laranja_mm") > 0.5).sum()), falta_verde_gt_05=int((v("falta_verde_mm") > 0.5).sum()))
	return out


# ---------------------------------------------------------------- 5. regra da forma
def lado_entalhes(lado_mm: np.ndarray) -> int:
	"""Entalhes de um lado (pontos em mm, de canto a canto): em cada metade, do canto para o meio, a regra do
	`vetor._sem_entalhes` sobre a distância à reta do ombro (ajustada aos primeiros `OMBRO_INI` do lado)."""
	n = 0
	for s in (lado_mm, lado_mm[::-1]):
		L = len(s)
		if L < 20:
			continue
		passo = float(np.linalg.norm(np.diff(s, axis=0), axis=1).mean())
		k = max(4, int(vetor.OMBRO_INI * L))
		m, d = vetor._reta_robusta(s[:k], tol=vetor.OMBRO_TOL_MM)
		q = s - m
		dist = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0])
		ok = np.ones(L, bool)
		fora = vetor._sem_entalhes(dist, ok, passo)
		if fora is not ok:
			idx = np.nonzero(~fora)[0]
			n += 1 + int((np.diff(idx) > 1).sum())
	return n


def entalhes(pasta: str, chaves: list) -> dict:
	"""Entalhes por peça (peças com 4 cantos) e a rugosidade do contorno (`Shape.roughness`)."""
	com, total, rug, pecas = [], 0, [], 0
	for k in chaves:
		d = carregar(pasta, k)
		for p in (d or {}).get("pieces", []):
			sh = SH.analyse(p["contour"], d.get("mm_per_px") or MMPP)
			rug.append(float(sh.roughness))
			if not sh.ok:
				continue
			pecas += 1
			e = sum(lado_entalhes(seg) for seg in SH._split_sides(sh.c, sh.corners))
			if e:
				com.append((k, p["n"], e))
				total += e
	return {"pecas": pecas, "pecas_com_entalhe": len(com), "entalhes": total, "lista": com,
			"rugosidade_mediana": float(np.median(rug)) if rug else None,
			"rugosidade_p95": float(np.percentile(rug, 95)) if rug else None}


# ---------------------------------------------------------------- tudo
def medir(pasta: str, projeto: str, verde=None, laranja=None, golden=None) -> dict:
	verde = verde or VERDE
	laranja = laranja or LARANJA
	out = {"variante": pasta, "detecao": {}, "pares": {}, "entalhes": {}, "tempo": {}}
	for nome, papel in (("verde", verde), ("laranja", laranja)):
		for saco, chaves in papel.items():
			d = detecao(pasta, chaves)
			d["esperado"] = ESPERADO.get(saco)
			out["detecao"][f"{nome}{saco}"] = d
			out["entalhes"][f"{nome}{saco}"] = entalhes(pasta, chaves)
			out["tempo"][f"{nome}{saco}"] = [round((carregar(pasta, k) or {}).get("seconds", float("nan")), 2) for k in chaves]
	for saco in verde:
		if saco in laranja:
			out["pares"][str(saco)] = pares(pasta, verde[saco], laranja[saco])
	if golden:
		dif = {}
		for sid, (k, n) in golden.items():
			d = carregar(pasta, k)
			if d is not None and len(d["pieces"]) != n:
				dif[sid] = (n, len(d["pieces"]))
		out["golden_contagens_diferentes"] = dif
		out["golden_folhas"] = len(golden)
	if projeto:
		ar = arestas(projeto)
		out["borda"] = borda(pasta, ar)
		sc = _scans(projeto)
		tudo = sorted({_chave(s["file"]) for s in sc.values()})
		out["todas"] = detecao(pasta, tudo)
		out["todas"]["folhas"] = len([k for k in tudo if carregar(pasta, k) is not None])
	return out


def _golden(repo: str, projeto: str) -> dict:
	fp = os.path.join(repo, "tests", "golden", "baseline.json")
	if not os.path.exists(fp) or not projeto:
		return {}
	with open(fp, encoding="utf-8") as f:
		b = json.load(f)
	sc = _scans(projeto)
	return {sid: (_chave(sc[sid]["file"]), v["n_pecas"]) for sid, v in b["regressao"]["folhas"].items() if sid in sc}


def _resumo(m: dict) -> str:
	L = [f"variante {m['variante']}"]
	for k, d in m["detecao"].items():
		L.append(f"  deteção {k}: {d['n']} (esperado {d['esperado']}), partidas {len(d['partidas'])}, fundidas {len(d['fundidas'])}, "
				 f"sem 4 cantos {len(d['sem_cantos'])}, rejeitadas {d['rejeitadas']}")
	if "golden_folhas" in m:
		L.append(f"  golden: {m['golden_folhas']} folhas, contagens diferentes {m['golden_contagens_diferentes']}")
	if "todas" in m:
		t = m["todas"]
		L.append(f"  todas as folhas do projeto ({t['folhas']}): {t['n']} peças, partidas {len(t['partidas'])}, fundidas {len(t['fundidas'])}, sem 4 cantos {len(t['sem_cantos'])}")
	b = m.get("borda") or {}
	if b.get("n"):
		L.append(f"  arestas pintadas (n {b['n']}): mordida > 0,5 mm {len(b['mordida_gt_05'])}, > 0,3 mm {len(b['mordida_gt_03'])}, máx {b['mordida_max']:.2f}; "
				 f"d média {b['d_media']:.3f} (mediana {b['d_media_mediana']:.3f}), p95 média {b['d_p95_media']:.3f} (mediana {b['d_p95_mediana']:.3f}); "
				 f"falta {b['falta_mm2_media']:.2f} / sobra {b['sobra_mm2_media']:.2f} mm²; peças com média ≤ 0,10: {b['n_d_media_ok']}, p95 ≤ 0,30: {b['n_d_p95_ok']}")
	for s, p in m["pares"].items():
		if p.get("n"):
			L.append(f"  pares saco {s}: {p['n_pares']}/{p['n']}, RMS mediana {p['rms_mediana']:.3f} p90 {p['rms_p90']:.3f}, área laranja − verde {p['d_area_mediana']:+.1f} mm², "
					 f"classe diferente {p['cls_diferente']}, discordância > 0,5 mm {p.get('disc_gt_05')} (falta no laranja {p.get('falta_laranja_gt_05')}, no verde {p.get('falta_verde_gt_05')}), > 1 mm {p.get('disc_gt_10')}, fora {p['fora']}")
	for k, e in m["entalhes"].items():
		L.append(f"  entalhes {k}: {e['entalhes']} em {e['pecas_com_entalhe']}/{e['pecas']} peças; rugosidade mediana {e['rugosidade_mediana']:.4f} p95 {e['rugosidade_p95']:.4f}")
	L.append(f"  tempo por folha (s): {m['tempo']}")
	return "\n".join(L)


def main(argv=None) -> int:
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("variante")
	ap.add_argument("--projeto", default=None)
	ap.add_argument("--saida", default=None)
	for nome in ("verde2", "verde5", "laranja2", "laranja5"):
		ap.add_argument("--" + nome, default=None)
	a = ap.parse_args(argv)
	verde = {s: (getattr(a, f"verde{s}").split(",") if getattr(a, f"verde{s}") else VERDE[s]) for s in (2, 5)}
	laranja = {s: (getattr(a, f"laranja{s}").split(",") if getattr(a, f"laranja{s}") else LARANJA[s]) for s in (2, 5)}
	repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
	m = medir(a.variante, a.projeto, verde, laranja, _golden(repo, a.projeto))
	print(_resumo(m))
	if a.saida:
		with open(a.saida, "w", encoding="utf-8") as f:
			json.dump(m, f, ensure_ascii=False, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
	return 0


if __name__ == "__main__":
	sys.exit(main())

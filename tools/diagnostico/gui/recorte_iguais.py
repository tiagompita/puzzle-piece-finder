"""F5 parte 1 (2026-11-29e): a interface completa e a GUI nova gravam o mesmo recorte e a mesma pose.

Duas cópias do projeto (``guarda.copytree``; nunca o projeto real), um servidor em processo em cada uma
(``src.interface.server.Gui`` sem preparação, como os testes), Chromium (Playwright). Para cada peça escolhida (céu, relva, uma
com sugestão da gémea utilizável, uma que já tem contorno manual, uma solta) os MESMOS traços (px do recorte, perto de
um canto + um laço no meio; na da gémea, primeiro «Usar o recorte da peça gémea") são aplicados pela interface completa
na cópia A e pela nova na cópia B; compara-se a última linha de ``overrides.jsonl`` de cada peça (``contour_px``,
``aresta_px``, ``mascara_rle``, ``tracos``, ``solver``, ``delta_mm``, ``base_gemea``, …) e o estado da peça (contorno do
npz, classe, cordas, área, recorte). Na cópia B, antes de gravar a 2.ª vez, o «Desfazer» da faixa tem de devolver o
estado de antes (ida e volta); no fim, na peça que já era manual, «Voltar ao recorte automático» + «Desfazer» também.
Pose: a mesma candidata nas duas interfaces numa peça colocada com vizinhas → eventos ``pose_set`` iguais (sem ``t``).

Escreve ``<out>/recorte_iguais.json`` e uma imagem por peça (scan | linha da antiga | linha da nova | diferença) e
``<out>/recorte_iguais.png`` (todas). Uso: ``python tools/diagnostico/gui/recorte_iguais.py [--out DIR]``."""
import argparse
import hashlib
import json
import os
import pathlib
import socket
import sys
import tempfile
import threading
import time

REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO), str(REPO / "tools" / "diagnostico" / "gui")]
import guarda  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.desenho import overrides as OV  # noqa: E402
from src.interface import server as SV  # noqa: E402
from src.projeto.state import Project  # noqa: E402

CAMPOS = ("contour_px", "aresta_px", "mascara_rle", "tracos", "solver", "delta_mm", "base_gemea", "metodo", "convencao",
		  "origem", "tamanho", "indice", "auto_contour_px", "auto_origem", "nota")


def serve(path, up):
	import uvicorn
	gui = SV.Gui(path, prepare=False, use_image=False, uploads=up, log=None)
	s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
	srv = uvicorn.Server(uvicorn.Config(SV.create_app(gui), host="127.0.0.1", port=port, log_level="warning"))
	th = threading.Thread(target=srv.run, daemon=True)
	th.start()
	t0 = time.time()
	while not srv.started and time.time() - t0 < 60:
		time.sleep(0.05)
	return gui, srv, th, f"http://127.0.0.1:{port}"


def last_line(path, pid):
	out = None
	with open(os.path.join(path, OV.OVERRIDES_FILE), encoding="utf-8") as f:
		for ln in f:
			if ln.strip():
				o = json.loads(ln)
				if o.get("piece") == pid:
					out = o
	return out


def state(path, pid):
	pr = Project.open(path)
	p = pr.piece(pid)
	c = pr.contour_px(pid)
	with open(os.path.join(path, "crops", f"{pid}.png"), "rb") as f:
		crop = hashlib.sha1(f.read()).hexdigest()
	return {"contour": None if c is None else np.asarray(c).tolist(), "cls": p.cls, "chords": p.chords_mm,
			"area": p.area_mm2, "manual": bool(p.flags.get(OV.MANUAL_FLAG)), "crop": crop,
			"aresta": (OV.latest_arestas(pr).get(pid) or {}).get("aresta_px")}


def choose(path):
	"""``{rotulo: pid}``: céu (fila <= 14) e relva (fila >= 41) colocadas sem contorno manual, uma com sugestão da gémea
	utilizável, uma já manual, uma solta."""
	pr = Project.open(path)
	zone = pr.profile.zone_of
	man = set(OV.latest_overrides(pr))
	placed = sorted((p for p in pr.pieces.values() if p.estado == "colocada" and p.celula), key=lambda p: p.id)
	out = {}
	for p in placed:
		if p.id in man or p.id in out.values():
			continue
		z = zone(*p.celula)
		if "ceu" not in out and z == "ceu":
			out["ceu"] = p.id
		elif "relva" not in out and z == "relva":
			out["relva"] = p.id
		if "ceu" in out and "relva" in out:
			break
	for p in placed:
		if p.id in man or p.id in out.values():
			continue
		sg = OV.twin_suggestion(pr, p.id)
		if sg is not None and sg["utilizavel"]:
			out["gemea"] = p.id
			break
	out["manual"] = next(p.id for p in placed if p.id in man and p.id not in out.values())
	out["solta"] = next(p.id for p in sorted(pr.pieces.values(), key=lambda p: p.id) if p.estado == "solta" and p.id not in man)
	return out


def strokes_for(pg):
	"""os traços (px do recorte) a partir do contorno atual do editor aberto: «Tirar» perto do canto com maior x + y e um
	laço «Acrescentar» no meio."""
	c_in, c_edge, centre = pg.evaluate("""(() => { const D = S.ced.d.denso; let b = D[0]; let cx = 0, cy = 0;
	  for (const p of D) { cx += p[0]; cy += p[1]; if (p[0] + p[1] > b[0] + b[1]) b = p; }
	  cx /= D.length; cy /= D.length; const dx = cx - b[0], dy = cy - b[1], L = Math.hypot(dx, dy) || 1;
	  return [[b[0] + dx / L * 16, b[1] + dy / L * 16], [b[0] + dx / L * 2, b[1] + dy / L * 2], [cx, cy]]; })()""")
	r = lambda v: round(v, 2)  # noqa: E731
	return [{"ferramenta": "pincel", "marca": "fundo", "raio_px": 10, "pontos": [[r(c_in[0]), r(c_in[1])], [r(c_edge[0]), r(c_edge[1])]]},
			{"ferramenta": "laco", "marca": "peca", "raio_px": 1,
			 "pontos": [[r(centre[0] + dx), r(centre[1] + dy)] for dx, dy in ((-8, -8), (8, -8), (8, 8), (-8, 8))]}]


def settled(pg):
	pg.wait_for_function("S.ced && S.ced.res && !S.ced.busy && !S.ced.inflight", timeout=120_000)


def open_editor(pg, old, pid):
	if old:
		pg.evaluate(f"openContourEditor({json.dumps(pid)}, {{kind: 'piece', pid: {json.dumps(pid)}}})")
	else:
		pg.evaluate(f"abrirRecorte({json.dumps(pid)}, {{tipo: 'painel'}})")
	pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=120_000)
	settled(pg)


def save_with(pg, old, pid, tracos, gemea):
	open_editor(pg, old, pid)
	if gemea:
		pg.click("#ced-usar-gemea")
		settled(pg)
	pg.evaluate(f"(() => {{ const E = S.ced; E.tracos = {json.dumps(tracos)}; E.pos = E.tracos.length; cedStrokesChanged(); }})()")
	settled(pg)
	body = pg.evaluate("cedSaveBody(S.ced)")
	pg.click("#ced-save")
	pg.wait_for_selector("#ced[hidden]", state="attached", timeout=300_000)
	if not old:
		pg.wait_for_function("!S.busy && S.undo && S.undo.tipo === 'recorte'", timeout=120_000)
	return body


def undo_new(pg):
	pg.evaluate("doUndo()")
	pg.wait_for_function("!S.undo && !S.busy", timeout=300_000)


def figure(path_a, path_b, pid, out):
	"""scan | linha da antiga (laranja: aresta, ciano: índice) | linha da nova | diferença das máscaras do índice."""
	pr = Project.open(path_a)
	p = pr.piece(pid)
	x0, y0, x1, y1, _ = OV.crop_window(pr, pid)
	with open(os.path.join(path_a, "scans", f"{p.scan_id}.json"), encoding="utf-8") as f:
		fn = REPO / json.load(f)["file"]
	img = cv2.imread(str(fn), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)[y0:y1, x0:x1]
	panes, masks = [img.copy()], []
	for path in (path_a, path_b):
		o = last_line(path, pid)
		v = img.copy()
		m = np.zeros(img.shape[:2], np.uint8)
		for key, col in (("aresta_px", (0, 176, 255)), ("contour_px", (230, 211, 41))):
			if o.get(key):
				q = (np.asarray(o[key], float) - [x0, y0]).round().astype(np.int32).reshape(-1, 1, 2)
				cv2.polylines(v, [q], True, col, 1, cv2.LINE_AA)
				if key == "contour_px":
					cv2.fillPoly(m, [q], 255)
		panes.append(v)
		masks.append(m)
	d = np.zeros_like(img)
	d[(masks[0] > 0) & (masks[1] > 0)] = (90, 90, 90)
	d[(masks[0] > 0) & (masks[1] == 0)] = (255, 0, 220)
	d[(masks[0] == 0) & (masks[1] > 0)] = (255, 225, 0)
	panes.append(d)
	row = np.hstack([cv2.copyMakeBorder(x, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(40, 40, 40)) for x in panes])
	cv2.imwrite(str(out / f"recorte_{pid}.png"), row)
	return row, int(((masks[0] > 0) ^ (masks[1] > 0)).sum())


def main(argv=None):
	from playwright.sync_api import sync_playwright
	ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
	ap.add_argument("--base", default=str(REPO / "projects" / "alpes"))
	ap.add_argument("--out", default=os.path.join(os.environ.get("PPF_SCRATCH") or tempfile.gettempdir(), "recorte_iguais"))
	a = ap.parse_args(argv)
	out = pathlib.Path(a.out)
	out.mkdir(parents=True, exist_ok=True)
	tmp = pathlib.Path(tempfile.mkdtemp(prefix="recorte_iguais_"))
	pa, pb = str(tmp / "a" / "alpes"), str(tmp / "b" / "alpes")
	for p in (pa, pb):
		guarda.copytree(a.base, p)
	escolha = choose(pa)
	print("peças:", escolha, flush=True)
	before = {k: state(pb, pid) for k, pid in escolha.items()}
	ga, sa, ta, base_a = serve(pa, str(tmp / "ua"))
	gb, sb, tb, base_b = serve(pb, str(tmp / "ub"))
	res = {"pecas": escolha, "linhas": {}, "estado": {}, "corpo": {}, "ida_e_volta": {}, "pixeis_diferentes": {}}
	try:
		with sync_playwright() as pw:
			br = pw.chromium.launch()
			A = br.new_page(viewport={"width": 1366, "height": 768})
			B = br.new_page(viewport={"width": 1366, "height": 768})
			A.goto(base_a + "/"); A.wait_for_selector("body[data-ready='1']", timeout=900_000)
			B.goto(base_b + "/novo/"); B.wait_for_selector("body[data-ready='1']", timeout=900_000)
			for k, pid in escolha.items():
				t0 = time.time()
				open_editor(A, True, pid)
				tracos = strokes_for(A)
				A.evaluate("cedLeave()")
				gem = k == "gemea"
				body_a = save_with(A, True, pid, tracos, gem)
				# B: gravar, desfazer (ida e volta), gravar outra vez com os mesmos traços
				save_with(B, False, pid, tracos, gem)
				undo_new(B)
				res["ida_e_volta"][k] = state(pb, pid) == before[k]
				body_b = save_with(B, False, pid, tracos, gem)
				res["corpo"][k] = body_a == body_b
				la, lb = last_line(pa, pid), last_line(pb, pid)
				res["linhas"][k] = {c: la.get(c) == lb.get(c) for c in CAMPOS}
				res["estado"][k] = state(pa, pid) == state(pb, pid)
				print(f"{k} {pid}: corpo {res['corpo'][k]} linhas {all(res['linhas'][k].values())} estado {res['estado'][k]} "
					  f"ida e volta {res['ida_e_volta'][k]} ({time.time() - t0:.1f} s)", flush=True)
			# «Voltar ao recorte automático» + «Desfazer» na peça que já era manual (na cópia B)
			pid = escolha["manual"]
			s0 = state(pb, pid)
			open_editor(B, False, pid)
			B.click("#rc-mais > summary"); B.click("#rc-auto"); B.click("#rc-conf-sim")
			B.wait_for_selector("#ced[hidden]", state="attached", timeout=300_000)
			B.wait_for_function("!S.busy && S.undo && S.undo.tipo === 'recorte'", timeout=120_000)
			auto = state(pb, pid)
			undo_new(B)
			res["ida_e_volta"]["voltar_automatico"] = {"mudou": auto != s0, "automatico": not auto["manual"], "desfeito_igual": state(pb, pid) == s0}
			print("voltar ao automático:", res["ida_e_volta"]["voltar_automatico"], flush=True)
			# pose: a mesma candidata nas duas interfaces
			pp = escolha["ceu"]
			cand = "{ theta: S.pose.d.automatica.theta_deg + 1.5, dx: 0.25, dy: -0.15 }"
			cell = Project.open(pa).piece(pp).celula
			A.evaluate(f"openCell({cell[0]}, {cell[1]}, {{zoom: true}})")
			A.wait_for_selector("[data-pose-btn]", timeout=120_000)
			A.evaluate(f"openPoseEditor({json.dumps(pp)})"); A.wait_for_function("S.pose && S.pose.res", timeout=120_000)
			A.evaluate(f"poseSet({cand})"); A.click("#pose-save"); A.wait_for_function("!S.pose", timeout=300_000)
			B.evaluate(f"openPainel({cell[0]}, {cell[1]})"); B.wait_for_selector("#p-mais", timeout=120_000)
			B.click("#p-mais > summary"); B.click("#p-ajustar"); B.wait_for_function("S.pose && S.pose.res", timeout=120_000)
			B.evaluate(f"poseSet({cand})"); B.click("#pos-gravar")
			B.wait_for_function("!S.busy && !S.pose && S.undo && S.undo.tipo === 'posicao'", timeout=300_000)

			def ev(path):
				with open(os.path.join(path, "log.jsonl"), encoding="utf-8") as f:
					e = [json.loads(ln) for ln in f if ln.strip()]
				e = [x for x in e if x.get("action") == "pose_set" and x.get("piece") == pp][-1]
				return {k: v for k, v in e.items() if k not in ("t", "ts")}
			res["pose_igual"] = ev(pa) == ev(pb)
			pm0 = Project.open(pb).piece(pp).pose_manual
			undo_new(B)
			res["ida_e_volta"]["pose"] = {"gravada": pm0 is not None, "desfeita": Project.open(pb).piece(pp).pose_manual is None}
			print("pose igual:", res["pose_igual"], res["ida_e_volta"]["pose"], flush=True)
			br.close()
	finally:
		for s, t in ((sa, ta), (sb, tb)):
			s.should_exit = True
			t.join(timeout=20)
	rows = []
	for k, pid in escolha.items():
		row, nd = figure(pa, pb, pid, out)
		res["pixeis_diferentes"][k] = nd
		rows.append(row)
	w = max(r.shape[1] for r in rows)
	sheet = np.vstack([cv2.copyMakeBorder(r, 0, 0, 0, w - r.shape[1], cv2.BORDER_CONSTANT, value=(20, 20, 20)) for r in rows])
	cv2.imwrite(str(out / "recorte_iguais.png"), sheet)
	with open(out / "recorte_iguais.json", "w", encoding="utf-8") as f:
		json.dump(res, f, ensure_ascii=False, indent=1)
	guarda.rmtree(str(tmp), ignore_errors=True)
	ok = (all(res["corpo"].values()) and all(all(v.values()) for v in res["linhas"].values()) and all(res["estado"].values())
		  and all(v is True or (isinstance(v, dict) and all(v.values())) for v in res["ida_e_volta"].values()) and res.get("pose_igual"))
	print("TUDO IGUAL" if ok else "DIFERENÇAS (ver recorte_iguais.json)", "->", out, flush=True)
	return 0 if ok else 1


if __name__ == "__main__":
	sys.exit(main())

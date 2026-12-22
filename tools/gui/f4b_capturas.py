"""Capturas da F4b (ronda 2026-12-01), numa cópia do projeto: «Grupos que montaste: confirma», a lista dos grupos soltos do
legado (ponto 5: continuam visíveis depois de e13a071?), o tabuleiro na vista dos grupos e o cartão de grupo do Montar
depois de «Tenho assim» no grupo da peça do saco 8 · nº 26 (quadrado 11). A 1366 × 768 e 390 × 844.

Uso: .venv/Scripts/python.exe tools/gui/f4b_capturas.py --base projects/alpes [--out docs/gui/screenshots/2026-12-01]
"""
import argparse
import json
import pathlib
import subprocess
import sys
import tempfile
import time
import urllib.request

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "tools" / "diagnostico" / "gui")]
import guarda  # noqa: E402
VPS = {"1366": (1366, 768), "390": (390, 844)}


def _post(base, path, body):
	rq = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"})
	with urllib.request.urlopen(rq, timeout=300) as r:
		return json.loads(r.read())


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--out", default=str(REPO / "docs" / "gui" / "screenshots" / "2026-12-01"))
	a = ap.parse_args()
	import gil_intervalo as G
	from playwright.sync_api import sync_playwright
	out = pathlib.Path(a.out)
	out.mkdir(parents=True, exist_ok=True)
	G.PORT = 8797
	G.BASE_URL = f"http://127.0.0.1:{G.PORT}"
	tmp = pathlib.Path(tempfile.mkdtemp())
	proj = tmp / "proj"
	guarda.copytree(a.base, proj)
	f = open(tmp / "srv.log", "w", encoding="utf-8")
	p = subprocess.Popen([sys.executable, "-m", "src.interface.server", "--project", str(proj), "--port", str(G.PORT),
						  "--uploads", str(tmp / "up"), "--ui", "novo"], cwd=str(REPO), stdout=f, stderr=subprocess.STDOUT)
	info = {}
	try:
		G._wait_ready()
		G._wait_holes()
		t0 = time.time()
		with urllib.request.urlopen(G.BASE_URL + "/api/grupos", timeout=120) as r:
			gj = json.loads(r.read())
		info["api_grupos"] = {"n_grupos": gj["n_grupos"], "n_pecas": gj["n_pecas"], "n_mostrados": gj["n_mostrados"],
							  "com_lugar_provavel": sum(1 for g in gj["grupos"] if g.get("lugar_provavel")),
							  "segundos": round(time.time() - t0, 2)}
		with sync_playwright() as pw:
			br = pw.chromium.launch()
			for vp, (w, h) in VPS.items():
				pg = br.new_page(viewport={"width": w, "height": h})
				pg.goto(G.BASE_URL + "/")
				pg.wait_for_selector("body[data-ready='1']", timeout=120_000)
				pg.wait_for_function("!!S.grupos && !!S.propostas", timeout=60_000)
				pg.click("#vista-grupos")
				pg.wait_for_selector("#tab-montar [data-vista='grupos']", timeout=10_000)
				pg.wait_for_timeout(2500)
				pg.screenshot(path=str(out / f"F4b_confirma_{vp}.png"))
				pg.evaluate("document.querySelector('#grp-lista-tit') && document.querySelector('#grp-lista-tit').scrollIntoView()")
				pg.wait_for_timeout(1500)
				pg.screenshot(path=str(out / f"F4b_lista_legado_{vp}.png"))
				info[f"lista_{vp}"] = {"linhas": pg.locator(".grp-row").count(), "no_tabuleiro": pg.locator("#lyr-grupos [data-grupo]").count(),
									   "propostas": pg.locator(".prop-card").count()}
				pg.close()
			r = _post(G.BASE_URL, "/api/confirm", {"acao": "grupo", "grupo": {"acao": "tenho", "proposta": "Q11"}})
			info["tenho_Q11"] = {"ok": r.get("ok"), "gid": (r.get("grupo") or {}).get("gid"), "segundos": r.get("segundos")}
			G._wait_holes()
			for vp, (w, h) in VPS.items():
				pg = br.new_page(viewport={"width": w, "height": h})
				pg.goto(G.BASE_URL + "/")
				pg.wait_for_selector("body[data-ready='1']", timeout=120_000)
				pg.wait_for_selector("#tab-montar .card-grupo", timeout=60_000)
				pg.wait_for_timeout(3000)
				pg.screenshot(path=str(out / f"F4b_cartao_grupo_{vp}.png"))
				info[f"cartao_{vp}"] = pg.inner_text("#tab-montar .card-grupo")[:400]
				pg.close()
			br.close()
	finally:
		G._stop(p, f)
		time.sleep(1)
		guarda.rmtree(tmp, ignore_errors=True)
	(out / "F4b_capturas.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
	print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
	main()

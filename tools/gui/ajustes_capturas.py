"""Capturas dos ajustes da GUI nova (ronda 2026-12-01, ``privado/prompts/2026-12-01-gui-ajustes.md``), numa cópia do projeto:
(1) um grupo escolhido a meio de um arrasto (sem «Mover»), (2) o X do grupo a três zooms, (3) «Peças» com scroll e a barra dos
filtros à vista, (4) o filtro «Reportadas» e o painel da peça com «Fechar» / «Eliminar», (5) o histórico do desfazer com
«Voltar até aqui» e a confirmação. A 1366 × 768 e 390 × 844. As escritas (mostrar, mover, reportar) são só na cópia.

Uso: .venv/Scripts/python.exe tools/gui/ajustes_capturas.py --base projects/alpes [--out DIR]   (por omissão fora do repositório)
"""
import argparse
import json
import os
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


def _get(base, path):
	with urllib.request.urlopen(base + path, timeout=300) as r:
		return json.loads(r.read())


def _post(base, path, body):
	rq = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"})
	with urllib.request.urlopen(rq, timeout=300) as r:
		return json.loads(r.read())


def _xy(pg, l, c):
	return pg.evaluate("""([l, c]) => { const r = svgRect(), v = S.vb;
		return { x: r.left + ((c - 0.5) - v.x) / v.w * r.width, y: r.top + (((l - 0.5) * S.hr) - v.y) / v.h * r.height }; }""", [l, c])


def _zoom(pg, cpx, l, c):
	pg.evaluate("""([cpx, l, c]) => { const r = svgRect(), w = r.width / cpx, h = w * r.height / r.width;
		setView({ x: c - 0.5 - w / 2, y: (l - 0.5) * S.hr - h / 2, w }, true); }""", [cpx, l, c])
	pg.wait_for_function("(k) => Math.abs(pxPerCell() - k) < 0.5", arg=cpx, timeout=5_000)


def _abrir(br, base, w, h):
	pg = br.new_page(viewport={"width": w, "height": h})
	pg.goto(base + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=120_000)
	pg.wait_for_function("!!S.grupos", timeout=60_000)
	return pg


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--out", default=os.path.join(os.environ.get("PPF_SCRATCH") or tempfile.gettempdir(), "ppf_ajustes_gui"))
	a = ap.parse_args()
	import gil_intervalo as G
	from playwright.sync_api import sync_playwright
	out = pathlib.Path(a.out)
	out.mkdir(parents=True, exist_ok=True)
	G.PORT = 8798
	G.BASE_URL = f"http://127.0.0.1:{G.PORT}"
	tmp = pathlib.Path(tempfile.mkdtemp())
	proj = tmp / "proj"
	guarda.copytree(a.base, proj)
	f = open(tmp / "srv.log", "w", encoding="utf-8")
	p = subprocess.Popen([sys.executable, "-m", "src.interface.server", "--project", str(proj), "--port", str(G.PORT),
						  "--uploads", str(tmp / "up"), "--ui", "novo"], cwd=str(REPO), stdout=f, stderr=subprocess.STDOUT)
	info = {}
	B = G.BASE_URL
	try:
		G._wait_ready()
		G._wait_holes()
		# um grupo de 2+ peças por mostrar: mostra-se perto do centro do tabuleiro (só na cópia)
		gj = _get(B, "/api/grupos")
		g = next(x for x in sorted(gj["grupos"], key=lambda x: -x["n"]) if not x.get("sobreposto") and x["n"] >= 2)
		if not g.get("mostrado"):
			g = _post(B, f"/api/grupos/{g['id']}/mostrar", {"centro": [30.0, 20.0]})["grupo"]
		gid, fp = g["id"], g["footprint"]
		l0, c0 = min(x[0] for x in fp), min(x[1] for x in fp)
		info["grupo"] = {"n": g["n"], "footprint": fp}
		# reports abertos numa solta e numa colocada (só na cópia)
		pc = _get(B, "/api/pecas")
		tiles = [t for b in pc["blocos"] for t in b["pecas"]]
		solta = next(t for t in tiles if t["filtro"] == "espera" and t["estado"] == "solta")
		posta = next(t for t in tiles if t["filtro"] == "tabuleiro" and t.get("celula"))
		_post(B, "/api/report", {"piece": solta["id"], "cell": None, "tipo": "mal_lida", "texto": "recorte comido em baixo", "vista": "capturas"})
		_post(B, "/api/report", {"piece": posta["id"], "cell": posta["celula"], "tipo": "mal_colocada", "texto": "parece rodada", "vista": "capturas"})
		with sync_playwright() as pw:
			br = pw.chromium.launch()
			for vp, (w, h) in VPS.items():
				# 1. grupo escolhido a meio de um arrasto (sem «Mover»): os botões de rodar ficam no painel
				pg = _abrir(br, B, w, h)
				pg.evaluate("(gid) => escolherGrupo(gid)", gid)
				pg.wait_for_selector("#g-barra", timeout=10_000)
				_zoom(pg, 70 if vp == "1366" else 40, l0, c0)
				try:
					pg.wait_for_function("document.body.dataset.detail", timeout=15_000)   # o detalhe só existe com zoom suficiente
				except Exception:  # noqa: BLE001
					pass
				a, b = _xy(pg, fp[0][0], fp[0][1]), _xy(pg, fp[0][0] + 1, fp[0][1] + 2)
				pg.mouse.move(a["x"], a["y"]); pg.mouse.down()
				for i in range(1, 9):
					pg.mouse.move(a["x"] + (b["x"] - a["x"]) * i / 8, a["y"] + (b["y"] - a["y"]) * i / 8)
				pg.screenshot(path=str(out / f"1_arrastar_{vp}.png"))
				info[f"arrastar_{vp}"] = {"transform": pg.get_attribute(f"#lyr-grupos [data-grupo='{gid}']", "transform"),
										  "vb_igual": True, "botoes": pg.locator("#g-barra button").all_inner_texts()}
				pg.keyboard.press("Escape"); pg.mouse.up()
				# 2. o X a três zooms
				for cpx in (40, 80, 160):
					_zoom(pg, cpx, l0, c0)
					pg.screenshot(path=str(out / f"2_x_{cpx}px_{vp}.png"))
					info[f"x_{cpx}_{vp}"] = pg.evaluate("(() => { const x = document.querySelector('#g-x'); return x ? { longe: x.classList.contains('longe'), px: x.dataset.px } : null; })()")
				pg.close()
				# 3. «Peças» com scroll: a barra dos filtros à vista
				pg = _abrir(br, B, w, h)
				pg.click("#tabs button[data-tab='pecas']")
				pg.wait_for_selector("#tab-pecas[data-ready='1'] .pc-tile", timeout=60_000)
				pg.evaluate("document.querySelector('#tab-pecas').scrollTop = 2500")
				pg.wait_for_timeout(1500)
				pg.screenshot(path=str(out / f"3_pecas_scroll_{vp}.png"))
				info[f"pecas_{vp}"] = pg.evaluate("(() => { const t = document.querySelector('#tab-pecas'), f = document.querySelector('#pc-filtros').getBoundingClientRect(); return { scrollTop: t.scrollTop, tab: t.getBoundingClientRect().top, filtros: f.top }; })()")
				# 4. «Reportadas» e o painel com «Fechar» / «Eliminar»
				pg.click("#pc-filtros .pc-chip[data-f='reportada']")
				pg.wait_for_timeout(800)
				pg.screenshot(path=str(out / f"4_reportadas_{vp}.png"))
				pg.click(f".pc-tile[data-piece='{solta['id']}']")
				pg.wait_for_selector("#painel-solta [data-report]", timeout=60_000)
				pg.evaluate("document.querySelector('#painel-solta [data-report]').scrollIntoView({ block: 'center' })")
				pg.wait_for_timeout(800)
				pg.screenshot(path=str(out / f"4_painel_report_{vp}.png"))
				pg.click("#painel-solta [data-report] button[data-acao='close']")
				pg.wait_for_selector("#pc-ultimo-faixa", timeout=60_000)
				pg.evaluate("document.querySelector('#tab-pecas').scrollTop = 0")
				pg.wait_for_timeout(800)
				pg.screenshot(path=str(out / f"4_fechado_desfazer_{vp}.png"))
				pg.click("#pc-desfazer")
				pg.wait_for_selector("#painel-solta [data-report]", timeout=60_000)
				pg.close()
				# 5. histórico: três ações e «Voltar até aqui» com a confirmação
				pg = _abrir(br, B, w, h)
				pg.evaluate("(gid) => escolherGrupo(gid)", gid)
				pg.wait_for_selector("#g-barra", timeout=10_000)
				dc = pg.evaluate("(g) => { for (const d of [1, -1, 2, -2]) if (!motivoNaoCabe(g, 0, d)) return d; return null; }", gid)
				if dc is not None:
					pg.evaluate("([g, d]) => { const p = grupo(g).posicao; return gravarGrupo(g, { l0: p.l0, c0: p.c0 + d, rot: p.rot }, `Grupo de ${pecasTxt(grupo(g).n)} movido.`); }", [gid, dc])
					pg.wait_for_function("!S.busy", timeout=30_000)
					pg.evaluate("([g, d]) => { const p = grupo(g).posicao; return gravarGrupo(g, { l0: p.l0, c0: p.c0 - d, rot: p.rot }, `Grupo de ${pecasTxt(grupo(g).n)} movido.`); }", [gid, dc])
					pg.wait_for_function("!S.busy", timeout=30_000)
				pg.click("#g-rodar-dir")
				pg.wait_for_function("!S.busy", timeout=30_000)
				pg.click("#hist-btn")
				pg.wait_for_selector("#hist-l", timeout=10_000)
				pg.wait_for_timeout(500)
				pg.screenshot(path=str(out / f"5_historico_{vp}.png"))
				n = pg.locator("#hist-l .hist-voltar").count()
				if n:
					pg.locator("#hist-l .hist-voltar").nth(n - 1).click()
					pg.wait_for_selector("#hist-conf", timeout=5_000)
					pg.screenshot(path=str(out / f"5_historico_confirma_{vp}.png"))
					pg.click("#hist-sim")
					pg.wait_for_selector("#hist-res", timeout=60_000)
					pg.screenshot(path=str(out / f"5_historico_feito_{vp}.png"))
					info[f"hist_{vp}"] = pg.inner_text("#hist-res")
				pg.close()
			br.close()
	finally:
		G._stop(p, f)
		time.sleep(1)
		guarda.rmtree(tmp, ignore_errors=True)
	(out / "capturas.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
	print(out)
	print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
	main()

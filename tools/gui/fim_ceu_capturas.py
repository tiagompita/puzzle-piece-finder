"""Capturas do modo «fim do céu» (ronda 2026-12-02, ``privado/prompts/2026-12-02-fim-do-ceu.md``, critérios C3 e C4), numa
cópia do projeto com ``calibration.buraco.fim_de_zona`` ligado: (1) o 1.º cartão ``fim_zona`` do Montar a 1366 × 768 e
390 × 844 (frase «A testar: …», posição na fila); (2) «Não encaixa» nesse cartão (só na cópia): o log da cópia ganha o
``hole_rejected`` dessa peça nesse lugar e, depois do recálculo, o lugar mostra outra peça ou nenhum cartão, nunca a
mesma; captura do «Porquê?» e do cartão seguinte. Grava ``c4.json`` com o que foi medido.

Uso: .venv/Scripts/python.exe tools/gui/fim_ceu_capturas.py --base projects/alpes [--out DIR]   (por omissão fora do repositório)
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "tools" / "diagnostico" / "gui")]
import guarda  # noqa: E402
VPS = {"1366": (1366, 768), "390": (390, 844)}


def _abrir(br, base, w, h):
	pg = br.new_page(viewport={"width": w, "height": h})
	pg.goto(base + "/")
	pg.wait_for_selector("body[data-ready='1']", timeout=180_000)
	pg.wait_for_selector("#tab-montar .card[data-tipo='buraco']", timeout=180_000)
	return pg


def _rejeicoes(proj, piece, cell):
	n = 0
	with open(proj / "log.jsonl", encoding="utf-8") as f:
		for line in f:
			e = json.loads(line)
			if e.get("action") == "hole_rejected" and e.get("piece") == piece and list(e.get("cell") or []) == list(cell):
				n += 1
	return n


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--out", default=os.path.join(os.environ.get("PPF_SCRATCH") or tempfile.gettempdir(), "ppf_fim_ceu"))
	a = ap.parse_args()
	import gil_intervalo as G
	from playwright.sync_api import sync_playwright
	from src.encaixe import fit as F
	out = pathlib.Path(a.out)
	out.mkdir(parents=True, exist_ok=True)
	G.PORT = 8797
	G.BASE_URL = f"http://127.0.0.1:{G.PORT}"
	tmp = pathlib.Path(tempfile.mkdtemp())
	proj = tmp / "proj"
	guarda.copytree(a.base, proj)
	f = open(tmp / "srv.log", "w", encoding="utf-8")
	p = subprocess.Popen([sys.executable, "-m", "src.interface.server", "--project", str(proj), "--port", str(G.PORT),
						  "--uploads", str(tmp / "up"), "--ui", "novo", "--sem-previsoes"], cwd=str(REPO), stdout=f, stderr=subprocess.STDOUT)
	B = G.BASE_URL
	info = {"copia": str(proj)}
	try:
		G._wait_ready()
		G._wait_holes()
		m = G._json("/api/montar")
		it0 = m["itens"][0]
		info["primeiro"] = {k: it0.get(k) for k in ("piece", "cell", "decision", "lote", "n_no_lote", "posicao", "faixa_txt")}
		info["n_itens"] = len(m["itens"])
		info["n_fim"] = sum(1 for x in m["itens"] if x.get("decision") == F.REGRA_FIM)
		with sync_playwright() as pw:
			br = pw.chromium.launch()
			for k, (w, h) in VPS.items():
				pg = _abrir(br, B, w, h)
				card = pg.locator("#tab-montar .card[data-tipo='buraco']").first
				if k == "390":                          # telemóvel: a faixa; o cartão inteiro (▲) tem a linha «A testar»
					pg.screenshot(path=str(out / "fim_faixa_390.png"))
					pg.locator("#b-mais-cartao").wait_for(state="visible", timeout=30_000)
					pg.click("#b-mais-cartao")
					pg.wait_for_selector("#b-mais-cartao[aria-expanded='true']", timeout=30_000)
					pg.screenshot(path=str(out / "fim_aberto_390_antes.png"))
				vis = pg.locator("#tab-montar .card p#m-testar").first
				vis.wait_for(timeout=30_000)
				info[f"cartao_{k}"] = {"piece": card.get_attribute("data-piece"), "m_testar": vis.inner_text()}
				pg.screenshot(path=str(out / f"fim_cartao_{k}.png"))
				if k == "1366":
					piece, cell = it0["piece"], it0["cell"]
					n0 = _rejeicoes(proj, piece, cell)
					pg.click("#b-nao")
					pg.wait_for_selector("#tab-montar .card.nao", timeout=30_000)
					pg.wait_for_function("() => { const b = document.querySelector('#tab-montar .card.nao'); return b && b.dataset.estado === 'feita'; }",
										 timeout=120_000)
					pg.screenshot(path=str(out / "fim_nao_porque_1366.png"))
					n1 = _rejeicoes(proj, piece, cell)
					G._wait_holes()
					m2 = G._json("/api/montar")
					hj = G._json("/api/holes")
					hh = next((x for x in hj["buracos"] if x["cell"] == cell), None)
					same = [x for x in m2["itens"] if x["cell"] == cell]
					info["c4"] = {"piece": piece, "cell": cell, "hole_rejected_antes": n0, "hole_rejected_depois": n1,
								  "cartao_no_lugar_depois": [{kk: x.get(kk) for kk in ("piece", "decision", "posicao")} for x in same],
								  "candidata1_depois": (hh["candidatas"][0]["piece"] if hh and hh.get("candidatas") else None),
								  "sugestao_depois": (hh.get("sugestao") if hh else None),
								  "mesma_peca_em_algum_cartao_no_lugar": any(x["piece"] == piece for x in same),
								  "peca_nas_candidatas_do_lugar": bool(hh and any(c["piece"] == piece for c in hh.get("candidatas", [])))}
					(out / "c4.json").write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
					pg.click("#b-proxima")
					pg.wait_for_selector("#tab-montar .card[data-tipo='buraco']", timeout=60_000)
					pg.screenshot(path=str(out / "fim_seguinte_1366.png"))
				pg.close()
			br.close()
	finally:
		p.terminate()
		p.wait(30)
		f.close()
	(out / "c4.json").write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
	print(json.dumps(info, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
	main()

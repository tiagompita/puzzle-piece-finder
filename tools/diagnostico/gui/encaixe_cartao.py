"""Clique «Encaixa» → cartão seguinte visível, no browser real (ronda 2026-12-01, ponto A; critérios no ficheiro da ronda).

Cada corrida: cópia nova da base (``guarda.copytree``), servidor real (``python -m src.interface.server`` a partir de ``--repo``),
Chromium (Playwright) 1366 × 768 em ``/``; espera o «pronto» e o ranking dos buracos; depois ``--cliques`` vezes:
o cartão do Montar (só cartões de buraco: os outros são saltados, como «Saltar» duas vezes), clique no «Encaixa»,
espera o cartão final (fila da versão nova com o ranking pronto, sem gravação em curso, estável 1,5 s), regista a
linha do tempo e espera ``--espera`` s (ir buscar a peça) antes do clique seguinte.

«Cartão seguinte visível» = o 1.º instante depois do clique a partir do qual o cartão no DOM já é o final.
Decomposição: POST (browser, Resource/fetch), ``segundos`` da resposta, linha ``consulta incremental`` do registo do
servidor, SSE ``holes_changed`` (``segundos``, ``especulativo``), SSE ``suspeitas_changed``, o ``/api/montar`` (ou o
``/api/especular``) que trouxe o cartão final e o desenho.

Uso: ``python tools/diagnostico/gui/encaixe_cartao.py --out <json> --pares 10 --repo-antes <worktree>
[--cliques 10] [--espera 8]`` (alterna antes | depois em cada par; ``--so depois`` só uma versão)."""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
import guarda  # noqa: E402

PORT = 8798
BASE = f"http://127.0.0.1:{PORT}"

INIT_JS = r"""
(() => {
  window.__tl = []; window.__req = []; window.__sse = [];
  const key = () => { const c = document.querySelector('#tab-montar .card[data-piece]'); return c ? c.dataset.piece + '|' + c.dataset.tipo : null; };
  const st = () => { try { const m = S.montar; return m ? [m.versao, !!(m.a_preparar && m.a_preparar.buracos)] : null; } catch (e) { return null; } };
  const rec = () => { const k = key(), s = JSON.stringify(st()); const l = window.__tl[window.__tl.length - 1];
    if (!l || l.key !== k || l.st !== s) window.__tl.push({ t: performance.now(), key: k, st: s }); };
  new MutationObserver(rec).observe(document, { subtree: true, childList: true, attributes: true });
  const f0 = window.fetch;
  window.fetch = async function (u, o) {
    const url = String(u), t = performance.now();
    const r = await f0.apply(this, arguments);
    const e = { url, method: (o && o.method) || 'GET', t0: t, t1: performance.now() };
    window.__req.push(e);
    if (/\/api\/(holes\/\d+\/\d+\/confirmar|montar|especular)/.test(url)) {
      r.clone().json().then((j) => { e.t2 = performance.now(); e.segundos = j.segundos; e.versao = j.versao;
        e.estado = j.estado; e.a_prep = !!(j.a_preparar && j.a_preparar.buracos); }).catch(() => {});
    }
    return r;
  };
  const es = new EventSource('/api/events');
  for (const n of ['holes_changed', 'suspeitas_changed', 'board_changed']) {
    es.addEventListener(n, (ev) => { let d = null; try { d = JSON.parse(ev.data); } catch (e) {} window.__sse.push({ n, t: performance.now(), d }); });
  }
})();
"""

FINAL_JS = r"""
async ([v0, t0]) => {
  const ok = () => { try { const m = S.montar; return m && typeof m.versao === 'number' && m.versao >= 0 && m.versao !== v0
    && !(m.a_preparar && m.a_preparar.buracos) && !S.busy && !S.pendente; } catch (e) { return false; } };
  const T = performance.now();
  let since = null;
  while (performance.now() - T < 120000) {
    if (ok()) { if (since === null) since = performance.now(); if (performance.now() - since > 1500) break; } else since = null;
    await new Promise((r) => setTimeout(r, 50));
  }
  return { ok: ok(), tl: window.__tl.filter((x) => x.t >= t0 - 5), req: window.__req.filter((x) => x.t0 >= t0 - 5),
           sse: window.__sse.filter((x) => x.t >= t0 - 5), versao: S.montar.versao };
}
"""

PICK_JS = r"""
() => {
  for (let i = 0; i < 40; i++) {
    const cur = current();
    if (!cur) return null;
    if ((cur.tipo === 'buraco' || cur.tipo === 'fundida') && document.querySelector('#b-encaixa')) {
      return { piece: cur.piece, tipo: cur.tipo, cell: cur.cell, decision: cur.decision, versao: S.montar.versao };
    }
    sess.saltos[cur.piece] = 2; saveSess(); renderMontar();
  }
  return null;
}
"""


def _json(path, timeout=60):
	with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
		return json.loads(r.read())


def wait_server(p, timeout=900):
	t0 = time.time()
	while time.time() - t0 < timeout:
		if p.poll() is not None:
			raise RuntimeError(f"servidor saiu com {p.returncode}")
		try:
			st = _json("/api/status", 30)
			if st.get("estado") == "pronto" and not st.get("job"):
				break
		except Exception:  # noqa: BLE001 - not up yet
			pass
		time.sleep(0.5)
	while time.time() - t0 < timeout:
		h = _json("/api/holes", 300)
		if not h.get("a_calcular"):
			return round(time.time() - t0, 1)
		time.sleep(0.5)
	raise RuntimeError("servidor/buracos não ficaram prontos")


def consultas(proj):
	out = []
	for fp in sorted(glob.glob(os.path.join(proj, "logs", "servidor-*.log"))):
		with open(fp, encoding="utf-8", errors="replace") as f:
			for line in f:
				m = re.search(r"consulta incremental.* em ([\d.]+) s", line)
				if m:
					out.append(float(m.group(1)))
	return out


def analyse(click, fin):
	"""Visible time and decomposition of one click (ms on the page clock -> s)."""
	t0 = click["t0"]
	tl = [x for x in fin["tl"] if x["t"] >= t0]
	final_key = fin["tl"][-1]["key"] if fin["tl"] else None
	vis = None
	for x in reversed([x for x in fin["tl"]]):
		if x["key"] != final_key:
			break
		vis = x["t"]
	vis = max(vis, t0) if vis is not None else None
	req = fin["req"]
	post = next((r for r in req if "/confirmar" in r["url"] and r["method"] == "POST"), None)
	# the /api/montar answer that put the final card on screen: the last one that arrived by the visible instant
	mont = [r for r in req if "/api/montar" in r["url"] and r.get("t2") is not None and vis is not None and r["t2"] <= vis + 50]
	bring = max(mont, key=lambda r: r["t2"], default=None)
	hc = [s for s in fin["sse"] if s["n"] == "holes_changed" and s["t"] >= t0]
	sc = [s for s in fin["sse"] if s["n"] == "suspeitas_changed" and s["t"] >= t0]
	r3 = lambda v: None if v is None else round(v / 1000.0, 3)  # noqa: E731
	spec_used = bool(vis is not None and post is not None and vis < post["t1"])
	return {"visivel_s": r3(vis - t0) if vis is not None else None, "cartao_final": final_key,
			"post_s": r3(post["t1"] - t0) if post else None, "post_segundos_srv": post.get("segundos") if post else None,
			"ranking_sse_s": r3(hc[0]["t"] - t0) if hc else None, "ranking_segundos": (hc[0]["d"] or {}).get("segundos") if hc else None,
			"ranking_especulativo": bool(hc and (hc[0]["d"] or {}).get("especulativo")),
			"suspeitas_sse_s": r3(sc[0]["t"] - t0) if sc else None,
			"montar_ini_s": r3(bring["t0"] - t0) if bring else None, "montar_fim_s": r3(bring["t2"] - t0) if bring else None,
			"montar_dur_s": r3(bring["t2"] - bring["t0"]) if bring else None,
			"desenho_s": (r3(vis - bring["t2"]) if (bring and vis is not None and not spec_used) else (r3(vis - t0) if spec_used else None)),
			"cartao_antes_do_post": spec_used, "n_mudancas": len({x["key"] for x in tl})}


def run(a, repo, tag, browser):
	work = tempfile.mkdtemp(prefix=f"ppf_enc_{tag}_")
	proj, up = os.path.join(work, "proj"), os.path.join(work, "up")
	guarda.copytree(a.base, proj)
	os.makedirs(up, exist_ok=True)
	logf = open(os.path.join(work, "srv.log"), "w", encoding="utf-8")
	p = subprocess.Popen([sys.executable, "-m", "src.interface.server", "--project", proj, "--port", str(PORT), "--uploads", up,
						  "--ui", "novo"], cwd=repo, stdout=logf, stderr=subprocess.STDOUT)
	out = {"tag": tag, "repo": repo, "cliques": []}
	try:
		out["pronto_s"] = wait_server(p)
		pg = browser.new_page(viewport={"width": 1366, "height": 768})
		pg.add_init_script(INIT_JS)
		pg.goto(BASE + "/")
		pg.wait_for_function("() => document.body.dataset.ready === '1' && typeof S !== 'undefined' && S.montar && !(S.montar.a_preparar && S.montar.a_preparar.buracos)", timeout=300000)
		pg.wait_for_timeout(a.espera * 1000)
		for k in range(a.cliques):
			cur = pg.evaluate(PICK_JS)
			if cur is None:
				out["fim"] = "sem cartão de buraco"
				break
			st0 = _json("/api/status").get("especulacao")
			t0 = pg.evaluate("() => { const t = performance.now(); document.querySelector('#b-encaixa').click(); return t; }")
			fin = pg.evaluate(FINAL_JS, [cur["versao"], t0])
			row = dict(cur, k=k, **analyse({"t0": t0}, fin))
			row["especulacao_antes"], row["especulacao_depois"] = st0, _json("/api/status").get("especulacao")
			out["cliques"].append(row)
			print(json.dumps({x: row.get(x) for x in ("k", "piece", "decision", "visivel_s", "post_s", "ranking_sse_s", "montar_fim_s", "cartao_antes_do_post")}), flush=True)
			pg.wait_for_timeout(a.espera * 1000)
		q = consultas(proj)[-len(out["cliques"]):] if out["cliques"] else []      # the last N: the start-up queries come first
		for row, s in zip(out["cliques"], q):
			row["consulta_s"] = s
		pg.close()
	finally:
		p.terminate()
		try:
			p.wait(30)
		except subprocess.TimeoutExpired:
			p.kill()
		logf.close()
		guarda.rmtree(work, ignore_errors=True)
	return out


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", default=os.path.join(ROOT, "projects", "alpes"))
	ap.add_argument("--out", required=True)
	ap.add_argument("--pares", type=int, default=10)
	ap.add_argument("--cliques", type=int, default=10)
	ap.add_argument("--espera", type=float, default=8.0)
	ap.add_argument("--repo-antes")
	ap.add_argument("--so", choices=("antes", "depois", "ambos"), default="ambos")
	a = ap.parse_args()
	from playwright.sync_api import sync_playwright
	runs = []
	with sync_playwright() as pw:
		browser = pw.chromium.launch()
		for i in range(a.pares):
			order = (("antes", a.repo_antes), ("depois", ROOT)) if i % 2 == 0 else (("depois", ROOT), ("antes", a.repo_antes))
			for tag, repo in order:
				if a.so != "ambos" and tag != a.so:
					continue
				r = run(a, repo, f"{tag}{i}", browser)
				r["versao_codigo"], r["par"] = tag, i
				runs.append(r)
				with open(a.out, "w", encoding="utf-8") as f:
					json.dump({"espera_s": a.espera, "corridas": runs}, f, ensure_ascii=False, indent=1)
		browser.close()


if __name__ == "__main__":
	main()

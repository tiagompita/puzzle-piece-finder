"""«Encaixa» rápido e sem cliques perdidos (frente B, ronda 2026-12-02; critérios C1, C3, C4 em
``privado/prompts/2026-12-02-montar-rapido.md``).

Numa cópia do projeto (``guarda.copytree``) com um servidor de teste noutra porta e Chromium (Playwright):

* ``--modo tempos``: ``--n`` cliques «Encaixa» em cartões de buraco, alternando «com especulativo pronto» (espera que o
  ``S.espec`` do cartão tenha a fila) e «sem» (clica logo que o cartão aparece). Por clique: ms até ao 1.º retorno no
  painel, até um cartão de outra peça estar no ecrã (``visivel``) e até esse cartão ter o botão principal ativo
  (``utilizavel``); pedidos por caminho entre o clique e o sossego (só este browser), duração de cada ``/api/montar`` e
  a pilha JS de quem o pediu (``fetch`` embrulhado).
* ``--modo pares``: ``--n`` pares de «Encaixa»: o 2.º clique no cartão seguinte logo que ele aparece, mas não antes de
  ``GAP2_S`` depois do 1.º (dois toques em < 350 ms são um toque duplo: a página só conta um), sempre < 2 s; botão
  desativado = clique perdido, como um dedo. Conta os ``hole_confirmed`` novos no log da cópia: têm de
  ser as duas peças, pela ordem.

Cada corrida copia a base de novo (``--base``; os dados ignorados pelo git vivem no checkout principal). O servidor corre
do checkout ``--repo`` (por omissão este). Nada se escreve fora da pasta temporária.

Uso: ``python tools/diagnostico/gui/montar_rapido.py --base <projeto> --out <json> [--modo tempos|pares] [--n 10]
[--viewport 1366x768] [--porta 8797] [--repo <checkout>]``."""
import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools", "diagnostico", "gui"))
import guarda  # noqa: E402

HOLE_TYPES = ("buraco", "fundida")
GAP2_S = 0.45                 # pares: the 2nd click this long after the 1st at the earliest (still < 2 s)

INIT_JS = r"""
(() => {
  window.__reqs = [];
  const of = window.fetch;
  window.fetch = function (u, o) {
    const url = String(u && u.url ? u.url : u);
    if (url.includes('/api/montar')) window.__reqs.push({ url, t: performance.now(), stack: (new Error().stack || '').split('\n').slice(2, 9).join(' | ') });
    return of.apply(this, arguments);
  };
  window.__m = null;
  const watch = () => {
    const T = document.getElementById('tab-montar');
    if (!T) { setTimeout(watch, 50); return; }
    new MutationObserver(() => {
      const m = window.__m;
      if (!m) return;
      const dt = performance.now() - m.t0;
      if (m.fb === null) m.fb = dt;
      const c = T.querySelector('.card[data-piece]:not([data-piece=""])');
      if (c && c.dataset.piece !== m.p0) {
        if (m.vis === null) m.vis = dt;
        const b = c.querySelector('#b-encaixa, #b-guardar, #b-grupo-sim');
        if (b && !b.disabled && m.use === null) m.use = dt;
      }
    }).observe(T, { subtree: true, childList: true, attributes: true, characterData: true });
  };
  watch();
})();
"""

CARD_JS = r"""
(() => {
  const c = document.querySelector('#tab-montar .card[data-piece]:not([data-piece=""])');
  if (!c) return null;
  let spec = null;
  try {
    const m = S.montar, cur = current();
    if (cur && cur.encaixa && m) { const e = S.espec[especChave(cur.encaixa, m.versao)]; spec = !!(e && e.montar); }
  } catch (e) { spec = null; }
  const b = c.querySelector('#b-encaixa');
  return { piece: c.dataset.piece, tipo: c.dataset.tipo, enc: !!b, enabled: !!(b && !b.disabled), spec,
           preparar: !!(S.montar && S.montar.a_preparar && S.montar.a_preparar.buracos) };
})()
"""

CLICK_JS = r"""
(p0) => {
  window.__m = { t0: performance.now(), p0, fb: null, vis: null, use: null };
  const b = document.querySelector('#tab-montar .card[data-piece] #b-encaixa');
  const ok = !!(b && !b.disabled);
  if (b) b.click();
  return ok;
}
"""

CLICK2_JS = r"""
(p0) => {
  const b = document.querySelector('#tab-montar .card[data-piece] #b-encaixa');
  const ok = !!(b && !b.disabled);
  if (b) b.click();
  return { ok, dt: performance.now() - window.__m.t0 };
}
"""


def get(url, timeout=60):
	with urllib.request.urlopen(url, timeout=timeout) as r:
		return json.loads(r.read())


def kill_tree(p):
	subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
	try:
		p.wait(30)
	except subprocess.TimeoutExpired:
		pass


class Server:
	def __init__(self, a, proj, work):
		self.a, self.proj, self.work = a, proj, work
		self.base = f"http://127.0.0.1:{a.porta}"

	def __enter__(self):
		repo = self.a.repo or ROOT
		self.f = open(os.path.join(self.work, "srv.log"), "w", encoding="utf-8")
		cmd = [sys.executable, "-m", "src.interface.server", "--project", self.proj, "--port", str(self.a.porta),
			   "--uploads", os.path.join(self.work, "up"), "--ui", "novo"]
		self.p = subprocess.Popen(cmd, cwd=repo, stdout=self.f, stderr=subprocess.STDOUT,
								  env=dict(os.environ, PPF_REPO=repo, PYTHONIOENCODING="utf-8"))
		t0 = time.time()
		while True:
			if self.p.poll() is not None:
				raise RuntimeError(f"o servidor saiu com {self.p.returncode} (ver {self.work}/srv.log)")
			try:
				st = get(self.base + "/api/status", 10)
				if st.get("estado") == "pronto" and not st.get("job"):
					m = get(self.base + "/api/montar", 120)
					if not (m.get("a_preparar") or {}).get("buracos"):
						break
			except Exception:  # noqa: BLE001 - not up yet
				pass
			if time.time() - t0 > 900:
				raise RuntimeError("servidor não ficou pronto")
			time.sleep(0.5)
		self.pronto_s = round(time.time() - t0, 1)
		return self

	def __exit__(self, *exc):
		kill_tree(self.p)
		self.f.close()


def log_events(proj, off):
	fp = os.path.join(proj, "log.jsonl")
	with open(fp, "rb") as f:
		f.seek(off)
		data = f.read()
	out = []
	for line in data.splitlines():
		try:
			out.append(json.loads(line))
		except ValueError:
			pass
	return out


def log_size(proj):
	return os.path.getsize(os.path.join(proj, "log.jsonl"))


class Net:
	"""Requests of this page between two instants (path → count, durations)."""

	def __init__(self, page):
		self.rows, self.open = [], {}
		page.on("request", self._req)
		page.on("requestfinished", lambda r: self._end(r, True))
		page.on("requestfailed", lambda r: self._end(r, False))

	def _req(self, r):
		self.open[id(r)] = {"m": r.method, "url": r.url, "t0": time.perf_counter(), "t1": None, "ok": None}
		self.rows.append(self.open[id(r)])

	def _end(self, r, ok):
		x = self.open.pop(id(r), None)
		if x is not None:
			x["t1"], x["ok"] = time.perf_counter(), ok

	def inflight(self):
		return [x for x in self.open.values() if "/api/events" not in x["url"]]

	def since(self, t0):
		return [x for x in self.rows if x["t0"] >= t0]


def path_of(url):
	p = url.split("://", 1)[-1]
	p = p[p.find("/"):]
	return p.split("?")[0]


def quiet(page, net, secs=2.0, timeout=90.0):
	"""Wait until no request of this page (but the SSE) is in flight for ``secs`` and the Montar is not «a preparar»."""
	t_end = time.time() + timeout
	calm = None
	while time.time() < t_end:
		busy = bool(net.inflight())
		try:
			c = page.evaluate(CARD_JS)
		except Exception:  # noqa: BLE001 - page re-rendering
			c = None
		prep = bool(c and c.get("preparar"))
		pend = page.evaluate("() => !!(typeof S !== 'undefined' && (S.pendente || (S.fila && S.fila.length)))")
		if busy or prep or pend:
			calm = None
		elif calm is None:
			calm = time.time()
		elif time.time() - calm >= secs:
			return True
		page.wait_for_timeout(100)
	return False


def hole_card(page, net, max_skip=8):
	"""Make the current card a hole card with an «Encaixa» (skip others with «Saltar por agora»); None if none."""
	for _ in range(max_skip):
		c = None
		for _ in range(300):
			c = page.evaluate(CARD_JS)
			if c and c.get("enabled"):
				break
			page.wait_for_timeout(100)
		if not c:
			return None
		if c["tipo"] in HOLE_TYPES and c["enc"]:
			return c
		page.click("#b-saltar")
		quiet(page, net, 1.0)
	return None


def wait_spec(page, timeout=60.0):
	t_end = time.time() + timeout
	while time.time() < t_end:
		c = page.evaluate(CARD_JS)
		if c and c.get("spec"):
			return True
		page.wait_for_timeout(100)
	return False


def open_page(browser, base, vp):
	w, h = (int(x) for x in vp.split("x"))
	ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=w < 900, is_mobile=False)
	ctx.add_init_script(INIT_JS)
	page = ctx.new_page()
	net = Net(page)
	page.goto(base + "/")
	page.wait_for_function("() => document.body.dataset.ready === '1'", timeout=600000)
	return ctx, page, net


def run_tempos(a, page, net, proj, srv):
	rows = []
	for k in range(a.n):
		with_spec = k % 2 == 0
		c = hole_card(page, net)
		if c is None:
			break
		if not with_spec:                    # «sem especulativo pronto»: the speculation never arrives for this click
			page.route("**/api/especular", lambda r: r.abort())
			page.evaluate("() => { S.espec = {}; }")
		quiet(page, net, 1.0)
		if with_spec and not wait_spec(page):
			with_spec = None
		c = page.evaluate(CARD_JS)
		off = log_size(proj)
		page.evaluate("() => { window.__reqs = []; }")
		if with_spec and a.frio and k + 1 < a.n:
			# --frio: the next click («sem») gets no speculation on the server either: its card never asks for one
			page.route("**/api/especular", lambda r: r.abort())
		t0 = time.perf_counter()
		ok = page.evaluate(CLICK_JS, c["piece"])
		for _ in range(300):
			m = page.evaluate("() => window.__m")
			if m and m["use"] is not None:
				break
			page.wait_for_timeout(50)
		if not with_spec:
			page.unroute("**/api/especular")
		quiet(page, net)
		if not with_spec:                    # the aborted speculation of the new card: ask again (as a re-render does)
			page.evaluate("() => { S.espec = {}; renderMontar(); }")
			quiet(page, net, 1.0)
		m = page.evaluate("() => window.__m")
		reqs = net.since(t0)
		cnt = {}
		for x in reqs:
			p = path_of(x["url"])
			if p.startswith("/api/") and p != "/api/events":
				cnt[p] = cnt.get(p, 0) + 1
		mont = [round(x["t1"] - x["t0"], 2) for x in reqs if path_of(x["url"]) == "/api/montar" and x["t1"]]
		evs = [e for e in log_events(proj, off) if e.get("action") in ("hole_confirmed", "hole_rejected")]
		row = {"k": k, "especulativo": None if with_spec is None else bool(with_spec and c.get("spec")), "piece": c["piece"],
			   "clique_aceite": ok, "fb_ms": m and m["fb"], "visivel_ms": m and m["vis"], "utilizavel_ms": m and m["use"],
			   "pedidos": cnt, "montar_s": mont, "pilhas_montar": page.evaluate("() => window.__reqs.map(r => r.stack)"),
			   "eventos": [(e["action"], e.get("piece")) for e in evs]}
		rows.append(row)
		print(json.dumps({k2: v for k2, v in row.items() if k2 != "pilhas_montar"}, ensure_ascii=False), flush=True)
	return rows


def run_pares(a, page, net, proj, srv):
	rows = []
	for k in range(a.n):
		c = hole_card(page, net)
		if c is None:
			break
		quiet(page, net, 1.0)
		spec = wait_spec(page)
		c = page.evaluate(CARD_JS)
		off = log_size(proj)
		ok1 = page.evaluate(CLICK_JS, c["piece"])
		p2, r2 = None, None
		t_end = time.time() + 2.0
		while time.time() < t_end:
			c2 = page.evaluate(CARD_JS)
			if c2 and c2["piece"] != c["piece"] and c2["enc"]:
				if c2["tipo"] in HOLE_TYPES:
					p2 = c2["piece"]
					# a person: >= GAP2_S after the 1st click (the page takes 2 clicks in < 350 ms for one double tap)
					dt = page.evaluate("() => performance.now() - window.__m.t0") / 1000.0
					if dt < GAP2_S:
						page.wait_for_timeout(int((GAP2_S - dt) * 1000))
					r2 = page.evaluate(CLICK2_JS, c["piece"])
				break
			page.wait_for_timeout(20)
		if p2 is None:                      # no hole card in time: count the first click only
			r2 = None
		quiet(page, net, 2.0, timeout=180.0)
		evs = [(e["action"], e.get("piece")) for e in log_events(proj, off) if e.get("action") in ("hole_confirmed", "hole_rejected")]
		want = [("hole_confirmed", c["piece"])] + ([("hole_confirmed", p2)] if p2 else [])
		fb = page.evaluate("() => window.__m && window.__m.fb")
		row = {"k": k, "especulativo": spec, "p1": c["piece"], "p2": p2, "clique1_ativo": ok1, "clique2": r2, "fb_ms": fb,
			   "rapido": bool(r2 and r2["dt"] < 2000), "eventos": evs, "esperado": want, "certo": evs == want,
			   "perdidos": len([w for w in want if w not in evs]), "a_mais": max(0, len(evs) - len(want))}
		rows.append(row)
		print(json.dumps(row, ensure_ascii=False), flush=True)
	return rows


def med(v):
	v = [x for x in v if x is not None]
	return round(statistics.median(v), 1) if v else None


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--base", required=True)
	ap.add_argument("--out", required=True)
	ap.add_argument("--modo", choices=("tempos", "pares"), default="tempos")
	ap.add_argument("--n", type=int, default=10)
	ap.add_argument("--viewport", default="1366x768")
	ap.add_argument("--porta", type=int, default=8797)
	ap.add_argument("--repo", default=None)
	ap.add_argument("--frio", action="store_true", help="tempos: os cliques «sem» também sem especulativo no servidor")
	a = ap.parse_args()
	from playwright.sync_api import sync_playwright
	work = tempfile.mkdtemp(prefix="ppf_mr_")
	proj = os.path.join(work, "proj")
	guarda.copytree(a.base, proj)
	out = {"modo": a.modo, "viewport": a.viewport, "repo": a.repo or ROOT, "n": a.n, "frio": a.frio}
	try:
		with Server(a, proj, work) as srv, sync_playwright() as pw:
			out["pronto_s"] = srv.pronto_s
			browser = pw.chromium.launch()
			ctx, page, net = open_page(browser, srv.base, a.viewport)
			errs = []
			page.on("pageerror", lambda e: errs.append(str(e)))
			quiet(page, net, 2.0, timeout=300.0)
			rows = (run_tempos if a.modo == "tempos" else run_pares)(a, page, net, proj, srv)
			out["linhas"] = rows
			out["erros_pagina"] = errs
			if a.modo == "tempos":
				for tag, sel in (("com", True), ("sem", False)):
					rr = [r for r in rows if r["especulativo"] is sel]
					out[f"resumo_{tag}"] = {"n": len(rr), "fb_ms": med([r["fb_ms"] for r in rr]),
											"visivel_ms": med([r["visivel_ms"] for r in rr]),
											"utilizavel_ms": med([r["utilizavel_ms"] for r in rr]),
											"montar_s_med": med([x for r in rr for x in r["montar_s"]]),
											"montar_por_escrita": med([r["pedidos"].get("/api/montar", 0) for r in rr]),
											"board_por_escrita": med([r["pedidos"].get("/api/board", 0) for r in rr]),
											"ghosts_por_escrita": med([r["pedidos"].get("/api/ghosts", 0) for r in rr])}
			else:
				out["resumo"] = {"pares": len(rows), "rapidos": sum(r["rapido"] for r in rows),
								 "perdidos": sum(r["perdidos"] for r in rows), "a_mais": sum(r["a_mais"] for r in rows),
								 "certos": sum(r["certo"] for r in rows)}
				out["resumo"]["fb_ms_max"] = max([r["fb_ms"] for r in rows if r.get("fb_ms") is not None] or [None], key=lambda x: x or 0)
			try:                                     # the server's own count (frente B: GET /api/montar per state)
				st = get(srv.base + "/api/status", 30)
				out["servidor"] = {k: st.get(k) for k in ("montar", "especulacao")}
			except Exception as e:  # noqa: BLE001 - an old checkout has no such field
				out["servidor"] = {"erro": str(e)}
			ctx.close()
			browser.close()
	finally:
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump(out, f, ensure_ascii=False, indent=1)
		print(json.dumps({k: v for k, v in out.items() if k != "linhas"}, ensure_ascii=False))
		guarda.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
	main()

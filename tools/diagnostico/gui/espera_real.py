"""A espera do Tiago: do clique («Encaixa» / «Colocar aqui») até à peça seguinte à vista, com a carga dele.

O ``encaixe_cartao.py`` mede uma janela num servidor parado; no PC do Tiago (2026-12-22) há DUAS janelas abertas (uma delas
parada no painel de um buraco) e ele clica outra vez poucos segundos depois, com o trabalho do clique anterior ainda a
correr. Este guião repete isso: servidor real sobre uma cópia do projeto, ``--janelas`` páginas do Chromium, ``--cliques``
cliques com ``--pausa`` s entre o cartão à vista e o clique seguinte (não espera que o servidor acalme).

Por clique: ``cartao`` (o cartão seguinte no ecrã, com os botões ligados), ``imagem`` (a imagem dele carregada), ``post`` (a
gravação) e se o cartão mostrado mudou sozinho depois (``trocou``).

Uso: ``python tools/diagnostico/gui/espera_real.py --projeto PASTA --out x.json [--repo WORKTREE] [--janelas 2] [--cliques 8]
[--pausa 10] [--painel 38 35] [--gil S]``. A cópia fica numa pasta temporária e é apagada no fim (``guarda``)."""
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

ESPIAO = r"""
(() => {
  window.__post = [];
  const f0 = window.fetch;
  window.fetch = async function (u, o) {
    const t = performance.now(), r = await f0.apply(this, arguments);
    if (o && o.method === 'POST' && !/especular|cliente/.test(String(u))) window.__post.push({ url: String(u), t0: t, t1: performance.now(), st: r.status });
    return r;
  };
})();
"""
CLIQUE = r"""
async (limite) => {
  const cartao = () => document.querySelector('#tab-montar .card[data-piece]');
  const botao = () => document.querySelector('#b-encaixa, #b-guardar');
  const c0 = cartao(), b0 = botao();
  if (!c0 || !b0) return { erro: 'sem cartão' };
  const p0 = c0.dataset.piece, t0 = performance.now();
  b0.click();
  const pronto = () => { const c = cartao(), b = botao(); return c && b && !b.disabled && c.dataset.piece !== p0 ? c : null; };
  let tc = null, ti = null, p1 = null;
  while (performance.now() - t0 < limite) {
    const c = pronto();
    if (c && tc === null) { tc = performance.now() - t0; p1 = c.dataset.piece; }
    if (c && tc !== null) { const im = c.querySelector('.pimg img'); if (im && im.complete && im.naturalWidth) { ti = performance.now() - t0; break; } }
    await new Promise((r) => setTimeout(r, 20));
  }
  return { de: p0, para: p1, cartao: tc, imagem: ti, t0, avanco: !!(S.montar && S.montar.avanco) };
}
"""


def _cpu(pid):
	"""Segundos de processador gastos pelo servidor (só Linux; None fora)."""
	try:
		with open(f"/proc/{pid}/stat") as fh:
			x = fh.read().rsplit(")", 1)[1].split()
		return (int(x[11]) + int(x[12])) / os.sysconf("SC_CLK_TCK")
	except OSError:
		return None


def _get(base, path, timeout=60):
	with urllib.request.urlopen(base + path, timeout=timeout) as r:
		return json.load(r)


def corrida(a, porta):
	from playwright.sync_api import sync_playwright
	tmp = tempfile.mkdtemp(prefix="espera_real_")
	proj = os.path.join(tmp, "projects", "alpes")
	os.makedirs(os.path.dirname(proj))
	guarda.copytree(a.projeto, proj)
	log = open(os.path.join(tmp, "servidor.txt"), "w")
	cmd = [sys.executable, "-u", "-m", "src.interface.server", "--project", proj, "--port", str(porta)]
	if a.gil is not None:
		cmd += ["--gil-intervalo", str(a.gil)]
	cmd += a.extra or []
	env = dict(os.environ, **({"LD_PRELOAD": a.preload} if a.preload else {}))
	srv = subprocess.Popen(cmd, cwd=a.repo, stdout=log, stderr=subprocess.STDOUT, env=env)
	base = f"http://127.0.0.1:{porta}"
	out = {"repo": a.repo, "janelas": a.janelas, "pausa": a.pausa, "gil": a.gil, "extra": a.extra, "cliques": []}
	try:
		t0 = time.time()
		while time.time() - t0 < 300:
			try:
				if _get(base, "/api/status").get("estado") == "pronto" and not _get(base, "/api/holes").get("a_calcular"):
					break
			except OSError:
				pass
			if srv.poll() is not None:
				raise SystemExit(f"o servidor não arrancou (código {srv.returncode}): porta {porta} ocupada?")
			time.sleep(1)
		out["arranque_s"] = round(time.time() - t0, 1)
		with sync_playwright() as pw:
			br = pw.chromium.launch()
			pgs = []
			for i in range(a.janelas):
				pg = br.new_page(viewport={"width": 1366, "height": 768})
				pg.add_init_script(ESPIAO)
				pg.goto(base + "/")
				pg.wait_for_selector("body[data-ready='1']", timeout=120_000)
				pg.wait_for_selector("#tab-montar .card[data-piece]", timeout=120_000)
				pgs.append(pg)
			if a.janelas > 1 and a.painel:
				pgs[1].evaluate("([l, c]) => openPainel(l, c)", a.painel)
			pg = pgs[0]
			if a.sem_espec:
				for x in pgs:
					x.evaluate("() => { especular = () => {}; }")
			pg.wait_for_timeout(int(a.assentar * 1000))
			c0, t1 = _cpu(srv.pid), time.time()
			for k in range(a.cliques):
				r = pg.evaluate(CLIQUE, 90_000)
				if r.get("erro"):
					out["cliques"].append(r)
					break
				pg.wait_for_timeout(int(a.pausa * 1000))
				r["trocou"] = pg.evaluate("(p) => { const c = document.querySelector('#tab-montar .card[data-piece]'); return !c || c.dataset.piece !== p; }", r["para"])
				ps = pg.evaluate("(t) => window.__post.filter((x) => x.t0 >= t - 5)", r["t0"])
				r["post"] = round(ps[0]["t1"] - ps[0]["t0"]) if ps else None
				out["cliques"].append(r)
				print(k, {x: (round(v) if isinstance(v, float) else v) for x, v in r.items() if x != "t0"}, flush=True)
			c1 = _cpu(srv.pid)
			if c0 is not None and c1 is not None and out["cliques"]:
				out["cpu_por_clique_s"] = round((c1 - c0) / len(out["cliques"]), 2)
				out["cpu_ocupacao"] = round((c1 - c0) / (time.time() - t1), 2)
			pg.wait_for_timeout(1000)
			br.close()
	finally:
		srv.terminate()
		srv.wait(30)
		log.close()
		lp = os.path.join(proj, "logs")
		out["log"] = {f: open(os.path.join(lp, f), encoding="utf-8").read() for f in os.listdir(lp)} if os.path.isdir(lp) and a.guardar_log else None
		guarda.rmtree(tmp)
	for k in ("cartao", "imagem", "post"):
		v = [c[k] for c in out["cliques"] if c.get(k) is not None]
		if v:
			out[k + "_ms"] = {"mediana": round(statistics.median(v)), "max": round(max(v)), "n": len(v)}
	return out


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("--projeto", required=True)
	ap.add_argument("--repo", default=ROOT)
	ap.add_argument("--out", default=None)
	ap.add_argument("--janelas", type=int, default=2)
	ap.add_argument("--cliques", type=int, default=8)
	ap.add_argument("--pausa", type=float, default=10.0)
	ap.add_argument("--assentar", type=float, default=15.0, help="s entre as janelas abertas e o 1.º clique")
	ap.add_argument("--painel", type=int, nargs=2, default=[38, 35])
	ap.add_argument("--gil", type=float, default=None, help="--gil-intervalo do servidor")
	ap.add_argument("--sem-espec", action="store_true", help="sem o cálculo do cartão seguinte antes do clique")
	ap.add_argument("--preload", default=None, help="biblioteca a pré-carregar só no servidor (espera do GIL como no Windows)")
	ap.add_argument("--porta", type=int, default=8797)
	ap.add_argument("--guardar-log", action="store_true")
	ap.add_argument("--extra", nargs=argparse.REMAINDER, help="argumentos a mais para o servidor")
	a = ap.parse_args()
	r = corrida(a, a.porta)
	print(json.dumps({k: v for k, v in r.items() if k not in ("cliques", "log")}, ensure_ascii=False))
	if a.out:
		with open(a.out, "w", encoding="utf-8") as fh:
			json.dump(r, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
	main()

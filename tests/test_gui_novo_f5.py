"""GUI nova, F5 parte 1 (2026-11-29e): «Corrigir recorte» (src/web/novo/recorte.js sobre src/web/editor_core.js),
miniaturas vivas (``piece_changed`` → ``S.pecaV``) e «Ajustar posição» (src/web/novo/posicao.js sobre
src/web/pose_core.js). Projeto sintético (tests/test_query.py ``_project``) com a peça colocada em (2, 3), a gémea
solta e o chamariz posto em (2, 4) para haver uma vizinha (folgas).

* recorte: entradas pelos três painéis (lugar, peça solta, grupo), traços com rato e toque, Tirar / Acrescentar,
  Desfazer, Recomeçar (confirmação em página), Mais opções, Guardar (+1 linha em ``overrides.jsonl``), sair com
  alterações (confirmação em página, nunca ``confirm()``), «Voltar ao recorte automático»; o «Desfazer» da faixa
  repõe o estado de antes (ida e volta: npz, classe, cordas e recorte iguais);
* comparação: os mesmos traços pela interface completa e pela nova, em duas cópias do projeto → linhas de
  ``overrides.jsonl`` iguais; a mesma pose → eventos ``pose_set`` iguais;
* miniaturas: depois de gravar, o ``src`` da miniatura muda em «Peças», no painel e no grupo, sem recarregar;
* posição: só a peça e a pega por omissão, «Mostrar contornos», limite ±15°, folgas em números, gravar, repor,
  desfazer (ida e volta da pose manual);
* 1366 e 390 px: sem scroll horizontal, alvos >= 44 px; no editor nunca aparece o código P#### nem medidas.
"""

import hashlib
import json
import os
import shutil

import numpy as np
import pytest

pytestmark = pytest.mark.slow
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")

from src import overrides as OV  # noqa: E402
from src.state import Project  # noqa: E402
from test_gui_guardadas import _serve  # noqa: E402
from test_query import _project  # noqa: E402

SHOTS = os.environ.get("PPF_SHOTS")
STROKE = [{"ferramenta": "pincel", "marca": "fundo", "raio_px": 8, "pontos": None}]   # pontos: perto de um canto


def _launch(pw):
	try:
		return pw.chromium.launch()
	except Exception as e:  # chromium not installed
		pytest.skip(f"chromium indisponível: {e}")


def _proj(tmp_path):
	os.makedirs(tmp_path, exist_ok=True)
	from src import render
	from src.query import run_query
	pr, placed, tw, dec = _project(tmp_path)
	# as formas sintéticas passam a ser as da segmentação (como no projeto real): a reposição do automático
	# (re-segmentar a folha) devolve então exatamente o contorno de antes
	sid = pr.piece(placed).scan_id
	r = render.rebuild_assets(pr, progress=None, scans=[sid], force_scans=[sid], motivo="teste", clean=False, register=False)
	assert not r["errors"], r["errors"]
	pr.place(dec, (2, 4), theta_deg=0.0)
	pr.save()
	run_query(pr, use_image=False)
	return pr, placed, tw, dec


def _nlines(fp):
	if not os.path.exists(fp):
		return 0
	with open(fp, encoding="utf-8") as f:
		return len([ln for ln in f if ln.strip()])


def _lines(path):
	fp = os.path.join(path, OV.OVERRIDES_FILE)
	if not os.path.exists(fp):
		return []
	with open(fp, encoding="utf-8") as f:
		return [json.loads(ln) for ln in f if ln.strip()]


def _state(path, pid):
	"""What the round trip must restore: contour (npz), class, chords, flags of the outline and the crop's bytes."""
	pr = Project.open(path)
	p = pr.piece(pid)
	c = pr.contour_px(pid)
	crop = os.path.join(path, "crops", f"{pid}.png")
	h = None
	if os.path.exists(crop):
		with open(crop, "rb") as f:
			h = hashlib.sha1(f.read()).hexdigest()
	return {"contour": None if c is None else np.asarray(c).tolist(), "cls": p.cls, "chords": p.chords_mm,
			"area": p.area_mm2, "manual": bool(p.flags.get(OV.MANUAL_FLAG)), "crop": h,
			"aresta": (OV.latest_arestas(pr).get(pid) or {}).get("aresta_px")}


def _page(pw, base, w=1366, hh=768, touch=False):
	br = _launch(pw)
	ctx = br.new_context(viewport={"width": w, "height": hh}, has_touch=touch, is_mobile=touch)
	pg = ctx.new_page()
	errs, dialogs = [], []
	pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
	pg.on("pageerror", lambda e: errs.append(str(e)))
	pg.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
	pg.goto(base + "/novo/")
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	return br, pg, errs, dialogs


def _settled(pg):
	pg.wait_for_function("S.ced && S.ced.res && !S.ced.busy && !S.ced.inflight", timeout=30_000)


def _corner(pg):
	return pg.evaluate("""(() => { const D = S.ced.d.denso; let b = D[0]; let cx = 0, cy = 0;
	  for (const p of D) { cx += p[0]; cy += p[1]; if (p[0] + p[1] > b[0] + b[1]) b = p; }
	  cx /= D.length; cy /= D.length; const dx = cx - b[0], dy = cy - b[1], L = Math.hypot(dx, dy) || 1;
	  return [[b[0] + dx / L * 14, b[1] + dy / L * 14], [b[0] + dx / L * 2, b[1] + dy / L * 2], [cx, cy]]; })()""")


def _stroke(pg, pts, steps=3):
	pp = [pg.evaluate(f"cedPagePoint({json.dumps(p)})") for p in pts]
	pg.mouse.move(*pp[0])
	pg.mouse.down()
	for q in pp[1:]:
		pg.mouse.move(q[0], q[1], steps=steps)
	pg.mouse.up()


def _touch_stroke(pg, pts):
	"""a real touch stroke through CDP (pointerType touch)."""
	cdp = pg.context.new_cdp_session(pg)
	pp = [pg.evaluate(f"cedPagePoint({json.dumps(p)})") for p in pts]
	cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": pp[0][0], "y": pp[0][1]}]})
	for q in pp[1:]:
		cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": q[0], "y": q[1]}]})
	cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def _open_from_cell(pg, cell=(2, 3)):
	pg.evaluate(f"openPainel({cell[0]}, {cell[1]})")
	pg.wait_for_selector("#p-recorte", timeout=30_000)
	pg.click("#p-recorte")
	pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
	_settled(pg)


def _no_h_scroll(pg):
	return pg.evaluate("""(() => { const r = document.querySelector('.rc-corpo');
	  return document.documentElement.scrollWidth <= innerWidth + 1 && (!r || r.scrollWidth <= r.clientWidth + 1); })()""")


def _small_targets(pg, sel):
	return pg.evaluate(f"""(() => [...document.querySelectorAll({json.dumps(sel)})].filter((b) => b.offsetParent)
	  .map((b) => {{ const r = b.getBoundingClientRect(); return [b.id || b.textContent.trim().slice(0, 30), Math.round(r.width), Math.round(r.height)]; }})
	  .filter((x) => x[1] < 44 || x[2] < 44))()""")


def _shot(pg, name):
	if SHOTS:
		os.makedirs(SHOTS, exist_ok=True)
		pg.screenshot(path=os.path.join(SHOTS, name))


# ---------------------------------------------------------------------------------------------- recorte
def test_recorte_guardar_desfazer_ida_e_volta(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	fp = os.path.join(path, OV.OVERRIDES_FILE)
	antes = _state(path, placed)
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_from_cell(pg)
			txt = pg.inner_text("#ced")
			assert "Corrigir recorte" in txt and "Saco 3 · peça nº" in txt
			assert placed not in txt and "P0" not in txt and " mm" not in txt and "mm²" not in txt, txt
			# «Tirar» ativo por omissão; «Acrescentar» muda a marca
			assert pg.get_attribute("[data-pincel='fundo']", "aria-pressed") == "true"
			pg.click("[data-pincel='peca']")
			assert pg.evaluate("S.ced.marca") == "peca" and pg.get_attribute("[data-pincel='peca']", "aria-pressed") == "true"
			pg.click("[data-pincel='fundo']")
			assert not _small_targets(pg, "#ced button"), _small_targets(pg, "#ced button")
			assert _no_h_scroll(pg)
			c_in, c_edge, centre = _corner(pg)
			_stroke(pg, [c_in, c_edge])
			assert pg.evaluate("S.ced.tracos.length") == 1
			# Desfazer / Refazer (Mais opções)
			pg.click("#ced-undo")
			assert pg.evaluate("S.ced.pos") == 0
			pg.click("#rc-mais > summary")
			pg.click("#ced-redo")
			assert pg.evaluate("S.ced.pos") == 1
			_settled(pg)
			assert pg.inner_text("#rc-estado") in ("Pronto para guardar.", "Igual ao recorte guardado.")
			_shot(pg, "recorte_1366.png")
			n0 = _nlines(fp)
			pg.click("#ced-save")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			assert _nlines(fp) == n0 + 1
			last = _lines(path)[-1]
			assert last["metodo"] == "tracos" and last["piece"] == placed
			pg.wait_for_selector("#m-ultimo #b-desfazer-ultimo", timeout=30_000)
			assert "Recorte" in pg.inner_text("#m-ultimo")
			depois = _state(path, placed)
			assert depois["manual"] is True and depois["contour"] != antes["contour"]
			# Desfazer: volta ao automático, igual ao estado de antes
			pg.click("#b-desfazer-ultimo")
			pg.wait_for_function("!S.undo && !S.busy", timeout=60_000)
			assert _nlines(fp) == n0 + 2
			assert _lines(path)[-1]["metodo"] == OV.REPOSICAO
			assert _state(path, placed) == antes
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_recorte_manual_voltar_automatico_e_desfazer(tmp_path):
	"""numa peça com contorno manual: um 2.º recorte desfaz-se para o 1.º (o manual de antes, exato);
	«Voltar ao recorte automático» desfaz-se para o manual."""
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			auto = _state(path, placed)
			_open_from_cell(pg)
			c_in, c_edge, centre = _corner(pg)
			_stroke(pg, [c_in, c_edge])
			_settled(pg)
			pg.click("#ced-save")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_selector("#b-desfazer-ultimo", timeout=30_000)
			manual1 = _state(path, placed)
			assert manual1["manual"]
			# 2.º recorte (traço maior) e desfazer → o 1.º, exato
			_open_from_cell(pg)
			assert pg.evaluate("S.ced.tracos.length") == 1         # o editor reabre com os traços gravados
			_stroke(pg, [centre, c_in, c_edge])
			_settled(pg)
			pg.click("#ced-save")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			pg.wait_for_selector("#b-desfazer-ultimo", timeout=30_000)
			pg.click("#b-desfazer-ultimo")
			# 2026-12-01 (pilha do desfazer): fica o 1.º recorte por desfazer, por baixo
			pg.wait_for_function("S.hist.length === 1 && S.undo.tipo === 'recorte' && !S.busy", timeout=60_000)
			assert _lines(path)[-1]["motivo"] == "desfazer"
			assert _state(path, placed) == manual1
			# «Voltar ao recorte automático» (Mais opções, confirmação em página) e desfazer
			_open_from_cell(pg)
			pg.click("#rc-mais > summary")
			pg.click("#rc-auto")
			pg.wait_for_selector("#rc-conf:not([hidden]) #rc-conf-sim")
			_shot(pg, "recorte_auto_conf_1366.png")
			pg.click("#rc-conf-sim")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			assert _lines(path)[-1]["metodo"] == OV.REPOSICAO
			assert _state(path, placed) == auto
			pg.wait_for_selector("#b-desfazer-ultimo", timeout=30_000)
			pg.click("#b-desfazer-ultimo")
			pg.wait_for_function("S.hist.length === 1 && !S.busy", timeout=60_000)
			assert _state(path, placed) == manual1
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_recorte_sair_recomecar_sem_confirm_nativo(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	fp = os.path.join(path, OV.OVERRIDES_FILE)
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_from_cell(pg)
			c_in, c_edge, centre = _corner(pg)
			_stroke(pg, [c_in, c_edge])
			# Recomeçar: pergunta em página; Cancelar guarda os traços, Recomeçar apaga-os
			pg.click("#ced-clear")
			pg.wait_for_selector("#rc-conf:not([hidden])")
			pg.click("#rc-conf-nao")
			assert pg.evaluate("S.ced.tracos.length") == 1
			pg.click("#ced-clear")
			pg.click("#rc-conf-sim")
			assert pg.evaluate("S.ced.tracos.length") == 0
			_stroke(pg, [c_in, c_edge])
			# sair com alterações: Cancelar → pergunta; «Continuar a editar» fica; Esc → pergunta; «Descartar» sai
			pg.click("#rc-cancelar")
			pg.wait_for_selector("#rc-conf:not([hidden])")
			assert "Descartar as alterações ao contorno?" in pg.inner_text("#rc-conf")
			pg.click("#rc-conf-nao")
			assert pg.evaluate("!!S.ced")
			pg.keyboard.press("Escape")
			pg.wait_for_selector("#rc-conf:not([hidden])")
			pg.keyboard.press("Escape")                              # Esc fecha só a pergunta
			assert pg.evaluate("!!S.ced") and pg.is_hidden("#rc-conf")
			pg.click("#rc-voltar")
			pg.click("#rc-conf-sim")
			pg.wait_for_selector("#ced[hidden]", state="attached")
			assert pg.is_visible("#p-recorte")                       # volta ao painel de onde veio
			assert _nlines(fp) == 0
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_recorte_solta_toque_390_e_miniaturas(tmp_path):
	"""peça solta pelo separador «Peças» a 390 px com toque: ferramentas por baixo da imagem, sem scroll
	horizontal, alvos >= 44 px; depois de gravar a miniatura de «Peças» e a do painel mudam sem recarregar."""
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	fp = os.path.join(path, OV.OVERRIDES_FILE)
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base, 390, 844, touch=True)
			pg.evaluate("showTab('pecas')")
			pg.wait_for_selector(f".pc-tile[data-piece='{tw}'] img[src]", timeout=30_000)
			thumb0 = pg.get_attribute(f".pc-tile[data-piece='{tw}'] img", "src")
			pg.click(f".pc-tile[data-piece='{tw}']")
			pg.wait_for_selector("#ps-recorte", timeout=30_000)
			img0 = pg.get_attribute("#ps-peca img", "src")
			pg.click("#ps-recorte")
			pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
			_settled(pg)
			assert _no_h_scroll(pg)
			assert not _small_targets(pg, "#ced button"), _small_targets(pg, "#ced button")
			# as ferramentas ficam por baixo da imagem
			assert pg.evaluate("document.querySelector('.rc-tools').getBoundingClientRect().top >= document.querySelector('.rc-views').getBoundingClientRect().bottom - 1")
			_shot(pg, "recorte_390.png")
			c_in, c_edge, centre = _corner(pg)
			_touch_stroke(pg, [c_in, c_edge])
			assert pg.evaluate("S.ced.tracos.length") == 1
			_settled(pg)
			pg.locator("#ced-save").scroll_into_view_if_needed()
			pg.click("#ced-save")
			pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
			assert _nlines(fp) == 1
			pg.wait_for_function(f"document.querySelector('#ps-peca img').getAttribute('src') !== {json.dumps(img0)}", timeout=30_000)
			assert pg.is_visible("#pc-ultimo-faixa")                 # a faixa «Desfazer» também em «Peças»
			pg.click("#ps-voltar")
			pg.wait_for_function(f"(() => {{ const i = document.querySelector(\".pc-tile[data-piece='{tw}'] img\"); return i && i.getAttribute('src') !== {json.dumps(thumb0)}; }})()", timeout=30_000)
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_recorte_pelo_grupo_e_imagem_do_grupo(tmp_path):
	"""a entrada do painel do grupo abre o editor (sem a ponte para a interface completa) e uma peça que muda
	muda o endereço da imagem dos grupos que a têm (só desses)."""
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			assert pg.evaluate("document.querySelectorAll('a[href*=\"contorno=1\"]').length") == 0
			pg.evaluate(f"""(() => {{ const el = pecaGrupoEl({{ id: {json.dumps(tw)}, lote: 3, n_no_lote: 2 }}, 0, {{ id: 'G9', reports_abertos: [] }});
			  el.id = 'grp-teste'; document.querySelector('#tab-montar').append(el); }})()""")
			pg.click("#grp-teste .grp-recorte")
			pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
			assert pg.evaluate("S.ced.host.volta.tipo") == "grupo"
			pg.click("#rc-voltar")                                    # sem alterações: sai sem perguntar
			pg.wait_for_selector("#ced[hidden]", state="attached")
			u = pg.evaluate(f"""(() => {{ const a = {{ imagem: {{ url: '/api/grupos/A.png?rot=0' }}, pecas: [{{ id: {json.dumps(tw)} }}] }},
			  b = {{ imagem: {{ url: '/api/grupos/B.png?rot=0' }}, pecas: [{{ id: 'P9999' }}] }};
			  const a0 = pngUrl(a), b0 = pngUrl(b); pecaMudou({json.dumps(tw)}); return [a0, pngUrl(a), b0, pngUrl(b)]; }})()""")
			assert u[0] != u[1] and u[2] == u[3], u
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


# ---------------------------------------------------------------------------------------------- antiga = nova
def _save_with_strokes(pw, base, old, pid, cell, tracos):
	br = _launch(pw)
	pg = br.new_page(viewport={"width": 1366, "height": 768})
	pg.goto(base + ("/antiga/" if old else "/"))   # F6 passo 1: a antiga em /antiga/
	pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
	if old:
		pg.evaluate(f"openContourEditor({json.dumps(pid)}, {{kind: 'cell', cell: {json.dumps(list(cell))}}})")
	else:
		pg.evaluate(f"abrirRecorte({json.dumps(pid)}, {{tipo: 'painel'}})")
	pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
	_settled(pg)
	pg.evaluate(f"(() => {{ const E = S.ced; E.tracos = {json.dumps(tracos)}; E.pos = E.tracos.length; cedStrokesChanged(); }})()")
	_settled(pg)
	body = pg.evaluate("cedSaveBody(S.ced)")
	pg.click("#ced-save")
	pg.wait_for_selector("#ced[hidden]", state="attached", timeout=60_000)
	br.close()
	return body


CAMPOS = ("contour_px", "aresta_px", "mascara_rle", "tracos", "solver", "delta_mm", "base_gemea", "metodo", "convencao",
		  "origem", "tamanho", "indice", "auto_contour_px", "nota")


def test_antiga_e_nova_gravam_o_mesmo(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path / "a")
	pb = str(tmp_path / "b" / os.path.basename(pr.path))
	shutil.copytree(pr.path, pb)
	ga, sa, ta, base_a = _serve(pr.path, str(tmp_path / "ua"))
	gb, sb, tb, base_b = _serve(pb, str(tmp_path / "ub"))
	try:
		with sync_api.sync_playwright() as pw:
			# traços em px do recorte, perto de um canto (o mesmo nas duas)
			br = _launch(pw)
			pg = br.new_page(viewport={"width": 1366, "height": 768})
			pg.goto(base_a + "/novo/")
			pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
			pg.evaluate(f"abrirRecorte({json.dumps(placed)}, {{tipo: 'painel'}})")
			pg.wait_for_selector("#ced:not([hidden]) #ced-canvas", timeout=30_000)
			_settled(pg)
			c_in, c_edge, centre = _corner(pg)
			br.close()
			tracos = [{"ferramenta": "pincel", "marca": "fundo", "raio_px": 8, "pontos": [[round(c_in[0], 2), round(c_in[1], 2)], [round(c_edge[0], 2), round(c_edge[1], 2)]]},
					  {"ferramenta": "laco", "marca": "peca", "raio_px": 1, "pontos": [[round(centre[0] + dx, 2), round(centre[1] + dy, 2)] for dx, dy in ((-6, -6), (6, -6), (6, 6), (-6, 6))]}]
			ba = _save_with_strokes(pw, base_a, True, placed, (2, 3), tracos)
			bb = _save_with_strokes(pw, base_b, False, placed, (2, 3), tracos)
		assert ba == bb
		la, lb = _lines(pr.path)[-1], _lines(pb)[-1]
		for k in CAMPOS:
			assert la.get(k) == lb.get(k), k
		assert _state(pr.path, placed) == _state(pb, placed)
	finally:
		for s, t in ((sa, ta), (sb, tb)):
			s.should_exit = True
			t.join(timeout=10)


# ---------------------------------------------------------------------------------------------- posição
def _open_pose(pg, cell=(2, 3)):
	pg.evaluate(f"openPainel({cell[0]}, {cell[1]})")
	pg.wait_for_selector("#p-mais", timeout=30_000)
	pg.click("#p-mais > summary")
	pg.click("#p-ajustar")
	pg.wait_for_selector("#pos-painel", timeout=30_000)
	pg.wait_for_function("S.pose && S.pose.res", timeout=30_000)


def _strip(pg, msg):
	"""a faixa «Desfazer» da ação acabada de gravar (não a de uma ação anterior)."""
	pg.wait_for_function(f"!S.busy && !S.pose && S.undo && S.undo.msg === {json.dumps(msg)} && !!document.querySelector('#m-ultimo #b-desfazer-ultimo')", timeout=60_000)


def _pose_events(path):
	with open(os.path.join(path, "log.jsonl"), encoding="utf-8") as f:
		return [e for e in (json.loads(ln) for ln in f if ln.strip()) if e.get("action") in ("pose_set", "pose_cleared")]


def _manual(path, pid):
	pm = Project.open(path).piece(pid).pose_manual
	return None if pm is None else {k: pm.get(k) for k in ("theta_deg", "dx_mm", "dy_mm", "pivot_mm", "nota")}


def test_posicao_limite_folgas_gravar_repor_desfazer(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	path = pr.path
	gui, server, th, base = _serve(path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base)
			_open_pose(pg)
			# por omissão: sem contornos (nem da peça nem das vizinhas), só a peça e a pega
			assert pg.evaluate("document.querySelector('#pose-layer').classList.contains('sem-contornos')")
			assert pg.evaluate("getComputedStyle(document.querySelector('#pose-layer .pose-neigh')).display") == "none"
			assert pg.is_visible("#pose-rot")
			pg.check("#pos-contornos")
			assert pg.evaluate("getComputedStyle(document.querySelector('#pose-layer .pose-neigh')).display") != "none"
			pg.uncheck("#pos-contornos")
			# folgas em números (a vizinha da direita), sem linhas no tabuleiro
			pg.wait_for_function("/mm de folga|sobrepõe/.test(document.querySelector('#pos-folgas li[data-dir=E]').textContent)")
			assert "sem peça ao lado" in pg.inner_text("#pos-folgas li[data-dir=N]")
			assert "Alinhar" not in pg.inner_text("#pos-painel") and "null" not in pg.inner_text("#pos-painel")
			assert not _small_targets(pg, "#pos-painel button")
			_shot(pg, "posicao_1366.png")
			# arrastar a pega muito: a rotação fica presa a ±15° da automática, com aviso
			a = pg.evaluate("S.pose.d.automatica.theta_deg")
			box = pg.evaluate("(() => { const r = document.querySelector('#pose-rot').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
			piv = pg.evaluate("(() => { const r = document.querySelector('#pose-layer .pose-pivot').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
			pg.mouse.move(*box)
			pg.mouse.down()
			pg.mouse.move(piv[0] + (box[1] - piv[1]) * -1.0, piv[1], steps=8)        # ≈ 90° à volta do pivô
			pg.mouse.up()
			dv = pg.evaluate("wrap180(S.pose.cand.theta - S.pose.d.automatica.theta_deg)")
			assert abs(abs(dv) - 15) < 2e-3, (dv, a)          # r3: 3 casas decimais
			assert pg.is_visible("#pos-aviso")
			# teclas: Q volta para dentro do limite; arrastar a peça desloca
			pg.keyboard.press("q") if dv > 0 else pg.keyboard.press("e")
			assert abs(pg.evaluate("wrap180(S.pose.cand.theta - S.pose.d.automatica.theta_deg)")) < 15
			hit = pg.evaluate("(() => { const r = document.querySelector('#pose-hit').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
			pg.mouse.move(*hit)
			pg.mouse.down()
			pg.mouse.move(hit[0] + 6, hit[1] + 3, steps=4)
			pg.mouse.up()
			assert pg.evaluate("S.pose.cand.dx !== S.pose.d.efetiva.dx_mm")
			# gravar → pose_set; desfazer → sem pose manual (era automática)
			n0 = len(_pose_events(path))
			pg.click("#pos-gravar")
			_strip(pg, "Posição gravada.")
			assert _pose_events(path)[-1]["action"] == "pose_set" and len(_pose_events(path)) == n0 + 1
			m1 = _manual(path, placed)
			assert m1 is not None
			pg.click("#b-desfazer-ultimo")
			pg.wait_for_function("!S.undo && !S.busy", timeout=60_000)
			assert _manual(path, placed) is None
			# gravar outra vez, depois «Repor automática» e desfazer → a manual de antes, igual
			_open_pose(pg)
			pg.evaluate("poseSet({ theta: S.pose.d.automatica.theta_deg + 3, dx: 0.4, dy: -0.2 })")
			pg.click("#pos-gravar")
			_strip(pg, "Posição gravada.")
			m2 = _manual(path, placed)
			_open_pose(pg)
			assert pg.is_visible("#pos-repor")
			pg.click("#pos-repor")
			_strip(pg, "Posição automática reposta.")
			assert _manual(path, placed) is None
			pg.click("#b-desfazer-ultimo")
			# 2026-12-01 (pilha do desfazer): por baixo fica o «Posição gravada.» de antes
			pg.wait_for_function("!S.busy && (S.hist.length === 1 || document.querySelector('#toast').textContent)", timeout=60_000)
			assert pg.evaluate("S.hist.length === 1 && S.undo.msg === 'Posição gravada.'"), pg.inner_text("#toast")
			assert _manual(path, placed) == m2
			# cancelar com alterações: pergunta em página
			_open_pose(pg)
			pg.evaluate("poseSet({ dx: S.pose.cand.dx + 0.3 })")
			pg.click("#pos-cancelar")
			pg.wait_for_selector("#pos-conf")
			pg.click("#pos-conf-sim")
			pg.wait_for_function("!S.pose")
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_posicao_390_toque(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path)
	gui, server, th, base = _serve(pr.path, str(tmp_path / "uploads"))
	try:
		with sync_api.sync_playwright() as pw:
			br, pg, errs, dialogs = _page(pw, base, 390, 844, touch=True)
			_open_pose(pg)
			assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
			assert not _small_targets(pg, "#pos-painel button")
			_shot(pg, "posicao_390.png")
			hit = pg.evaluate("(() => { const r = document.querySelector('#pose-hit').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
			cdp = pg.context.new_cdp_session(pg)
			cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": hit[0], "y": hit[1]}]})
			for i in range(1, 5):
				cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": hit[0] + 3 * i, "y": hit[1]}]})
			cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
			assert pg.evaluate("S.pose.cand.dx > S.pose.d.efetiva.dx_mm")
			assert not dialogs and not errs, (dialogs, errs)
			br.close()
	finally:
		server.should_exit = True
		th.join(timeout=10)


def test_antiga_e_nova_gravam_a_mesma_pose(tmp_path):
	pr, placed, tw, dec = _proj(tmp_path / "a")
	pb = str(tmp_path / "b" / os.path.basename(pr.path))
	shutil.copytree(pr.path, pb)
	ga, sa, ta, base_a = _serve(pr.path, str(tmp_path / "ua"))
	gb, sb, tb, base_b = _serve(pb, str(tmp_path / "ub"))
	cand = "{ theta: S.pose.d.automatica.theta_deg + 2.5, dx: 0.3, dy: -0.4 }"
	try:
		with sync_api.sync_playwright() as pw:
			br = _launch(pw)
			pg = br.new_page(viewport={"width": 1366, "height": 768})
			pg.goto(base_a + "/antiga/")
			pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
			pg.evaluate(f"openCell(2, 3, {{zoom: true}})")
			pg.wait_for_selector("[data-pose-btn]", timeout=30_000)
			pg.evaluate(f"openPoseEditor({json.dumps(placed)})")
			pg.wait_for_function("S.pose && S.pose.res", timeout=30_000)
			pg.evaluate(f"poseSet({cand})")
			body_a = pg.evaluate("poseSaveBody(S.pose)")
			pg.click("#pose-save")
			pg.wait_for_function("!S.pose", timeout=60_000)
			pg.goto(base_b + "/novo/")
			pg.wait_for_selector("body[data-ready='1']", timeout=60_000)
			_open_pose(pg)
			pg.evaluate(f"poseSet({cand})")
			body_b = pg.evaluate("poseSaveBody(S.pose)")
			pg.click("#pos-gravar")
			pg.wait_for_function("!S.pose", timeout=60_000)
			br.close()
		assert body_a == body_b
		ea, eb = _pose_events(pr.path)[-1], _pose_events(pb)[-1]
		strip = lambda e: {k: v for k, v in e.items() if k not in ("t", "ts", "n")}  # noqa: E731
		assert strip(ea) == strip(eb)
	finally:
		for s, t in ((sa, ta), (sb, tb)):
			s.should_exit = True
			t.join(timeout=10)

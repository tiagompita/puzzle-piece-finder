"""Ponta a ponta da F4b pela API, numa CÓPIA do projeto (ronda 2026-12-01).

Copia ``--projeto`` para uma pasta temporária (só por ``tools/diagnostico/gui/guarda.py``), arranca um ``Gui`` sobre a
cópia (sem preparação; o ranking dos buracos calcula-se à vista) e faz, pela API:

1. o Montar de hoje: os cartões das peças da proposta ``--proposta`` (por omissão a do quadrado 11, com P1284);
2. «Tenho assim» dessa proposta e do grupo 1+12; o Montar outra vez: nenhuma peça dos grupos aparece sozinha, e cada
   lugar que antes era sugerido para uma peça do grupo dá agora um cartão de grupo (ou o motivo por que caiu);
3. o filtro «grupo» de Peças e a lista «Grupos soltos»;
4. o «Encaixa» do 1.º cartão de grupo (se houver): peças colocadas, poses; o desfazer; o replay igual ao de antes;
5. o desfazer de cada resposta: o replay volta ao de antes da ronda (estado das peças, tabuleiro, secções).

Escreve um JSON com tudo em ``--saida``. Uso: ``python tools/diagnostico/grupos_soltos/f4b_ponta.py --saida X.json``."""
import argparse
import json
import os
import sys
import tempfile
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools", "diagnostico", "gui"))


def _snap(pr):
	from src.projeto.state import _replay_model, read_log
	m = _replay_model(read_log(pr.log_path), pr.profile)
	return (json.dumps(m.pieces_state(), sort_keys=True), json.dumps(m.board.to_dict(), sort_keys=True),
			sorted(m.sections), sorted(m.propostas_recusadas))


def main(argv=None):
	import guarda
	ap = argparse.ArgumentParser()
	ap.add_argument("--projeto", default=os.path.join(REPO, "projects", "alpes"))
	ap.add_argument("--saida", required=True)
	ap.add_argument("--propostas", default="Q11,Q01+Q12")
	a = ap.parse_args(argv)
	from fastapi.testclient import TestClient
	from src.interface import server as S
	tmp = os.path.join(tempfile.gettempdir(), "ppf_f4b_ponta")
	if os.path.exists(tmp):
		guarda.rmtree(tmp)
	dst = os.path.join(tmp, "alpes")
	guarda.copytree(a.projeto, dst)
	gui = S.Gui(dst, prepare=False, use_image=True, uploads=os.path.join(tmp, "uploads"), log=None, queue=False)
	gui.state = "pronto"
	cl = TestClient(S.create_app(gui))
	out = {"copia": dst}
	t0 = time.time()
	gui.holes_json(wait=True)
	out["ranking_s"] = round(time.time() - t0, 1)
	before = _snap(gui.pr)
	props = {p["id"]: p for p in cl.get("/api/grupos/propostas").json()["propostas"]}
	out["n_propostas"] = len(props)
	sel = [x for x in a.propostas.split(",") if x]
	members = {q["peca"]: pid for pid in sel for q in props[pid]["pecas"]}
	m0 = cl.get("/api/montar").json()
	out["antes"] = [{"piece": it["piece"], "cell": it["cell"], "tipo": it["tipo"], "decision": it.get("decision"),
					 "lote": it.get("lote"), "n_no_lote": it.get("n_no_lote")} for it in m0["itens"] if it["piece"] in members]
	resp = {}
	inv = {}
	for pid in sel:
		r = cl.post("/api/confirm", json={"acao": "grupo", "grupo": {"acao": "tenho", "proposta": pid}}).json()
		resp[pid] = {k: r.get(k) for k in ("ok", "error", "grupo", "segundos", "mensagens")}
		inv[pid] = r.get("inversa")
	out["respostas"] = resp
	t0 = time.time()
	gui.holes_json(wait=True)
	out["ranking2_s"] = round(time.time() - t0, 1)
	m1 = cl.get("/api/montar").json()
	gids = {resp[p]["grupo"]["gid"]: p for p in sel if resp[p].get("grupo")}
	out["depois"] = {
		"sozinhas": [it["piece"] for it in m1["itens"] if it["tipo"] != "grupo" and it["piece"] in members],
		"cartoes_grupo": [{k: it.get(k) for k in ("gid", "piece", "cell", "decision", "anchor", "confianca", "vizinhas", "razoes_txt")}
						  for it in m1["itens"] if it["tipo"] == "grupo"],
		"caidos": m1.get("grupos_caidos"),
	}
	before_cells = {(x["piece"], tuple(x["cell"])) for x in out["antes"]}
	after_g = {(c["piece"], tuple(c["cell"])) for c in out["depois"]["cartoes_grupo"]}
	caidos = {(c["piece"], tuple(c["cell"] or ())) for c in (m1.get("grupos_caidos") or [])}
	out["lugar_continua"] = [{"piece": p, "cell": list(c), "cartao_grupo": (p, c) in after_g,
							  "caiu": (p, c) in caidos} for p, c in sorted(before_cells)]
	pc = cl.get("/api/pecas").json()
	out["pecas_grupo"] = sorted(pid for b in pc.get("blocos", []) for pid in [x.get("id") for x in b.get("pecas", [])
																		if x.get("filtro") == "grupo"] if pid in members)
	gj = cl.get("/api/grupos").json()
	out["grupos_soltos"] = [{"id": g["id"], "n": g["n"], "montado_por_ti": g.get("montado_por_ti"),
							 "lugar_provavel": g.get("lugar_provavel")} for g in gj["grupos"] if g["id"] in gids]
	cards = [it for it in m1["itens"] if it["tipo"] == "grupo" and it["gid"] in gids]
	if cards:
		c = cards[0]
		b0 = _snap(gui.pr)
		r = cl.post(c["encaixa"]["url"], json=c["encaixa"]["body"]).json()
		pls = {pid: gui.pr.piece(pid).celula for pid in gui.pr.sections[c["gid"]].cells_local}
		out["encaixa"] = {"ok": r.get("ok"), "error": r.get("error"), "vizinhas": r.get("vizinhas"),
						  "confianca": r.get("confianca"), "celulas": {k: list(v) if v else None for k, v in pls.items()},
						  "anchor": gui.pr.sections[c["gid"]].anchor, "inversa": r.get("inversa")}
		from src.desenho import render
		out["encaixa"]["poses"] = {pid: render.initial_theta(gui.pr, pid) for pid in pls}
		u = cl.post(r["inversa"]["url"], json=r["inversa"]["body"]).json()
		out["encaixa"]["desfazer"] = {"ok": u.get("ok"), "error": u.get("error")}
		out["encaixa"]["replay_igual_depois_de_desfazer"] = _snap(gui.pr)[:3] == b0[:3]
	for pid in reversed(sel):
		if inv.get(pid):
			u = cl.post(inv[pid]["url"], json=inv[pid]["body"]).json()
			out.setdefault("desfazer_respostas", {})[pid] = {"ok": u.get("ok"), "error": u.get("error")}
	out["replay_igual_ao_inicio"] = _snap(gui.pr) == before
	out["invariantes"] = gui.pr.check_invariants()
	gui.stop() if hasattr(gui, "stop") else None
	with open(a.saida, "w", encoding="utf-8") as f:
		json.dump(out, f, ensure_ascii=False, indent=1, default=str)
	print(json.dumps({k: out[k] for k in ("ranking_s", "ranking2_s", "lugar_continua", "replay_igual_ao_inicio", "invariantes")},
					 ensure_ascii=False, indent=1, default=str))
	print(json.dumps(out["depois"], ensure_ascii=False, indent=1, default=str)[:3000])
	print(json.dumps(out.get("encaixa"), ensure_ascii=False, indent=1, default=str)[:2000])
	return 0


if __name__ == "__main__":
	sys.exit(main())

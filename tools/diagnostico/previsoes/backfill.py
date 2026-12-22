"""Registo de previsões, backfill retrospetivo e medição do custo (ronda 2026-12-01, `privado/prompts/2026-12-01-registo-previsoes.md`).

Copia o projeto para uma pasta temporária (``guarda.copytree``), refaz o log a partir de ``--desde`` (UTC do log) e,
antes de cada evento que muda o estado (com o tabuleiro / pool / rejeições diferentes do último registo), calcula o
ranking dos buracos desse estado (``fit.rank_all`` sobre um ``SpecProject``, só memória) e as previsões
(``previsoes.predict``), e acrescenta a linha ao ``previsoes.jsonl`` DA CÓPIA com ``modo: retrospetivo``. No fim rotula e
escreve o relatório. Mede por estado: segundos do ranking e das previsões, bytes da linha (cheia e delta) e, nos primeiros
``--mem`` estados, o pico de memória das previsões (tracemalloc).

Só lê o projeto real. uso (raiz do repo): python -m tools.diagnostico.previsoes.backfill projects/alpes <saida.json>
  [--desde 2026-11-30T20:00] [--max N] [--mem 3] [--manter]"""
import argparse
import json
import os
import sys
import tempfile
import time
import tracemalloc

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

from src.encaixe import fit, previsoes as PV
from src.projeto import mesa  # noqa: E402
from src.encaixe.especular import SpecProject, cache_view  # noqa: E402
from src.projeto.state import Project, _replay_model, apply  # noqa: E402
from tools.diagnostico.gui import guarda  # noqa: E402


def _sig(sp):
	pl = PV._placed_map(sp.model.board)
	return (tuple(sorted(pl.items())), tuple(fit.pool_ids(sp)), tuple(sorted(map(str, sp.model.rejections))))


def main(argv=None):
	ap = argparse.ArgumentParser()
	ap.add_argument("project")
	ap.add_argument("out")
	ap.add_argument("--desde", default="2026-11-30T20:00")
	ap.add_argument("--max", type=int, default=0)
	ap.add_argument("--mem", type=int, default=3)
	ap.add_argument("--manter", action="store_true")
	ap.add_argument("--reusar", type=int, default=1)
	ap.add_argument("--verificar", type=int, default=0, help="nos primeiros N estados, recalcular sem reutilizar e comparar")
	a = ap.parse_args(argv)
	sys.stdout.reconfigure(encoding="utf-8")
	tmp = tempfile.mkdtemp(prefix="ppf_prev_")
	cp = os.path.join(tmp, "proj")
	guarda.copytree(a.project, cp, ignore=lambda d, names: [n for n in names if n in ("logs", "previsoes.jsonl")])
	try:
		pr = Project.open(cp)
		events = pr.events()
		sigs = [s.hex() for s in mesa.last_anchor_index(pr)["sigs"]]
		assert len(sigs) == len(events)
		i0 = next(i for i, e in enumerate(events) if (e.get("t") or "") >= a.desde)
		calib = fit.calibration(pr)
		base_cache = fit._Cache(pr, calib)
		sp = SpecProject(pr, events=events[:i0])
		sp.model = _replay_model(events[:i0], pr.profile)
		fp = PV.prev_path(pr)
		reg = PV.Registo(fp, modo="retrospetivo")
		per, last_sig, store = [], None, {}
		n_ver = [0, 0]
		t_all = time.time()
		for i in range(i0, len(events)):
			ev = events[i]
			if ev.get("action") not in PV.INFO_ACTIONS:
				s = _sig(sp)
				if s != last_sig:
					last_sig = s
					cache = cache_view(base_cache, sp)
					t0 = time.perf_counter()
					rk = fit.rank_all(sp, calib=calib, cache=cache)
					t1 = time.perf_counter()
					mem = None
					if len(per) < a.mem:
						tracemalloc.start()
					body = PV.predict(sp, rk.get("holes", []), cache=cache, calib=calib, ctx_store=(store if a.reusar else None))
					t2 = time.perf_counter()
					if len(per) < a.verificar:
						b2 = PV.predict(sp, rk.get("holes", []), cache=cache_view(base_cache, sp), calib=calib)
						iguais = b2["buracos"] == body["buracos"] and b2["pool"] == body["pool"]
						n_ver[0] += 1
						n_ver[1] += int(iguais)
					if len(per) < a.mem:
						mem = tracemalloc.get_traced_memory()[1] / 2**20
						tracemalloc.stop()
					line = reg.make(body, log_n=i, log_sig=(sigs[i - 1] if i else None), calib=calib, segundos=t2 - t1)
					nb = reg.write(line)
					per.append({"log_n": i, "tipo": line["tipo"], "bytes": nb, "rank_s": round(t1 - t0, 2),
								"prev_s": round(t2 - t1, 2), "mem_mb": (None if mem is None else round(mem, 1)),
								"n_buracos": line["n_buracos"], "n_look": line["n_look"], "n_mudados": len(line["buracos"]),
								"t": ev.get("t")})
					print(f"estado {len(per)} log_n {i} {line['tipo']} {nb} B rank {t1 - t0:.1f} s prev {t2 - t1:.1f} s "
						  f"buracos {line['n_buracos']} look {line['n_look']} mudados {len(line['buracos'])}"
						  + (f" mem {mem:.0f} MB" if mem is not None else ""), flush=True)
					if a.max and len(per) >= a.max:
						break
			apply(sp.model, ev)
			sp._events.append(ev)
		t_states = time.time() - t_all
		# label and report against the full log of the copy
		t0 = time.time()
		st = {}
		tl = PV.timeline(pr)
		lab = PV.label(PV.read_states(fp, st), tl, sigs)
		rep = PV.report(lab)
		t_rep = time.time() - t0
		# growth per day: bytes over the log time span covered
		ts = [PV._ts(p["t"]) for p in per if p.get("t")]
		span_h = (max(ts) - min(ts)) / 3600 if len(ts) > 1 else None
		tot = sum(p["bytes"] for p in per)
		full = [p["bytes"] for p in per if p["tipo"] == "cheio"]
		dl = [p["bytes"] for p in per if p["tipo"] == "delta"]
		ctx = store.get("ctx")
		memo = {"entradas": len(ctx.memo), "mb": round(sum(v.nbytes for v in ctx.memo.values()) / 2**20, 1)} if ctx is not None else None
		out = {"memo_custos_lado": memo, "verificacao_reuso": {"n": n_ver[0], "iguais": n_ver[1]}, "desde": a.desde, "i0": i0, "n_eventos": len(events), "n_estados": len(per), "segundos_total": round(t_states, 1),
			   "segundos_relatorio": round(t_rep, 1), "leitura": st,
			   "custo": {"prev_s_mediana": float(np.median([p["prev_s"] for p in per])) if per else None,
						 "prev_s_p90": float(np.percentile([p["prev_s"] for p in per], 90)) if per else None,
						 "prev_s_max": max((p["prev_s"] for p in per), default=None),
						 "rank_s_mediana": float(np.median([p["rank_s"] for p in per])) if per else None,
						 "mem_mb": [p["mem_mb"] for p in per if p["mem_mb"] is not None],
						 "bytes_cheio": full, "bytes_delta_mediana": (float(np.median(dl)) if dl else None),
						 "bytes_delta_p90": (float(np.percentile(dl, 90)) if dl else None), "bytes_total": tot,
						 "horas_de_log": (round(span_h, 2) if span_h else None)},
			   "estados": per, "relatorio": rep}
		with open(a.out, "w", encoding="utf-8") as f:
			json.dump(out, f, ensure_ascii=False, indent=1, default=float)
		with open(a.out.replace(".json", "_amostras.json"), "w", encoding="utf-8") as f:
			json.dump(lab, f, ensure_ascii=False, default=float)
		print("reuso verificado:", n_ver)
		print(json.dumps(out["custo"], ensure_ascii=False, default=float))
		print(json.dumps(rep["contagens"], ensure_ascii=False))
		for modo, sec in rep["modos"].items():
			print(modo, "n", sec["n"], "erros", sec["erros"], "pop", sec["n_populacao"])
			for c in sec["sinais"]:
				print("  ", c["sinal"], c["estado"], "n", c["n"], "erros", c["erros"], "auc", c.get("auc"), "margem", c.get("auc_margem"),
					  "ic", c.get("ic95_dif"))
	finally:
		if not a.manter:
			guarda.rmtree(tmp)
		else:
			print("cópia mantida em", cp)


if __name__ == "__main__":
	main()

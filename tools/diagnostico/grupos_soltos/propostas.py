"""Gera ``projects/<id>/grupos_propostos.json``: os quadrados 2×2 montados pelo Tiago, fundidos, para ele os confirmar
na GUI nova (F4b, ronda 2026-12-01).

Fonte: ``docs/diagnostico/grupos_soltos/quadrados_17.json`` (17 quadrados de 2026-11-10, 17/17 testados fisicamente).
Os quadrados que partilham peças fundem-se num só grupo (componentes ligadas, :func:`src.encaixe.propostas.fundir_quadrados`:
1+12; 7+8+16+17), com a coerência das posições e das rotações das peças partilhadas conferida. O projeto só se LÊ:
cada peça leva o estado de agora (``estado_na_geracao``: colocada, descartada, noutro grupo), para o relatório; o
estado vivo vem sempre do log (:func:`src.encaixe.propostas.estado`).

O único ficheiro escrito é o ``grupos_propostos.json`` (configuração versionada: o projeto real só muda depois pelas
respostas do Tiago na GUI).

uso: python tools/diagnostico/grupos_soltos/propostas.py [--projeto projects/alpes] [--saida <ficheiro>] [--verificar]
  --verificar: não escreve; sai com 1 se o ficheiro existente for diferente do que se geraria.
"""
import argparse
import io
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, REPO)
from src.encaixe import propostas as PR  # noqa: E402
from src.projeto.state import Project  # noqa: E402

FONTE = os.path.join("docs", "diagnostico", "grupos_soltos", "quadrados_17.json")


def gerar(project) -> dict:
	with open(os.path.join(REPO, FONTE), encoding="utf-8") as f:
		q = json.load(f)
	props = PR.fundir_quadrados(q["grupos"])
	for p in props:
		est = {}
		for pc in p["pecas"]:
			x = project.pieces.get(pc["peca"])
			if x is None:
				est[pc["peca"]] = "desconhecida"
				continue
			if x.lote != pc["saco"] or x.n_no_lote != pc["n_no_saco"]:
				raise SystemExit(f"{pc['peca']}: saco/nº {x.lote}/{x.n_no_lote} != {pc['saco']}/{pc['n_no_saco']} do quadrado")
			est[pc["peca"]] = x.estado + (f" ({x.seccao_id})" if x.seccao_id else "") + (" repetida" if x.same_as else "")
		p["estado_na_geracao"] = est
	return {
		"versao": 1,
		"descricao": "Grupos que o Tiago montou entre peças soltas (os 17 quadrados 2×2 de 2026-11-10, testados "
					 "fisicamente 17/17), fundidos quando partilham peças. Nenhum está registado: cada um passa a grupo "
					 "só com a resposta do Tiago na GUI («Tenho assim», «Está diferente», «Não tenho / desmanchei»).",
		"gerado_por": "tools/diagnostico/grupos_soltos/propostas.py",
		"fonte": FONTE.replace(os.sep, "/"),
		"convencoes": q.get("convencoes", {}),
		"propostas": props,
	}


def main(argv=None):
	sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
	ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
	ap.add_argument("--projeto", default=os.path.join(REPO, "projects", "alpes"))
	ap.add_argument("--saida", default=None)
	ap.add_argument("--verificar", action="store_true")
	a = ap.parse_args(argv)
	pr = Project.open(a.projeto)
	d = gerar(pr)
	out = a.saida or pr.p(PR.FICHEIRO)
	txt = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
	for p in d["propostas"]:
		print(f"{p['id']:>20}  {len(p['pecas']):2d} peças  margem {p['margem']:.3f}  "
			  + ", ".join(f"{k}={v}" for k, v in p["estado_na_geracao"].items() if v != "solta"))
	if a.verificar:
		cur = open(out, encoding="utf-8").read() if os.path.exists(out) else None
		print("igual" if cur == txt else "DIFERENTE")
		return 0 if cur == txt else 1
	with open(out, "w", encoding="utf-8", newline="\n") as f:
		f.write(txt)
	print(f"{len(d['propostas'])} propostas -> {out}")
	return 0


if __name__ == "__main__":
	sys.exit(main())

import sys, json, numpy as np, cv2
sys.path.insert(0, r"E:/Projects/puzzle_piece_finder")
from src.projeto.state import Project
from src.desenho import overrides as OV, render as R, strokes as ST
from src.leitura.shape import analyse
pr = Project.open("projects/alpes"); pid = sys.argv[1] if len(sys.argv) > 1 else "P0670"
rec = [json.loads(l) for l in open("projects/alpes/overrides.jsonl", encoding="utf-8") if f'"{pid}"' in l][-1]
mm = R._scan_mmpp(pr, pr.piece(pid).scan_id); rgb = OV.load_scan_rgb(pr, pr.piece(pid).scan_id)
x0, y0 = rec["origem"]; w, h = rec["tamanho"]
crop = np.ascontiguousarray(rgb[y0:y0 + h, x0:x0 + w])
au = np.asarray(rec["auto_contour_px"], float).reshape(-1, 2) - [x0, y0]
auto = np.zeros((h, w), np.uint8); cv2.fillPoly(auto, [au.astype(np.int32)], 1); auto = auto > 0
tr, err = ST.validar_tracos(rec["tracos"], w, h)
print("traços:", len(tr), [ (t["ferramenta"], t["marca"], len(t["pontos"])) for t in tr][:12])
r = ST.resolver(crop, auto, tr, mm, solver="grabcut", params=rec["solver"]["params"], normalizar_indice=True)
ci = ST.mascara_poligono(r["mask"])
cl = lambda c: [round(float(x), 2) for x in analyse(np.asarray(c, float), mm).lens]
print("índice só dos traços:", cl(ci), "área %.1f" % (r["mask"].sum() * mm * mm))
print("aresta dos traços:", cl(r["aresta"]))
print("índice guardado:", cl(np.asarray(rec["contour_px"], float)))
print("índice lido:", cl(pr.contour_px(pid)))
print("auto:", cl(np.asarray(rec["auto_contour_px"], float)))
q = {"P0670": "P0236"}.get(pid)
if q: print("gémea", q, cl(pr.contour_px(q)))

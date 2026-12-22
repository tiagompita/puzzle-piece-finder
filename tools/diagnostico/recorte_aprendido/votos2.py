import os, sys
PROJ = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('PPF_PROJ', '.')
OUT = os.environ.get('PPF_SCRATCH', '/tmp')
import json, numpy as np
from collections import Counter, defaultdict
from src.projeto.state import Project
from src.interface import recortes_voto as RV
from src.desenho import overrides as OV
pr = Project.open(PROJ); st = RV.votos(pr)
zona = lambda pid: (pr.profile.zone_of(*pr.pieces[pid].celula) if pr.pieces[pid].celula and pr.pieces[pid].estado == 'colocada' else 'fora')
byz = defaultdict(Counter)
for pid, v in st.items():
    byz[zona(pid)]['nenhum' if v['voto'] == 'nenhum' else 'voto'] += 1
print({z: dict(c) for z, c in byz.items()})
# frente a frente: só peças em que os dois níveis eram opções diferentes
def h2h(a, b):
    wa = wb = out = 0
    for v in st.values():
        ga = next((g for g in v['opcoes'] if a in g), None); gb = next((g for g in v['opcoes'] if b in g), None)
        if ga is None or gb is None or ga == gb or v['voto'] == 'nenhum': continue
        if a in v['niveis']: wa += 1
        elif b in v['niveis']: wb += 1
        else: out += 1
    return wa, wb, out
for a, b in (('leve', 'hoje'), ('hoje', 'curvas'), ('hoje', 'tudo'), ('curvas', 'tudo')):
    print(a, 'vs', b, h2h(a, b))
# peças com 4-5 opções (o corte pela cor fazia diferença): quem ganhou
c = Counter(); n = 0
for pid, v in st.items():
    if len(v['opcoes']) >= 4:
        n += 1; c[v['voto'] if v['voto'] == 'nenhum' else '+'.join(v['niveis'])] += 1
print('com cor diferente', n, dict(c))
c = Counter()
for pid, v in st.items():
    if len(v['opcoes']) == 3: c[v['voto'] if v['voto'] == 'nenhum' else '+'.join(v['niveis'])] += 1
print('sem diferença de cor', dict(c))
# nenhum -> corrigiu à mão depois?
lat = OV.latest_arestas(pr)
nen = [p for p, v in st.items() if v['voto'] == 'nenhum']
print('nenhum:', len(nen), 'com recorte manual hoje:', sum(1 for p in nen if p in lat and lat[p]['t'] >= '2026-12-14'))
# traços: direção do centro do traço em relação ao centro da peça
L = [json.loads(x) for x in open(OUT + '/pc/overrides.jsonl') if x.strip()]
sec = defaultdict(Counter); NM = ['E', 'SE', 'S', 'SO', 'O', 'NO', 'N', 'NE']
for d in L:
    if d.get('metodo') != 'tracos' or not d.get('tamanho'): continue
    w, h = d['tamanho']
    for t in d.get('tracos') or []:
        P = np.asarray(t.get('pontos') or [], float).reshape(-1, 2)
        if not len(P) or t.get('marca') not in ('peca', 'fundo'): continue
        c0 = P.mean(0) - (w / 2, h / 2)
        a = (np.degrees(np.arctan2(c0[1], c0[0])) + 22.5) % 360
        sec[t['marca']][NM[int(a // 45)]] += 1
for m in sec: print(m, sum(sec[m].values()), {k: sec[m][k] for k in NM})

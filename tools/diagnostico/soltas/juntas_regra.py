"""Juntas verdadeiras (colocadas lado a lado) contra juntas falsas (peças ao acaso da mesma zona, lado complementar) por
zona: rms da forma, dE da cor, custo; regra das sugestões de lugar vizinhas (ronda 2026-12-17,
docs/diagnostico/soltas/VIZINHAS.md). Só leitura; correr numa CÓPIA.

uso: python tools/diagnostico/soltas/juntas_regra.py <projeto-copia>
"""
import os, sys, json, random, collections, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.encaixe import fit as F
from src.leitura.shape import f_adjacent
from src.projeto.state import Project
import cego
pr = Project.open(sys.argv[1]); calib = F.calibration(pr); cache = F._Cache(pr, calib)
cell_of, dirs, at = cego.verdade(pr, cache)
ids = sorted(cell_of); items = F.pool_items(pr, pieces=ids, cache=cache); idx={it.id:k for k,it in enumerate(items)}
pa = F.pool_arrays(items)
memo={}
def row(a,i):
    if (a,i) in memo: return memo[(a,i)]
    A=items[idx[a]]; fa=f_adjacent([s.kind for s in A.sides])
    hs=F.HoleSide(piece_id=a,direction="N",side=A.sides[i],f_adj=bool(fa[i]),strip=None if A.strips is None else A.strips[i])
    r=F.side_costs(hs,pa,calib); memo[(a,i)]=r; return r
zona={p:F.zone_of(c,pr.profile) for p,c in cell_of.items()}
rng=random.Random(2); T=collections.defaultdict(list); N=collections.defaultdict(list)
for p,(l,c) in cell_of.items():
    z=zona[p]
    if z=='céu' and rng.random()>0.15: continue
    for d,o in (("E","W"),("S","N")):
        q=at.get((l+F.STEP[d][0],c+F.STEP[d][1]))
        if q is None or q not in idx: continue
        i=dirs[p][d]; j=dirs[q][o]
        if items[idx[p]].sides[i].kind not in 'TB': continue
        r=row(p,i)
        T[z].append((float(r['rms'][idx[q],j]),float(r['dE'][idx[q],j]),float(r['pen'][idx[q],j]),float(r['cost'][idx[q],j])))
        # falsos: 5 peças aleatórias da mesma zona, lado complementar (finito) 
        same=[x for x in ids if zona[x]==z and x not in (p,q)]
        for x in rng.sample(same,min(8,len(same))):
            k=idx[x]; fin=[jj for jj in range(4) if np.isfinite(r['cost'][k,jj])]
            if not fin: continue
            jj=min(fin,key=lambda jj:r['cost'][k,jj])
            N[z].append((float(r['rms'][k,jj]),float(r['dE'][k,jj]),float(r['pen'][k,jj]),float(r['cost'][k,jj])))
for z in T:
    t=np.array(T[z]); n=np.array(N[z])
    print(z,len(t),len(n))
    print('  true rms p50/90/95',np.round(np.percentile(t[:,0],[50,90,95]),2),'cost p50/90/95',np.round(np.percentile(t[:,3],[50,90,95]),2),'pen>0',np.mean(t[:,2]>0).round(2))
    print('  false rms p5/50',np.round(np.percentile(n[:,0],[5,50]),2),'cost p5/50',np.round(np.percentile(n[:,3],[5,50]),2))
    for thr in (0.5,0.6,0.7,0.8):
        print('   rms<=%.1f &pen0: TPR %.2f FPR %.2f'%(thr,np.mean((t[:,0]<=thr)&(t[:,2]==0)),np.mean((n[:,0]<=thr)&(n[:,2]==0))))
    print('   cost<=2.0: TPR %.2f FPR %.2f'%(np.mean(t[:,3]<=2),np.mean(n[:,3]<=2)))
    f=lambda a:(a[:,3]<=2)|((a[:,0]<=0.6)&(a[:,2]==0)&(a[:,1]<=30))
    print('   regra 2026-12-17 (custo<=2 ou rms<=0,6 e dE<=30): TPR %.3f FPR %.3f'%(f(t).mean(),f(n).mean()))

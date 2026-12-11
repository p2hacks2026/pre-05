"""07 機構の土台の背面（Y最小面）の穴と外形を 3MF から読み取る。"""
import sys, zipfile, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
SRC = sys.argv[1]
r = ET.fromstring(zipfile.ZipFile(SRC).read("3D/3dmodel.model"))
ns = {"m": r.tag[1:].split("}")[0]}
def obj(oid):
    o = [o for o in r.findall(".//m:object", ns) if o.get("id") == str(oid)][0]
    m = o.find("m:mesh", ns)
    v = np.array([[float(a.get(k)) for k in "xyz"] for a in m.find("m:vertices", ns)])
    t = np.array([[int(a.get(k)) for k in ("v1", "v2", "v3")] for a in m.find("m:triangles", ns)])
    return v, t
v, t = obj(14)
y0 = v[:, 1].min()
mask = np.all(np.abs(v[t, 1] - y0) < 0.02, axis=1)
ec = Counter()
for tri in t[mask]:
    for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
        ec[(min(a, b), max(a, b))] += 1
adj = defaultdict(list)
for (a, b), c in ec.items():
    if c == 1:
        adj[a].append(b); adj[b].append(a)
seen = set(); loops = []
for s in adj:
    if s in seen: continue
    lp = []; cur = s
    while cur not in seen:
        seen.add(cur); lp.append(cur)
        nx = [n for n in adj[cur] if n not in seen]
        if not nx: break
        cur = nx[0]
    loops.append(lp)
print(f"face Y={y0:.3f}, loops={len(loops)}")
for lp in sorted(loops, key=lambda l: -len(l)):
    p = v[lp][:, [0, 2]]
    lo, hi = p.min(0), p.max(0)
    c = (lo + hi) / 2
    print(f"n={len(lp):4d} X[{lo[0]:.2f},{hi[0]:.2f}] Z[{lo[1]:.2f},{hi[1]:.2f}] size {hi[0]-lo[0]:.2f}x{hi[1]-lo[1]:.2f} center ({c[0]:.2f},{c[1]:.2f})")
    if len(lp) <= 12 or hi[0]-lo[0] > 100:
        # outline vertices (dedupe)
        pts = np.unique(np.round(p, 2), axis=0)
        if len(pts) <= 40: print("   ", pts.tolist())

"""レインコートの背中を Y=Yj の面とみなし、「！」が起き上がる間に布を突き抜ける範囲を出す。"""
import sys, math, zipfile, xml.etree.ElementTree as ET
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
r = ET.fromstring(zipfile.ZipFile(sys.argv[1]).read("3D/3dmodel.model")); ns = {"m": r.tag[1:].split("}")[0]}
def obj(i):
    o = [o for o in r.findall(".//m:object", ns) if o.get("id") == str(i)][0]
    return np.array([[float(q.get(k)) for k in "xyz"] for q in o.find("m:mesh", ns).find("m:vertices", ns)])
mov = np.vstack([obj(i) for i in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12)])
fixed = np.vstack([obj(i) for i in (14, 13, 15, 16, 17, 10)])
ay, az = 137.0, 88.0
print("固定部（土台・サーボ等）の最も外 Y:", fixed[:, 1].max().round(1), " 上端 Z:", fixed[:, 2].max().round(1))
def rot(t):
    t = math.radians(t); dy, dz = mov[:, 1] - ay, mov[:, 2] - az
    return np.column_stack([mov[:, 0], ay + dy*math.cos(t) + dz*math.sin(t), az - dy*math.sin(t) + dz*math.cos(t)])
st = rot(180)
print("格納時 Y 最大:", st[:, 1].max().round(1), " Z 範囲:", st[:, 2].min().round(1), st[:, 2].max().round(1), " X 範囲:", st[:, 0].min().round(1), st[:, 0].max().round(1))
for yj in (172, 180, 190):
    zs, xs = [], []
    for deg in np.arange(0, 180.1, 1):
        P = rot(deg); out = P[P[:, 1] > yj]
        # 布を突き抜けるのは、布の面を横切る所（Y=yj 付近）
        cross = P[np.abs(P[:, 1] - yj) < 4]
        if len(out) and len(cross):
            zs += list(cross[:, 2]); xs += list(cross[:, 0])
    print(f"布の面 Y={yj}（背板の外面から {yj-99}mm）: 横切る Z {min(zs):.0f}〜{max(zs):.0f}, X {min(xs):.0f}〜{max(xs):.0f}")
# 起き上がりの途中で一番外へ出る距離
print("振っている間の最大 Y:", max(rot(d)[:, 1].max() for d in range(0, 181, 2)).round(0))

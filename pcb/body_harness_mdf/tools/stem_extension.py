"""「！」の軸（ハブと丸の間）を伸ばした時の見え方とサーボの負担を見積もる（検討用）。
python -I tools/stem_extension.py
重さは download.csv の値（中身 100% の目安）。重心は各部品のメッシュの外接箱の中心で近似する。
"""
import json, math, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parents[1]
MF = json.loads((HERE / "build_manifest.json").read_text(encoding="utf-8"))
r3 = ET.fromstring(zipfile.ZipFile(HERE / "input" / "assembly.3mf").read("3D/3dmodel.model"))
ns3 = {"m": r3.tag[1:].split("}")[0]}
def verts(i):
    o = [o for o in r3.findall(".//m:object", ns3) if o.get("id") == str(i)][0]
    return np.array([[float(q.get(k)) for k in "xyz"] for q in o.find("m:mesh", ns3).find("m:vertices", ns3)])

AY, AZ = 137.0, 88.0
# (3MF の object id, 重さ g, 軸を伸ばすと外へずれるか)
PARTS = {"L01 棒の板×2": ([2, 3], 11.2, True), "L03 棒の側面": ([6], 13.8, True), "L02 丸の板×2": ([4, 5], 3.2, True),
         "L04 丸の側面": ([7], 4.4, True), "L06 スペーサー": ([9], 2.1, True), "04 ハブ": ([11], 28.1, False)}
L05B = ([8], 10.7)          # 補強棒：ハブから棒の上まで通っている → 伸ばすと長さも重さも増える

TILT, (CX, CZ), DZ = MF["tilt"], MF["c_rot"], MF["dz"]
TANS = math.tan(math.radians(TILT))
z_sh = lambda x: 80.0 - (abs(x) - 103.0) * TANS
def L2B(x, z):
    a = math.radians(-TILT); dx, dz = x - CX, z - CZ
    return CX + dx * math.cos(a) - dz * math.sin(a), CZ + dx * math.sin(a) + dz * math.cos(a) + DZ

def evaluate(ext):
    torque = 0.0; inertia = 0.0
    for name, (ids, m, moves) in PARTS.items():
        v = np.vstack([verts(i) for i in ids])
        r = (v[:, 2].min() + v[:, 2].max()) / 2 - AZ + (ext if moves else 0)
        torque += m * r; inertia += m * r * r
    v = verts(L05B[0][0]); z0, z1 = v[:, 2].min() - AZ, v[:, 2].max() - AZ + ext
    m = L05B[1] * (z1 - z0) / (v[:, 2].max() - v[:, 2].min())
    torque += m * (z0 + z1) / 2; inertia += m * (z1 ** 3 - z0 ** 3) / (3 * (z1 - z0))
    # 見え方（体座標）
    dot = np.vstack([verts(i) for i in (4, 5, 7)]); bar = np.vstack([verts(i) for i in (2, 3, 6)])
    dot_low = min((L2B(x, z + ext) for x, z in dot[:, [0, 2]]), key=lambda p: p[1] - z_sh(p[0]))
    top = max(L2B(x, z + ext)[1] for x, z in bar[:, [0, 2]])
    allz = np.vstack([dot, bar, verts(8)])
    reach = np.hypot(allz[:, 1] - AY, allz[:, 2] - AZ + ext).max()
    stow_bottom = min(L2B(x, AZ - (z + ext - AZ))[1] for x, z in bar[:, [0, 2]])
    return dict(torque=torque / 10, inertia=inertia / 100, dot_gap=dot_low[1] - z_sh(dot_low[0]),
                top=top - z_sh(60), reach=reach, stow_bottom=stow_bottom)

if __name__ == "__main__":
    base = evaluate(0)
    print("伸ばす量 | 丸の下端と肩の線 | 「！」上端（首の付け根の肩から） | 水平時の重さのトルク | 慣性 | 振る半径 | 格納時の下端（肩の線から）")
    for ext in (0, 20, 30, 40, 50, 60, 80):
        e = evaluate(ext)
        print(f"{ext:>3}mm | {e['dot_gap']:5.0f}mm | {e['top']:5.0f}mm | {e['torque']:6.0f} g·cm（{e['torque']/base['torque']*100:4.0f}%） | "
              f"{e['inertia']/base['inertia']*100:4.0f}% | {e['reach']:4.0f}mm | {e['stow_bottom'] - z_sh(60):5.0f}mm")

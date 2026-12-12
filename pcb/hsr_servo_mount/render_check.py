"""HSR の受け・連結A・連結B を今の機構（assembly.3mf）に重ねた確認図。
  python -I render_check.py → preview/hsr_取り付け確認.png
"""
import math
import struct
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
MF3 = HERE.parent / "body_harness_mdf" / "input" / "assembly.3mf"
STL = HERE / "stl_v1"
OUT = HERE / "preview" / "hsr_取り付け確認.png"
FONT, FB = "C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/meiryob.ttc"
AY, AZ = 137.0, 88.0


def read_stl(p):
    b = Path(p).read_bytes()
    n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("x", "<u2")]))
    return a["v"].reshape(-1, 3, 3).astype(np.float64)


r = ET.fromstring(zipfile.ZipFile(MF3).read("3D/3dmodel.model"))
ns = {"m": r.tag[1:].split("}")[0]}


def obj(i):
    o = [o for o in r.findall(".//m:object", ns) if o.get("id") == str(i)][0]
    m = o.find("m:mesh", ns)
    v = np.array([[float(a.get(k)) for k in "xyz"] for a in m.find("m:vertices", ns)])
    t = np.array([[int(a.get(k)) for k in ("v1", "v2", "v3")] for a in m.find("m:triangles", ns)])
    return v[t]


def box_tris(x0, x1, y0, y1, z0, z1):
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    out = []
    for a, b, cc, d in f:
        out += [(c[a], c[b], c[cc]), (c[a], c[cc], c[d])]
    return np.array(out)


def cyl_tris(x0, x1, rad, n=48):
    out = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = lambda x, a: (x, AY + rad * math.cos(a), AZ + rad * math.sin(a))
        out += [(p(x0, a0), p(x1, a0), p(x1, a1)), (p(x0, a0), p(x1, a1), p(x0, a1)),
                ((x0, AY, AZ), p(x0, a1), p(x0, a0)), ((x1, AY, AZ), p(x1, a0), p(x1, a1))]
    return np.array(out)


# サーボ（実測）とホーン
servo = box_tris(11.82, 48.9, AY - 9.965, AY + 9.965, 98.5 - 39.99, 98.5)
horn = np.concatenate([cyl_tris(48.9, 52.4, 4.5), cyl_tris(52.4, 54.4, 9.95)])

PARTS = [  # (名前, 三角形, 色)
    ("07 土台（今のまま）", obj(14), (205, 205, 210)),
    ("今の05（そのまま）", obj(12), (150, 190, 230)),
    ("軸 L08", obj(10), (90, 90, 90)),
    ("軸受け", np.concatenate([obj(15), obj(16)]), (120, 120, 120)),
    ("04 ハブ", obj(11), (160, 200, 160)),
    ("HSR-5498SG（実測）", servo, (50, 50, 55)),
    ("アルミのホーン", horn, (190, 192, 198)),
    ("新: 受け", read_stl(STL / "asm_bracket.stl"), (240, 140, 50)),
    ("新: 連結A", read_stl(STL / "asm_partA.stl"), (60, 170, 90)),
    ("新: 連結B", read_stl(STL / "asm_partB.stl"), (170, 90, 200)),
]


def render(view, W, H, x_rng, y_rng, title, d, ox, oy, F):
    """view: 'side'=+Y から（X 右・Z 上）、'top'=+Z から（X 右・Y 上）、'end'=-X から（Y 右・Z 上）、'iso'"""
    S = min(W / (x_rng[1] - x_rng[0]), H / (y_rng[1] - y_rng[0]))
    L = np.array([0.4, 0.8, 0.45]); L /= np.linalg.norm(L)
    if view == "side":
        M = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]])          # (u, v, depth=+Y 手前)
    elif view == "top":
        M = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    elif view == "end":
        M = np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]])         # -X から見る
    else:
        a, e = math.radians(35), math.radians(25)
        R1 = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]])
        R2 = np.array([[1, 0, 0], [0, math.cos(e), math.sin(e)], [0, -math.sin(e), math.cos(e)]])
        M = (R2 @ R1)[[0, 2, 1]]
        M[2] = -M[2]
    polys = []
    for name, T, col in PARTS:
        P = T @ M.T
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
        nv = n @ M.T
        shade = 0.45 + 0.55 * np.abs(nv @ (M @ L))
        for i in range(len(P)):
            polys.append((P[i, :, 2].mean(), P[i, :, :2], tuple(int(c * shade[i]) for c in col)))
    polys.sort(key=lambda p: p[0])
    for _, uv, col in polys:
        pts = [(ox + (u - x_rng[0]) * S, oy + H - (v - y_rng[0]) * S) for u, v in uv]
        d.polygon(pts, fill=col)
    d.text((ox, oy - 34), title, font=F, fill="black")


W0, H0 = 1900, 1500
im = Image.new("RGB", (W0, H0), "white")
d = ImageDraw.Draw(im)
Fh = ImageFont.truetype(FB, 24); Fs = ImageFont.truetype(FONT, 17); Ft = ImageFont.truetype(FB, 32)
d.text((30, 16), "HSR-5498SG の取り付け確認（今の機構に新しい部品を重ねた図）", font=Ft, fill="black")
d.text((30, 60), "07 の壁（灰）の外側に「受け」（橙）を M4 で 3 本留め、サーボ（黒）を差し込む。連結A（緑）の四角い軸が壁の窓を通り、"
                 "今の05（青）に留めた連結B（紫）に入る。", font=Fs, fill=(80, 80, 80))
render("side", 860, 560, (0, 200), (40, 140), "① 背中の側から（+Y から見る。右が肩の外側、上が首の側）", d, 40, 150, Fh)
render("top", 860, 560, (0, 200), (95, 170), "② 上から（+Z から見る。下が体の側）", d, 1000, 150, Fh)
render("end", 700, 560, (-175, -95), (40, 120), "③ 首の側から（-X から見る）", d, 40, 820, Fh)
render("iso", 860, 560, (-40, 160), (-60, 120), "④ ななめから", d, 1000, 820, Fh)
# 凡例
y = 1420
x = 40
for name, _, col in PARTS:
    d.rectangle([x, y, x + 22, y + 22], fill=col, outline="black")
    d.text((x + 28, y), name, font=Fs, fill="black")
    x += 28 + d.textlength(name, font=Fs) + 26
OUT.parent.mkdir(parents=True, exist_ok=True)
im.save(OUT)
print("saved", OUT.name.encode("unicode_escape").decode())

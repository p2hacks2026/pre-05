"""レインコートを着た時のシルエットを案ごとに比べる図（検討用）。
上段: 相手から見た正面 / 下段: 上から見た断面（肩甲骨の高さ・背中の出っ張り）
python -I tools/silhouette_options.py
"""
import json, math, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parents[1]
MF = json.loads((HERE / "build_manifest.json").read_text(encoding="utf-8"))
FONT = "C:/Windows/Fonts/meiryo.ttc"
f_big, f_mid, f_sm = (ImageFont.truetype(FONT, s) for s in (30, 21, 17))

r3 = ET.fromstring(zipfile.ZipFile(HERE / "input" / "assembly.3mf").read("3D/3dmodel.model"))
ns3 = {"m": r3.tag[1:].split("}")[0]}
def mesh(i):
    o = [o for o in r3.findall(".//m:object", ns3) if o.get("id") == str(i)][0]
    m = o.find("m:mesh", ns3)
    v = np.array([[float(q.get(k)) for k in "xyz"] for q in m.find("m:vertices", ns3)])
    t = np.array([[int(q.get(k)) for k in ("v1", "v2", "v3")] for q in m.find("m:triangles", ns3)])
    return v[t]
LAN = np.concatenate([mesh(i) for i in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12)])
FIX = np.concatenate([mesh(i) for i in (14, 13, 15, 16, 17, 10)])
AY, AZ = 137.0, 88.0
TAN = math.tan(math.radians(MF["params"]["shoulder_slope"]))
def z_sh(x):
    return 80.0 - (abs(x) - 103.0) * TAN


def box(x0, x1, y0, y1, z0, z1):
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
    idx = [(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 3, 7), (1, 7, 5)]
    return c[np.array(idx)]


def swing(T, deg):
    t = math.radians(deg); out = T.copy()
    dy, dz = T[..., 1] - AY, T[..., 2] - AZ
    out[..., 1] = AY + dy * math.cos(t) + dz * math.sin(t)
    out[..., 2] = AZ - dy * math.sin(t) + dz * math.cos(t)
    return out


def tilt(T, ang, c, dz):
    a = math.radians(ang); out = T.copy()
    x, z = T[..., 0] - c[0], T[..., 2] - c[1]
    out[..., 0] = c[0] + x * math.cos(a) - z * math.sin(a)
    out[..., 2] = c[1] + x * math.sin(a) + z * math.cos(a) + dz
    return out


def stem(T, ext):
    out = T.copy(); out[..., 2] = np.where(T[..., 2] > 100, T[..., 2] + ext, T[..., 2]); return out


def option(name):
    lan = LAN if name != "D" else stem(LAN, 50.0)
    up, st = lan, swing(lan, 180)
    plate_now = np.concatenate([box(0, 200, 93, 99, -88, 112)])
    ribs = np.concatenate([box(x - 3, x + 3, 93 - 127, 99, zs - 60, zs + 22) for x, zs in zip(MF["rib_x"], MF["z_s"])])
    if name == "now":
        hidden = np.concatenate([FIX, st, plate_now, ribs])
        return dict(up=up, hidden=hidden, right=None, note="")
    ang = -MF["params"]["shoulder_slope"] if name in ("A", "B", "D") else 0.0
    c = (130.2, 110.0)
    top = np.array([[[x, 0, 110.0]] for x in np.linspace(69.7, 190.7, 25)])
    t0 = tilt(top, ang, c, 0)
    dz = min(z_sh(p[0][0]) - 5 - p[0][2] for p in t0)
    plate = box(62, 199, 93, 99, -88, 112)
    left = np.concatenate([tilt(FIX, ang, c, dz), tilt(st, ang, c, dz), tilt(plate, ang, c, dz)])
    right = None
    if name in ("B", "C", "D"):
        right = left.copy(); right[..., 0] *= -1
    return dict(up=tilt(up, ang, c, dz), hidden=left, right=right, dz=dz, ang=ang)


def upper_hull(P):
    P = sorted(set((round(x, 1), round(z, 1)) for x, z in P))
    H = []
    for p in P:
        while len(H) >= 2 and (H[-1][0] - H[-2][0]) * (p[1] - H[-2][1]) - (H[-1][1] - H[-2][1]) * (p[0] - H[-2][0]) >= 0:
            H.pop()
        H.append(p)
    return H


def hull(P):
    P = sorted(set(P))
    def half(Q):
        H = []
        for p in Q:
            while len(H) >= 2 and (H[-1][0] - H[-2][0]) * (p[1] - H[-2][1]) - (H[-1][1] - H[-2][1]) * (p[0] - H[-2][0]) <= 0:
                H.pop()
            H.append(p)
        return H
    lo, hi = half(P), half(P[::-1])
    return lo[:-1] + hi[:-1]


def front_jacket(T):
    pts = [(x, z_sh(x)) for x in np.linspace(60, 205, 40)] + [(-x, z_sh(x)) for x in np.linspace(60, 205, 40)]
    xz = T[..., [0, 2]].reshape(-1, 2)
    pts += [tuple(q) for q in xz if 55 <= abs(q[0]) <= 215]
    L = [(x, z + 4) for x, z in upper_hull([p for p in pts if p[0] > 0])]
    R = [(x, z + 4) for x, z in upper_hull([p for p in pts if p[0] < 0])]
    tipL, tipR = max(L), min(R)
    hem = 97 - 750
    poly = [(-62, z_sh(60) + 10)] + sorted([p for p in R if p[0] < -62], key=lambda p: -p[0]) + \
        [(tipR[0] - 8, tipR[1] - 25), (-235, hem), (235, hem), (tipL[0] + 8, tipL[1] - 25)] + \
        sorted([p for p in L if p[0] > 62], key=lambda p: -p[0]) + [(62, z_sh(60) + 10)]
    return poly, L, R


def at(H, x):
    H = sorted(H)
    for (x0, z0), (x1, z1) in zip(H, H[1:]):
        if x0 <= x <= x1:
            return z0 + (z1 - z0) * (x - x0) / (x1 - x0 + 1e-9)


# 体の断面（肩甲骨の高さ、胸囲 80cm 相当の角の丸い形）。Y が大きいほど背中側
A_, B_, NE = 190.0, 100.0, 3.2  # 肩甲骨の高さ（腕の付け根まで含む幅 380mm）
th = np.linspace(0, 2 * np.pi, 120)
BODY = [(A_ * np.sign(np.cos(t)) * abs(np.cos(t)) ** (2 / NE), 93 - B_ + B_ * np.sign(np.sin(t)) * abs(np.sin(t)) ** (2 / NE)) for t in th]
body_per = sum(math.dist(BODY[i], BODY[(i + 1) % len(BODY)]) for i in range(len(BODY)))

PW, PH1, PH2 = 600, 1030, 520
SC1, SC2 = 0.80, 1.05


def panel(key, title):
    o = option(key)
    hid = o["hidden"] if o["right"] is None else np.concatenate([o["hidden"], o["right"]])
    im = Image.new("RGBA", (PW, PH1 + PH2), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    X0, Z0 = PW / 2, 400 * SC1 + 75
    P = lambda x, z: (X0 + x * SC1, Z0 - z * SC1)
    d.ellipse([*P(-78, 97 + 270), *P(78, 97 + 40)], fill=(235, 215, 195), outline=(150, 120, 100), width=2)
    d.rectangle([*P(-45, 140), *P(45, 80)], fill=(235, 215, 195))
    jac, L, R = front_jacket(hid)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    for tri in hid[..., [0, 2]]:
        dl.polygon([P(*q) for q in tri], fill=(120, 90, 60, 255))
    dl.ellipse([*P(70 - 57, -140 + 57), *P(70 + 57, -140 - 57)], fill=(120, 90, 60, 255))
    im.alpha_composite(lay)
    jl = Image.new("RGBA", im.size, (0, 0, 0, 0)); dj = ImageDraw.Draw(jl)
    dj.polygon([P(*q) for q in jac], fill=(40, 70, 110, 215), outline=(20, 40, 70, 255))
    im.alpha_composite(jl)
    d = ImageDraw.Draw(im)
    for tri in o["up"][..., [0, 2]]:
        d.polygon([P(*q) for q in tri], fill=(205, 35, 35))
    diffs = [at(L, x) - at(R, -x) for x in (100, 140, 180)]
    up_top = o["up"][..., 2].max() - z_sh(60)
    d.text((14, 10), title, font=f_mid, fill="black")
    d.text((14, PH1 - 62), f"肩の線の左右差（左−右）：最大 {max(diffs):+.0f}mm", font=f_sm, fill="black")
    d.text((14, PH1 - 36), f"「！」の上端：首の付け根の肩の線から {up_top:.0f}mm 上", font=f_sm, fill="black")
    # 下段：上から見た断面
    Y0 = PH1 + 300
    Q = lambda x, y: (X0 + x * SC2, Y0 - (93 - 100 - y) * SC2 * -1 if False else Y0 + (y - 20) * SC2)
    pts = BODY[:]
    zmask = (hid[..., 2] > -150) & (hid[..., 2] < 115)
    xy = hid[..., [0, 1]][zmask]
    pts += [tuple(q) for q in xy]
    H = hull([(round(x, 1), round(y, 1)) for x, y in pts])
    cx, cy = np.mean([p[0] for p in H]), np.mean([p[1] for p in H])
    Hj = [(x + (x - cx) / max(math.hypot(x - cx, y - cy), 1e-6) * 5, y + (y - cy) / max(math.hypot(x - cx, y - cy), 1e-6) * 5) for x, y in H]
    per = sum(math.dist(Hj[i], Hj[(i + 1) % len(Hj)]) for i in range(len(Hj)))
    d.line([(14, PH1 + 4), (PW - 14, PH1 + 4)], fill=(200, 200, 200), width=2)
    d.text((14, PH1 + 14), "上から見た断面（肩甲骨の高さ・上＝体の前・右＝本人の左）", font=f_sm, fill="black")
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    dl.polygon([Q(*q) for q in BODY], fill=(235, 215, 195, 255), outline=(150, 120, 100, 255))
    for tri in xy.reshape(-1, 2)[:0]:
        pass
    hz = hid[zmask.all(axis=1)] if zmask.ndim == 2 else hid
    for tri in hid:
        if (tri[:, 2] > -150).all() and (tri[:, 2] < 115).all():
            dl.polygon([Q(q[0], q[1]) for q in tri], fill=(120, 90, 60, 255))
    im.alpha_composite(lay)
    jl = Image.new("RGBA", im.size, (0, 0, 0, 0)); dj = ImageDraw.Draw(jl)
    dj.polygon([Q(*q) for q in Hj], fill=(40, 70, 110, 120), outline=(20, 40, 70, 255))
    im.alpha_composite(jl)
    d = ImageDraw.Draw(im)
    back_l = max(y for x, y in Hj if x > 60) - 93
    back_r = max(y for x, y in Hj if x < -60) - 93
    d.text((14, PH1 + PH2 - 62), f"背中の出っ張り：左 {back_l:.0f}mm / 右 {back_r:.0f}mm", font=f_sm, fill="black")
    print(key, "肩差", [round(v) for v in diffs], "! 上端", round(up_top), "背中 左/右", round(back_l), round(back_r), "胴回り", round(per / 10), "dz", round(o.get("dz", 0), 1))
    return im


OPTS = [("now", "現状（今のデータ）"), ("A", "A 傾けて下げる\n電池・ESP32 は左のまま"), ("B", "B 傾けて下げる＋左右対称\n右肩に電池・ESP32＋カバー"),
        ("C", "C 垂直のまま下げる＋左右対称\n右肩に電池・ESP32＋カバー"), ("D", "D = B ＋「！」の軸を 5cm 延長\n（3D プリントの作り直しあり）")]
ims = [panel(k, t) for k, t in OPTS]
W = (PW + 10) * len(ims) + 10
out = Image.new("RGB", (W, PH1 + PH2 + 70), (245, 245, 245))
ImageDraw.Draw(out).text((20, 18), "レインコート（胸囲120cm・着丈75cm）を着たシルエット比較 — 正面は相手から見た図（画面の右＝本人の左肩）。茶色＝中の部品（透視）、赤＝立てた「！」", font=f_big, fill="black")
for i, im in enumerate(ims):
    out.paste(im.convert("RGB"), (10 + i * (PW + 10), 70))
out.save(HERE / "preview" / "silhouette_options.png")
print("saved", out.size, "体の断面の周長", round(body_per / 10), "cm")

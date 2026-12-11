"""完成イメージ 4 面図（v4：背中側／正面ハーネス3点張力／正面レインコート着用／横から）。
python -I tools/make_concept.py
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
f_big, f_mid, f_sm = (ImageFont.truetype(FONT, s) for s in (31, 23, 18))
TILT, (CX, CZ), DZ = MF["tilt"], MF["c_rot"], MF["dz"]
TANS = math.tan(math.radians(TILT))
z_sh = lambda x: 80.0 - (abs(x) - 103.0) * TANS


def L2B(x, z):
    a = math.radians(-TILT); dx, dz = x - CX, z - CZ
    return CX + dx * math.cos(a) - dz * math.sin(a), CZ + dx * math.sin(a) + dz * math.cos(a) + DZ


def R2B(x, z):
    X, Z = L2B(x, z); return -X, Z


r3 = ET.fromstring(zipfile.ZipFile(HERE / "input" / "assembly.3mf").read("3D/3dmodel.model"))
ns3 = {"m": r3.tag[1:].split("}")[0]}
def mesh(i):
    o = [o for o in r3.findall(".//m:object", ns3) if o.get("id") == str(i)][0]
    m = o.find("m:mesh", ns3)
    v = np.array([[float(q.get(k)) for k in "xyz"] for q in m.find("m:vertices", ns3)])
    t = np.array([[int(q.get(k)) for k in ("v1", "v2", "v3")] for q in m.find("m:triangles", ns3)])
    return v[t]

def to_body(T):
    out = T.copy()
    for idx in np.ndindex(T.shape[:2]):
        out[idx][0], out[idx][2] = L2B(T[idx][0], T[idx][2])
    return out

AY, AZ = 137.0, 88.0
REACH = 231.0
def swing(T, deg):
    t = math.radians(deg); out = T.copy(); dy, dz = T[..., 1] - AY, T[..., 2] - AZ
    out[..., 1] = AY + dy * math.cos(t) + dz * math.sin(t); out[..., 2] = AZ - dy * math.sin(t) + dz * math.cos(t)
    return out

LAN_L = np.concatenate([mesh(i) for i in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12)])
UP = to_body(LAN_L)
ST = to_body(swing(LAN_L, 180))
BASE = to_body(mesh(14)); SERVO = to_body(mesh(17)); SHAFT = to_body(np.concatenate([mesh(10), mesh(13), mesh(15), mesh(16)]))

MDF, MDF_D = (214, 178, 128), (150, 112, 70)
STYRO_C, STYRO_O = (130, 205, 235, 115), (45, 135, 180, 220)
SKIN, SKIN_D = (238, 218, 198), (170, 140, 115)
RED, PINK = (210, 35, 35), (245, 185, 185)
STRAP = (35, 35, 35)
JACKET = (52, 84, 128)

YOKES = [MF["parts"][k]["outer_local"] for k in ("P1L", "P1R")]
YOKE = YOKES[0] + YOKES[1]
YOKE_H = MF["parts"]["P1L"]["holes_local"] + MF["parts"]["P1R"]["holes_local"]
SPK = tuple(MF["speaker_mount_body"])
HUB = tuple(MF["chest_hub_body"])
YBK = tuple(MF["armpit_y_body"])


def torso_poly():
    return [(-62, z_sh(60) + 8), (-195, z_sh(195)), (-210, z_sh(195) - 30), (-170, -470), (170, -470),
            (210, z_sh(195) - 30), (195, z_sh(195)), (62, z_sh(60) + 8)]


def bb(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


def draw_body(d, P, back=False):
    d.polygon([P(*q) for q in torso_poly()], fill=SKIN, outline=SKIN_D)
    for s in (1, -1):
        d.polygon([P(s * 192, z_sh(195) - 5), P(s * 238, z_sh(195) - 45), P(s * 232, -430), P(s * 200, -430), P(s * 182, -60)],
                  fill=SKIN, outline=SKIN_D)
    d.rectangle(bb(P(-45, 150), P(45, z_sh(60))), fill=SKIN)
    d.ellipse(bb(P(-80, 380), P(80, 135)), fill=SKIN, outline=SKIN_D, width=2)
    if back:
        d.arc(bb(P(-78, 375), P(78, 140)), 180, 360, fill=(90, 70, 50), width=26)


def tri_fill(d, T, proj, P, col):
    for tri in T:
        d.polygon([P(*proj(q)) for q in tri], fill=col)


def poly_fill(d, pts, P, fill, outline=None, width=1):
    d.polygon([P(*q) for q in pts], fill=fill, outline=outline, width=width)


def band(d, p0, p1, P, w=25, col=STRAP):
    (x0, y0), (x1, y1) = P(*p0), P(*p1)
    d.line([(x0, y0), (x1, y1)], fill=col, width=max(2, int(w * P.s)))


# ---------------------------------------------------------------- ① 背中側
def back_view():
    W, H = 820, 1100; s = 1.45
    im = Image.new("RGBA", (W, H), (255, 255, 255, 255)); d = ImageDraw.Draw(im)
    def P(X, Z): return (W / 2 - X * s, 520 - Z * s)
    P.s = s
    draw_body(d, P, back=True)
    tri_fill(d, ST, lambda q: (q[0], q[2]), P, PINK)
    for yk in YOKES:
        poly_fill(d, yk, P, MDF, MDF_D, 2)
    for h in YOKE_H:
        if h[0] == "circle":
            x, y = P(h[1], h[2]); r = max(1.5, h[3] * s); d.ellipse([x - r, y - r, x + r, y + r], fill=(75, 55, 35))
        else:
            xs = [q[0] for q in h[1]]
            d.polygon([P(*q) for q in h[1]], fill=SKIN if (max(xs) - min(xs) > 30) else (60, 45, 30))

    # 右側：縦置き電池BOX×2・開放ESP32-S3・汎用アンプ
    for name, x0, x1, z0, z1 in MF["bays_right_local"]:
        pts = [R2B(x0, z0), R2B(x1, z0), R2B(x1, z1), R2B(x0, z1)]
        col = (30, 30, 30) if "ESP" in name else (110, 55, 145) if "アンプ" in name else (55, 55, 55)
        poly_fill(d, pts, P, col)
        if "電池" in name:
            poly_fill(d, [R2B(x0 + 4, z0 + 5), R2B(x1 - 4, z0 + 5), R2B(x1 - 4, z1 - 5), R2B(x0 + 4, z1 - 5)], P, (45, 130, 65))
        elif "ESP" in name:
            # 下端 USB-C コネクタ表現
            poly_fill(d, [R2B(x0 + 10, z0 - 3), R2B(x1 - 10, z0 - 3), R2B(x1 - 10, z0 + 6), R2B(x0 + 10, z0 + 6)], P, (195, 195, 195))

    # スタイロフォーム「コの字」ブリッジ（半透明水色で透視表示）
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    fin_in, fin_out = MF["styro_feet_local"]
    cap_pts = [R2B(fin_in[1], fin_in[3]), R2B(fin_out[2], fin_out[3]), R2B(fin_out[2], fin_out[4]), R2B(fin_in[1], fin_in[4])]
    poly_fill(dl, cap_pts, P, (130, 205, 235, 75), STYRO_O, 3)
    for _, x0, x1, z0, z1 in MF["styro_feet_local"]:
        poly_fill(dl, [R2B(x0, z0), R2B(x1, z0), R2B(x1, z1), R2B(x0, z1)], P, STYRO_C, STYRO_O, 2)
    im.alpha_composite(lay); d = ImageDraw.Draw(im)

    tri_fill(d, BASE, lambda q: (q[0], q[2]), P, (165, 165, 165))
    tri_fill(d, SHAFT, lambda q: (q[0], q[2]), P, (120, 120, 120))
    tri_fill(d, SERVO, lambda q: (q[0], q[2]), P, (60, 80, 170))
    tri_fill(d, UP, lambda q: (q[0], q[2]), P, RED)

    sx, sz = MF["shoulder_strap_center"]; sa = math.radians(MF["shoulder_strap_angle"])
    t = 0.0
    while sz + t * math.cos(sa) < z_sh(max(60.0, sx + t * math.sin(sa))) + 2:
        t += 1.0
    for side in (1, -1):
        band(d, (side * sx, sz), (side * (sx + t * math.sin(sa)), sz + t * math.cos(sa)), P)
        ua = L2B(*MF["ua_center_local"])
        band(d, (side * ua[0], ua[1]), (side * 205, ua[1] - 8), P)
    for zb in MF["bridge_z"]:
        band(d, (40, zb), (-40, zb), P)

    (tx, tz), (bx, bz) = MF["jacket_slit_body"]["top"], MF["jacket_slit_body"]["bottom"]
    for k in range(0, 20, 2):
        a0, a1 = k / 20, (k + 1) / 20
        d.line([P(tx + (bx - tx) * a0, tz + (bz - tz) * a0), P(tx + (bx - tx) * a1, tz + (bz - tz) * a1)], fill=(230, 120, 0), width=4)

    d.text((16, 12), "① 背中側（コートなし）", font=f_mid, fill="black")
    d.text((16, 46), "右は縦電池＋下向きUSB-C開放＋スタイロ橋", font=f_sm, fill=(60, 60, 60))
    notes = [
        ("「！」（立てた状態／薄赤＝格納）", RED),
        ("ヨーク左右（背骨40mmあけ・スパン拡大）", MDF_D),
        ("縦並び電池BOX×2（上へフタ開放）", (45, 130, 65)),
        ("縦置きESP32-S3（下へUSB-C開放）＋汎用アンプ", (110, 55, 145)),
        ("手持ち25mmスタイロ「コの字」橋（65mm高）", (65, 165, 210)),
        ("レインコート背面の切れ目", (230, 120, 0)),
    ]
    for i, (t_, c) in enumerate(notes):
        d.rectangle([18, 885 + i * 30, 38, 905 + i * 30], fill=c); d.text((46, 882 + i * 30), t_, font=f_sm, fill="black")
    d.text((W - 150, 470), "本人の右 →", font=f_sm, fill="black"); d.text((16, 470), "← 本人の左", font=f_sm, fill="black")
    return im.convert("RGB")


# ---------------------------------------------------------------- ② 正面ハーネス構造（コートなし・3点支持の釣り合い）
def front_harness_view():
    W, H = 820, 1100; s = 1.25
    im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
    def P(X, Z): return (W / 2 + X * s, 470 - Z * s)   # 相手から見る：本人の左(+X)＝画面の右
    P.s = s
    draw_body(d, P)
    tri_fill(d, UP, lambda q: (q[0], q[2]), P, RED)

    # 帯の経路
    sh_L = (72.0, 82.0)
    sh_R = (-72.0, 82.0)
    ua_L = (192.0, -94.0)
    ua_R = (-192.0, -98.0)
    band(d, sh_L, SPK, P)          # ① 左肩 → P7A
    band(d, SPK, HUB, P)           # ①b P7A → P5A
    band(d, SPK, YBK, P)           # ⑤ P7A → P6J（外下へ引いて自立させる支え帯！）
    band(d, YBK, HUB, P)           # ③a P6J → P5A
    band(d, ua_L, YBK, P)          # ③ 左わき → P6J
    band(d, sh_R, HUB, P)          # ② 右肩 → P5A
    band(d, ua_R, HUB, P)          # ④ 右わき → P5A

    # P5A 胸中央リング
    hx, hy = P(*HUB)
    ro5 = MF["speaker"]["ring_od"] / 2 * s; ri5 = 13.0 * s
    d.ellipse([hx - ro5, hy - ro5, hx + ro5, hy + ro5], fill=MDF, outline=MDF_D, width=2)
    d.ellipse([hx - ri5, hy - ri5, hx + ri5, hy + ri5], fill=SKIN, outline=MDF_D)
    d.text((hx - 52, hy + ro5 + 8), "P5A 胸中央ハブ", font=f_sm, fill="black")

    # P6J 左わき Y バックル
    yx, yy = P(*YBK)
    d.ellipse([yx - 32 * s, yy - 32 * s, yx + 32 * s, yy + 32 * s], fill=MDF, outline=MDF_D, width=2)
    d.text((yx - 85, yy + 36 * s), "P6J 左わきY分岐", font=f_sm, fill="black")

    # P7A 左肩スピーカー台座（3耳）
    sx, sy = P(*SPK)
    ro7 = MF["speaker"]["clamp_od"] / 2 * s; ri7 = MF["speaker"]["front_hole"] / 2 * s
    d.ellipse([sx - (ro7 + 12), sy - (ro7 + 12), sx + (ro7 + 12), sy + (ro7 + 12)], fill=MDF, outline=MDF_D, width=2)
    d.ellipse([sx - ri7, sy - ri7, sx + ri7, sy + ri7], fill=(28, 28, 28))
    d.ellipse([sx - ri7 * 0.5, sy - ri7 * 0.5, sx + ri7 * 0.5, sy + ri7 * 0.5], fill=(65, 65, 65))

    # 3方向の張力矢印（緑）
    for ang in (116, 209, 306):
        a = math.radians(ang)
        x0_, y0_ = sx + 42 * math.cos(a), sy - 42 * math.sin(a)
        x1_, y1_ = sx + 78 * math.cos(a), sy - 78 * math.sin(a)
        d.line([(x0_, y0_), (x1_, y1_)], fill=(20, 145, 70), width=4)
        d.ellipse([x1_ - 5, y1_ - 5, x1_ + 5, y1_ + 5], fill=(20, 145, 70))

    d.text((16, 12), "② 正面ハーネス（コートの下の構造）", font=f_mid, fill="black")
    d.text((16, 46), "P7A を 3 方向の帯で引き合い、鎖骨下に自立固定", font=f_sm, fill=(20, 120, 60))
    d.text((16, 980), "・コートとボルト共締めしないため、先に体へしっかり締めてから", font=f_sm, fill="black")
    d.text((16, 1012), "　上からレインコートを羽織るだけで着脱完了（シワ・引きつり無し）", font=f_sm, fill="black")
    d.text((16, 1044), "・体側はフラット面＋スポンジ（鎖骨に当たる蝶ナット突起ゼロ）", font=f_sm, fill="black")
    return im


# ---------------------------------------------------------------- ③ 正面（レインコート着用）
def upper_hull(Pts):
    Pts = sorted(set((round(x, 1), round(z, 1)) for x, z in Pts)); H = []
    for p in Pts:
        while len(H) >= 2 and (H[-1][0] - H[-2][0]) * (p[1] - H[-2][1]) - (H[-1][1] - H[-2][1]) * (p[0] - H[-2][0]) >= 0:
            H.pop()
        H.append(p)
    return H


def front_view():
    W, H = 820, 1100; s = 1.0
    im = Image.new("RGBA", (W, H), (255, 255, 255, 255)); d = ImageDraw.Draw(im)
    def P(X, Z): return (W / 2 + X * s, 470 - Z * s)
    P.s = s
    draw_body(d, P)
    hid = [tuple(q) for q in np.concatenate([BASE, ST])[..., [0, 2]].reshape(-1, 2)]
    hid += [tuple(q) for q in YOKE] + [(-x, z) for x, z in hid]
    pts = [(x, z_sh(x)) for x in np.linspace(60, 205, 40)] + [(-x, z_sh(x)) for x in np.linspace(60, 205, 40)]
    pts += [q for q in hid if 55 <= abs(q[0]) <= 215]
    L = [(x, z + 4) for x, z in upper_hull([p for p in pts if p[0] > 0])]
    R = [(x, z + 4) for x, z in upper_hull([p for p in pts if p[0] < 0])]
    tipL, tipR = max(L), min(R)
    hem = z_sh(60) - 750
    jac = [(-60, z_sh(60) + 12)] + sorted([p for p in R if p[0] < -62], key=lambda p: -p[0]) + \
          [(tipR[0] - 10, tipR[1] - 30), (-252, -420), (-262, hem + 40), (-236, hem), (236, hem), (262, hem + 40), (252, -420),
           (tipL[0] + 10, tipL[1] - 30)] + sorted([p for p in L if p[0] > 62], key=lambda p: -p[0]) + [(60, z_sh(60) + 12)]
    tri_fill(d, UP, lambda q: (q[0], q[2]), P, RED)
    d.polygon([P(*q) for q in jac], fill=JACKET, outline=(25, 45, 75))
    d.line([P(0, z_sh(60) - 10), P(0, hem)], fill=(30, 55, 90), width=3)
    d.polygon([P(-60, z_sh(60) + 12), P(-75, z_sh(60) + 34), P(75, z_sh(60) + 34), P(60, z_sh(60) + 12), P(0, z_sh(60) - 18)], fill=(45, 75, 115))

    # コートの下の左肩スピーカー位置（破線円＋音波アーク）
    sx, sy = P(*SPK)
    for a in range(0, 360, 28):
        d.arc([sx - 24, sy - 24, sx + 24, sy + 24], a, a + 15, fill=(255, 232, 130), width=3)
    for k in range(3):
        r = 40 + k * 18
        d.arc([sx - r, sy - r, sx + r, sy + r], 205, 335, fill=(255, 232, 130), width=3)

    d.text((16, 12), "③ 正面（レインコート着用・相手から見た図）", font=f_mid, fill="black")
    d.text((16, 46), "肩の線は左右対称。コート表面にMDFリング露出なし", font=f_sm, fill=(60, 60, 60))
    d.text((sx - 350, sy - 12), "コート下の左肩SP（小孔または布越し発音）", font=f_sm, fill="white")
    return im.convert("RGB")


# ---------------------------------------------------------------- ④ 横から
def side_view():
    W, H = 820, 1100; s = 1.25
    im = Image.new("RGBA", (W, H), (255, 255, 255, 255)); d = ImageDraw.Draw(im)
    def P(Y, Z): return (280 + Y * s, 500 - Z * s)
    P.s = s
    front_y, back_y = 93 - 210, 93
    body = [(back_y, -470), (back_y, z_sh(150) - 40), (back_y - 30, z_sh(150) + 5), (front_y + 50, z_sh(150) + 5),
            (front_y + 10, z_sh(150) - 40), (front_y, -150), (front_y + 15, -470)]
    yk = [L2B(x, z) for x, z in ((62, -88), (199, -88), (199, 110), (62, 110))]
    pts = [(y, z) for y, z in body] + [(y, z) for y, z in np.concatenate([BASE, ST])[..., [1, 2]].reshape(-1, 2)[::7]]
    pts += [(99 + MF["styro_depth"], z) for z in (-24, 76)]
    pts += [(front_y - 20, SPK[1] + 32), (front_y - 20, SPK[1] - 32)]
    pts = [(y + (4 if y > 0 else -4), z) for y, z in pts if z < z_sh(150) + 40]
    def hull2(Pp):
        Pp = sorted(set(Pp))
        def half(Q):
            Hs = []
            for p in Q:
                while len(Hs) >= 2 and (Hs[-1][0] - Hs[-2][0]) * (p[1] - Hs[-2][1]) - (Hs[-1][1] - Hs[-2][1]) * (p[0] - Hs[-2][0]) <= 0:
                    Hs.pop()
                Hs.append(p)
            return Hs
        lo, hi = half(Pp), half(Pp[::-1])
        return lo[:-1] + hi[:-1]
    jac = hull2(pts + [(front_y - 10, -560), (back_y + 80, -560)])
    d.ellipse(bb(P(-90, 390), P(70, 150)), fill=SKIN, outline=SKIN_D, width=2)
    d.rectangle(bb(P(-40, 160), P(30, z_sh(150))), fill=SKIN)
    d.polygon([P(*q) for q in body], fill=SKIN, outline=SKIN_D)

    d.rectangle(bb(P(93, max(z for _, z in yk)), P(99, min(z for _, z in yk))), fill=MDF_D)
    d.rectangle(bb(P(99, 76 * 0.94 + DZ), P(99 + MF["styro_depth"], -24 * 0.94 + DZ)), outline=(45, 135, 180), width=3)
    tri_fill(d, BASE, lambda q: (q[1], q[2]), P, (165, 165, 165))
    tri_fill(d, ST, lambda q: (q[1], q[2]), P, PINK)
    # 鎖骨下のスピーカー（体側フラット＋コート内側）
    d.rectangle(bb(P(front_y - 18, SPK[1] + 30), P(front_y + 2, SPK[1] - 30)), fill=MDF, outline=MDF_D, width=2)

    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    dl.polygon([P(*q) for q in jac], fill=(52, 84, 128, 115), outline=(25, 45, 75, 255))
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    tri_fill(d, UP, lambda q: (q[1], q[2]), P, RED)
    rmax = REACH * s; ax, az = P(137, L2B(139.4, 88.0)[1])
    d.arc([ax - rmax, az - rmax, ax + rmax, az + rmax], -90, 90, fill=(225, 140, 140), width=2)
    d.text((16, 12), "④ 横から（左＝体の前・コート透視）", font=f_mid, fill="black")
    d.text((16, 46), "鎖骨側フラット、右はスタイロ橋（青枠）で厚み一致", font=f_sm, fill=(60, 60, 60))
    d.text(P(172, -140), "格納した「！」", font=f_sm, fill=(200, 100, 100))
    d.text(P(104, -45), "右スタイロ橋\n（65mm高）", font=f_sm, fill=(35, 115, 160))
    d.text(P(front_y - 95, SPK[1] - 60), "左肩SP（コート内）", font=f_sm, fill=(110, 80, 40))
    return im.convert("RGB")


if __name__ == "__main__":
    ims = [back_view(), front_harness_view(), front_view(), side_view()]
    W = sum(i.width for i in ims) + 50
    out = Image.new("RGB", (W, 1100 + 80), (245, 243, 238))
    ImageDraw.Draw(out).text((20, 20), "P2HACKS 2026 「！」ハーネス v4（3点支持自立スピーカー・スタイロ厚み合わせ・電装開放版）完成イメージ", font=f_big, fill="black")
    x = 10
    for im in ims:
        out.paste(im, (x, 75)); x += im.width + 10
    out.save(HERE / "preview" / "v4_完成イメージ.png")
    print("saved", out.size)

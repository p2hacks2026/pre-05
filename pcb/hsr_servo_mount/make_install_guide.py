"""HSR-5498SG の取り付け手順の図（2 枚）。部品は stl_v1 の組み立て位置の STL と assembly.3mf。
  python -I make_install_guide.py → preview/hsr_取り付け手順_1.png, _2.png
"""
import math
import struct
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
MF3 = HERE.parent / "body_harness_mdf" / "input" / "assembly.3mf"
STL = HERE / "stl_v1"
FONT, FB = "C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/meiryob.ttc"
AY, AZ = 137.0, 88.0
BOLTS = [(117.75, 88.0), (112.0, 98.0), (112.0, 72.0)]   # cad_hsr_mount.py と同じ


def read_stl(p):
    b = Path(p).read_bytes()
    n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("x", "<u2")]))
    return a["v"].reshape(-1, 3, 3).astype(np.float64)


r3 = ET.fromstring(zipfile.ZipFile(MF3).read("3D/3dmodel.model"))
ns = {"m": r3.tag[1:].split("}")[0]}


def obj(i):
    o = [o for o in r3.findall(".//m:object", ns) if o.get("id") == str(i)][0]
    m = o.find("m:mesh", ns)
    v = np.array([[float(a.get(k)) for k in "xyz"] for a in m.find("m:vertices", ns)])
    t = np.array([[int(a.get(k)) for k in ("v1", "v2", "v3")] for a in m.find("m:triangles", ns)])
    return v[t]


def box(x0, x1, y0, y1, z0, z1):
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    out = []
    for a, b, cc, d in f:
        out += [(c[a], c[b], c[cc]), (c[a], c[cc], c[d])]
    return np.array(out)


def cyl(x0, x1, rad, y=AY, z=AZ, n=40):
    out = []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = lambda x, a: (x, y + rad * math.cos(a), z + rad * math.sin(a))
        out += [(p(x0, a0), p(x1, a0), p(x1, a1)), (p(x0, a0), p(x1, a1), p(x0, a1)),
                ((x0, y, z), p(x0, a1), p(x0, a0)), ((x1, y, z), p(x1, a0), p(x1, a1))]
    return np.array(out, float)


def mv(T, dx=0.0, dy=0.0, dz=0.0):
    return T + np.array([dx, dy, dz])


# ---- 部品 ---------------------------------------------------------------------------
BASE07 = obj(14)
P05 = obj(12)
SHAFT = obj(10)
BEAR = np.concatenate([obj(15), obj(16)])
HUB = obj(11)
SERVO = box(11.82, 48.9, AY - 9.965, AY + 9.965, 98.5 - 39.99, 98.5)
HORN = np.concatenate([cyl(48.9, 52.4, 4.5), cyl(52.4, 54.4, 9.95)])
BRACKET = read_stl(STL / "asm_bracket.stl")
PA = read_stl(STL / "asm_partA.stl")
PB = read_stl(STL / "asm_partB.stl")
BOLTSET = np.concatenate([np.concatenate([cyl(60.7, 63.7, 3.8, y, z, 24), cyl(63.7, 81.7, 2.0, y, z, 16),
                                          cyl(76.7, 77.5, 4.5, y, z, 24), cyl(77.5, 80.7, 3.9, y, z, 6)])
                          for y, z in BOLTS])
# 結束バンド（受けの端の 2 つの穴を通り、サーボの底をまたぐ）
oz0, oz1 = 58.16 - 2.5, 98.85 + 2.5
TIE = np.concatenate([box(10.2, 11.6, AY - 1.8, AY + 1.8, oz0 - 1.0, oz1 + 1.0),
                      box(6.6, 11.6, AY - 1.8, AY + 1.8, oz1, oz1 + 1.0),
                      box(6.6, 11.6, AY - 1.8, AY + 1.8, oz0 - 1.0, oz0),
                      box(6.6, 7.6, AY - 1.8, AY + 1.8, oz0 - 1.0, oz1 + 1.0)])

C = {"07": (205, 205, 210), "05": (150, 190, 230), "shaft": (90, 90, 90), "bear": (120, 120, 120),
     "hub": (160, 200, 160), "servo": (50, 50, 55), "horn": (190, 192, 198), "br": (240, 140, 50),
     "A": (60, 170, 90), "B": (170, 90, 200), "bolt": (70, 70, 80), "tie": (250, 215, 0)}


# ---- 描画 ---------------------------------------------------------------------------
def view(d, up=(0, 0, 1)):
    d = np.array(d, float); d /= np.linalg.norm(d)
    f = -d
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return np.array([r, u, d])          # 行: 画面の右, 画面の上, 手前


def render(parts, M, W, H, fit, margin=30):
    """parts: [(三角形, 色, 薄くするか)]。fit: 画面に収める三角形（世界座標）。戻り値は (画像, 3D→画面の関数)"""
    P = np.concatenate([f.reshape(-1, 3) for f in fit]) @ M.T
    lo, hi = P[:, :2].min(0), P[:, :2].max(0)
    S = min((W - 2 * margin) / (hi[0] - lo[0]), (H - 2 * margin) / (hi[1] - lo[1]))
    cx, cy = (lo + hi) / 2
    proj = lambda p: (W / 2 + (np.asarray(p, float) @ M[0] - cx) * S, H / 2 - (np.asarray(p, float) @ M[1] - cy) * S)
    L = np.array([0.35, 0.6, 0.72]); L /= np.linalg.norm(L)
    polys = []
    for part in parts:
        T, col, faded = part[:3]
        top = len(part) > 3 and part[3]
        Q = T @ M.T
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
        shade = 0.5 + 0.5 * np.abs((n @ M.T) @ L)
        for i in range(len(Q)):
            c = np.array(col) * shade[i]
            if faded:
                c = c * 0.35 + 255 * 0.65
            uv = [(W / 2 + (q[0] - cx) * S, H / 2 - (q[1] - cy) * S) for q in Q[i]]
            polys.append((Q[i, :, 2].mean() + (1e6 if top else 0), uv, tuple(int(v) for v in c)))
    polys.sort(key=lambda p: p[0])
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    for _, uv, col in polys:
        d.polygon(uv, fill=col)
    return im, proj, d


def arrow(d, p0, p1, col=(220, 30, 30), w=5):
    d.line([p0, p1], fill=col, width=w)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    h = 18
    d.polygon([p1, (p1[0] - h * math.cos(a - 0.45), p1[1] - h * math.sin(a - 0.45)),
               (p1[0] - h * math.cos(a + 0.45), p1[1] - h * math.sin(a + 0.45))], fill=col)


def label(d, pt, text, off, F, col=(200, 20, 20)):
    tx, ty = pt[0] + off[0], pt[1] + off[1]
    d.line([pt, (tx, ty)], fill=col, width=2)
    d.ellipse([pt[0] - 4, pt[1] - 4, pt[0] + 4, pt[1] + 4], fill=col)
    bb = d.multiline_textbbox((tx, ty), text, font=F)
    dx = -(bb[2] - bb[0]) - 6 if off[0] < 0 else 6
    d.rectangle([tx + dx - 4, ty - 4, tx + dx + bb[2] - bb[0] + 4, ty + bb[3] - bb[1] + 8], fill="white", outline=col)
    d.multiline_text((tx + dx, ty), text, font=F, fill=col)


FT = ImageFont.truetype(FB, 34)
FH = ImageFont.truetype(FB, 26)
FS = ImageFont.truetype(FONT, 19)
FL = ImageFont.truetype(FB, 18)
PW, PH, IH = 900, 700, 470          # パネルの幅・高さ・図の高さ


def panel(page, col, row, title, notes, im):
    x0, y0 = 30 + col * (PW + 30), 110 + row * (PH + 20)
    d = ImageDraw.Draw(page)
    d.rounded_rectangle([x0, y0, x0 + PW, y0 + PH], radius=14, outline=(150, 150, 150), width=2)
    d.text((x0 + 18, y0 + 12), title, font=FH, fill="black")
    page.paste(im, (x0 + 10, y0 + 52))
    y = y0 + 52 + IH + 10
    for line in notes:
        d.text((x0 + 22, y), line, font=FS, fill=(40, 40, 40))
        y += 28


def legend(page, y):
    d = ImageDraw.Draw(page)
    x = 40
    for name, key in [("07 土台", "07"), ("05", "05"), ("受け", "br"), ("連結A", "A"), ("連結B", "B"),
                      ("HSR-5498SG", "servo"), ("アルミのホーン", "horn"), ("M4 ボルト", "bolt")]:
        d.rectangle([x, y, x + 22, y + 22], fill=C[key], outline="black")
        d.text((x + 28, y - 1), name, font=FS, fill="black")
        x += 28 + d.textlength(name, font=FS) + 30


def new_page(title, sub):
    page = Image.new("RGB", (1890, 110 + 2 * (PH + 20) + 50), "white")
    d = ImageDraw.Draw(page)
    d.text((30, 18), title, font=FT, fill="black")
    d.text((30, 66), sub, font=FS, fill=(90, 90, 90))
    return page


W, H = PW - 20, IH
OUT = HERE / "preview"

# =========================================================================== 1 枚目
page = new_page("HSR-5498SG の取り付け手順 1/2 — 準備と、受けを壁に留める",
                "図は 3D データから描いたもの。色: 橙＝受け、緑＝連結A、紫＝連結B、青＝今の 05、灰＝07 土台。薄い色はその手順で触らない部品。")

# ① はめあい
M = view((0.35, 1.0, 0.55))
A1, B1 = PA, mv(PB, dx=28)
im, pj, d = render([(A1, C["A"], False), (B1, C["B"], False)], M, W, H, [A1, B1], margin=70)
arrow(d, pj((86, AY, AZ + 14)), pj((101, AY, AZ + 14)))
label(d, pj((75, AY + 3.75, AZ + 3.75)), "四角い軸 7.5 角", (40, -130), FL)
label(d, pj((105.5, AY + 8, AZ)), "受け口 7.9 角（この奥）", (-40, -150), FL)
label(d, pj((58, AY + 10, AZ - 3)), "ホーンに当てる面", (-60, 120), FL)
panel(page, 0, 0, "① サポートを取り、はめあいを確かめる",
      ["・受けの中（ホーンが回る丸い所 φ23・四角い軸の穴）のサポートを残さず取る。",
       "・連結A の四角い軸を連結B の受け口に差してみる（すき間は片側 0.2mm）。",
       "  きつければ軸をやすりで少し削る。ガタガタなら接着の時に薄くテープを巻く。"], im)

# ② 05 の位置
M = view((0, 0, 1), up=(0, 1, 0))
parts = [(BASE07, C["07"], True), (SHAFT, C["shaft"], True), (BEAR, C["bear"], True), (HUB, C["hub"], True),
         (P05, C["05"], False), (PB, C["B"], False)]
im, pj, d = render(parts, M, W, H, [box(55, 115, 95, 165, 0, 1)], margin=20)
yl = 104
d.line([pj((76.7, yl, 120)), pj((76.7, 118, 120))], fill=(200, 20, 20), width=2)
d.line([pj((87.4, yl, 120)), pj((87.4, 118, 120))], fill=(200, 20, 20), width=2)
arrow(d, pj((82, yl, 120)), pj((76.7, yl, 120)), w=3)
arrow(d, pj((82, yl, 120)), pj((87.4, yl, 120)), w=3)
d.text((pj((82, yl, 120))[0] - 60, pj((82, yl, 120))[1] + 8), "10.7mm", font=FH, fill=(200, 20, 20))
label(d, pj((73.2, 150, 120)), "07 の壁", (-20, 40), FL)
label(d, pj((93, 155, 120)), "05（青）", (60, 30), FL)
label(d, pj((85.9, 125, 120)), "ここに連結B（紫）が入る", (150, 70), FL)
panel(page, 1, 0, "② 05 を軸ごと、壁から 10.7mm 離せるか確かめる（上から見た図）",
      ["・今は SG92R の耳を壁の外に当てて組んであり、05 が壁にほぼ接している。",
       "・壁と 05 の間に連結B（厚さ 9.9mm）が入るので、10.7mm のすき間が要る。",
       "・離せなければ、ここで止めて写真を送る（連結B を作り直す）。"], im)

# ③ 穴の印
M = view((-1, 0, 0))
parts = [(BASE07, C["07"], False), (BRACKET, C["br"], False)]
im, pj, d = render(parts, M, W, H, [box(60, 70, 96, 160, 45, 112)], margin=20)
for (y, z), txt, off in zip(BOLTS, ["穴1: 今ある φ2 の穴\n→ φ4.3 に広げる", "穴2: 新しく φ4.3", "穴3: 新しく φ4.3"],
                            [(-60, -110), (130, -50), (130, 40)]):
    p = pj((60, y, z))
    d.ellipse([p[0] - 16, p[1] - 16, p[0] + 16, p[1] + 16], outline=(200, 20, 20), width=4)
    label(d, (p[0] + 16, p[1]), txt, off, FL)
label(d, pj((40, AY, 80)), "受けの筒（サーボが入る）", (-120, 150), FL)
panel(page, 0, 1, "③ 受けを壁の外側に当てて、3 つの穴に印を付ける（首の側から見た図）",
      ["・穴1 は SG90 用にあいている φ2 の穴と重なる。受けの穴から壁に印を付ける。",
       "・受けを外してから、壁だけに φ2 の下穴 → φ4.3 であける（受けを当てたままだと",
       "  ドリルのチャックが受けの筒に当たる）。ドリルがハーネスに当たるなら、07 を",
       "  ヨークから外してからあける。"], im)

# ④ M4 で留める
M = view((0, -1, 0))
parts = [(BASE07, C["07"], True), (P05, C["05"], True), (SHAFT, C["shaft"], True), (PB, C["B"], True),
         (BRACKET, C["br"], False), (BOLTSET, C["bolt"], False, True)]
im, pj, d = render(parts, M, W, H, [box(0, 100, 99, 160, 40, 118)], margin=60)
label(d, pj((73.2, 99, 106)), "07 の壁", (120, -30), FL)
label(d, pj((61.5, 112, 98 + 3.8)), "ボルトの頭は受けの側", (-160, -50), FL)
label(d, pj((79, 112, 72 - 3.9)), "ワッシャーとナットは\n壁の内側（05 の側）", (-240, 70), FL)
panel(page, 1, 1, "④ 受けを M4 で 3 本留める（背中の側から透かして見た図）",
      ["・ボルトは 18mm 以上（受け 6mm＋壁 7mm＋ワッシャー・ナット）。",
       "・頭は受けの側、ワッシャーとナットは壁の内側。ナットは 05 に当たらない位置。",
       "・ドライバーは軸が 6cm 以上のもの（受けの筒をよけるため）。"], im)
legend(page, page.height - 42)
page.save(OUT / "hsr_取り付け手順_1.png")

# =========================================================================== 2 枚目
page = new_page("HSR-5498SG の取り付け手順 2/2 — 連結を貼って、サーボを差し込む",
                "連結を貼る時の基準は「しまう位置」＝ 2100µs（「！」が真下に垂れる）。ESP32 には HSR 版を書き込んでおく（起動すると 2100 で止まる）。")

# ⑤ 連結B を 05 に貼る
M = view((-1.0, 0.85, 0.5))
Bx = mv(PB, dx=-26)
parts = [(SHAFT, C["shaft"], True), (HUB, C["hub"], True), (P05, C["05"], False), (Bx, C["B"], False)]
im, pj, d = render(parts, M, W, H, [P05, Bx], margin=60)
arrow(d, pj((62, AY, AZ + 22)), pj((80, AY, AZ + 22)))
label(d, pj((58.4, AY + 9.9, AZ + 9.9)), "穴 4 つを 05 の穴に合わせる", (-60, -120), FL)
label(d, pj((51.5, AY, AZ - 4)), "四角の辺を「！」の棒と\n平行・直角に", (-160, 40), FL)
panel(page, 0, 0, "⑤ 連結B を 05 に貼る（瞬間接着剤）",
      ["・「！」を真下に垂らした状態で貼る。",
       "・受け口の四角の辺が「！」の棒と平行・直角になる向きにする。",
       "・穴 4 つを 05 の穴に合わせると、真ん中に合わせやすい。"], im)

# ⑥ 連結A をホーンに貼る
M = view((1.0, 0.8, 0.5))
Ax = mv(PA, dx=26)
parts = [(SERVO, C["servo"], False), (HORN, C["horn"], False), (Ax, C["A"], False)]
im, pj, d = render(parts, M, W, H, [SERVO, Ax], margin=50)
arrow(d, pj((86, AY, AZ - 20)), pj((64, AY, AZ - 20)))
label(d, pj((88.9, AY + 7.4, AZ)), "M2 の穴をホーンの穴に合わせる", (-20, -130), FL)
label(d, pj((109, AY, AZ + 3.75)), "四角い軸の辺を\nサーボの箱の辺と平行に", (40, -230), FL)
label(d, pj((30, AY + 9.97, 70)), "電源を入れて 2100（しまう位置）で止めたまま", (-60, 110), FL)
panel(page, 1, 0, "⑥ 連結A をアルミのホーンに貼る（瞬間接着剤）",
      ["・サーボに電源を入れ、しまう位置（2100µs）で止めたまま貼る。",
       "・四角い軸の辺をサーボの箱の辺と平行に。M2 の穴をホーンの穴に合わせると中心が出る。",
       "・固まるまで待つ。"], im)

# ⑦ 差し込む
M = view((-1.0, 0.75, 0.55))
dx = -55
parts = [(BASE07, C["07"], True), (P05, C["05"], True), (SHAFT, C["shaft"], True), (PB, C["B"], True),
         (BRACKET, C["br"], False), (BOLTSET, C["bolt"], True),
         (mv(SERVO, dx=dx), C["servo"], False), (mv(HORN, dx=dx), C["horn"], False), (mv(PA, dx=dx), C["A"], False)]
im, pj, d = render(parts, M, W, H, [box(-45, 95, 100, 160, 50, 110)], margin=20)
arrow(d, pj((-30, AY, 112)), pj((5, AY, 112)))
label(d, pj((83 + dx, AY, AZ + 3.75)), "四角い軸が壁の窓を通って\n連結B に入る", (60, -140), FL)
panel(page, 0, 1, "⑦ サーボを受けに差し込む",
      ["・電源を入れたまま（2100）、「！」を真下に垂らして差し込む。",
       "・四角が合わずに入らなければ、「！」を手で少し回して合わせる。",
       "・サーボの上の面が受けの段に当たるまで押し込む。"], im)

# ⑧ 結束バンド・試す
M = view((-1.0, 0.45, 0.4))
parts = [(BASE07, C["07"], True), (BRACKET, C["br"], False), (SERVO, C["servo"], False),
         (TIE, C["tie"], False), (BOLTSET, C["bolt"], True)]
im, pj, d = render(parts, M, W, H, [box(0, 75, 100, 160, 50, 110)], margin=20)
label(d, pj((7.1, AY, oz1 + 1)), "結束バンド：受けの端の穴 2 つに通し、\nサーボの底をまたいで締める", (60, -120), FL)
panel(page, 1, 1, "⑧ 結束バンドで留めて、動かしてみる",
      ["・受けの端の 2 つの穴に結束バンドを通し、サーボの底をまたいで締める。",
       "・ボタンで「！」が背中から離れる側を回って立つか確かめる。",
       "・真下・真上からのずれは、hsr_test で微調整して値を AI に渡す。"], im)
legend(page, page.height - 42)
page.save(OUT / "hsr_取り付け手順_2.png")
print("saved")

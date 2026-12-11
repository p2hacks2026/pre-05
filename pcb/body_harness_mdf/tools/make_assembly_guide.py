"""v4 の組み立て手順（図入り）を作る。python -I tools/make_assembly_guide.py
出力: preview/v4_組み立て手順_1〜3.png と preview/v4_組み立て手順.pdf
帯の長さは STRAPS の表（体: 胸囲 80cm の胴をだ円 横 280・前後 228mm、肩の上の越え 130mm、
両端を 2 連スリットに通して折り返す分 各 7cm を含む）。
"""
import importlib.util
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("concept", HERE / "make_concept.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
MF = C.MF
FONT = "C:/Windows/Fonts/meiryo.ttc"
FONTB = "C:/Windows/Fonts/meiryob.ttc"
F = {k: ImageFont.truetype(FONT, v) for k, v in dict(s=19, m=22, l=26).items()}
FB = {k: ImageFont.truetype(FONTB, v) for k, v in dict(s=20, m=24, l=30, xl=38).items()}
MDF, MDF_D = C.MDF, C.MDF_D
STRAP = (40, 40, 40)
ACC = (200, 60, 20)
BLUE = (40, 80, 190)
GRAY = (90, 90, 90)

# ---------------------------------------------------------------- 帯の切る長さ（cm）
STRAPS = [
    ("①", "左肩", "ヨーク左の上（点1）→ 左肩の上 → 肩スピーカー台座 P7A の上の耳（点1）", 40),
    ("①b", "左肩→胸", "P7A の内下の耳（点1）→ 胸の中央のリング P5A（点1）", 18),
    ("②", "右肩", "ヨーク右の上（点2）→ 右肩の上 → P5A（点2）", 45),
    ("③", "左わき", "ヨーク左の下（点3）→ 左わきの下 → 左わきの分岐 P6J（点3）", 30),
    ("③a", "左わき→胸", "P6J（点3）→ P5A（点3）", 28),
    ("④", "右わき", "ヨーク右の下（点4）→ 右わきの下 → P5A（点4）", 40),
    ("⑤", "肩スピーカーの支え", "P7A の外下の耳（点5）→ P6J（点5）", 20),
    ("つなぎ上", "背骨の上", "ヨーク左右の上側の縦 2 連スリットどうし", 20),
    ("つなぎ下", "背骨の下", "ヨーク左右の下側の縦 2 連スリットどうし", 20),
]
PACKS = [["②", "①", "④", "⑤"], ["③", "③a", "①b", "つなぎ上", "つなぎ下"]]
LEN = {s[0]: s[3] for s in STRAPS}


# ---------------------------------------------------------------- 描画の道具
class View:
    """体座標 (X, Z) → 画面。back=True で背中側から見る（本人の左が画面の左）。"""
    def __init__(self, ox, oz, s, back=False):
        self.ox, self.oz, self.s, self.back = ox, oz, s, back
    def __call__(self, X, Z):
        return (self.ox + (-X if self.back else X) * self.s, self.oz - Z * self.s)


def rot(pts, ang, cx=0.0, cz=0.0):
    a = math.radians(ang)
    return [(cx + x * math.cos(a) - z * math.sin(a), cz + x * math.sin(a) + z * math.cos(a)) for x, z in pts]


def placed(ang, cx, cz):
    return lambda q: rot([q], ang, cx, cz)[0]


def draw_shape(d, sh, V, tf, fill=None, outline=None, width=1):
    if sh[0] == "circle":
        _, x, z, r = sh
        px, py = V(*tf((x, z))); rr = r * V.s
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=fill, outline=outline, width=width)
    else:
        d.polygon([V(*tf(q)) for q in sh[1]], fill=fill, outline=outline, width=width)


def draw_part(d, pid, V, tf=lambda p: p, fill=MDF, outline=MDF_D, hole=(255, 255, 255), eng=False, width=2):
    p = MF["parts"][pid]
    d.polygon([V(*tf(q)) for q in p["outer_local"]], fill=fill, outline=outline, width=width)
    for h in p["holes_local"]:
        draw_shape(d, h, V, tf, fill=hole, outline=outline)
    if eng:
        for e in p["engrave_local"]:
            if e[0] == "poly":
                pts = [V(*tf(q)) for q in e[1]]
                d.line(pts + ([pts[0]] if e[2] else []), fill=BLUE, width=2)
            else:
                px, py = V(*tf((e[1], e[2])))
                d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=BLUE)


def tag(d, xy, text, font, fg=(255, 255, 255), bg=ACC):
    tw = d.textlength(text, font=font); th = font.size
    x, y = xy[0] - tw / 2, xy[1] - th / 2 - 2
    d.rounded_rectangle([x - 6, y - 3, x + tw + 6, y + th + 7], 6, fill=bg)
    d.text((x, y), text, font=font, fill=fg)


def label(d, xy, text, font=None, box=True):
    """白地のラベル。"""
    font = font or F["s"]
    tw = d.textlength(text, font=font)
    x, y = xy
    if box:
        d.rounded_rectangle([x - 5, y - 3, x + tw + 5, y + font.size + 8], 5, fill=(255, 255, 255), outline=(190, 190, 190))
    d.text((x, y), text, font=font, fill="black")


def band(d, a, b, V, w=25.0, col=STRAP, lab=None):
    (x0, y0), (x1, y1) = V(*a), V(*b)
    d.line([(x0, y0), (x1, y1)], fill=col, width=max(3, int(w * V.s)))
    if lab:
        tag(d, ((x0 + x1) / 2, (y0 + y1) / 2), lab, FB["s"])


def text_block(d, x, y, lines, w, font=None, gap=7, col=(20, 20, 20), bg=False):
    """自動改行つきの段落（行頭の記号の後ろはぶら下げ）。bg=True で白地を敷く。"""
    font = font or F["m"]
    rows = []
    for ln in lines:
        cur, first = "", True
        for ch in ln:
            if d.textlength(cur + ch, font=font) > w - (0 if first else 30):
                rows.append((cur, first)); cur, first = "", False
            cur += ch
        rows.append((cur, first)); rows.append(("", None))
    if bg:
        h = sum((font.size + gap) if f is not None else 4 for _, f in rows)
        d.rounded_rectangle([x - 12, y - 10, x + w + 12, y + h + 8], 8, fill=(255, 255, 255), outline=(200, 195, 185))
    for t, first in rows:
        if first is None:
            y += 4; continue
        d.text((x + (0 if first else 30), y), t, font=font, fill=col)
        y += font.size + gap
    return y


PW, PH = 1190, 830


def panel(num, title):
    im = Image.new("RGB", (PW, PH), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, PW - 1, PH - 1], outline=(200, 195, 185), width=2)
    return im, d


def header(d, num, title):
    d.rectangle([0, 0, PW, 54], fill=(52, 84, 128))
    if num:
        d.ellipse([12, 8, 50, 46], fill=(255, 255, 255))
        tw = d.textlength(str(num), font=FB["m"])
        d.text((31 - tw / 2, 11), str(num), font=FB["m"], fill=(52, 84, 128))
    d.text((62 if num else 16, 10), title, font=FB["m"], fill="white")


def front_nodes():
    """前から見た時の部品の位置（P6J は帯⑤の分だけ P7A から離れた所）。"""
    p7 = tuple(MF["speaker_mount_body"]); hub = tuple(MF["chest_hub_body"])
    a = math.radians(306); r = 100 + 20
    p6 = (p7[0] + r * math.cos(a), p7[1] + r * math.sin(a))
    rot6 = math.degrees(math.atan2(p7[1] - p6[1], p7[0] - p6[0])) - 118
    return p7, hub, p6, rot6


def ear(center, ang_part, ang_ear, r):
    a = math.radians(ang_part + ang_ear)
    return (center[0] + r * math.cos(a), center[1] + r * math.sin(a))


def front_harness(d, V, labels=True, hi=None):
    p7, hub, p6, rot6 = front_nodes()
    sh_l, sh_r = (70.0, C.z_sh(70) - 4), (-70.0, C.z_sh(70) - 4)
    segs = [("①", sh_l, ear(p7, 0, 116, 40)), ("①b", ear(p7, 0, 209, 40), ear(hub, 0, 38, 42)),
            ("②", sh_r, ear(hub, 0, 118, 42)), ("⑤", ear(p7, 0, 306, 40), ear(p6, rot6, 118, 34)),
            ("③a", ear(p6, rot6, 182, 34), ear(hub, 0, 352, 42)), ("③", ear(p6, rot6, 318, 34), (210, p6[1] - 70)),
            ("④", ear(hub, 0, 193, 42), (-210, -110))]
    for n, a, b in segs:
        band(d, a, b, V, col=(ACC if hi == n else STRAP), lab=(n if labels else None))
    draw_part(d, "P5A", V, tf=placed(0, *hub), eng=labels)
    draw_part(d, "P7A", V, tf=placed(0, *p7), eng=labels)
    draw_part(d, "P6J", V, tf=placed(rot6, *p6), eng=labels)
    return p7, hub, p6


# ---------------------------------------------------------------- 各パネル
def p_parts():
    im, d = panel(0, "")
    items = [("P1L", "ヨーク左", (150, 250), 0.85, True), ("P1R", "ヨーク右", (410, 250), 0.85, True),
             ("P5A", "胸の中央のリング", (650, 175), 1.05, False), ("P7A", "肩スピーカー台座", (850, 175), 1.05, False),
             ("P6J", "左わきの分岐", (1060, 175), 1.05, False), ("P7B", "スピーカー胴枠", (650, 400), 1.05, False),
             ("P7C", "スピーカー押さえ", (850, 400), 1.05, False), ("P0", "テストゲージ", (1060, 400), 1.6, False)]
    for pid, name, (cx, cy), s, body in items:
        pts = np.array(MF["parts"][pid]["outer_local"])
        mx, mz = (pts[:, 0].min() + pts[:, 0].max()) / 2, (pts[:, 1].min() + pts[:, 1].max()) / 2
        V = View(cx, cy, s, back=body)
        draw_part(d, pid, V, tf=lambda q, mx=mx, mz=mz: (q[0] - mx, q[1] - mz), eng=True)
        bottom = cy + (mz - pts[:, 1].min()) * s + 10
        for i, t in enumerate((pid, name)):
            tw = d.textlength(t, font=FB["s"] if i == 0 else F["s"])
            d.text((cx - tw / 2, bottom + i * 26), t, font=FB["s"] if i == 0 else F["s"], fill="black")
    text_block(d, 30, 580, [
        "・ヨーク左右は「刻印のある面」が背中から離れる面（07 土台や電池を付ける面）。刻印のない面が体側。",
        "・青い線と点は刻印。点の数が帯の番号（点1＝帯①、点2＝②…点5＝⑤）。",
        "・塗装するなら組み立ての前に。刻印が隠れないよう薄く塗るか、先に鉛筆で位置を写しておく。",
        "・帯（PP テープ）の切り口は、ライターで一瞬あぶるとほつれない。",
    ], PW - 60, font=F["s"])
    header(d, 0, "部品の確認（MDF 8 点。P0 はテスト用で組み込まない）")
    return im


def p_base():
    im, d = panel(1, "")
    V = View(330, 360, 1.5, back=True)
    draw_part(d, "P1L", V, eng=True)
    C.tri_fill(d, C.BASE, lambda q: (q[0], q[2]), V, (178, 178, 178))
    for i, (x, z) in enumerate(MF["m4_holes_body"]):
        px, py = V(x, z)
        d.ellipse([px - 10, py - 10, px + 10, py + 10], outline=ACC, width=4)
        tag(d, (px + 28, py - 22), "ABCD"[i], FB["m"])
    label(d, (40, 610), "背中側から見た図（左＝肩先側、右＝背骨側）", F["s"], box=False)
    # 断面の図（ねじの重なり）
    ox, oy, sc = 700, 165, 11
    layers = [("ナット", 3.2, (120, 120, 120), 90), ("ワッシャー", 0.8, (160, 160, 160), 120),
              ("07 土台の板 8mm", 8, (190, 190, 190), 170), ("ヨーク MDF 6mm", 6, MDF, 170),
              ("ねじ頭（トラス）", 2.6, (90, 90, 90), 120), ("スポンジ（体側）", 4, (250, 215, 110), 170)]
    y = oy
    for name, t, col, w in layers:
        h = t * sc
        d.rectangle([ox + 85 - w / 2, y, ox + 85 + w / 2, y + h], fill=col, outline=(80, 80, 80))
        d.text((ox + 200, y + h / 2 - 12), name, font=F["s"], fill="black")
        y += h
    d.rectangle([ox + 85 - 11, oy - 30, ox + 85 + 11, y - 6.6 * sc], fill=(110, 110, 110))
    d.text((ox - 10, oy - 70), "断面（ねじは体側から差す）", font=FB["s"], fill="black")
    d.line([(ox + 10, y + 16), (ox + 10, oy - 20)], fill=ACC, width=4)
    d.polygon([(ox + 2, oy - 6), (ox + 10, oy - 26), (ox + 18, oy - 6)], fill=ACC)
    text_block(d, 690, 500, [
        "1. 空の 07 土台（サーボ・軸・「！」はまだ付けない）を、刻印の外形線に合わせて置く。",
        "2. M4×20 トラス小ねじ 4 本を体側から通し、土台の内側でワッシャー＋ナットで締める。",
        "・穴 B（右上）の真上にはあとでサーボが来る。必ずサーボより先に締める。",
        "・穴 D（左上）は土台の壁が近い。ワッシャーが入らなければナットだけでよい。",
        "・M4×25 はサーボに当たるので使わない。",
    ], 480, font=F["s"])
    header(d, 1, "07 土台をヨーク左に留める（サーボを付ける前に）")
    return im


def p_mech():
    im, d = panel(2, "")
    V = View(340, 470, 1.0, back=True)
    draw_part(d, "P1L", V)
    C.tri_fill(d, C.ST, lambda q: (q[0], q[2]), V, (245, 195, 195))
    C.tri_fill(d, C.BASE, lambda q: (q[0], q[2]), V, (178, 178, 178))
    C.tri_fill(d, C.SHAFT, lambda q: (q[0], q[2]), V, (110, 110, 110))
    C.tri_fill(d, C.SERVO, lambda q: (q[0], q[2]), V, (60, 80, 170))
    C.tri_fill(d, C.UP, lambda q: (q[0], q[2]), V, (210, 35, 35))
    label(d, (40, 770), "濃い赤＝立てた「！」、うすい赤＝格納（下に垂れた）位置", F["s"], box=False)
    text_block(d, 660, 90, [
        "1. SG90・軸・ハブ・「！」を、3MF「組み立て_ランタンと機構」のとおりに組む。",
        "2. 「！」の軸はアルミ棒。長いほうから試し、重くて上がりにくければ少しずつ短く切る。",
        "3. ヨークを手で持って「！」を振り、背中側（ヨークの外）へ 180° 回って下に垂れることを確かめる。",
        "・振る時は周りに人がいない所で。動きはゆっくりに（担当の方へ）。",
    ], 500, font=F["s"])
    header(d, 2, "機構を組む（3MF のとおり）")
    return im


def ladder_inset(d, ox, oy):
    """2 連スリットの通し方（断面・左が引っぱる側）。"""
    sc = 9.0
    t, sw, bar = 6 * sc, 4 * sc, 6 * sc
    x0 = ox
    xA0 = x0 + 150; xA1 = xA0 + sw; xB0 = xA1 + bar; xB1 = xB0 + sw
    d.rectangle([x0, oy, xA0, oy + t], fill=MDF, outline=MDF_D, width=2)
    d.rectangle([xA1, oy, xB0, oy + t], fill=MDF, outline=MDF_D, width=2)
    d.rectangle([xB1, oy, xB1 + 120, oy + t], fill=MDF, outline=MDF_D, width=2)
    cA, cB = (xA0 + xA1) / 2, (xB0 + xB1) / 2
    lw = 9
    load = [(x0 - 40, oy - 30), (cA - 6, oy - 30), (cA - 6, oy + t + 16), (cB + 6, oy + t + 16), (cB + 6, oy - 14)]
    tail = [(cB + 6, oy - 14), (cA + 2, oy - 12), (x0 + 30, oy - 12)]
    d.line(load, fill=STRAP, width=lw, joint="curve")
    d.line(tail, fill=(120, 120, 120), width=lw, joint="curve")
    d.polygon([(x0 - 52, oy - 30), (x0 - 30, oy - 42), (x0 - 30, oy - 18)], fill=STRAP)
    d.text((x0 - 50, oy - 82), "← 引っぱる側", font=F["s"], fill=ACC)
    tag(d, (cA, oy + t + 50), "A", FB["m"]); tag(d, (cB, oy + t + 50), "B", FB["m"])
    d.text((x0 + 10, oy + t + 10), "板（上が表）", font=F["s"], fill="black")
    d.text((x0 + 10, oy - 70 + 0), "", font=F["s"])
    d.line([(x0 + 60, oy - 12), (x0 + 60, oy + t + 70)], fill=GRAY, width=1)
    d.text((x0 + 20, oy + t + 74), "灰色＝折り返した端（帯と板の間に挟む）", font=F["s"], fill=GRAY)
    return ["(a) 引っぱる側から来た帯を、近いスリット A から裏へ通す。",
            "(b) 裏で棒の下をくぐらせ、遠いスリット B から表へ出す。",
            "(c) 端を折り返し、表の帯と板の間に挟む。引っぱるほど締まる。ゆるめる時は端を持ち上げる。"]


def p_join():
    im, d = panel(3, "")
    V = View(300, 330, 1.05, back=True)
    for k in ("P1L", "P1R"):
        draw_part(d, k, V)
    for zb in MF["bridge_z"]:
        band(d, (40, zb), (-40, zb), V)
    a, b = V(20, 75), V(-20, 75)
    d.line([a, b], fill=ACC, width=3)
    tag(d, ((a[0] + b[0]) / 2, a[1] - 28), "40mm", FB["m"])
    label(d, (30, 590), "背中側から見た図（左＝本人の左）", F["s"], box=False)
    d.text((640, 80), "2 連スリットの通し方（断面）", font=FB["s"], fill="black")
    lines = ladder_inset(d, 700, 190)
    y = text_block(d, 30, 640, [
        "1. ヨーク左右を、刻印のある面を上にして並べる（背骨の上は 40mm）。",
        "2. つなぎの帯（各 20cm）を、上下の縦 2 連スリットに右図の通し方でつなぐ。",
    ], 560, font=F["s"])
    text_block(d, 640, 420, lines, 520, font=F["s"])
    header(d, 3, "ヨーク左右をつなぐ（背骨の上は 40mm あける）")
    return im


def p_sponge():
    im, d = panel(4, "")
    V = View(310, 330, 1.05, back=False)
    for k in ("P1L", "P1R"):
        draw_part(d, k, V)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    for k in ("P1L", "P1R"):
        dl.polygon([V(*q) for q in MF["parts"][k]["outer_local"]], fill=(250, 205, 80, 140))
    im.paste(Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB"))
    d = ImageDraw.Draw(im)
    for x, z in MF["m4_holes_body"]:
        px, py = V(x, z)
        d.ellipse([px - 8, py - 8, px + 8, py + 8], fill=(90, 90, 90))
    label(d, (30, 600), "体側から見た図（右＝本人の左）。黄色＝スポンジ、灰色の丸＝ねじ頭", F["s"], box=False)
    text_block(d, 640, 100, [
        "1. ヨーク左右の体側の面に、厚さ 3〜5mm の粘着スポンジを貼る。ねじ頭 4 つの上も覆う。",
        "2. 帯のスリットと結束の穴はふさがない（貼ってからカッターで切り抜く）。",
        "3. 肩スピーカーの押さえ P7C の体側にも貼る（手順 8）。",
    ], 510, font=F["s"])
    header(d, 4, "体側にスポンジを貼る")
    return im


def p_elec():
    im, d = panel(5, "")
    V = View(430, 300, 1.7, back=True)
    draw_part(d, "P1R", V, eng=True)
    R2B = C.R2B
    def box(x0, x1, z0, z1, col):
        d.polygon([V(*R2B(x, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))], fill=col, outline=(20, 20, 20))
    bays = {b[0]: b[1:] for b in MF["bays_right_local"]}
    for name in ("電池BOX①", "電池BOX②"):
        x0, x1, z0, z1 = bays[name]
        box(x0, x1, z0, z1, (60, 60, 60))
        box(x0 + 4, x1 - 4, z0 + 4, (z0 + z1) / 2 - 1, (40, 140, 70)); box(x0 + 4, x1 - 4, (z0 + z1) / 2 + 1, z1 - 4, (40, 140, 70))
    x0, x1, z0, z1 = bays["ESP32-S3"]
    box(x0, x1, z0, z1, (25, 25, 25)); box(x0 + 6, x1 - 6, z1 - 26, z1 - 4, (180, 180, 180)); box(x0 + 10, x1 - 10, z0 - 10, z0 + 2, (150, 150, 150))
    x0, x1, z0, z1 = bays["アンプ汎用"]
    box(x0 + 2, x1 - 2, z0 + 8, z1 - 8, (100, 50, 150))
    # 配線
    servo = [V(*R2B(118, -40)), V(-31, -48), V(-31, -18), V(30, -18)]
    d.line(servo, fill=(230, 120, 0), width=6)
    d.polygon([(servo[-1][0] - 16, servo[-1][1]), (servo[-1][0], servo[-1][1] - 9), (servo[-1][0], servo[-1][1] + 9)], fill=(230, 120, 0))
    spk = [V(*R2B(150, -30)), V(*R2B(150, 5)), V(-31, 20), V(30, 20)]
    d.line(spk, fill=(20, 150, 200), width=6)
    d.polygon([(spk[-1][0] - 16, spk[-1][1]), (spk[-1][0], spk[-1][1] - 9), (spk[-1][0], spk[-1][1] + 9)], fill=(20, 150, 200))
    for t, z, col in (("← サーボへ（約 30cm 延長）", -18, (230, 120, 0)), ("← 左肩のスピーカーへ（約 50cm）", 20, (20, 150, 200))):
        tw = d.textlength(t, font=F["s"]); px, py = V(30, z)
        label(d, (px - 24 - tw, py - 14), t, F["s"])
    for t, (x, z), (lx, ly) in (("電池 BOX①②（フタは上へ開く）", R2B(133, 75), (800, 120)),
                                ("ESP32-S3（USB-C は下向き）", R2B(122, -40), (800, 420)),
                                ("アンプ（丸穴のどこでも）", R2B(157, -30), (800, 470))):
        ax, ay = V(x, z)
        d.line([(ax, ay), (lx - 6, ly + 12)], fill=GRAY, width=2)
        label(d, (lx, ly), t, F["s"])
    text_block(d, 30, 620, [
        "1. 電池 BOX 2 個を上の枠に縦に、ESP32-S3 を左下の枠に縦に（USB-C が下）、アンプを右下の丸穴に、結束バンドで留める。",
        "2. サーボの線は中央寄りの丸穴と背骨のつなぎ帯に沿わせて左のヨークへ。肩スピーカーの線は左肩の帯①に沿わせる。",
        "・ESP32 のアンテナ（基板の端のジグザグ部分）の上に電池や金属を重ねない。",
    ], PW - 60, font=F["s"])
    header(d, 5, "ヨーク右に電装を載せる（背中側から見た図）")
    return im


def p_wiring():
    im, d = panel(6, "")
    def blk(x, y, w, h, t, col=(235, 240, 250)):
        d.rounded_rectangle([x, y, x + w, y + h], 10, fill=col, outline=(60, 60, 60), width=2)
        for i, ln in enumerate(t.split("\n")):
            tw = d.textlength(ln, font=F["s"])
            d.text((x + w / 2 - tw / 2, y + 10 + i * 26), ln, font=F["s"], fill="black")
    def wire(pts, col, w=5):
        d.line(pts, fill=col, width=w)
    RED_, ORG = (210, 40, 40), (230, 130, 0)
    d.text((24, 70), "案 1：今の部品だけ（単 3×4 本を全部に使う）", font=FB["s"], fill="black")
    blk(30, 115, 170, 80, "電池 BOX\n単3×2")
    blk(30, 225, 170, 80, "電池 BOX\n単3×2")
    blk(250, 170, 150, 80, "スイッチ\n（BOX のもの）")
    blk(440, 170, 150, 80, "ダイオード\n1N4007")
    blk(660, 95, 170, 70, "ESP32-S3\n5V / GND")
    blk(660, 195, 170, 70, "アンプ\nVIN / GND")
    blk(660, 295, 170, 70, "サーボ SG90\n赤 / 茶")
    blk(900, 95, 240, 70, "ESP32 の GPIO\n→ サーボの橙")
    blk(900, 195, 240, 70, "アンプ → 左肩の\nスピーカー（約 50cm）")
    blk(440, 295, 150, 80, "コンデンサ\n470〜1000µF")
    wire([(200, 155), (222, 155), (222, 265), (200, 265)], RED_)
    d.text((140, 200), "直列", font=F["s"], fill=RED_)
    wire([(222, 210), (250, 210)], RED_); wire([(400, 210), (440, 210)], RED_)
    wire([(590, 210), (630, 210), (630, 130), (660, 130)], RED_); wire([(630, 210), (630, 230), (660, 230)], RED_)
    wire([(630, 230), (630, 330), (660, 330)], RED_); wire([(590, 335), (630, 335)], RED_)
    wire([(830, 330), (870, 330), (870, 130), (900, 130)], ORG, 4)
    text_block(d, 24, 405, [
        "・電池 4 本直列の新品は 6.4V。ダイオードで約 0.7V 下げて ESP32 の 5V ピンへ（3V3 ピンには入れない）。GND は全部共通。",
        "・コンデンサは＋−の向きに注意して、サーボの赤と茶の間（サーボの近く）に入れる。",
    ], PW - 50, font=F["s"])
    d.text((24, 520), "案 2：より安定（モバイルバッテリーを足す）", font=FB["s"], fill="black")
    text_block(d, 24, 565, [
        "・ESP32-S3 とアンプは USB-C からモバイルバッテリー（5V）で動かし、サーボだけ単 3×4 本＋ダイオードにする。GND はつなぐ。",
        "・案 1 は電池が減ると ESP32 が先に止まりやすい（本番は新品電池で）。案 2 は止まりにくい。",
        "・PC と USB でつなぐ時は電池のスイッチを切る。",
    ], PW - 50, font=F["s"])
    header(d, 6, "配線（電源のつなぎ方は実装の担当の方と確認）")
    return im


def p_styro():
    im, d = panel(7, "")
    s = 2.2
    ox, oy = 50, 110
    def rect_dim(x, y, w, h):
        d.rectangle([x, y, x + w * s, y + h * s], fill=(130, 205, 235), outline=(45, 135, 180), width=3)
    rect_dim(ox, oy, 17, 40); rect_dim(ox + 60, oy, 17, 40)
    text_block(d, ox, oy + 40 * s + 12, ["脚 ×2", "16〜18×40mm", "長さ 100mm"], 200, font=F["s"], gap=2)
    rect_dim(ox + 160, oy, 117, 25)
    text_block(d, ox + 160, oy + 25 * s + 12, ["天板 ×1", "117×25mm（厚さ 25）", "長さ 100mm"], 300, font=F["s"], gap=2)
    bx, by = 640, 110
    d.rectangle([bx, by, bx + 117 * s, by + 25 * s], fill=(130, 205, 235), outline=(45, 135, 180), width=3)
    d.rectangle([bx, by + 25 * s, bx + 17 * s, by + 65 * s], fill=(130, 205, 235), outline=(45, 135, 180), width=3)
    d.rectangle([bx + 100 * s, by + 25 * s, bx + 117 * s, by + 65 * s], fill=(130, 205, 235), outline=(45, 135, 180), width=3)
    d.rectangle([bx - 10, by + 65 * s, bx + 117 * s + 10, by + 65 * s + 14], fill=MDF, outline=MDF_D)
    d.rectangle([bx + 23 * s, by + 47 * s, bx + 56 * s, by + 65 * s], fill=(60, 60, 60))
    d.rectangle([bx + 61 * s, by + 47 * s, bx + 94 * s, by + 65 * s], fill=(60, 60, 60))
    d.line([(bx + 117 * s + 26, by), (bx + 117 * s + 26, by + 65 * s)], fill=ACC, width=3)
    d.text((bx + 117 * s + 34, by + 60), "65mm", font=FB["m"], fill=ACC)
    d.text((bx - 10, by + 65 * s + 24), "組んだ形（下の電池の上に約 20mm のすき間）", font=F["s"], fill="black")
    text_block(d, 30, 430, [
        "1. 手持ちの 25mm スタイロから、カッターで脚 2 本と天板 1 枚を切り出す。",
        "2. 強力両面テープ（または木工用ボンド）で「コの字」に貼る。",
        "3. 脚をヨーク右の両脇の斜線入りの刻印枠に立て、外側の φ4.5 丸穴 4 つに長い結束バンドを通して橋を留める（短いのを 2 本つないでもよい）。",
        "・橋の上下は開いているので、付けたまま電池のフタの開け閉めと USB-C の抜き差しができる。",
    ], PW - 60, font=F["s"])
    header(d, 7, "右の厚み合わせ：スタイロの「コの字」橋")
    return im


def p_speaker():
    im, d = panel(8, "")
    # 横から見た重なり（左が前＝コート側、右が体側）
    ox, oy, s = 60, 200, 3.4
    H = 68 * s
    def layer(x, t, h, col):
        y0 = oy + (H - h) / 2
        d.rectangle([x, y0, x + t * s, y0 + h], fill=col, outline=(60, 60, 60), width=2)
        return x + t * s
    x = layer(ox, 6, H, MDF)                                      # P7A
    xs = x
    d.rectangle([x, oy + (H - 40 * s) / 2, x + 20 * s, oy + (H + 40 * s) / 2], fill=(45, 45, 45), outline=(20, 20, 20))   # スピーカー
    d.rectangle([x, oy, x + 6 * s, oy + (H - 41 * s) / 2], fill=MDF, outline=(60, 60, 60))          # P7B（上）
    d.rectangle([x, oy + (H + 41 * s) / 2, x + 6 * s, oy + H], fill=MDF, outline=(60, 60, 60))      # P7B（下）
    x = x + 20 * s
    x2 = layer(x, 6, H, MDF)                                      # P7C
    x3 = layer(x2, 4, H, (250, 215, 110))                          # スポンジ
    for yy in (oy + 14, oy + H - 14):
        d.line([(ox - 14, yy), (x2 + 4, yy)], fill=(20, 20, 20), width=3)
        d.rectangle([ox - 30, yy - 9, ox - 14, yy + 9], fill=(20, 20, 20))
    for t, xx, (lx, ly) in (("P7A 台座（前・刻印面を前）", ox + 3 * s, (ox + 150, oy - 64)), ("P7B 胴枠（スピーカーの周り）", xs + 3 * s, (ox + 150, oy - 32)),
                           ("P7C 押さえ", x + 3 * s, (ox + 150, oy))):
        d.line([(xx, oy + 4), (xx, ly + 12), (lx - 6, ly + 12)], fill=GRAY, width=2)
        d.text((lx, ly), t, font=F["s"], fill="black")
    d.text((xs + 10 * s - 50, oy + H / 2 - 12), "スピーカー", font=F["s"], fill="white")
    d.text((x3 + 10, oy + H / 2 - 12), "スポンジ（体側）", font=F["s"], fill="black")
    d.text((ox - 40, oy + H + 14), "← 前（コート側）　結束バンド ×3、ロック頭は前", font=F["s"], fill=ACC)
    # P7A を前から
    V = View(930, 260, 2.0)
    draw_part(d, "P7A", V, eng=True)
    for ang, lab, dx in ((116, "帯①（左肩の上から）", -60), (209, "帯①b（胸の中央へ）", -150), (306, "帯⑤（左わきの分岐へ）", -90)):
        a = math.radians(ang)
        px, py = V(66 * math.cos(a), 66 * math.sin(a))
        label(d, (px + dx, py - 14), lab, F["s"])
    d.text((800, 440), "P7A を前から（右＝本人の左）", font=F["s"], fill=GRAY)
    text_block(d, 30, 530, [
        "1. 前から順に P7A（刻印面が前）→ スピーカー（コーンが前）＋周りに P7B → P7C を重ねる。線は P7B・P7C の切り欠きから出す。",
        "2. 周りの 3 つの丸穴に結束バンドを通して締める。ロック頭は前（P7A 側）に置き、体に当たらないようにする。",
        "3. P7C の体側にスポンジを貼る。",
    ], PW - 60, font=F["s"])
    header(d, 8, "左肩スピーカーを組む（コートとは留めない）")
    return im


def p_cut():
    im, d = panel(9, "")
    y, sc = 78, 13.0
    for no, short, route, cm in STRAPS:
        d.rounded_rectangle([30, y, 30 + cm * sc, y + 34], 6, fill=STRAP)
        tag(d, (30 + 44, y + 17), no, FB["s"])
        d.text((30 + cm * sc + 14, y + 2), f"{cm}cm  {short}", font=FB["s"], fill="black")
        y += 47
    total = sum(LEN.values())
    d.text((30, y + 4), f"合計 {total}cm（1.5m を 2 本で足りる。3 本目は失敗した時の予備）", font=FB["s"], fill=ACC)
    y += 46
    for i, pk in enumerate(PACKS, 1):
        d.text((30, y), f"{i} 本目（150cm）: " + " + ".join(f"{n} {LEN[n]}" for n in pk) + f" = {sum(LEN[n] for n in pk)}cm",
               font=F["s"], fill="black")
        y += 30
    text_block(d, 30, y + 14, [
        "・長さは目安（胸囲 80cm・肩幅 370〜390mm から計算し、両端を 2 連スリットに通して折り返す分 各 7cm を含む）。長めに切り、着て締めてから端を 5cm 残して切りそろえる。",
        "・切ったらすぐテープにマジックで番号を書く。切り口はライターで一瞬あぶる。",
    ], PW - 60, font=F["s"])
    header(d, 9, "帯（PP テープ 25mm）を切る")
    return im


def p_route():
    im, d = panel(10, "")
    V = View(300, 70 + 380 * 0.78, 0.78)
    C.draw_body(d, V)
    front_harness(d, V)
    label(d, (24, 640), "前（相手から見た図・右＝本人の左）", F["s"], box=False)
    V2 = View(880, 70 + 380 * 0.78, 0.78, back=True)
    C.draw_body(d, V2, back=True)
    for k in ("P1L", "P1R"):
        draw_part(d, k, V2)
    sx, sz = MF["shoulder_strap_center"]; sa = math.radians(30)
    ua = C.L2B(182.0, -66.0)
    for side, lab_s, lab_u in ((1, "①", "③"), (-1, "②", "④")):
        band(d, (side * sx, sz), (side * (sx + 42 * math.sin(sa)), C.z_sh(70) - 2), V2, lab=lab_s)
        band(d, (side * ua[0], ua[1]), (side * 210, ua[1] + 8), V2, lab=lab_u)
    for zb in MF["bridge_z"]:
        band(d, (40, zb), (-40, zb), V2)
    label(d, (640, 640), "後ろ（背中側から・左＝本人の左）", F["s"], box=False)
    text_block(d, 30, 690, [
        "・帯の番号＝刻印の点の数。①は左肩を越えて P7A の上の耳へ、②は右肩を越えて胸の中央 P5A へ。③④はわきの下を通って前へ。",
        "・⑤はできるだけ短く（P7A と P6J の耳の間 2cm くらい）。P6J は左わきの前〜横に来る。",
    ], PW - 60, font=F["s"], bg=True)
    header(d, 10, "帯をつなぐ（前と後ろ）")
    return im


def p_wear():
    im, d = panel(11, "")
    V = View(290, 70 + 380 * 0.78, 0.78)
    C.draw_body(d, V)
    p7, hub, p6 = front_harness(d, V, labels=False, hi="④")
    for (x, z), n in (((-150, -105), "1"), ((-75, 90), "2"), ((p7[0], p7[1] + 10), "3"), ((p6[0] + 20, p6[1]), "4")):
        px, py = V(x, z)
        d.ellipse([px - 19, py - 19, px + 19, py + 19], fill=ACC)
        tw = d.textlength(n, font=FB["m"]); d.text((px - tw / 2, py - 16), n, font=FB["m"], fill="white")
    text_block(d, 590, 80, [
        "1. 帯④（赤）を胸の中央のリングから外し、ベストのように袖を通して背負ってから、④を通し直して締める。毎回外すのが面倒なら、25mm のワンタッチバックルを④の途中に入れる。",
        "2. ①②の長さで高さを合わせる。ヨークの上の辺が肩の線のすぐ下、07 土台の上端が肩の線の約 5mm 下。",
        "3. P7A（スピーカー）が左の鎖骨の下に来るよう ①・①b・⑤ を合わせる。⑤は短く。",
        "4. 腕を下ろして、P6J が二の腕の内側に当たらないか確かめる（当たる時は知らせる）。",
        "5. 最後にレインコートを羽織る。背中の切れ目は、「！」を動かして確かめてから切る。",
    ], 570, font=F["s"])
    header(d, 11, "着る・合わせる")
    return im


def page(panels, title, sub):
    W = PW * 2 + 30; H = PH * 2 + 120
    pg = Image.new("RGB", (W, H), (246, 244, 239))
    d = ImageDraw.Draw(pg)
    d.text((20, 18), title, font=FB["xl"], fill="black")
    d.text((22, 70), sub, font=F["m"], fill=(80, 80, 80))
    for i, p in enumerate(panels):
        pg.paste(p, (10 + (i % 2) * (PW + 10), 110 + (i // 2) * (PH + 10)))
    return pg


if __name__ == "__main__":
    out = C.HERE / "preview"
    pages = [
        page([p_parts(), p_base(), p_mech(), p_join()], "「！」ハーネス v4 組み立て手順（1/3）部品・機構・ヨーク",
             "数字は手順の順番。帯の番号は丸数字（＝刻印の点の数）。切断データ: svg_for_vls375/p2hacks_harness_v4_…_with_engrave.svg"),
        page([p_sponge(), p_elec(), p_wiring(), p_styro()], "「！」ハーネス v4 組み立て手順（2/3）体側・電装・スタイロ",
             "電装の配線は実装の担当の方と確認してから"),
        page([p_speaker(), p_cut(), p_route(), p_wear()], "「！」ハーネス v4 組み立て手順（3/3）スピーカー・帯・着る",
             "帯の長さは目安。長めに切って、着てから切りそろえる"),
    ]
    import fitz
    pdf = fitz.open()
    for i, pg in enumerate(pages, 1):
        path = out / f"v4_組み立て手順_{i}.png"
        pg.save(path)
        rect = fitz.Rect(0, 0, 842, 842 * pg.height / pg.width)
        pdf.new_page(width=rect.width, height=rect.height).insert_image(rect, filename=str(path))
        print("saved", path.name, pg.size)
    pdf.save(out / "v4_組み立て手順.pdf", deflate=True, garbage=3)
    print("saved pdf")

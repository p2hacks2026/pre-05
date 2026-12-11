"""v2 電装（本人の手描き構成 2026-12-10）を、ブレッドボード配線図（清書）のとおり装着具 v4 に配線したイメージ。
python -I tools/make_electronics_concept.py  →  preview/v4_電装取り付けイメージ.png

配線の正本は firmware/exclaim_test/breadboard_v2.png（線の番号 1〜20 もそれと同じ）。
寸法は仮（実物未計測）:
  ブレッドボード①（ESP32 を挿した物、本人の写真から推定）55×85mm
  ブレッドボード②（400 穴）55×82mm。行は右ヨークのローカル x に沿う（行 1＝MB102 の端が首側）
    列は z に沿う: 右レール（5V・GND）が z の小さい側（橋の下の①に近い側）、左レール（サーボの電池）が z の大きい側
  9V 電池 BOX 32×60mm、MP3-TF-16P 21×21mm、単 3×2 電池 BOX は v4 の枠のまま
"""
import importlib.util
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("concept", HERE / "make_concept.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
MF, R2B, L2B = C.MF, C.R2B, C.L2B

FONT, FB = "C:/Windows/Fonts/meiryo.ttc", "C:/Windows/Fonts/meiryob.ttc"
f_big, f_mid, f_sm, f_xs = (ImageFont.truetype(FB, 31), ImageFont.truetype(FB, 23),
                            ImageFont.truetype(FONT, 18), ImageFont.truetype(FONT, 15))
f_num, f_pinb = ImageFont.truetype(FB, 13), ImageFont.truetype(FB, 15)
BB_C, BB_O = (250, 250, 246), (150, 150, 150)
ESP_C, MP3_C, MOD_C, BAT_C = (25, 25, 30), (30, 90, 170), (30, 120, 60), (45, 45, 45)
RED, BLK, ORG, GRN, TEAL = (215, 30, 30), (30, 30, 30), (245, 130, 0), (20, 150, 70), (0, 140, 160)
PUR, BRN, BLU, GRY, CAP = (130, 60, 190), (120, 70, 30), (40, 90, 200), (120, 120, 120), (20, 20, 80)

# ---------------------------------------------------------------- ブレッドボード②の穴（右ヨークのローカル座標 mm）
B2 = (92, 174, 18, 73)                         # x0, x1, z0, z1
RX = lambda r: 96 + (r - 1) * 2.54             # 行 r の x
ZC = dict(rm=20.5, rp=23.5, j=28.0, i=30.5, h=33.0, g=35.5, f=38.0,
          e=45.6, d=48.1, c=50.7, b=53.2, a=55.8, lp=63.5, lm=66.5)
H = lambda col, r: (RX(r), ZC[col])

# 線（清書の番号, 色, ローカル座標の点列, 行き先）。最後の点が②の外へ出る所
WIRES = [
    (1, BLK, [(84, 8), (84, H("e", 1)[1]), (92, H("e", 1)[1])], "9V"),
    (4, GRN, [(RX(18), 2), H("j", 18)], "ESP"),
    (5, TEAL, [(RX(24), 2), H("j", 24)], "ESP"),
    (6, ORG, [(RX(26), 2), H("e", 26)], "ESP"),
    (7, GRY, [(RX(27), 2), H("j", 27)], "ESP"),
    (2, RED, [(RX(28), 2), H("rp", 28)], "ESP"),
    (3, BLK, [(RX(29), 2), H("rm", 29)], "ESP"),
    (8, RED, [H("j", 16), H("rp", 16)], None),
    (9, BLK, [H("j", 22), H("rm", 22)], None),
    (11, PUR, [H("j", 21), (RX(21), 12), (100, 12)], "SPK"),
    (11, PUR, [H("j", 23), (RX(23), 14.5), (100, 14.5)], "SPK"),
    (12, BRN, [H("lm", 17), (RX(17), 82)], "SERVO"),
    (13, RED, [H("lp", 18), (RX(18), 82)], "SERVO"),
    (14, ORG, [H("a", 26), (RX(19.2), 59.6), (RX(19.2), 82)], "SERVO"),
    (16, RED, [H("lp", 27), (RX(27), 84)], "BAT"),
    (17, RED, [H("c", 29), (RX(28), 52.5), (RX(28), 84)], "BAT"),
    (17, BLK, [H("a", 29), (RX(29), 84)], "BAT"),
    (18, BLK, [H("lm", 30), (172.5, 68.5), (172.5, 84)], "BAT"),
    (19, BLK, [H("lm", 25), (RX(25) + 0.8, 60), (RX(25) + 0.8, 26), H("rm", 25)], None),
    (20, GRY, [H("f", 27), (180, ZC["f"])], "BTN"),
    (20, BLK, [H("rm", 30), (180, ZC["rm"])], "BTN"),
]


def rect_local(d, P, x0, x1, z0, z1, fill, outline=None, width=1):
    d.polygon([P(*R2B(x, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))], fill=fill, outline=outline, width=width)


def dots_local(d, P, x0, x1, z0, z1, step=5.08):
    x = x0 + 3
    while x < x1 - 2:
        z = z0 + 3
        while z < z1 - 2:
            X, Y = P(*R2B(x, z)); d.ellipse([X - 1, Y - 1, X + 1, Y + 1], fill=(190, 190, 190)); z += step
        x += step


def wire(d, pts, col, w=5):
    d.line(pts, fill=col, width=w, joint="curve")


def label_at(d, xy, text, font=f_xs, fill="black"):
    bb = d.multiline_textbbox(xy, text, font=font)
    d.rectangle([bb[0] - 4, bb[1] - 2, bb[2] + 4, bb[3] + 2], fill=(255, 255, 255), outline=(170, 170, 170))
    d.multiline_text(xy, text, font=font, fill=fill)


def tag(d, xy, n, col, r=11):
    x, y = xy
    d.ellipse([x - r, y - r, x + r, y + r], fill="white", outline=col, width=3)
    s = str(n); d.text((x - d.textlength(s, font=f_num) / 2, y - 9), s, font=f_num, fill=col)


def centroid(T):
    return float(T[..., 0].mean()), float(T[..., 2].mean())


def draw_board2(d, P, detail=False):
    """ブレッドボード②と、その上の部品・線（清書のとおり）。detail=True で穴・抵抗・番号まで描く"""
    x0, x1, z0, z1 = B2
    rect_local(d, P, x0, x1, z0, z1, BB_C, BB_O, 2)
    if detail:
        for r in range(1, 31):
            for c in "abcdefghij":
                X, Y = P(*R2B(*H(c, r))); d.ellipse([X - 2, Y - 2, X + 2, Y + 2], fill=(200, 200, 200))
        for c, col in (("rm", BLU), ("rp", RED), ("lp", RED), ("lm", BLU)):
            d.line([P(*R2B(x0 + 2, ZC[c])), P(*R2B(x1 - 2, ZC[c]))], fill=col, width=3)
    else:
        dots_local(d, P, x0, x1, z0, z1)
    rect_local(d, P, x0, 125, z0, z1, MOD_C)                                   # MB102（行 1〜13）
    rect_local(d, P, RX(15.5), RX(23.5), 31, 52.5, MP3_C)                      # MP3（行 16〜23）
    rect_local(d, P, RX(15.5), RX(16.5), 34, 49, (190, 190, 190))              # microSD（上＝行 16 側）
    rect_local(d, P, RX(21) - 1.6, RX(21) + 1.6, 61.5, 68.5, CAP)              # コンデンサ（行 21）
    w = 4 if detail else 2
    if detail:                                                                 # 抵抗 h17–h24
        pts = [P(*R2B(*H("h", 17)))]
        for k in range(1, 14):
            pts.append(P(*R2B(RX(17) + k * (RX(24) - RX(17)) / 14, ZC["h"] + (1.1 if k % 2 else -1.1))))
        pts.append(P(*R2B(*H("h", 24)))); d.line(pts, fill=(150, 100, 40), width=3)
    for n, col, pts, _ in WIRES:
        wire(d, [P(*R2B(*p)) for p in pts], col, w)
        if detail:
            for p in (pts[0],):
                X, Y = P(*R2B(*p)); d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill=col, outline="white")


def exit_pt(P, kind):
    """行き先ごとに、②から出る線の端（画面座標）をまとめて返す"""
    return [P(*R2B(*pts[-1])) for _, _, pts, k in WIRES if k == kind]


def back_base(title, sub, W=820, H_=1100, s=1.45):
    im = Image.new("RGBA", (W, H_), (255, 255, 255, 255)); d = ImageDraw.Draw(im)
    def P(X, Z): return (W / 2 - X * s, 520 - Z * s)
    P.s = s
    C.draw_body(d, P, back=True)
    C.tri_fill(d, C.ST, lambda q: (q[0], q[2]), P, C.PINK)
    for yk in C.YOKES:
        C.poly_fill(d, yk, P, C.MDF, C.MDF_D, 2)
    for h in C.YOKE_H:
        if h[0] == "circle":
            x, y = P(h[1], h[2]); r = max(1.5, h[3] * s); d.ellipse([x - r, y - r, x + r, y + r], fill=(75, 55, 35))
        else:
            xs = [q[0] for q in h[1]]
            d.polygon([P(*q) for q in h[1]], fill=C.SKIN if (max(xs) - min(xs) > 30) else (60, 45, 30))
    C.tri_fill(d, C.BASE, lambda q: (q[0], q[2]), P, (165, 165, 165))
    C.tri_fill(d, C.SHAFT, lambda q: (q[0], q[2]), P, (120, 120, 120))
    C.tri_fill(d, C.SERVO, lambda q: (q[0], q[2]), P, (60, 80, 170))
    C.tri_fill(d, C.UP, lambda q: (q[0], q[2]), P, C.RED)
    sx, sz = MF["shoulder_strap_center"]; sa = math.radians(MF["shoulder_strap_angle"])
    t = 0.0
    while sz + t * math.cos(sa) < C.z_sh(max(60.0, sx + t * math.sin(sa))) + 2:
        t += 1.0
    tops = {}
    for side in (1, -1):
        top = (side * (sx + t * math.sin(sa)), sz + t * math.cos(sa))
        C.band(d, (side * sx, sz), top, P); tops[side] = top
        ua = L2B(*MF["ua_center_local"])
        C.band(d, (side * ua[0], ua[1]), (side * 205, ua[1] - 8), P)
    for zb in MF["bridge_z"]:
        C.band(d, (40, zb), (-40, zb), P)
    d.rectangle([8, 6, 700, 74], fill=(255, 255, 255))
    d.text((16, 12), title, font=f_mid, fill="black")
    d.text((16, 46), sub, font=f_sm, fill=(60, 60, 60))
    d.text((W - 150, 470), "本人の右 →", font=f_sm, fill="black"); d.text((16, 470), "← 本人の左", font=f_sm, fill="black")
    return im, d, P, tops


# 橋の下（MDF の上）に載せる物
def draw_lower(d, P):
    for _, x0, x1, z0, z1 in MF["bays_right_local"][:2]:      # サーボ用の電池 BOX×2（v4 の枠）
        rect_local(d, P, x0, x1, z0, z1, BAT_C)
        rect_local(d, P, x0 + 4, x1 - 4, z0 + 5, z1 - 5, (45, 130, 65))
    rect_local(d, P, 106, 165, -86, -2, BB_C, BB_O, 2)          # ブレッドボード①
    dots_local(d, P, 106, 165, -86, -2)
    rect_local(d, P, 121, 150, -78, -10, ESP_C)                 # ESP32-S3
    rect_local(d, P, 126, 145, -14, -4, (60, 60, 65))           # アンテナ（上）
    rect_local(d, P, 124, 132, -84, -77, (190, 190, 195)); rect_local(d, P, 139, 147, -84, -77, (190, 190, 195))  # USB-C（下）


def draw_upper(d, P, detail=False):
    fin_in, fin_out = MF["styro_feet_local"]
    rect_local(d, P, fin_in[1], fin_out[2], fin_in[3], fin_in[4], (150, 210, 235), C.STYRO_O, 3)  # スタイロ橋の天板
    rect_local(d, P, 76, 136, -22, 8, (35, 35, 35))                                              # 9V 電池 BOX
    draw_board2(d, P, detail)


# ---------------------------------------------------------------- ① 橋の下
def panel_lower():
    im, d, P, tops = back_base("① 背中・スタイロ橋の下（MDF に直接）",
                               "右ヨーク P1R：サーボ用の電池 BOX×2 と ESP32 のブレッドボード①")
    draw_lower(d, P)
    for _, x0, x1, z0, z1 in MF["styro_feet_local"]:
        rect_local(d, P, x0, x1, z0, z1, None, C.STYRO_O, 2)
    # ESP32 からの 6 本（④〜⑦・②・③）：①の上の縁 → 橋の上の②へ
    for k, (n, col) in enumerate(((4, GRN), (5, TEAL), (6, ORG), (7, GRY), (2, RED), (3, BLK))):
        x = 139 + k * 5
        wire(d, [P(*R2B(x, -12)), P(*R2B(x, 6))], col, 3)
    # 電池 BOX の線：橋の縁を回って②の左レールへ
    for x, col in ((118, RED), (124, BLK), (150, RED), (156, BLK)):
        wire(d, [P(*R2B(x, 80)), P(*R2B(x, 92))], col, 3)
    x, y = P(*R2B(160, 8)); label_at(d, (x + 14, y - 8), "ESP32 の 6 本は\n①の上の縁から\n橋の上の②へ")
    x, y = P(*R2B(135, -95)); label_at(d, (x - 80, y + 8), "ブレッドボード①（ESP32）\nUSB-C は下向き・挿したまま")
    x, y = P(*R2B(133, 96)); label_at(d, (x - 90, y - 70), "単3×2 電池 BOX×2（サーボ用・エネループ）\n線は橋の縁から②の左レールへ")
    notes = [("ブレッドボード①＋ESP32（約55×85mm・推定）", (120, 120, 120)),
             ("電池 BOX×2（サーボ用・約4.8V）", (45, 130, 65)),
             ("ESP32 → ②の線（16・17・13・14・5Vin・GND）", GRN),
             ("スタイロ橋の脚（この上に天板＝②の面）", (65, 165, 210)),
             ("※ サーボの線はもう①から出さない（②の a26 と左レールから）", ORG)]
    for i, (t_, c) in enumerate(notes):
        d.rectangle([18, 905 + i * 30, 38, 925 + i * 30], fill=c); d.text((46, 902 + i * 30), t_, font=f_sm, fill="black")
    return im.convert("RGB")


# ---------------------------------------------------------------- ② 橋の上
def panel_upper():
    im, d, P, tops = back_base("② 背中・スタイロ橋の上（外側の層）",
                               "天板にブレッドボード②と 9V 電池。線は清書の配線図どおり")
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    draw_lower(dl, P)
    lay.putalpha(lay.getchannel("A").point(lambda v: v * 45 // 100))
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    draw_upper(d, P)
    zt = MF["bridge_z"][0]
    srv = centroid(C.SERVO)
    # サーボの 3 本（茶・赤・橙）：②の上の縁 → 上のつなぎ帯 → 左ヨークのサーボ
    for (n, col, pts, k), off in zip([w for w in WIRES if w[3] == "SERVO"], (-4, 0, 4)):
        a = P(*R2B(*pts[-1]))
        y = P(0, zt + 2)[1] + off
        wire(d, [a, (a[0], y), (P(srv[0], 0)[0], y), (P(*srv)[0] + off, P(*srv)[1])], col, 3)
    # スピーカー線（紫）：②の首側 → 上のつなぎ帯 → 左肩の帯①
    a = exit_pt(P, "SPK")[0]; y = P(0, zt + 10)[1]
    wire(d, [a, (a[0], y), P(MF["shoulder_strap_center"][0], zt + 10), P(*tops[1])], PUR, 4)
    # ボタン線（灰・黒）：②の外側の端 → 右肩の帯②
    a = exit_pt(P, "BTN")[0]; tp = P(*tops[-1])
    wire(d, [a, (tp[0] + 8, tp[1])], GRY, 4); wire(d, [(a[0] + 4, a[1] + 4), (tp[0] + 13, tp[1] + 3)], BLK, 3)
    x, y = P(*tops[1]); label_at(d, (x - 230, y - 70), "スピーカー線 → 左肩を越えて\n前の P7A へ（約 70cm）", fill=PUR)
    x, y = P(*tops[-1]); label_at(d, (x + 20, y - 70), "ボタン線 → 右肩を越えて\n胸の P5A へ（約 70cm）", fill=(80, 80, 80))
    x, y = P(srv[0], zt); label_at(d, (x - 40, y + 26), "サーボの線（茶・赤・橙）は\n上の帯に沿わせて左へ", fill=(180, 90, 0))
    notes = [("ブレッドボード②（400 穴・55×82mm）", (150, 150, 150)),
             ("5V 電源モジュール MB102（行 1〜13）", MOD_C), ("MP3-TF-16P（行 16〜23）", MP3_C),
             ("9V 電池 BOX（MB102 の DC ジャックへ）", (35, 35, 35)), ("コンデンサ C（左レール・行 21）", CAP),
             ("拡大は ④", (255, 255, 255))]
    for i, (t_, c) in enumerate(notes):
        d.rectangle([18, 885 + i * 30, 38, 905 + i * 30], fill=c, outline=(150, 150, 150)); d.text((46, 882 + i * 30), t_, font=f_sm, fill="black")
    return im.convert("RGB")


# ---------------------------------------------------------------- ③ 正面（コートの下）
def panel_front():
    im = C.front_harness_view(); d = ImageDraw.Draw(im)
    W, s = 820, 1.25
    def P(X, Z): return (W / 2 + X * s, 470 - Z * s)
    d.rectangle([0, 0, W, 75], fill="white")
    d.rectangle([0, 960, W, 1100], fill="white")
    sh_L, sh_R = (72.0, 82.0), (-72.0, 82.0)
    off = 9
    a, b = P(*sh_L), P(*C.SPK)
    wire(d, [(a[0] + off, a[1]), (b[0] + off, b[1] - 20)], PUR, 5)
    a, b = P(*sh_R), P(*C.HUB)
    wire(d, [(a[0] - off, a[1]), (b[0] - 30, b[1] - 30)], GRY, 5)
    hx, hy = b
    d.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=(60, 60, 60))
    d.ellipse([hx - 8, hy - 8, hx + 8, hy + 8], fill=(220, 40, 40))
    label_at(d, (hx - 330, hy - 150), "胸のボタン：P5A の中央の穴（φ52）\n体側に基板を貼り、頭を 2〜4mm 出す", fill="black")
    sx, sy = P(*C.SPK)
    label_at(d, (sx - 150, sy - 150), "スピーカー（MP3 の SPK1/SPK2）", fill=PUR)
    d.text((16, 12), "③ 正面（コートの下）", font=f_mid, fill="black")
    d.text((16, 46), "背中から来た線は肩の帯に沿わせる", font=f_sm, fill=(60, 60, 60))
    d.text((16, 975), "・紫＝スピーカー線（線 11。左肩の帯①に沿う）", font=f_sm, fill=PUR)
    d.text((16, 1005), "・灰＝ボタン線（線 20。右肩の帯②に沿う・2 本ねじる）", font=f_sm, fill=(80, 80, 80))
    d.text((16, 1035), "・帯には数か所を結束バンドで留める", font=f_sm, fill="black")
    return im


# ---------------------------------------------------------------- ④ ブレッドボード②の拡大（装着具の上の向きのまま）
def panel_zoom():
    W, H_, s = 820, 1100, 5.3
    im = Image.new("RGB", (W, H_), (255, 255, 255)); d = ImageDraw.Draw(im)
    X0, Z0 = R2B(128, 40)
    def P(X, Z): return (W / 2 - (X - X0) * s, 500 - (Z - Z0) * s)
    P.s = s
    draw_upper(d, P, detail=True)
    # 番号（清書の配線図と同じ）
    seen = set()
    for n, col, pts, kind in WIRES:
        if (n, kind) in seen:
            continue
        seen.add((n, kind))
        i = len(pts) // 2
        a, b = P(*R2B(*pts[i - 1])), P(*R2B(*pts[i]))
        tag(d, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), n, col)
    tag(d, P(*R2B(RX(20.5), 33)), 10, BRN); tag(d, P(*R2B(RX(21), 71)), 15, CAP)
    # 部品の名前
    for (x, z), t_, col in (((108, 45), "MB102\n左＝OFF\n右＝5V", "white"), ((RX(19.5), 42), "MP3", "white")):
        X, Y = P(*R2B(x, z)); d.multiline_text((X - 24, Y - 20), t_, font=f_pinb, fill=col, align="center")
    X, Y = P(*R2B(106, -8)); d.text((X - 30, Y - 10), "9V 電池", font=f_pinb, fill="white")
    # 行番号（1・16・23・30）
    for r in (1, 16, 23, 30):
        X, Y = P(*R2B(RX(r), 77)); d.text((X - 8, Y - 8), str(r), font=f_num, fill=(90, 90, 90))
    # 行き先
    def dest(kind, text, col, dx=0, dy=0):
        pts = exit_pt(P, kind); X = sum(p[0] for p in pts) / len(pts); Y = sum(p[1] for p in pts) / len(pts)
        bb = d.multiline_textbbox((0, 0), text, font=f_xs)
        x = max(12, min(X + dx, W - bb[2] - 12))
        label_at(d, (x, Y + dy), text, f_xs, col)
    dest("SERVO", "→ 上の帯 → 左ヨークのサーボ\n（茶・赤・橙）", (180, 90, 0), -40, -62)
    dest("BAT", "↓ 橋の縁を回って\n下の電池 BOX A・B へ", BLK, 10, -55)
    dest("ESP", "↑ 橋の下の①（ESP32）から\n6 本（16・17・13・14・5Vin・GND）", GRN, -10, 130)
    dest("SPK", "← スピーカー\n（上の帯 → 左肩 → P7A）", PUR, -210, 0)
    dest("BTN", "→ 右肩 → 胸のボタン\n（約 70cm×2）", (80, 80, 80), 20, -70)
    d.rectangle([0, 0, W, 80], fill="white")
    d.text((16, 12), "④ ブレッドボード②の拡大（装着具に付けた向きのまま）", font=f_mid, fill="black")
    d.text((16, 46), "丸の番号＝清書の配線図（breadboard_v2.png）の線の番号", font=f_sm, fill=(60, 60, 60))
    d.text((16, 985), "・行 1（MB102 の端）が首側、行 30 が肩側。5V の右レールが下（①に近い側）", font=f_sm, fill="black")
    d.text((16, 1015), "・サーボの電池の左レールが上。電池とサーボの線は上の縁から出る", font=f_sm, fill="black")
    d.text((16, 1045), "・線は抜けないように、組み終わったらテープで押さえる", font=f_sm, fill="black")
    return im


if __name__ == "__main__":
    ims = [panel_lower(), panel_upper(), panel_zoom(), panel_front()]
    W = 2 * 820 + 30
    out = Image.new("RGB", (W, 2 * 1100 + 140), (245, 243, 238))
    dd = ImageDraw.Draw(out)
    dd.text((20, 16), "P2HACKS 2026 「！」電装 v2 を配線図（清書）どおりに装着具 v4 に付けたイメージ", font=f_big, fill="black")
    dd.text((22, 62), "寸法は仮・実物未計測。ESP32-S3＋MP3-TF-16P＋SG90＋胸のボタン（本人の手描き構成 2026-12-10）",
            font=f_sm, fill=(70, 70, 70))
    for i, im in enumerate(ims):
        out.paste(im, (10 + (i % 2) * 830, 110 + (i // 2) * 1110))
    p = C.HERE / "preview" / "v4_電装取り付けイメージ.png"
    out.save(p)
    print("saved", p, out.size)
